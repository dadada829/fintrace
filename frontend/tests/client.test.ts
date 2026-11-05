import { describe, expect, it, vi } from "vitest";

import { apiGet, apiGetBytes } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { listRuns } from "@/lib/api/runs";
import { runListPageSchema } from "@/lib/api/schemas";

const TOKEN = "unit-test-token-0123456789abcdef-0123456789";
const RUN = {
  run_id: "7b0c1c7e-3f0a-4d55-9a53-5d1b0b6f2a10",
  kind: "due_diligence",
  status: "succeeded",
  created_at: "2026-11-02T10:00:00+00:00",
  updated_at: "2026-11-02T10:05:00+00:00",
  finished_at: "2026-11-02T10:05:00+00:00",
  cancel_requested_at: null,
  report_available: true,
  report_version: 1,
  workflow_phase: "published",
};

function respond(status: number, body: unknown, init?: { raw?: boolean }) {
  return vi.fn(async () =>
    new Response(init?.raw ? (body as string) : JSON.stringify(body), {
      status,
      headers: { "Content-Type": init?.raw ? "text/html" : "application/json" },
    }),
  );
}

function envelope(code: string, message: string, data: unknown = null, details?: unknown) {
  return { code, message, data, trace_id: "trace-abc", details: details ?? null };
}

function asFetch(fn: unknown): typeof fetch {
  return fn as unknown as typeof fetch;
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    expect(error).toBeInstanceOf(ApiError);
    return error as ApiError;
  }
  throw new Error("预期失败");
}

describe("apiGet 请求形态", () => {
  it("令牌只在 Authorization header，禁止缓存/Cookie/重定向", async () => {
    const fetchImpl = respond(200, envelope("OK", "success", { schema_version: "p7-run-read-v1", items: [] }));
    await listRuns({ status: "running", limit: 500 }, { token: TOKEN, fetchImpl });
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/p7/runs?status=running&limit=100");
    expect(url).not.toContain(TOKEN);
    expect((init.headers as Record<string, string>).Authorization).toBe(`Bearer ${TOKEN}`);
    expect(init.cache).toBe("no-store");
    expect(init.credentials).toBe("omit");
    expect(init.redirect).toBe("error");
  });

  it("拒绝非同源相对路径", async () => {
    await expect(
      apiGet("https://evil.example/x", runListPageSchema, { token: TOKEN, fetchImpl: respond(200, {}) }),
    ).rejects.toThrow("同源");
  });
});

describe("apiGetBytes 认证 Range", () => {
  const bytes = Uint8Array.from({ length: 10 }, (_, index) => index + 1);

  function rangedFetch(options?: { etag?: string; badRange?: boolean; contentType?: string }) {
    return vi.fn(async (_input: string, init: RequestInit) => {
      const range = new Headers(init.headers).get("Range") ?? "";
      const match = /^bytes=(\d+)-(\d+)$/.exec(range);
      if (!match) throw new Error("缺少 Range");
      const start = Number(match[1]);
      const end = Math.min(Number(match[2]), bytes.length - 1);
      const body = bytes.slice(start, end + 1);
      return new Response(body, {
        status: 206,
        headers: {
          "Content-Type": options?.contentType ?? "application/pdf",
          "Content-Range": options?.badRange
            ? "bytes 0-1/10"
            : `bytes ${start}-${end}/${bytes.length}`,
          ETag: options?.etag ?? '"same"',
        },
      });
    });
  }

  it("按 Range 分段请求、校验 Content-Range/ETag 并原样拼装", async () => {
    const fetchImpl = rangedFetch();
    const result = await apiGetBytes(
      "/p7/runs/r/sources/d/file",
      { token: TOKEN, fetchImpl: asFetch(fetchImpl) },
      "application/pdf",
      4,
    );
    expect([...new Uint8Array(result)]).toEqual([...bytes]);
    expect(fetchImpl).toHaveBeenCalledTimes(3);
    for (const [, init] of fetchImpl.mock.calls as unknown as [string, RequestInit][]) {
      expect((init.headers as Record<string, string>).Authorization).toBe(`Bearer ${TOKEN}`);
      expect((init.headers as Record<string, string>).Range).toMatch(/^bytes=\d+-\d+$/);
      expect(init.cache).toBe("no-store");
    }
  });

  it("服务端忽略 Range 返回 200 时接受完整响应", async () => {
    const fetchImpl = vi.fn(async () =>
      new Response(bytes, {
        status: 200,
        headers: { "Content-Type": "application/pdf", ETag: '"full"' },
      }),
    );
    const result = await apiGetBytes(
      "/p7/runs/r/sources/d/file",
      { token: TOKEN, fetchImpl: asFetch(fetchImpl) },
      "application/pdf",
      4,
    );
    expect([...new Uint8Array(result)]).toEqual([...bytes]);
  });

  it("Content-Range 不连续/格式非法 → incompatible", async () => {
    const error = await failure(
      apiGetBytes(
        "/p7/runs/r/sources/d/file",
        { token: TOKEN, fetchImpl: asFetch(rangedFetch({ badRange: true })) },
        "application/pdf",
        4,
      ),
    );
    expect(error.kind).toBe("incompatible");
  });

  it("分段读取中 ETag 变化 → conflict，不混合两份原件", async () => {
    let calls = 0;
    const fetchImpl = vi.fn(async (_input: string, init: RequestInit) => {
      const range = new Headers(init.headers).get("Range") ?? "";
      const match = /^bytes=(\d+)-(\d+)$/.exec(range);
      const start = Number(match![1]);
      const end = Math.min(Number(match![2]), bytes.length - 1);
      calls += 1;
      return new Response(bytes.slice(start, end + 1), {
        status: 206,
        headers: {
          "Content-Type": "application/pdf",
          "Content-Range": `bytes ${start}-${end}/${bytes.length}`,
          ETag: calls === 1 ? '"v1"' : '"v2"',
        },
      });
    });
    const error = await failure(
      apiGetBytes(
        "/p7/runs/r/sources/d/file",
        { token: TOKEN, fetchImpl: asFetch(fetchImpl) },
        "application/pdf",
        4,
      ),
    );
    expect(error.kind).toBe("conflict");
  });

  it("主动取消在途分段 → aborted", async () => {
    const controller = new AbortController();
    const fetchImpl = vi.fn(async (_input: string, init: RequestInit) => {
      const range = new Headers(init.headers).get("Range") ?? "";
      const match = /^bytes=(\d+)-(\d+)$/.exec(range);
      const start = Number(match![1]);
      if (start > 0) throw new DOMException("aborted", "AbortError");
      return new Response(bytes.slice(0, 4), {
        status: 206,
        headers: {
          "Content-Type": "application/pdf",
          "Content-Range": `bytes 0-3/${bytes.length}`,
          ETag: '"v1"',
        },
      });
    });
    const pending = apiGetBytes(
      "/p7/runs/r/sources/d/file",
      { token: TOKEN, fetchImpl: asFetch(fetchImpl), signal: controller.signal },
      "application/pdf",
      4,
    );
    controller.abort();
    expect((await failure(pending)).kind).toBe("aborted");
  });

  it("原件类型不符 → incompatible", async () => {
    const error = await failure(
      apiGetBytes(
        "/p7/runs/r/sources/d/file",
        { token: TOKEN, fetchImpl: asFetch(rangedFetch({ contentType: "text/html" })) },
        "application/pdf",
        4,
      ),
    );
    expect(error.kind).toBe("incompatible");
  });
});

describe("响应解析与错误分类", () => {
  it("成功信封通过运行时校验，允许后端新增可忽略字段", async () => {
    const fetchImpl = respond(
      200,
      envelope("OK", "success", {
        schema_version: "p7-run-read-v1",
        items: [{ ...RUN, future_field: "x" }],
        next_cursor: "abc",
      }),
    );
    const page = await listRuns({}, { token: TOKEN, fetchImpl });
    expect(page.items[0]?.run_id).toBe(RUN.run_id);
    expect(page.next_cursor).toBe("abc");
  });

  it.each([
    [401, "SYS_1004", "unauthorized"],
    [403, "SYS_1005", "forbidden"],
    [404, "SYS_1002", "not_found"],
    [404, "RUN_4001", "not_found"],
    [409, "RUN_4002", "conflict"],
    [422, "SYS_1001", "validation"],
    [500, "SYS_1007", "not_enabled"],
    [503, "INF_2001", "unavailable"],
    [500, "SYS_1000", "unavailable"],
  ])("HTTP %i / %s → %s", async (status, code, kind) => {
    const error = await failure(
      listRuns({}, { token: TOKEN, fetchImpl: respond(status, envelope(code, "服务器文案")) }),
    );
    expect(error.kind).toBe(kind);
    expect(error.code).toBe(code);
    expect(error.traceId).toBe("trace-abc");
    expect(error.message).toBe("服务器文案");
  });

  it("代理返回非 JSON 的 502 视为服务不可用，而不是没有数据", async () => {
    const error = await failure(
      listRuns({}, { token: TOKEN, fetchImpl: respond(502, "<html>Bad Gateway</html>", { raw: true }) }),
    );
    expect(error.kind).toBe("unavailable");
  });

  it("未知 schema_version → incompatible，不猜字段继续渲染", async () => {
    const error = await failure(
      listRuns(
        {},
        {
          token: TOKEN,
          fetchImpl: respond(200, envelope("OK", "success", { schema_version: "p7-run-read-v2", items: [] })),
        },
      ),
    );
    expect(error.kind).toBe("incompatible");
    expect(error.message).toContain("p7-run-read-v2");
  });

  it("字段类型偏差 → incompatible", async () => {
    const error = await failure(
      listRuns(
        {},
        {
          token: TOKEN,
          fetchImpl: respond(
            200,
            envelope("OK", "success", {
              schema_version: "p7-run-read-v1",
              items: [{ ...RUN, report_available: "yes" }],
            }),
          ),
        },
      ),
    );
    expect(error.kind).toBe("incompatible");
  });

  it("网络失败 → network；主动中止 → aborted", async () => {
    const down = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    expect((await failure(listRuns({}, { token: TOKEN, fetchImpl: down }))).kind).toBe("network");

    const controller = new AbortController();
    controller.abort();
    const aborted = vi.fn(async () => {
      throw new DOMException("aborted", "AbortError");
    });
    expect(
      (await failure(listRuns({}, { token: TOKEN, fetchImpl: aborted, signal: controller.signal }))).kind,
    ).toBe("aborted");
  });
});

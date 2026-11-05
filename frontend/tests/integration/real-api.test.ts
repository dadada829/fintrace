/**
 * 真实 API 集成检查（F0 退出条件）：经 Next.js 同源入口访问隔离环境中的真实 FastAPI。
 *
 * 前置：scripts/p7_frontend_dev_stack.py setup / serve / seed-runs，以及 `npm run start`。
 * 环境变量：
 *   FINTRACE_DEV_MANIFEST  隔离环境 manifest 路径（含测试主体令牌，令牌不输出）
 *   FINTRACE_WEB_ORIGIN    同源入口，默认 http://127.0.0.1:3000
 */
import { readFileSync } from "node:fs";

import { beforeAll, describe, expect, it } from "vitest";

import { apiGet } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { listRuns } from "@/lib/api/runs";
import { envelopeSchema, runListPageSchema } from "@/lib/api/schemas";

interface Manifest {
  schema: string;
  principals: Record<string, { token: string; enabled: boolean; permissions: string[] }>;
  runs: Record<string, string[]>;
}

const manifestPath = process.env.FINTRACE_DEV_MANIFEST;
const origin = process.env.FINTRACE_WEB_ORIGIN ?? "http://127.0.0.1:3000";
let manifest: Manifest;

function token(name: string): string {
  const value = manifest.principals[name]?.token;
  if (!value) throw new Error(`manifest 缺少主体 ${name}`);
  return value;
}

function runsOf(name: string): string[] {
  return manifest.runs[name] ?? [];
}

async function raw(path: string, init: RequestInit = {}) {
  const response = await fetch(`${origin}/api/v1${path}`, { ...init, redirect: "manual" });
  const body = await response.json().catch(() => null);
  return { response, body, envelope: envelopeSchema.safeParse(body) };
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

beforeAll(() => {
  if (!manifestPath) throw new Error("需要 FINTRACE_DEV_MANIFEST");
  manifest = JSON.parse(readFileSync(manifestPath, "utf-8")) as Manifest;
  expect(manifest.schema).toMatch(/^p7_fe_dev_[0-9a-f]{32}$/);
  expect(runsOf("fe-owner").length).toBeGreaterThan(0);
  expect(runsOf("fe-peer").length).toBeGreaterThan(0);
});

describe("认证读取真实可见任务（同源入口）", () => {
  it("fe-owner 只看到自己创建的 run，响应通过前端运行时契约", async () => {
    const page = await listRuns({ limit: 100 }, { token: token("fe-owner"), baseUrl: origin });
    const expected = [...runsOf("fe-owner")].sort();
    const ids = page.items.map((run) => run.run_id);
    // 隔离 schema 还会承载 F3 审批夹具产生的 governed_tools run；它们属于同一
    // 主体但不在 manifest 的尽调清单里。这里验证“至少包含全部 manifest run，
    // 且不出现他人 run”，而不是把开发库随时间增长误判为越权。
    expect(ids).toEqual(expect.arrayContaining(expected));
    expect(ids.some((id) => runsOf("fe-peer").includes(id))).toBe(false);
    for (const run of page.items.filter((item) => expected.includes(item.run_id))) {
      expect(run.kind).toBe("due_diligence");
      expect(["succeeded", "canceled"]).toContain(run.status);
      expect(run.report_available).toBe(run.status === "succeeded");
    }
  });

  it("fe-peer 只看到自己的 run", async () => {
    const page = await listRuns({ limit: 100 }, { token: token("fe-peer"), baseUrl: origin });
    expect(page.items.map((run) => run.run_id).sort()).toEqual([...runsOf("fe-peer")].sort());
  });

  it("fe-auditor（view_all_runs）看到全部 run；键集分页无重复无遗漏", async () => {
    const expected = [...runsOf("fe-owner"), ...runsOf("fe-peer")].sort();
    const seen: string[] = [];
    let cursor: string | null = null;
    // 开发库会随验收运行增长：按实际数量分页直到游标耗尽，而不是硬编码页数。
    for (let i = 0; i < expected.length + 200; i += 1) {
      const page = await listRuns({ cursor, limit: 1 }, { token: token("fe-auditor"), baseUrl: origin });
      seen.push(...page.items.map((run) => run.run_id));
      cursor = page.next_cursor ?? null;
      if (!cursor) break;
    }
    expect(new Set(seen).size).toBe(seen.length);
    expect(seen).toEqual(expect.arrayContaining(expected));
  });

  it("状态过滤由服务端执行", async () => {
    const page = await listRuns(
      { status: "running", limit: 100 },
      { token: token("fe-auditor"), baseUrl: origin },
    );
    expect(page.items.every((run) => run.status === "running")).toBe(true);
  });
});

describe("拒绝路径", () => {
  it("缺少 Authorization → 401 SYS_1004（信封完整）", async () => {
    const { response, envelope } = await raw("/p7/runs");
    expect(response.status).toBe(401);
    expect(envelope.success && envelope.data.code).toBe("SYS_1004");
  });

  it.each([
    ["格式非法的令牌", "short"],
    ["格式合法但未登记的令牌", "x".repeat(64)],
  ])("%s → unauthorized", async (_label, value) => {
    const error = await failure(listRuns({}, { token: value, baseUrl: origin }));
    expect(error.kind).toBe("unauthorized");
    expect(error.status).toBe(401);
  });

  it("已禁用主体 → unauthorized", async () => {
    const error = await failure(listRuns({}, { token: token("fe-disabled"), baseUrl: origin }));
    expect(error.kind).toBe("unauthorized");
  });

  it("缺 view_run → forbidden 403 SYS_1005", async () => {
    const error = await failure(listRuns({}, { token: token("fe-no-run"), baseUrl: origin }));
    expect(error.kind).toBe("forbidden");
    expect(error.code).toBe("SYS_1005");
  });

  it("跨主体读取他人 run 快照 → 404（不泄露存在性），与随机 UUID 无法区分", async () => {
    const other = runsOf("fe-owner")[0]!;
    const crossed = await raw(`/p7/runs/${other}`, {
      headers: { Authorization: `Bearer ${token("fe-peer")}` },
    });
    const random = await raw(`/p7/runs/${crypto.randomUUID()}`, {
      headers: { Authorization: `Bearer ${token("fe-peer")}` },
    });
    expect(crossed.response.status).toBe(404);
    expect(random.response.status).toBe(404);
    expect(crossed.envelope.success && crossed.envelope.data.code).toBe(
      random.envelope.success && random.envelope.data.code,
    );
  });

  it("篡改游标 → 422 validation", async () => {
    const error = await failure(
      apiGet("/p7/runs?cursor=tampered-cursor", runListPageSchema, {
        token: token("fe-auditor"),
        baseUrl: origin,
      }),
    );
    expect(error.kind).toBe("validation");
  });

  it("旧 run 入口在 P7 开启时同样拒绝匿名/跨主体（防旁路）", async () => {
    const other = runsOf("fe-owner")[0]!;
    const anonymous = await raw(`/runs/${other}`);
    expect(anonymous.response.status).toBe(401);
    const crossed = await raw(`/runs/${other}`, {
      headers: { Authorization: `Bearer ${token("fe-peer")}` },
    });
    expect(crossed.response.status).toBe(404);
  });

  it("跨来源写请求被后端拒绝（403）", async () => {
    const own = runsOf("fe-owner")[0]!;
    const { response } = await raw(`/p7/runs/${own}/cancel`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token("fe-owner")}`, Origin: "http://evil.example" },
    });
    expect(response.status).toBe(403);
  });
});

describe("同源入口行为（记录实测值，供部署冻结）", () => {
  // G-02 已由后端中间件修复。G-01 在 Next rewrites 直连入口仍不满足；F2 写命令/SSE
  // 的生产与验收入口是 scripts/p7_same_origin_proxy.py（见 integration/proxy.test.ts）。

  it("页面响应带安全头，且不暴露框架标识", async () => {
    const response = await fetch(`${origin}/tasks`);
    expect(response.status).toBe(200);
    expect(response.headers.get("x-content-type-options")).toBe("nosniff");
    expect(response.headers.get("x-frame-options")).toBe("DENY");
    expect(response.headers.get("referrer-policy")).toBe("no-referrer");
    expect(response.headers.get("x-powered-by")).toBeNull();
  });

  it("API 转发不向浏览器泄露后端内部地址", async () => {
    const { response } = await raw("/p7/runs?limit=1", {
      headers: { Authorization: `Bearer ${token("fe-owner")}` },
    });
    expect(response.status).toBe(200);
    for (const [, value] of response.headers) expect(value).not.toContain("127.0.0.1:8000");
  });

  it("认证读取响应带 Cache-Control: no-store（G-02 已由后端 no-store 中间件修复）", async () => {
    const { response } = await raw("/p7/runs?limit=1", {
      headers: { Authorization: `Bearer ${token("fe-owner")}` },
    });
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control") ?? "").toContain("no-store");
  });

  const proxyMode = process.env.FINTRACE_SAME_ORIGIN_PROXY === "1";
  (proxyMode ? it : it.fails)(
    "[G-01] 同源写请求通过 Origin 校验（终态 run 取消 → 409，无副作用）",
    async () => {
      const own = runsOf("fe-owner")[0]!;
      const { response } = await raw(`/p7/runs/${own}/cancel`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token("fe-owner")}`, Origin: origin },
      });
      // Next 直连仍会 403（Host 被改写）；代理入口保留 Host，应到达后端并返回 409。
      expect(response.status).toBe(409);
    },
  );
});

/**
 * F2 真实链路集成检查（隔离环境 + 同源代理入口）。
 *
 * 覆盖：快照水位、事件分页、SSE 追平与断线续读、创建幂等、真实取消、
 * 恢复冲突、输入枚举。所有写命令都携带浏览器同源 Origin（Node fetch 不会
 * 自动生成），因此仍由后端 `same_origin` 实际校验。
 *
 * 运行：
 *   FINTRACE_DEV_MANIFEST=<manifest> FINTRACE_WEB_ORIGIN=http://127.0.0.1:3000 \
 *     npx vitest run --config vitest.integration.config.ts tests/integration/f2.test.ts
 */
import { readFileSync } from "node:fs";

import { beforeAll, describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api/errors";
import { fetchInputs } from "@/lib/api/reports";
import {
  cancelRun,
  createDueDiligenceRun,
  getRunSnapshot,
  listRunEvents,
  listRuns,
  resumeRun,
} from "@/lib/api/runs";
import { readSse } from "@/lib/tasks/sse";

interface Manifest {
  principals: Record<string, { token: string }>;
  runs: Record<string, string[]>;
  input_sha256: string;
}

const manifestPath = process.env.FINTRACE_DEV_MANIFEST;
const origin = process.env.FINTRACE_WEB_ORIGIN ?? "http://127.0.0.1:3000";
let manifest: Manifest;
let token: string;
let options: {
  token: string;
  baseUrl: string;
  fetchImpl: typeof fetch;
};

/** Node fetch 不自动带 Origin；这里显式模拟浏览器同源写请求。 */
const browserFetch = (async (input: RequestInfo | URL, init: RequestInit = {}) => {
  const headers = new Headers(init.headers);
  headers.set("Origin", origin);
  return fetch(input, { ...init, headers });
}) as typeof fetch;

async function waitTerminal(runId: string, timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    const snapshot = await getRunSnapshot(runId, options);
    if (["succeeded", "failed", "canceled"].includes(snapshot.status)) return snapshot;
    if (Date.now() > deadline) throw new Error("任务未在期限内进入终态");
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
}

async function stream(runId: string, after: number) {
  const response = await fetch(
    `${origin}/api/v1/p7/runs/${runId}/stream?after=${after}`,
    { headers: { Authorization: `Bearer ${token}`, Accept: "text/event-stream" } },
  );
  expect(response.status).toBe(200);
  expect(response.body).not.toBeNull();
  const events: { id: number; type: string | null; data: Record<string, unknown> }[] = [];
  let terminal = false;
  for await (const record of readSse(response.body!)) {
    if (record.kind === "comment") {
      if (record.text.trim() === "terminal") terminal = true;
      continue;
    }
    events.push({
      id: Number(record.id),
      type: record.event,
      data: JSON.parse(record.data) as Record<string, unknown>,
    });
  }
  return { events, terminal };
}

beforeAll(() => {
  if (!manifestPath) throw new Error("需要 FINTRACE_DEV_MANIFEST");
  manifest = JSON.parse(readFileSync(manifestPath, "utf-8")) as Manifest;
  token = manifest.principals["fe-owner"]?.token ?? "";
  expect(token.length).toBeGreaterThan(0);
  options = { token, baseUrl: origin, fetchImpl: browserFetch };
});

describe("F2 快照与事件", () => {
  it("终态任务的快照包含水位且不提供写操作", async () => {
    const page = await listRuns({ status: "succeeded", limit: 5 }, options);
    const run = page.items[0];
    expect(run).toBeDefined();
    const snapshot = await getRunSnapshot(run!.run_id, options);
    expect(snapshot.event_watermark).toBeGreaterThan(0);
    expect(snapshot.allowed_operations).toEqual([]);
    expect(["published", "unregistered", "not_published"]).toContain(snapshot.report.state);
  });

  it("事件分页从快照水位衔接，序号严格递增且无重复", async () => {
    const page = await listRuns({ status: "succeeded", limit: 5 }, options);
    const runId = page.items[0]!.run_id;
    const snapshot = await getRunSnapshot(runId, options);
    const events = await listRunEvents(runId, { after: 0, limit: 256 }, options);
    expect(events.run_id).toBe(runId);
    expect(events.watermark).toBe(snapshot.event_watermark);
    const ids = events.events.map((event) => event.event_id);
    expect(ids).toEqual([...ids].sort((a, b) => a - b));
    expect(new Set(ids).size).toBe(ids.length);
    // terminal 表示终态 run 已追平水位；>256 事件的第一页仍有后续页。
    expect(events.terminal).toBe(events.next_after >= snapshot.event_watermark);
    expect(events.next_after).toBe(Math.min(snapshot.event_watermark, ids.at(-1) ?? 0));

    // 从当前页末尾继续，必须从 next_after+1 开始，不重发已读事件。
    if (events.next_after < snapshot.event_watermark) {
      const next = await listRunEvents(
        runId,
        { after: events.next_after, limit: 256 },
        options,
      );
      expect(next.events[0]?.event_id).toBe(events.next_after + 1);
    }
  });

  it("SSE 从 0 追平全部持久事件后发送 : terminal", async () => {
    const page = await listRuns({ status: "succeeded", limit: 5 }, options);
    const runId = page.items[0]!.run_id;
    const snapshot = await getRunSnapshot(runId, options);
    const { events, terminal } = await stream(runId, 0);
    expect(terminal).toBe(true);
    expect(events.length).toBe(snapshot.event_watermark);
    expect(events.map((event) => event.id)).toEqual(
      Array.from({ length: snapshot.event_watermark }, (_, index) => index + 1),
    );
    expect(events.some((event) => event.type === "run_succeeded")).toBe(true);
    expect(events[0]?.data.schema_version).toBe("p7-run-event-v1");
  });

  it("断线后从最后应用事件续读，不重复已应用事件", async () => {
    const page = await listRuns({ status: "succeeded", limit: 5 }, options);
    const runId = page.items[0]!.run_id;
    const all = await listRunEvents(runId, { after: 0, limit: 256 }, options);
    const mid = all.events[Math.floor(all.events.length / 2)]!.event_id;
    const { events, terminal } = await stream(runId, mid);
    expect(terminal).toBe(true);
    expect(events.length).toBe(all.watermark - mid);
    expect(events[0]?.id).toBe(mid + 1);
    expect(events.at(-1)?.id).toBe(all.watermark);
  });
});

describe("F2 创建 / 取消 / 恢复（真实写命令）", () => {
  it("创建返回真实 run；同一请求身份重放返回同一任务", async () => {
    const body = {
      input_sha256: manifest.input_sha256,
      create_request_id: crypto.randomUUID(),
      budget_limits: { tokens: "0", tool_calls: "0", replans: "2" },
    };
    const created = await createDueDiligenceRun(body, options);
    expect(["pending", "running"]).toContain(created.status);
    const replay = await createDueDiligenceRun(body, options);
    expect(replay.run_id).toBe(created.run_id);

    const snapshot = await waitTerminal(created.run_id);
    expect(snapshot.status).toBe("succeeded");
    expect(snapshot.allowed_operations).toEqual([]);
    expect(["published", "unregistered"]).toContain(snapshot.report.state);
  });

  it("取消返回 202/已登记语义；最终状态由快照确认", async () => {
    const created = await createDueDiligenceRun(
      {
        input_sha256: manifest.input_sha256,
        create_request_id: crypto.randomUUID(),
        budget_limits: { tokens: "0", tool_calls: "0", replans: "2" },
      },
      options,
    );
    const accepted = await cancelRun(created.run_id, options);
    expect(accepted.accepted).toBe(true);
    expect(accepted.run_id).toBe(created.run_id);
    expect(accepted.cancel_requested_at).toBeTruthy();

    const snapshot = await waitTerminal(created.run_id);
    expect(["canceled", "succeeded"]).toContain(snapshot.status);
    expect(snapshot.allowed_operations).toEqual([]);
    if (snapshot.status === "canceled") {
      expect(snapshot.cancel_requested_at).toBeTruthy();
      expect(snapshot.report.state).toBe("not_published");
    }
  });

  it("重复取消由服务端去重，不产生第二个命令效果", async () => {
    const created = await createDueDiligenceRun(
      {
        input_sha256: manifest.input_sha256,
        create_request_id: crypto.randomUUID(),
        budget_limits: { tokens: "0", tool_calls: "0", replans: "2" },
      },
      options,
    );
    const first = await cancelRun(created.run_id, options);
    expect(first.accepted).toBe(true);
    await waitTerminal(created.run_id);
    await expect(cancelRun(created.run_id, options)).rejects.toBeInstanceOf(ApiError);
  });

  it("恢复终态任务返回 409 冲突（真实状态条件）", async () => {
    const page = await listRuns({ status: "succeeded", limit: 1 }, options);
    const runId = page.items[0]!.run_id;
    const snapshot = await getRunSnapshot(runId, options);
    expect(snapshot.status).toBe("succeeded");
    const version = snapshot.workflow?.version ?? 0;
    try {
      await resumeRun(
        runId,
        { request_id: crypto.randomUUID(), expected_version: version },
        options,
      );
      throw new Error("终态任务不应接受恢复");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect((error as ApiError).kind).toBe("conflict");
      expect((error as ApiError).status).toBe(409);
    }
  });
});

describe("F2 创建输入枚举", () => {
  it("只返回当前主体可用输入与预算天花板，不含事实/来源正文", async () => {
    const inputs = await fetchInputs(options);
    expect(inputs.length).toBeGreaterThan(0);
    for (const input of inputs) {
      expect(input.input_sha256).toMatch(/^[0-9a-f]{64}$/);
      expect(input.entity_id).toMatch(/^[0-9a-f-]{36}$/);
      expect(input.periods.length).toBeGreaterThan(0);
      expect(Object.keys(input.budget_limits).sort()).toEqual([
        "replans",
        "tokens",
        "tool_calls",
      ]);
      expect(Object.keys(input)).not.toContain("payload");
      expect(Object.keys(input)).not.toContain("facts");
    }
  });
});

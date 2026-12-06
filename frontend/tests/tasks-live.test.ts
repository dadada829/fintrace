import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api/errors";
import type { RunSnapshot } from "@/lib/api/schemas";
import {
  livePhaseLabel,
  runLiveSession,
  type LiveState,
} from "@/lib/tasks/live";

const RUN_ID = "8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10";
const RUN_B = "1b2c3d4e-5f60-4718-9a8b-7c6d5e4f3021";
const NOW = new Date("2026-11-04T10:00:00.000Z");

function snapshot(overrides: Partial<RunSnapshot> = {}): RunSnapshot {
  return {
    schema_version: "p7-run-read-v1",
    run_id: RUN_ID,
    kind: "due_diligence",
    status: "running",
    created_at: NOW.toISOString(),
    updated_at: NOW.toISOString(),
    consumption_stopped: false,
    lease_held: false,
    budget_limits: { tokens: "0", tool_calls: "0", replans: "2" },
    budget_snapshot: {},
    event_watermark: 0,
    steps: [],
    workflow: { phase: "state_executor", version: 3, block_reason: null, states: [] },
    report: { state: "not_published", readable: false, read_access: "not_published" },
    context_audit: { enabled: null, policy_version: null, template_version: null, audit_count: 0 },
    allowed_operations: ["cancel"],
    ...overrides,
  };
}

function event(id: number, type = "step_started") {
  return {
    schema_version: "p7-run-event-v1" as const,
    event_id: id,
    type,
    created_at: NOW.toISOString(),
    payload: {},
  };
}

function envelope(data: unknown, status = 200): Response {
  return new Response(
    JSON.stringify({ code: status >= 400 ? "SYS_1000" : "OK", message: "ok", data, trace_id: "t1" }),
    { status, headers: { "content-type": "application/json" } },
  );
}

function eventPage(ids: number[], after: number, watermark: number): Response {
  return envelope({
    schema_version: "p7-run-read-v1",
    run_id: RUN_ID,
    watermark,
    terminal: false,
    next_after: ids.length > 0 ? ids[ids.length - 1] : after,
    events: ids.map((id) => event(id)),
  });
}

function streamResponse(chunks: string[]): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(new TextEncoder().encode(chunk));
      controller.close();
    },
  });
  return new Response(body, {
    status: 200,
    headers: { "content-type": "text/event-stream" },
  });
}

function sseEvent(id: number, type: string, payload: Record<string, unknown> = {}): string {
  return `id: ${id}\nevent: ${type}\ndata: ${JSON.stringify({
    schema_version: "p7-run-event-v1",
    ...payload,
  })}\n\n`;
}

function harness(
  handler: (url: URL, init: RequestInit) => Response | Promise<Response>,
): { fetchImpl: typeof fetch; requests: string[] } {
  const requests: string[] = [];
  const fetchImpl = (async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://127.0.0.1");
    requests.push(`${init.method ?? "GET"} ${url.pathname}${url.search}`);
    return handler(url, init);
  }) as typeof fetch;
  return { fetchImpl, requests };
}

async function run(
  fetchImpl: typeof fetch,
  extra: {
    signal?: AbortSignal;
    sleep?: (ms: number, signal: AbortSignal) => Promise<void>;
    onUpdate?: (state: LiveState) => void;
    maxRetries?: number;
    previous?: LiveState;
  } = {},
): Promise<{ states: LiveState[]; error: unknown }> {
  const states: LiveState[] = [];
  let error: unknown = null;
  const controller = extra.signal ? null : new AbortController();
  try {
    await runLiveSession({
      runId: RUN_ID,
      token: "test-token",
      signal: extra.signal ?? controller!.signal,
      fetchImpl,
      now: () => NOW,
      sleep: extra.sleep ?? (async () => {}),
      maxRetries: extra.maxRetries,
      previous: extra.previous,
      onUpdate: (state) => {
        states.push(state);
        extra.onUpdate?.(state);
      },
    });
  } catch (cause) {
    error = cause;
  }
  return { states, error };
}

function last(states: LiveState[]): LiveState {
  const value = states[states.length - 1];
  if (!value) throw new Error("未产生状态");
  return value;
}

describe("任务实时状态机", () => {
  it("先快照后历史事件；已终态追平水位时不建立长连接", async () => {
    const { fetchImpl, requests } = harness((url) => {
      if (url.pathname.endsWith("/stream")) throw new Error("终态不应建立长连接");
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2, 3], Number(url.searchParams.get("after")), 3);
      }
      return envelope(snapshot({ status: "succeeded", event_watermark: 3 }));
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeNull();
    const final = last(states);
    expect(final.stopReason).toBe("terminal");
    expect(final.cursor).toBe(3);
    expect(final.events.map((item) => item.event_id)).toEqual([1, 2, 3]);
    expect(requests.some((item) => item.includes("/stream"))).toBe(false);
  });

  it("实时追加按事件序号去重；终态以快照确认后停止", async () => {
    let snapshots = 0;
    let streams = 0;
    const { fetchImpl } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        streams += 1;
        return streamResponse([
          sseEvent(3, "step_started"),
          sseEvent(2, "step_started"),
          sseEvent(4, "run_succeeded", { reason: null }),
          ": terminal\n\n",
        ]);
      }
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2], Number(url.searchParams.get("after")), 2);
      }
      snapshots += 1;
      return envelope(
        snapshots === 1
          ? snapshot({ event_watermark: 2 })
          : snapshot({ status: "succeeded", event_watermark: 4 }),
      );
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeNull();
    const final = last(states);
    expect(final.stopReason).toBe("terminal");
    expect(final.events.map((item) => item.event_id)).toEqual([1, 2, 3, 4]);
    expect(streams).toBe(1);
  });

  it("缺号时按事件分页补齐后再继续", async () => {
    let afterGapCalls = 0;
    const { fetchImpl, requests } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        return streamResponse([sseEvent(5, "step_started"), ": terminal\n\n"]);
      }
      if (url.pathname.endsWith("/events")) {
        const after = Number(url.searchParams.get("after"));
        if (after === 0) return eventPage([1, 2], 0, 5);
        afterGapCalls += 1;
        // 第一次读取缺号区间返回空页（模拟瞬时不一致），补齐时恢复连续事件。
        return afterGapCalls === 1 ? eventPage([], 2, 5) : eventPage([3, 4, 5], after, 5);
      }
      return envelope(snapshot({ event_watermark: 5 }));
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeNull();
    const final = last(states);
    expect(final.events.map((item) => item.event_id)).toEqual([1, 2, 3, 4, 5]);
    expect(final.stopReason).toBe("terminal");
    expect(requests.filter((item) => item.includes("/events"))).toHaveLength(3);
  });

  it("缺号无法补齐时受控停止，不静默跳过事件", async () => {
    const { fetchImpl, requests } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        return streamResponse([sseEvent(5, "step_started")]);
      }
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2], Number(url.searchParams.get("after")), 2);
      }
      return envelope(snapshot({ event_watermark: 2 }));
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeNull();
    const final = last(states);
    expect(final.stopReason).toBe("error");
    expect(final.cursor).toBe(2);
    expect(final.events.map((item) => item.event_id)).toEqual([1, 2]);
    expect(final.failure?.message).toContain("超出服务端水位");
    expect(requests.filter((item) => item.includes("/stream"))).toHaveLength(1);
  });

  it("未知事件 schema 立即停止且不重连", async () => {
    const { fetchImpl, requests } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        return streamResponse([
          `id: 3\nevent: step_started\ndata: {"schema_version":"p7-run-event-v2"}\n\n`,
        ]);
      }
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2], Number(url.searchParams.get("after")), 2);
      }
      return envelope(snapshot({ event_watermark: 2 }));
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeNull();
    const final = last(states);
    expect(final.stopReason).toBe("incompatible");
    expect(final.failure?.kind).toBe("incompatible");
    expect(requests.filter((item) => item.includes("/stream"))).toHaveLength(1);
  });

  it("服务端撤权信号清除内容并停止订阅", async () => {
    const { fetchImpl } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        return streamResponse([
          `event: authorization_changed\ndata: {"schema_version":"p7-run-event-v1","action":"clear_view"}\n\n`,
        ]);
      }
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2], Number(url.searchParams.get("after")), 2);
      }
      return envelope(snapshot({ event_watermark: 2 }));
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeNull();
    const final = last(states);
    expect(final.stopReason).toBe("authorization_changed");
    expect(final.cleared).toBe(true);
    expect(final.events).toEqual([]);
    expect(final.snapshot).toBeNull();
  });

  it("连接中断有限重试并保留最后同步状态，重连后追平终态", async () => {
    let snapshots = 0;
    let streams = 0;
    const sleeps: number[] = [];
    const { fetchImpl } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        streams += 1;
        if (streams === 1) {
          // 缺少终态的断流：模拟代理/网络提前关闭。
          return streamResponse([sseEvent(3, "step_started")]);
        }
        return streamResponse([sseEvent(4, "run_succeeded"), ": terminal\n\n"]);
      }
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2], Number(url.searchParams.get("after")), 2);
      }
      snapshots += 1;
      return envelope(
        snapshots === 1
          ? snapshot({ event_watermark: 2 })
          : snapshot({ status: "succeeded", event_watermark: 4 }),
      );
    });
    const { states, error } = await run(fetchImpl, {
      sleep: async (ms) => {
        sleeps.push(ms);
      },
    });
    expect(error).toBeNull();
    expect(sleeps).toEqual([500]);
    const reconnecting = states.find((state) => state.phase === "reconnecting");
    expect(reconnecting?.retryAttempt).toBe(1);
    expect(reconnecting?.events.map((item) => item.event_id)).toEqual([1, 2, 3]);
    expect(reconnecting?.lastSyncedAt).toBe(NOW.toISOString());
    const final = last(states);
    expect(final.stopReason).toBe("terminal");
    expect(final.events.map((item) => item.event_id)).toEqual([1, 2, 3, 4]);
    expect(streams).toBe(2);
  });

  it("重连 401 停止并抛出 unauthorized，由会话层失效", async () => {
    const { fetchImpl } = harness((url) => {
      if (url.pathname.endsWith("/stream")) {
        return envelope(
          { code: "SYS_1004", message: "令牌无效", trace_id: null },
          401,
        );
      }
      if (url.pathname.endsWith("/events")) {
        return eventPage([1, 2], Number(url.searchParams.get("after")), 2);
      }
      return envelope(snapshot({ event_watermark: 2 }));
    });
    const { states, error } = await run(fetchImpl);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).kind).toBe("unauthorized");
    expect(last(states).stopReason).toBe("unauthorized");
  });

  it("手动继续同一 Run 从已应用游标启动并保留事件", async () => {
    const first = harness((url) => {
      if (url.pathname.endsWith("/events")) return eventPage([1, 2], 0, 2);
      if (url.pathname.endsWith("/stream")) return streamResponse([]);
      return envelope(snapshot({ event_watermark: 2 }));
    });
    const previous = last((await run(first.fetchImpl, { maxRetries: 0 })).states);
    expect(previous.stopReason).toBe("error");
    let snapshots = 0;
    const next = harness((url) => {
      if (url.pathname.endsWith("/events")) throw new Error("不得从头重读事件");
      if (url.pathname.endsWith("/stream")) {
        expect(url.searchParams.get("after")).toBe("2");
        return streamResponse([sseEvent(2, "step_started"), sseEvent(3, "run_succeeded"), ": terminal\n\n"]);
      }
      return envelope(++snapshots === 1
        ? snapshot({ event_watermark: 2 })
        : snapshot({ status: "succeeded", event_watermark: 3 }));
    });
    const resumed = await run(next.fetchImpl, { previous });
    expect(resumed.error).toBeNull();
    expect(last(resumed.states).events.map((item) => item.event_id)).toEqual([1, 2, 3]);
  });

  it("中止后不再应用迟到的快照响应", async () => {
    const controller = new AbortController();
    let resolveSnapshot: (response: Response) => void = () => {};
    const fetchImpl = (() =>
      new Promise<Response>((resolve) => {
        resolveSnapshot = resolve;
      })) as typeof fetch;
    const updates: LiveState[] = [];
    const session = runLiveSession({
      runId: RUN_B,
      token: "test-token",
      signal: controller.signal,
      fetchImpl,
      now: () => NOW,
      sleep: async () => {},
      onUpdate: (state) => updates.push(state),
    });
    controller.abort();
    resolveSnapshot(envelope(snapshot({ run_id: RUN_B, event_watermark: 3 })));
    await session;
    expect(updates.filter((state) => state.snapshot !== null)).toEqual([]);
    expect(updates.at(-1)?.phase).not.toBe("connected");
  });

  it("连接状态标签区分连接中/已连接/重连中/停止", () => {
    const base = {
      runId: RUN_ID,
      snapshot: snapshot(),
      events: [],
      cursor: 0,
      watermark: 0,
      terminal: false,
      stopReason: null,
      failure: null,
      lastSyncedAt: null,
      retryAttempt: 0,
      historyComplete: true,
      historyLimitReached: false,
      cleared: false,
    } satisfies Omit<LiveState, "phase">;
    expect(livePhaseLabel({ ...base, phase: "connecting" })).toBe("连接中");
    expect(livePhaseLabel({ ...base, phase: "connected" })).toBe("实时已连接");
    expect(livePhaseLabel({ ...base, phase: "reconnecting", retryAttempt: 2 })).toContain(
      "第 2 次",
    );
    expect(
      livePhaseLabel({ ...base, phase: "stopped", stopReason: "terminal" }),
    ).toContain("终态已追平");
  });
});

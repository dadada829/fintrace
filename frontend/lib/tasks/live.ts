/**
 * 任务实时状态机（F2）。
 *
 * 契约（P7 总方案 §4）：
 * 1. 先读带 `event_watermark` 的快照，再消费水位之后的持久事件；历史事件用
 *    `/events` 前向分页补齐，不用轮询冒充实时。
 * 2. 去重键是 `(run_id, event_id)`；成功应用后才推进游标。
 * 3. 缺号时按协议补齐或做一次快照重同步；仍不连续则受控停止，不静默跳过。
 * 4. 未知 schema 立即停止（版本不兼容），不进入无限重连。
 * 5. 断线有限重试 + 退避，保留最后同步状态并标明非实时；401 停止重试。
 * 6. `authorization_changed` 清除已加载内容并停止订阅。
 * 7. `: terminal` 表示服务端已在终态追平水位；校验游标后关闭。
 *
 * 本模块不依赖 React，IO 可注入，便于按分块/断线/乱序做确定性测试。
 */
import { API_PREFIX } from "@/lib/api/client";
import { ApiError, isApiError, type ApiErrorKind } from "@/lib/api/errors";
import {
  MAX_EVENT_PAGE_SIZE,
  MAX_HISTORY_EVENTS,
  getRunSnapshot,
  listRunEvents,
} from "@/lib/api/runs";
import {
  RUN_EVENT_SCHEMA,
  type RunSnapshot,
} from "@/lib/api/schemas";

import { readSse, type SseRecord } from "./sse";

export type LivePhase = "loading" | "connecting" | "connected" | "reconnecting" | "stopped";

/**
 * SSE 只携带 `id`/`event`/`data`（data 为 payload + schema_version），不含
 * `created_at`。历史分页事件有服务端时间；实时事件没有，因此 `created_at` 为
 * null，另记本地接收时间并在界面标注，不把本地时钟冒充服务端时间。
 */
export interface LiveEvent {
  event_id: number;
  type: string;
  payload: Record<string, unknown>;
  created_at: string | null;
  received_at: string;
}

export type LiveStopReason =
  | "terminal"
  | "authorization_changed"
  | "incompatible"
  | "unauthorized"
  | "error"
  | "aborted"
  | "manual";

export interface LiveFailure {
  kind: ApiErrorKind;
  message: string;
  traceId: string | null;
}

export interface LiveState {
  runId: string;
  phase: LivePhase;
  snapshot: RunSnapshot | null;
  events: LiveEvent[];
  /** 已成功应用的最大事件序号；SSE 重连与缺号补齐都从这里继续。 */
  cursor: number;
  watermark: number;
  terminal: boolean;
  stopReason: LiveStopReason | null;
  failure: LiveFailure | null;
  /** 最后一次成功应用快照/事件的本地时间；不是轮询时间。 */
  lastSyncedAt: string | null;
  retryAttempt: number;
  historyComplete: boolean;
  historyLimitReached: boolean;
  /** 服务端撤权后内容已被清空。 */
  cleared: boolean;
}

export interface LiveDeps {
  runId: string;
  token: string;
  signal: AbortSignal;
  onUpdate: (state: LiveState) => void;
  previous?: LiveState | null;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
  now?: () => Date;
  sleep?: (ms: number, signal: AbortSignal) => Promise<void>;
  maxRetries?: number;
  /** 测试钩子：观察解析到的事件记录顺序。 */
  onRecord?: (record: SseRecord) => void;
}

const DEFAULT_MAX_RETRIES = 5;
const MAX_HISTORY_PAGES = 60;

export function initialLiveState(runId: string): LiveState {
  return {
    runId,
    phase: "loading",
    snapshot: null,
    events: [],
    cursor: 0,
    watermark: 0,
    terminal: false,
    stopReason: null,
    failure: null,
    lastSyncedAt: null,
    retryAttempt: 0,
    historyComplete: false,
    historyLimitReached: false,
    cleared: false,
  };
}

export function isTerminal(status: string): boolean {
  return status === "succeeded" || status === "failed" || status === "canceled";
}

export function isStale(state: LiveState): boolean {
  return (
    state.snapshot !== null &&
    (state.phase === "reconnecting" ||
      (state.phase === "stopped" && state.stopReason !== "terminal" && !state.cleared))
  );
}

export function livePhaseLabel(state: LiveState): string {
  if (state.phase === "loading") return "加载中";
  if (state.phase === "connecting") return "连接中";
  if (state.phase === "connected") return "实时已连接";
  if (state.phase === "reconnecting") return `重连中（第 ${state.retryAttempt} 次）`;
  if (state.stopReason === "terminal") return "同步完成（终态已追平）";
  if (state.stopReason === "authorization_changed") return "已停止（权限已撤销）";
  if (state.stopReason === "unauthorized") return "已停止（会话失效）";
  if (state.stopReason === "incompatible") return "已停止（版本不兼容）";
  if (state.stopReason === "manual") return "已停止（手动）";
  return "已停止（连接中断）";
}

function backoffMs(attempt: number): number {
  return Math.min(500 * 2 ** Math.max(attempt - 1, 0), 5_000);
}

function defaultSleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) {
      resolve();
      return;
    }
    let timer: ReturnType<typeof setTimeout> | null = null;
    const onAbort = () => {
      if (timer !== null) clearTimeout(timer);
      resolve();
    };
    timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

function apiFailure(error: unknown): LiveFailure {
  if (isApiError(error)) {
    return { kind: error.kind, message: error.message, traceId: error.traceId };
  }
  return { kind: "unavailable", message: "读取实时状态时发生未知错误", traceId: null };
}

/** 把非 2xx 的 SSE 响应转成与 JSON 端点同口径的 ApiError（不把拒绝当成功）。 */
async function classifyHttpFailure(response: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // 非 JSON 错误体：按状态码分类即可。
  }
  const envelope = body as { code?: unknown; message?: unknown; trace_id?: unknown } | null;
  const code = typeof envelope?.code === "string" ? envelope.code : null;
  const kind: ApiErrorKind =
    response.status === 401 || code === "SYS_1004"
      ? "unauthorized"
      : response.status === 403 || code === "SYS_1005"
        ? "forbidden"
        : response.status === 404
          ? "not_found"
          : response.status === 409
            ? "conflict"
            : response.status >= 500
              ? "unavailable"
              : "incompatible";
  return new ApiError({
    kind,
    status: response.status,
    code,
    message:
      typeof envelope?.message === "string" && envelope.message
        ? envelope.message
        : response.status >= 500
          ? "服务暂不可用"
          : "实时连接被拒绝",
    traceId: typeof envelope?.trace_id === "string" ? envelope.trace_id : null,
  });
}

function retryable(error: unknown): boolean {
  if (!isApiError(error)) return true;
  return error.kind === "network" || error.kind === "unavailable";
}

/**
 * 运行一次订阅直到终态/撤权/不可恢复错误/调用方中止。
 * 会话中途的取消由 `signal` 触发；返回后不会再有状态回调。
 */
export async function runLiveSession(deps: LiveDeps): Promise<void> {
  const { runId, token, signal } = deps;
  const fetchImpl = deps.fetchImpl ?? fetch;
  const now = deps.now ?? (() => new Date());
  const sleep = deps.sleep ?? defaultSleep;
  const maxRetries = deps.maxRetries ?? DEFAULT_MAX_RETRIES;
  const request = { token, signal, fetchImpl, baseUrl: deps.baseUrl };

  const previous = deps.previous;
  let state = previous?.runId === runId && !previous.cleared
    ? { ...previous, stopReason: null, failure: null }
    : initialLiveState(runId);
  /** 缺号后重连的次数；游标一旦前进就重置，避免无限循环。 */
  let gapReconnects = 0;

  const emit = (patch: Partial<LiveState>): void => {
    if (signal.aborted) return;
    state = { ...state, ...patch };
    deps.onUpdate(state);
  };

  const stop = (reason: LiveStopReason, patch: Partial<LiveState> = {}): void => {
    emit({ phase: "stopped", stopReason: reason, retryAttempt: 0, ...patch });
  };

  const failureOf = (error: unknown): Partial<LiveState> => ({ failure: apiFailure(error) });

  const markSynced = (): string => now().toISOString();

  async function refreshSnapshot(): Promise<RunSnapshot> {
    const snapshot = await getRunSnapshot(runId, request);
    if (signal.aborted) return snapshot;
    emit({
      snapshot,
      watermark: Math.max(state.watermark, snapshot.event_watermark),
      terminal: isTerminal(snapshot.status),
      lastSyncedAt: markSynced(),
      failure: null,
    });
    return snapshot;
  }

  async function applyEvent(event: LiveEvent): Promise<void> {
    gapReconnects = 0;
    emit({
      events: [...state.events, event],
      cursor: event.event_id,
      watermark: Math.max(state.watermark, event.event_id),
      lastSyncedAt: markSynced(),
    });
  }

  function historyEvent(event: {
    event_id: number;
    type: string;
    created_at: string;
    payload: Record<string, unknown>;
  }): LiveEvent {
    return {
      event_id: event.event_id,
      type: event.type,
      payload: event.payload,
      created_at: event.created_at,
      received_at: markSynced(),
    };
  }

  /** 从 `cursor` 连续补齐到 `target`；遇到缺号/无进展即停止，不跳过。 */
  async function loadUntil(target: number): Promise<void> {
    let pages = 0;
    while (state.cursor < target) {
      if (signal.aborted) return;
      const before = state.cursor;
      const page = await listRunEvents(
        runId,
        { after: before, limit: MAX_EVENT_PAGE_SIZE },
        request,
      );
      if (signal.aborted) return;
      for (const event of page.events) {
        if (event.event_id <= state.cursor) continue;
        if (event.event_id !== state.cursor + 1) break;
        await applyEvent(historyEvent(event));
      }
      pages += 1;
      // 只以“游标是否前进”判断进展；`next_after` 是最后一页的末序号，不能
      // 用来判断是否还有下一页。
      if (state.cursor === before) return;
      if (state.cursor >= MAX_HISTORY_EVENTS) return;
      if (pages > MAX_HISTORY_PAGES) return;
    }
  }

  async function loadHistory(): Promise<void> {
    const target = state.watermark;
    await loadUntil(target);
    if (signal.aborted) return;
    const limitReached = state.cursor < target;
    emit({
      historyComplete: !limitReached,
      historyLimitReached: limitReached,
    });
  }

  /**
   * 缺号/游标越界后的受控补齐：先按事件分页补到服务端水位，再按快照校正；
   * 只做有限次，仍不连续则受控报错。
   */
  async function resync(reason: string): Promise<boolean> {
    let snapshot: RunSnapshot;
    try {
      snapshot = await refreshSnapshot();
    } catch (error) {
      if (signal.aborted) return false;
      throw error;
    }
    if (signal.aborted) return false;
    if (snapshot.event_watermark < state.cursor) {
      // 本地游标超过服务端水位：丢弃越界内容，从权威水位继续。
      emit({
        events: state.events.filter((item) => item.event_id <= snapshot.event_watermark),
        cursor: snapshot.event_watermark,
        watermark: snapshot.event_watermark,
      });
      return true;
    }
    await loadUntil(snapshot.event_watermark);
    if (signal.aborted) return false;
    if (state.cursor >= snapshot.event_watermark) return true;
    emit({ failure: { kind: "incompatible", message: reason, traceId: null } });
    return false;
  }

  /**
   * 处理一条带序号的事件。返回 `stop` 表示会话结束，`reconnect` 表示已校正
   * 游标需重连，其余继续消费。
   */
  async function handleEventRecord(
    record: Extract<SseRecord, { kind: "event" }>,
  ): Promise<"continue" | "stop" | "reconnect"> {
    const eventId = record.id === null ? Number.NaN : Number(record.id);
    if (!Number.isSafeInteger(eventId) || eventId <= 0) {
      emit({
        failure: { kind: "incompatible", message: "事件序号缺失或非法，已停止订阅", traceId: null },
      });
      stop("incompatible");
      return "stop";
    }
    let payload: unknown;
    try {
      payload = JSON.parse(record.data);
    } catch {
      emit({
        failure: {
          kind: "incompatible",
          message: "事件内容不是合法 JSON，已停止订阅",
          traceId: null,
        },
      });
      stop("incompatible");
      return "stop";
    }
    const version =
      payload && typeof payload === "object"
        ? (payload as { schema_version?: unknown }).schema_version
        : null;
    if (version !== RUN_EVENT_SCHEMA) {
      emit({
        failure: {
          kind: "incompatible",
          message: `事件版本与前端契约不符（${String(version)}），已停止订阅`,
          traceId: null,
        },
      });
      stop("incompatible");
      return "stop";
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      emit({
        failure: { kind: "incompatible", message: "事件内容结构不符合契约，已停止订阅", traceId: null },
      });
      stop("incompatible");
      return "stop";
    }
    const data = payload as Record<string, unknown>;
    const type = record.event;
    if (type === null || type.trim() === "") {
      emit({
        failure: { kind: "incompatible", message: "事件缺少类型名称，已停止订阅", traceId: null },
      });
      stop("incompatible");
      return "stop";
    }
    const event: LiveEvent = {
      event_id: eventId,
      type,
      payload: Object.fromEntries(
        Object.entries(data).filter(([key]) => key !== "schema_version"),
      ),
      created_at: null,
      received_at: markSynced(),
    };
    if (event.event_id <= state.cursor) {
      // 重连时服务端会重发已应用事件；按 (run_id, event_id) 去重。
      return "continue";
    }
    if (event.event_id !== state.cursor + 1) {
      const before = state.cursor;
      const ok = await resync(
        `事件序号不连续（已应用 ${before}，收到 ${event.event_id}），重新同步后仍不连续`,
      );
      if (signal.aborted) return "stop";
      if (!ok) {
        stop("error");
        return "stop";
      }
      if (event.event_id !== state.cursor + 1) {
        if (state.watermark <= before) {
          // 服务端水位不包含该序号：它是越界/错乱事件，不能静默接受。
          emit({
            failure: {
              kind: "incompatible",
              message: `收到超出服务端水位的事件序号 ${event.event_id}，已停止订阅`,
              traceId: null,
            },
          });
          stop("error");
          return "stop";
        }
        gapReconnects += 1;
        if (gapReconnects > 2) {
          stop("error");
          return "stop";
        }
        return "reconnect";
      }
    }
    await applyEvent(event);
    const p5StepChanged =
      (event.type === "step_started" || event.type === "step_failed") &&
      state.snapshot?.steps.some((step) => step.operation === "p5.local@2" && step.step_id === event.payload.step_id);
    if (
      event.type === "run_succeeded" ||
      event.type === "run_failed" ||
      event.type === "run_canceled" ||
      event.type === "cancel_requested" ||
      event.type === "workflow_suspended" ||
      event.type === "resume_requested" ||
      (state.snapshot?.kind === "due_diligence" &&
        (event.type === "plan_committed" || event.type === "diligence_artifact_saved" || p5StepChanged))
    ) {
      // 终态/挂起/恢复都以服务端快照为准，不根据事件名猜业务状态。
      const snapshot = await refreshSnapshot();
      if (signal.aborted) return "stop";
      if (isTerminal(snapshot.status) && state.cursor >= snapshot.event_watermark) {
        stop("terminal", { terminal: true });
        return "stop";
      }
    }
    return "continue";
  }

  /** 处理无序号的控制信号事件（服务端按协议不带 id）。 */
  async function handleSignal(event: string): Promise<"continue" | "stop" | "reconnect"> {
    if (event === "authorization_changed") {
      stop("authorization_changed", {
        snapshot: null,
        events: [],
        watermark: 0,
        cursor: 0,
        terminal: false,
        cleared: true,
        lastSyncedAt: null,
      });
      return "stop";
    }
    if (event === "stream_error") {
      emit({
        failure: {
          kind: "unavailable",
          message: "服务端事件流遇到错误；已停止自动重连，可手动重试",
          traceId: null,
        },
      });
      stop("error");
      return "stop";
    }
    if (event === "cursor_out_of_range") {
      let ok: boolean;
      try {
        ok = await resync("服务端水位低于本地游标，已按快照校正");
      } catch (error) {
        if (signal.aborted) return "stop";
        if (!retryable(error)) {
          emit(failureOf(error));
          stop(isApiError(error) && error.kind === "unauthorized" ? "unauthorized" : "error");
          return "stop";
        }
        throw error;
      }
      if (signal.aborted) return "stop";
      if (!ok) {
        stop("error");
        return "stop";
      }
      return "reconnect";
    }
    return "continue";
  }

  async function finishTerminal(): Promise<void> {
    let snapshot: RunSnapshot;
    try {
      snapshot = await refreshSnapshot();
    } catch (error) {
      if (signal.aborted) return;
      emit(failureOf(error));
      stop("error");
      return;
    }
    if (signal.aborted) return;
    if (state.cursor < snapshot.event_watermark) {
      const ok = await resync("终态水位未追平，重新同步失败");
      if (!ok) {
        stop("error");
        return;
      }
    }
    stop("terminal", { terminal: true });
  }

  async function consumeStream(): Promise<"terminal" | "reconnect"> {
    const url = `${deps.baseUrl ?? ""}${API_PREFIX}/p7/runs/${runId}/stream?after=${state.cursor}`;
    let response: Response;
    try {
      response = await fetchImpl(url, {
        method: "GET",
        headers: {
          Accept: "text/event-stream",
          Authorization: `Bearer ${token}`,
          "Cache-Control": "no-store",
        },
        cache: "no-store",
        credentials: "omit",
        redirect: "error",
        signal,
      });
    } catch (error) {
      if (signal.aborted) throw new ApiError({ kind: "aborted", message: "订阅已取消" });
      throw new ApiError({
        kind: "network",
        message: "无法连接实时事件流",
        details: { cause: error instanceof Error ? error.name : "unknown" },
      });
    }
    if (!response.ok) throw await classifyHttpFailure(response);
    if (!response.body) {
      throw new ApiError({ kind: "incompatible", message: "实时响应缺少事件流" });
    }
    emit({ phase: "connected", retryAttempt: 0, failure: null });
    for await (const record of readSse(response.body, signal)) {
      if (signal.aborted) return "terminal";
      deps.onRecord?.(record);
      if (record.kind === "comment") {
        if (record.text.trim() === "terminal") {
          await finishTerminal();
          return "terminal";
        }
        // heartbeat 只证明连接存活，不推进数据同步时间。
        continue;
      }
      if (record.event !== null) {
        const signalOutcome = await handleSignal(record.event);
        if (signalOutcome === "stop") return "terminal";
        if (signalOutcome === "reconnect") return "reconnect";
      }
      const outcome = await handleEventRecord(record);
      if (outcome === "stop") return "terminal";
      if (outcome === "reconnect") return "reconnect";
    }
    if (signal.aborted) return "terminal";
    throw new ApiError({ kind: "network", message: "实时连接在终态前中断" });
  }

  try {
    emit({ phase: "connecting" });
    let initialRetry = 0;
    for (;;) {
      try {
        await refreshSnapshot();
        break;
      } catch (error) {
        if (signal.aborted) return;
        if (!retryable(error)) {
          emit(failureOf(error));
          stop(
            isApiError(error) && error.kind === "unauthorized" ? "unauthorized" : "error",
            isApiError(error) && (error.kind === "forbidden" || error.kind === "not_found")
              ? { snapshot: null, events: [], cleared: true }
              : {},
          );
          if (isApiError(error) && error.kind === "unauthorized") throw error;
          return;
        }
        initialRetry += 1;
        if (initialRetry > maxRetries) {
          emit(failureOf(error));
          stop("error");
          return;
        }
        emit({ ...failureOf(error), phase: "reconnecting", retryAttempt: initialRetry });
        await sleep(backoffMs(initialRetry), signal);
      }
    }
    if (signal.aborted) return;
    emit({ phase: "connecting", retryAttempt: 0 });
    await loadHistory();
    if (signal.aborted) return;
    if (state.terminal && state.cursor >= state.watermark) {
      // 已终态且历史完整：不必建立长连接。
      stop("terminal", { terminal: true });
      return;
    }

    let retry = 0;
    while (!signal.aborted) {
      try {
        const outcome = await consumeStream();
        if (signal.aborted) return;
        if (outcome === "terminal") return;
        // 已按协议校正游标：立即重连，不计入退避重试。
        continue;
      } catch (error) {
        if (signal.aborted) return;
        if (isApiError(error) && error.kind === "aborted") return;
        if (!retryable(error)) {
          emit(failureOf(error));
          if (isApiError(error) && error.kind === "unauthorized") {
            stop("unauthorized");
            throw error;
          }
          stop(
            isApiError(error) && error.kind === "forbidden" ? "error" : "incompatible",
            isApiError(error) && (error.kind === "forbidden" || error.kind === "not_found")
              ? { snapshot: null, events: [], cleared: true }
              : {},
          );
          return;
        }
        retry += 1;
        emit({ ...failureOf(error), phase: "reconnecting", retryAttempt: retry });
        if (retry > maxRetries) {
          stop("error");
          return;
        }
        await sleep(backoffMs(retry), signal);
      }
    }
  } catch (error) {
    if (signal.aborted) return;
    if (isApiError(error) && error.kind === "aborted") return;
    if (state.phase !== "stopped") {
      emit(failureOf(error));
      stop(
        isApiError(error) && error.kind === "unauthorized" ? "unauthorized" : "error",
        isApiError(error) && (error.kind === "forbidden" || error.kind === "not_found")
          ? { snapshot: null, events: [], cleared: true }
          : {},
      );
    }
    if (isApiError(error) && error.kind === "unauthorized") throw error;
  }
}

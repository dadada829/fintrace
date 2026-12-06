import { apiGet, apiPost, type RequestOptions } from "./client";
import type { CreatedRun, EventPage, OperationAccepted, RunSnapshot } from "./schemas";
import {
  createdRunSchema,
  eventPageSchema,
  operationAcceptedSchema,
  runListPageSchema,
  runSnapshotSchema,
  type RunListPage,
  type RunStatus,
} from "./schemas";

export const MAX_RUN_PAGE_SIZE = 100;
/** 事件分页上限与后端 `MAX_EVENT_LIMIT` 一致。 */
export const MAX_EVENT_PAGE_SIZE = 256;
/** 多页历史事件的单次加载上限，避免一次拉取无界历史。 */
export const MAX_HISTORY_EVENTS = 5120;

export interface ListRunsQuery {
  status?: RunStatus;
  kind?: string;
  reportAvailable?: boolean;
  cursor?: string | null;
  limit?: number;
}

/** GET /api/v1/p7/runs：服务端已按当前主体过滤可见范围。 */
export function listRuns(query: ListRunsQuery, options: RequestOptions): Promise<RunListPage> {
  const params = new URLSearchParams();
  if (query.status) params.set("status", query.status);
  if (query.kind) params.set("kind", query.kind);
  if (query.reportAvailable !== undefined) {
    params.set("report_available", String(query.reportAvailable));
  }
  if (query.cursor) params.set("cursor", query.cursor);
  const limit = Math.min(Math.max(query.limit ?? 50, 1), MAX_RUN_PAGE_SIZE);
  params.set("limit", String(limit));
  return apiGet(`/p7/runs?${params.toString()}`, runListPageSchema, options);
}

/** GET /p7/runs/{id}：同一只读事务内的当前状态 + 事件水位 + 建议操作。 */
export function getRunSnapshot(runId: string, options: RequestOptions): Promise<RunSnapshot> {
  return apiGet(`/p7/runs/${runId}`, runSnapshotSchema, options);
}

export interface ListEventsQuery {
  after?: number;
  limit?: number;
}

/** GET /p7/runs/{id}/events：run 内前向游标分页，`after` 为已应用事件序号。 */
export function listRunEvents(
  runId: string,
  query: ListEventsQuery,
  options: RequestOptions,
): Promise<EventPage> {
  const params = new URLSearchParams();
  params.set("after", String(Math.max(query.after ?? 0, 0)));
  params.set(
    "limit",
    String(Math.min(Math.max(query.limit ?? 100, 1), MAX_EVENT_PAGE_SIZE)),
  );
  return apiGet(`/p7/runs/${runId}/events?${params.toString()}`, eventPageSchema, options);
}

export interface CreateRunInput {
  /** 服务端已登记且当前主体获授权的输入摘要。 */
  input_sha256: string;
  /** 客户端生成的幂等键；响应丢失时用同一值重提，服务端返回原 run。 */
  create_request_id: string;
  budget_limits: { tokens: string; tool_calls: string; replans: string };
}

/**
 * POST /p7/runs：提交已登记输入的尽调创建请求。
 *
 * 202 只表示“服务端已受理并创建 run”，不表示执行完成。重复提交同一
 * `create_request_id` + 相同输入/预算会返回原 run；预算或输入不同则 409。
 */
export function createDueDiligenceRun(
  input: CreateRunInput,
  options: RequestOptions,
): Promise<CreatedRun> {
  return apiPost(
    "/p7/runs",
    {
      kind: "due_diligence",
      diligence: {
        create_request_id: input.create_request_id,
        input_sha256: input.input_sha256,
      },
      budget_limits: input.budget_limits,
    },
    createdRunSchema,
    { ...options, productSession: true },
  );
}

/** POST /p7/runs/{id}/cancel：只登记取消意图；权威状态以快照/事件为准。 */
export function cancelRun(runId: string, options: RequestOptions): Promise<OperationAccepted> {
  return apiPost(`/p7/runs/${runId}/cancel`, undefined, operationAcceptedSchema, options);
}

/**
 * POST /p7/runs/{id}/resume：恢复挂起的尽调工作流。
 *
 * 必须携带稳定 `request_id` 与服务端快照中的 `workflow.version`；响应只表示
 * 命令已受理，运行是否继续推进由后续权威状态确认。
 */
export function resumeRun(
  runId: string,
  input: { request_id: string; expected_version: number },
  options: RequestOptions,
): Promise<OperationAccepted> {
  return apiPost(`/p7/runs/${runId}/resume`, input, operationAcceptedSchema, options);
}

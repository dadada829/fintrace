/**
 * 回放、费用与上下文审计客户端（F3）。
 *
 * 所有读取都只访问历史/只读投影；不提交恢复、不启动 worker、不触发工具。
 * 冻结水位由首次回放页返回，后续翻页用服务端游标，避免追加事件造成重复/漏项。
 */
import { apiGet, type RequestOptions } from "./client";
import {
  contextAuditPageSchema,
  costViewSchema,
  replayAttemptsSchema,
  replayPageSchema,
  type ContextAuditPage,
  type CostView,
  type ReplayAttempts,
  type ReplayPage,
} from "./schemas";

export const MAX_REPLAY_PAGE_SIZE = 256;

export interface ReplayPageQuery {
  cursor?: string | null;
  watermark?: number | null;
  after?: number | null;
  limit?: number;
  type?: string | null;
  stepId?: string | null;
}

export function getReplayPage(
  runId: string,
  query: ReplayPageQuery,
  options: RequestOptions,
): Promise<ReplayPage> {
  const params = new URLSearchParams();
  if (query.cursor) params.set("cursor", query.cursor);
  if (query.watermark != null) params.set("watermark", String(query.watermark));
  if (query.after != null) params.set("after", String(query.after));
  params.set("limit", String(Math.min(Math.max(query.limit ?? 100, 1), MAX_REPLAY_PAGE_SIZE)));
  if (query.type) params.set("type", query.type);
  if (query.stepId) params.set("step_id", query.stepId);
  return apiGet(`/p7/runs/${runId}/replay/page?${params.toString()}`, replayPageSchema, options);
}

export function getReplayAttempts(
  runId: string,
  watermark: number | null,
  options: RequestOptions,
): Promise<ReplayAttempts> {
  const params = new URLSearchParams();
  if (watermark != null) params.set("watermark", String(watermark));
  return apiGet(
    `/p7/runs/${runId}/replay/attempts?${params.toString()}`,
    replayAttemptsSchema,
    options,
  );
}

export function getRunCost(runId: string, options: RequestOptions): Promise<CostView> {
  return apiGet(`/p7/runs/${runId}/cost`, costViewSchema, options);
}

export function getStepContextAudits(
  runId: string,
  stepId: string,
  options: RequestOptions,
): Promise<ContextAuditPage> {
  return apiGet(
    `/p7/runs/${runId}/contexts/${stepId}`,
    contextAuditPageSchema,
    options,
  );
}

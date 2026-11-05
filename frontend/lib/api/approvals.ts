/**
 * 审批与报告内容签核客户端（F3）。
 *
 * 列表/详情只读；决定沿用既有后端幂等与版本语义。POST 不自动重试：
 * 响应丢失时调用方必须重新读取权威详情，或用同一 `decision_request_id` 重提。
 */
import { apiGet, apiPost, type RequestOptions } from "./client";
import {
  approvalDecisionResultSchema,
  approvalDetailSchema,
  approvalListPageSchema,
  signoffDecisionSchema,
  signoffDetailSchema,
  signoffListPageSchema,
  type ApprovalDecisionResult,
  type ApprovalDetail,
  type ApprovalListPage,
  type SignoffDecision,
  type SignoffDetail,
  type SignoffListPage,
} from "./schemas";

export const APPROVAL_STATUSES = ["pending", "approved", "denied", "expired", "invalidated"] as const;

export interface ListApprovalsQuery {
  statuses?: readonly string[];
  runId?: string | null;
  offset?: number;
  limit?: number;
}

export function listApprovals(
  query: ListApprovalsQuery,
  options: RequestOptions,
): Promise<ApprovalListPage> {
  const params = new URLSearchParams();
  params.set("statuses", (query.statuses ?? ["pending"]).join(","));
  if (query.runId) params.set("run_id", query.runId);
  params.set("offset", String(Math.max(query.offset ?? 0, 0)));
  params.set("limit", String(Math.min(Math.max(query.limit ?? 50, 1), 100)));
  return apiGet(`/p7/approvals?${params.toString()}`, approvalListPageSchema, options);
}

export function getApproval(approvalId: string, options: RequestOptions): Promise<ApprovalDetail> {
  return apiGet(`/p7/approvals/${approvalId}`, approvalDetailSchema, options);
}

export interface ApprovalDecisionInput {
  decision_request_id: string;
  expected_version: number;
  intent_sha256: string;
  decision: "approve" | "deny";
  reason: string;
  confirm_target?: string | null;
}

/** POST /api/v1/approvals/{id}/decisions：服务端 200 只表示决定已记录。 */
export function decideApproval(
  approvalId: string,
  input: ApprovalDecisionInput,
  options: RequestOptions,
): Promise<ApprovalDecisionResult> {
  return apiPost(
    `/approvals/${approvalId}/decisions`,
    input,
    approvalDecisionResultSchema,
    options,
  );
}

export interface ListSignoffsQuery {
  offset?: number;
  limit?: number;
}

export function listSignoffs(
  query: ListSignoffsQuery,
  options: RequestOptions,
): Promise<SignoffListPage> {
  const params = new URLSearchParams();
  params.set("offset", String(Math.max(query.offset ?? 0, 0)));
  params.set("limit", String(Math.min(Math.max(query.limit ?? 50, 1), 100)));
  return apiGet(`/p7/signoffs?${params.toString()}`, signoffListPageSchema, options);
}

export function getSignoff(runId: string, options: RequestOptions): Promise<SignoffDetail> {
  return apiGet(`/p7/signoffs/${runId}`, signoffDetailSchema, options);
}

export interface SignoffInput {
  request_id: string;
  expected_version: number;
  published_sha256: string;
  bytes_sha256: string;
  decision: "approve" | "reject" | "withdraw";
  reason: string;
}

/** POST /p7/runs/{id}/signoff：复用 P6 版本、幂等与审计，不依赖导出开关。 */
export function submitSignoff(
  runId: string,
  input: SignoffInput,
  options: RequestOptions,
): Promise<SignoffDecision> {
  return apiPost(`/p7/runs/${runId}/signoff`, input, signoffDecisionSchema, options);
}

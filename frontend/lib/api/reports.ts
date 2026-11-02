/**
 * P7 报告、引用与计算依赖读取客户端。
 *
 * 所有端点需要认证；报告读取还需要 `view_report_content` 与该报告的 `read` 授权
 * （后端 `authorize_published_report`）。读取不依赖 `report_export` 配置。
 * 金额保持字符串，禁止 JS 浮点重算。
 */
import { z } from "zod";

import { apiGet } from "./client";
import type { RequestOptions } from "./client";
import type { CitationView, ClaimDocument, ReportDocument } from "./schemas";
import {
  RUN_READ_SCHEMA,
  citationViewSchema,
  claimDocumentSchema,
  reportDocumentSchema,
} from "./schemas";

/**
 * 获取已发布报告。
 *
 * @throws UnauthorizedError 未认证或令牌失效
 * @throws ForbiddenError 缺少 view_report_content 全局能力
 * @throws NotFoundError 报告不存在、尚未发布或当前身份无 read 授权（三者后端统一 404）
 * @throws IncompatibleVersionError schema_version 不是 p7-report-read-v1
 * @throws ServiceUnavailableError 后端不可用
 */
export async function fetchReport(
  runId: string,
  options: RequestOptions,
): Promise<ReportDocument> {
  return apiGet(`/p7/runs/${runId}/report`, reportDocumentSchema, options);
}

/**
 * 获取引用及其关联数值声明。
 *
 * @throws NotFoundError citation_id 不存在或不属于该报告的已发布版本
 * @throws IncompatibleVersionError schema_version 不是 p7-claim-read-v1
 */
export async function fetchCitation(
  runId: string,
  citationId: string,
  options: RequestOptions,
): Promise<CitationView> {
  return apiGet(`/p7/runs/${runId}/citations/${citationId}`, citationViewSchema, options);
}

/**
 * 获取单个数值声明及其计算依赖。
 *
 * 参数顺序固定为 (runId, claimId)：两者都是 UUID，传反不会得到类型错误，
 * 只会静默请求另一个 run 的资源。回归测试见 tests/reports.test.ts。
 *
 * @throws NotFoundError claim_id 不存在或不属于该报告的已发布版本
 * @throws IncompatibleVersionError schema_version 不是 p7-claim-read-v1
 */
export async function fetchClaim(
  runId: string,
  claimId: string,
  options: RequestOptions,
): Promise<ClaimDocument> {
  return apiGet(`/p7/runs/${runId}/claims/${claimId}`, claimDocumentSchema, options);
}

/** 后端 RunSnapshot.report.state：发布身份是否存在、是否已登记读取授权。 */
const reportStateSchema = z.object({
  schema_version: z.literal(RUN_READ_SCHEMA),
  run_id: z.uuid(),
  report: z.object({
    state: z.enum(["published", "unregistered", "not_published"]),
  }),
});
export type ReportState = z.infer<typeof reportStateSchema>["report"]["state"];

/**
 * 只读诊断：当前 run 的发布/授权登记状态。
 *
 * 报告端点对“不存在 / 未发布 / 无 read 授权”统一返回 404 以防枚举；当调用方已有
 * `view_run` 时，用同一 run 快照把可区分的状态说清楚。这里只读取 `report.state`，
 * 不承担 F2 的任务快照/实时进度职责，也不因此获得任何报告内容。
 * 失败（含无 view_run 的 403）由调用方忽略，仍显示统一的“不存在或无权访问”。
 */
export async function fetchReportState(
  runId: string,
  options: RequestOptions,
): Promise<ReportState> {
  const snapshot = await apiGet(`/p7/runs/${runId}`, reportStateSchema, options);
  return snapshot.report.state;
}

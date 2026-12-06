/**
 * P7 报告、引用与计算依赖读取客户端。
 *
 * 所有端点需要认证；报告读取还需要 `view_report_content` 与该报告的 `read` 授权
 * （后端 `authorize_published_report`）。读取不依赖 `report_export` 配置。
 * 金额保持字符串，禁止 JS 浮点重算。
 */
import { z } from "zod";

import { apiGet, apiGetBytes, apiPost } from "./client";
import type { RequestOptions } from "./client";
import type {
  CitationView,
  ClaimDocument,
  InputSummary,
  ReportDocument,
  SourceHtml,
  SourcePdf,
} from "./schemas";
import {
  RUN_READ_SCHEMA,
  citationViewSchema,
  claimDocumentSchema,
  inputListPageSchema,
  inputSummarySchema,
  reportDocumentSchema,
  sourceHtmlSchema,
  sourcePdfSchema,
} from "./schemas";

/**
 * 当前主体可用的已登记输入及服务端预算天花板（F2 创建前置）。
 * 不返回事实/来源正文；创建请求只能引用其中的 input_sha256。
 */
export async function fetchInputs(options: RequestOptions): Promise<InputSummary[]> {
  const page = await apiGet("/p7/inputs", inputListPageSchema, options);
  return page.items;
}

export const uploadedSourceSchema = z.object({
  doc_id: z.uuid(), source_sha256: z.string().regex(/^[a-f0-9]{64}$/), source_version: z.number().int().positive(),
});
export type UploadedSource = z.infer<typeof uploadedSourceSchema>;

const uploadedInputSchema = z.object({
  input: inputSummarySchema,
  source: uploadedSourceSchema,
  filename: z.string().nullable(),
  ticker: z.string(),
  fiscal_year: z.number().int(),
});
export type UploadedInput = z.infer<typeof uploadedInputSchema>;

export function registerUploadedInput(source: UploadedSource, options: RequestOptions): Promise<UploadedInput> {
  return apiPost("/p7/inputs/from-document", source, uploadedInputSchema, { ...options, productSession: true });
}

export async function isReportWriterConfigured(options: RequestOptions): Promise<boolean> {
  const { configured } = await apiGet("/p7/report-writer", z.object({ configured: z.boolean() }), options);
  return configured;
}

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

/**
 * 获取 HTML 来源安全阅读表示与引用目标。
 *
 * `citationNo` 是报告内 1 起的引用序号；服务端从不可变报告 payload 解析目标，
 * 客户端不能指定 cell/block 坐标。原始 HTML 不返回。
 */
export async function fetchSourceHtml(
  runId: string,
  docId: string,
  citationNo: number,
  options: RequestOptions,
): Promise<SourceHtml> {
  return apiGet(
    `/p7/runs/${runId}/sources/${docId}/html?citation=${citationNo}`,
    sourceHtmlSchema,
    options,
  );
}

/** PDF 页/区域定位元数据；坐标由服务端从冻结引用解析，客户端不提交 bbox。 */
export async function fetchSourcePdf(
  runId: string,
  docId: string,
  citationNo: number,
  options: RequestOptions,
): Promise<SourcePdf> {
  return apiGet(
    `/p7/runs/${runId}/sources/${docId}/pdf?citation=${citationNo}`,
    sourcePdfSchema,
    options,
  );
}

/** 受保护的原件字节；token 只在 Authorization 请求头，不进入 URL。 */
export async function fetchSourceFile(
  runId: string,
  docId: string,
  options: RequestOptions,
): Promise<ArrayBuffer> {
  return apiGetBytes(
    `/p7/runs/${runId}/sources/${docId}/file`,
    options,
    "application/pdf",
  );
}

/** 后端 RunSnapshot.report：发布登记 + 当前主体读取状态。 */
const reportStateSchema = z.object({
  schema_version: z.literal(RUN_READ_SCHEMA),
  run_id: z.uuid(),
  report: z.object({
    state: z.enum(["published", "unregistered", "not_published"]),
    readable: z.boolean().default(false),
    read_access: z
      .enum(["not_published", "unregistered", "never_granted", "revoked", "granted"])
      .default("not_published"),
  }),
});
export type ReportState = z.infer<typeof reportStateSchema>["report"]["state"];
export type ReportReadAccess = z.infer<typeof reportStateSchema>["report"]["read_access"];
export interface ReportAccess {
  state: ReportState;
  readable: boolean;
  readAccess: ReportReadAccess;
}

/**
 * 只读诊断：当前 run 的发布/授权状态。
 *
 * 报告端点对“不存在 / 未发布 / 无 read 授权”统一返回 404 以防枚举；当调用方已有
 * `view_run` 时，用同一 run 快照把可区分的状态说清楚。这里只读取报告状态，
 * 不承担 F2 的任务快照/实时进度职责，也不因此获得任何报告内容。
 * 失败（含无 view_run 的 403）由调用方忽略，仍显示统一的“不存在或无权访问”。
 */
export async function fetchReportState(
  runId: string,
  options: RequestOptions,
): Promise<ReportAccess> {
  const snapshot = await apiGet(`/p7/runs/${runId}`, reportStateSchema, options);
  return {
    state: snapshot.report.state,
    readable: snapshot.report.readable,
    readAccess: snapshot.report.read_access,
  };
}

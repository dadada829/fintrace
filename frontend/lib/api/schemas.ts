/**
 * 运行时响应校验。字段名与类型对齐后端 `backend/app/api/schemas/read_models.py`，
 * 对照快照见 `contracts/p7-openapi.json`（由 scripts/export_p7_openapi.py 生成，契约测试比对）。
 *
 * 约定：
 * - schema_version 必须精确匹配；未知版本 → incompatible，不猜字段继续渲染；
 * - 允许后端新增可忽略字段（契约声明的兼容扩展），解析时剥离；
 * - 时间、金额均保持字符串，不转 Number。
 */
import { z } from "zod";

import { citationSourceSchema, periodSchema } from "@/lib/reports/payload";

export const RUN_READ_SCHEMA = "p7-run-read-v1" as const;

export const envelopeSchema = z.object({
  code: z.string(),
  message: z.string(),
  data: z.unknown().optional(),
  trace_id: z.string().nullable().optional(),
  details: z.record(z.string(), z.unknown()).nullable().optional(),
});

export const runStatusSchema = z.enum(["pending", "running", "succeeded", "failed", "canceled"]);

export const runSummarySchema = z.object({
  run_id: z.uuid(),
  kind: z.string(),
  status: runStatusSchema,
  created_at: z.string(),
  updated_at: z.string(),
  finished_at: z.string().nullable().optional(),
  cancel_requested_at: z.string().nullable().optional(),
  report_available: z.boolean(),
  report_version: z.number().int().nullable().optional(),
  workflow_phase: z.string().nullable().optional(),
});

export const runListPageSchema = z.object({
  schema_version: z.literal(RUN_READ_SCHEMA),
  items: z.array(runSummarySchema),
  next_cursor: z.string().nullable().optional(),
});

export type RunStatus = z.infer<typeof runStatusSchema>;
export type RunSummary = z.infer<typeof runSummarySchema>;
export type RunListPage = z.infer<typeof runListPageSchema>;

/** 契约测试用：前端已接入的端点 → 对应后端 OpenAPI 组件名与本地 schema。 */
export const REPORT_READ_SCHEMA = "p7-report-read-v1" as const;
export const CLAIM_READ_SCHEMA = "p7-claim-read-v1" as const;

export const reportDocumentSchema = z.object({
  schema_version: z.literal(REPORT_READ_SCHEMA),
  source_run_id: z.string().uuid(),
  report_key: z.string(),
  artifact_id: z.string().uuid(),
  published_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  bytes_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  byte_size: z.number().int(),
  version: z.number().int(),
  decision_id: z.string().uuid().nullable().optional(),
  payload: z.record(z.string(), z.unknown()),
});

export const claimInputViewSchema = z.object({
  role: z.string(),
  fact_id: z.string().uuid(),
  metric_code: z.string(),
  value: z.string(),
  unit: z.string(),
  scale: z.number().int(),
  currency: z.string().nullable().optional(),
  period: periodSchema.nullable().optional(),
  fact_kind: z.string().nullable().optional(),
  source_kind: z.string().nullable().optional(),
  source: citationSourceSchema.nullable().optional(),
});

export const claimViewSchema = z.object({
  claim_id: z.string().uuid(),
  value: z.string(),
  unit: z.string(),
  scale: z.number().int(),
  currency: z.string(),
  period: periodSchema,
  source_kind: z.string(),
  source_id: z.string().uuid().nullable().optional(),
  formula_id: z.string().nullable().optional(),
  formula_version: z.string().nullable().optional(),
  inputs: z.array(claimInputViewSchema).default([]),
  source: citationSourceSchema.nullable().optional(),
  source_kind_detail: z.string().nullable().optional(),
  citation_ids: z.array(z.string().uuid()).default([]),
  incomplete: z.boolean().default(false),
  missing_fact_ids: z.array(z.string().uuid()).default([]),
});

export const citationViewSchema = z.object({
  schema_version: z.literal(CLAIM_READ_SCHEMA),
  run_id: z.string().uuid(),
  report_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  citation_id: z.string().uuid(),
  citation: z.record(z.string(), z.unknown()),
  claims: z.array(claimViewSchema),
  finding_ids: z.array(z.string().uuid()).default([]),
  incomplete: z.boolean().default(false),
});

export const claimDocumentSchema = z.object({
  schema_version: z.literal(CLAIM_READ_SCHEMA),
  run_id: z.string().uuid(),
  report_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  claim: claimViewSchema,
});

export type ReportDocument = z.infer<typeof reportDocumentSchema>;
export type ClaimInputView = z.infer<typeof claimInputViewSchema>;
export type ClaimView = z.infer<typeof claimViewSchema>;
export type CitationView = z.infer<typeof citationViewSchema>;
export type ClaimDocument = z.infer<typeof claimDocumentSchema>;

/** 契约测试用：前端已接入的端点 → 对应后端 OpenAPI 组件名与本地 schema。 */
export const CONTRACT_BINDINGS = [
  { component: "RunListPage", schema: runListPageSchema },
  { component: "RunSummary", schema: runSummarySchema },
  { component: "ReportDocument", schema: reportDocumentSchema },
  { component: "CitationView", schema: citationViewSchema },
  { component: "ClaimDocument", schema: claimDocumentSchema },
] as const;

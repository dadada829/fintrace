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

import { citationSourceSchema, periodSchema, textSourceLocatorSchema } from "@/lib/reports/payload";

export const RUN_READ_SCHEMA = "p7-run-read-v1" as const;

export const envelopeSchema = z.object({
  code: z.string(),
  message: z.string(),
  data: z.unknown().optional(),
  trace_id: z.string().nullable().optional(),
  details: z.record(z.string(), z.unknown()).nullable().optional(),
});

export const runStatusSchema = z.enum(["pending", "running", "succeeded", "failed", "canceled"]);

export const reportReadAccessSchema = z.enum([
  "not_published",
  "unregistered",
  "never_granted",
  "revoked",
  "granted",
]);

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
  report_readable: z.boolean().default(false),
  report_read_access: reportReadAccessSchema.default("not_published"),
  report_grant_version: z.number().int().nullable().optional(),
});

export const runListPageSchema = z.object({
  schema_version: z.literal(RUN_READ_SCHEMA),
  items: z.array(runSummarySchema),
  next_cursor: z.string().nullable().optional(),
});

export type RunStatus = z.infer<typeof runStatusSchema>;
export type RunSummary = z.infer<typeof runSummarySchema>;
export type RunListPage = z.infer<typeof runListPageSchema>;

export const RUN_EVENT_SCHEMA = "p7-run-event-v1" as const;

/** `RunSnapshot.steps[]`：服务端当前步骤行；不是历史尝试重建。 */
export const stepStateSchema = z.object({
  step_id: z.string().uuid(),
  step_seq: z.number().int(),
  logical_step_id: z.string(),
  operation: z.string(),
  status: z.string(),
  attempt: z.number().int(),
  error: z.string().nullable().optional(),
  started_at: z.string().nullable().optional(),
  finished_at: z.string().nullable().optional(),
});

export const reportRefSchema = z.object({
  state: z.enum(["published", "unregistered", "not_published"]),
  artifact_id: z.string().uuid().nullable().optional(),
  published_sha256: z.string().nullable().optional(),
  version: z.number().int().nullable().optional(),
  decision_id: z.string().uuid().nullable().optional(),
  readable: z.boolean().default(false),
  read_access: reportReadAccessSchema.default("not_published"),
  grant_version: z.number().int().nullable().optional(),
});

/**
 * `RunSnapshot.workflow` 在 due_diligence 下是 `workflow-progress-v1`，
 * 在 governed_tools 下只有 phase/block_reason/version。这里只声明两处真正
 * 用到的公共字段，其余按后端实际返回保留，不补造缺失阶段。
 */
export const runWorkflowSchema = z.looseObject({
  schema_version: z.string().optional(),
  phase: z.string(),
  version: z.number().int().nullable().optional(),
  block_reason: z.string().nullable().optional(),
  current_state_id: z.string().nullable().optional(),
  cursor: z.number().int().nullable().optional(),
  active_plan_revision: z.number().int().nullable().optional(),
  summary: z.record(z.string(), z.unknown()).nullable().optional(),
  states: z
    .array(
      z.object({
        state_id: z.string(),
        kind: z.string(),
        status: z.string(),
        inner_phase: z.string(),
        group_id: z.string().nullable().optional(),
        assessment: z.record(z.string(), z.unknown()).nullable().optional(),
      }),
    )
    .optional(),
});

export const contextAuditSummarySchema = z.object({
  enabled: z.boolean().nullable().optional(),
  policy_version: z.string().nullable().optional(),
  template_version: z.string().nullable().optional(),
  audit_count: z.number().int().nonnegative().default(0),
});

export const runSnapshotSchema = z.object({
  schema_version: z.literal(RUN_READ_SCHEMA),
  run_id: z.string().uuid(),
  kind: z.string(),
  status: runStatusSchema,
  trace_id: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string(),
  finished_at: z.string().nullable().optional(),
  cancel_requested_at: z.string().nullable().optional(),
  consumption_stopped: z.boolean(),
  lease_held: z.boolean(),
  lease_expires_at: z.string().nullable().optional(),
  budget_limits: z.record(z.string(), z.unknown()),
  budget_snapshot: z.record(z.string(), z.unknown()),
  event_watermark: z.number().int().nonnegative(),
  steps: z.array(stepStateSchema),
  workflow: runWorkflowSchema.nullable().optional(),
  report: reportRefSchema,
  /** 服务端建议的可用命令；命令端点仍是最终判定点。 */
  allowed_operations: z.array(z.string()).default([]),
  context_audit: contextAuditSummarySchema.default({ audit_count: 0 }),
});

export const runEventSchema = z.object({
  schema_version: z.literal(RUN_EVENT_SCHEMA),
  event_id: z.number().int().positive(),
  type: z.string(),
  created_at: z.string(),
  payload: z.record(z.string(), z.unknown()),
});

export const eventPageSchema = z.object({
  schema_version: z.literal(RUN_READ_SCHEMA),
  run_id: z.string().uuid(),
  watermark: z.number().int().nonnegative(),
  terminal: z.boolean(),
  next_after: z.number().int().nonnegative(),
  events: z.array(runEventSchema),
});

export const replayPageSchema = z.object({
  schema_version: z.literal("p7-replay-paged-v1"),
  run_id: z.string().uuid(),
  watermark: z.number().int().nonnegative(),
  event_total: z.number().int().nonnegative(),
  after: z.number().int().nonnegative(),
  limit: z.number().int().positive(),
  type: z.string().nullable().optional(),
  step_id: z.string().uuid().nullable().optional(),
  event_types: z.array(z.string()).default([]),
  next_after: z.number().int().nonnegative(),
  next_cursor: z.string().nullable().optional(),
  has_more: z.boolean(),
  timeline: z.array(runEventSchema),
});

export const attemptViewSchema = z.object({
  step_id: z.string(),
  logical_step_id: z.string().nullable().optional(),
  step_seq: z.number().int().nullable().optional(),
  attempt: z.number().int().positive(),
  status: z.string(),
  event_ids: z.array(z.number().int().positive()),
  refs: z.array(z.string()).default([]),
  errors: z.array(z.string()).default([]),
  started_at: z.string().nullable().optional(),
  finished_at: z.string().nullable().optional(),
  complete: z.boolean(),
});

export const replayAttemptsSchema = z.object({
  schema_version: z.literal("p7-replay-paged-v1"),
  run_id: z.string().uuid(),
  watermark: z.number().int().nonnegative(),
  event_total: z.number().int().nonnegative(),
  incomplete: z.boolean(),
  incomplete_reasons: z.array(z.string()),
  attempts: z.array(attemptViewSchema),
});

export type ReplayPage = z.infer<typeof replayPageSchema>;
export type ReplayAttempt = z.infer<typeof attemptViewSchema>;
export type ReplayAttempts = z.infer<typeof replayAttemptsSchema>;

export const operationAcceptedSchema = z.object({
  run_id: z.string().uuid(),
  accepted: z.boolean(),
  status: z.string(),
  duplicate: z.boolean().default(false),
  cancel_requested_at: z.string().nullable().optional(),
  detail: z.record(z.string(), z.unknown()).default({}),
});

/** `POST /p7/runs` 的 202 响应；创建只依赖 run_id/status，其余字段兼容扩展。 */
export const createdRunSchema = z.looseObject({
  run_id: z.string().uuid(),
  kind: z.string(),
  status: z.string(),
  last_event_id: z.number().int().optional(),
  budget_limits: z.record(z.string(), z.unknown()).optional(),
  budget_snapshot: z.record(z.string(), z.unknown()).optional(),
  fencing_token: z.number().int().optional(),
  lease_held: z.boolean().optional(),
  lease_expires_at: z.string().nullable().optional(),
  cancel_requested_at: z.string().nullable().optional(),
  finished_at: z.string().nullable().optional(),
  trace_id: z.string().nullable().optional(),
  steps: z.array(z.record(z.string(), z.unknown())).optional(),
  workflow: z.record(z.string(), z.unknown()).nullable().optional(),
});

export type RunSnapshot = z.infer<typeof runSnapshotSchema>;
export type RunWorkflow = z.infer<typeof runWorkflowSchema>;
export type RunStepState = z.infer<typeof stepStateSchema>;
export type RunEvent = z.infer<typeof runEventSchema>;
export type EventPage = z.infer<typeof eventPageSchema>;
export type OperationAccepted = z.infer<typeof operationAcceptedSchema>;
export type CreatedRun = z.infer<typeof createdRunSchema>;

/** 契约测试用：前端已接入的端点 → 对应后端 OpenAPI 组件名与本地 schema。 */
export const REPORT_READ_SCHEMA = "p7-report-read-v1" as const;
export const CLAIM_READ_SCHEMA = "p7-claim-read-v1" as const;

export const claimMetricSchema = z.object({
  claim_id: z.string().uuid(),
  metric_code: z.string(),
  metric_name: z.string().nullable().optional(),
});

export const documentNameSchema = z.object({
  doc_id: z.string().uuid(),
  filename: z.string().nullable().optional(),
});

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
  claim_metrics: z.array(claimMetricSchema),
  document_names: z.array(documentNameSchema),
});

export const claimInputViewSchema = z.object({
  role: z.string(),
  fact_id: z.string().uuid(),
  metric_code: z.string(),
  metric_name: z.string().nullable().optional(),
  value: z.string(),
  unit: z.string(),
  scale: z.number().int(),
  currency: z.string().nullable().optional(),
  period: periodSchema.nullable().optional(),
  fact_kind: z.string().nullable().optional(),
  source_kind: z.string().nullable().optional(),
  source: citationSourceSchema.nullable().optional(),
  citation_ids: z.array(z.string().uuid()).default([]),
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
  metric_code: z.string().nullable().optional(),
  metric_name: z.string().nullable().optional(),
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

export const sourceCellSchema = z.object({
  cell_id: z.string().uuid(),
  row: z.number().int(),
  col: z.number().int(),
  row_span: z.number().int(),
  col_span: z.number().int(),
  text: z.string(),
  header_path: z.array(z.string()).default([]),
  is_header: z.boolean().default(false),
  value_type: z.string(),
});

export const sourceTableSchema = z.object({
  table_id: z.string().uuid(),
  ordinal: z.number().int(),
  title: z.string().nullable().optional(),
  n_rows: z.number().int(),
  n_cols: z.number().int(),
  header_rows: z.number().int(),
  unit: z.string().nullable().optional(),
  scale: z.number().int().nullable().optional(),
  currency: z.string().nullable().optional(),
  period_hint: z.string().nullable().optional(),
  statement_kind: z.string(),
  cells: z.array(sourceCellSchema),
});

export const sourceTableTargetSchema = z.object({
  kind: z.literal("table_cell"),
  table_id: z.string().uuid(),
  table_ordinal: z.number().int(),
  row: z.number().int(),
  col: z.number().int(),
  cell_id: z.string().uuid(),
  raw_text: z.string(),
  header_path: z.array(z.string()).default([]),
  row_label: z.string().nullable().optional(),
  column_header: z.string().nullable().optional(),
});

export const sourceNarrativeTargetSchema = z.object({
  kind: z.literal("narrative"),
  block_ids: z.array(z.string().uuid()),
  start: z.number().int(),
  end: z.number().int(),
  raw_text: z.string(),
  page: z.number().int().nullable().optional(),
  source_anchor: z.string().nullable().optional(),
});
export const sourceTextTargetSchema = sourceTableTargetSchema.extend({
  kind: z.literal("html_text"),
  text_locator: textSourceLocatorSchema,
});

export const sourceParagraphSchema = z.object({
  block_id: z.string().uuid(),
  order_index: z.number().int(),
  page_no: z.number().int().nullable().optional(),
  block_type: z.string(),
  source_anchor: z.string().nullable().optional(),
  text: z.string(),
  is_target: z.boolean().default(false),
  highlight_start_utf16: z.number().int().nullable().optional(),
  highlight_end_utf16: z.number().int().nullable().optional(),
});

export const inputPeriodSchema = z.object({
  kind: z.string(),
  start: z.string().nullable().optional(),
  end: z.string(),
});

export const inputSummarySchema = z.object({
  input_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  schema_version: z.string(),
  entity_id: z.string().uuid(),
  currency: z.string(),
  periods: z.array(inputPeriodSchema),
  document_count: z.number().int().nonnegative(),
  subject_name: z.string().nullable().optional(),
  budget_limits: z.object({
    tokens: z.string(),
    tool_calls: z.string(),
    replans: z.string(),
  }),
  grant_version: z.number().int().positive(),
});

export const inputListPageSchema = z.object({
  schema_version: z.literal("p7-input-read-v1"),
  items: z.array(inputSummarySchema),
});

export type InputSummary = z.infer<typeof inputSummarySchema>;

export const sourcePdfPageSchema = z.object({
  page_no: z.number().int().positive(),
  width: z.number().positive(),
  height: z.number().positive(),
  rotation: z.number().int(),
  cropbox: z.array(z.number()).length(4),
  mediabox: z.array(z.number()).length(4),
  coordinate_system: z.literal("pdf_points_top_left"),
});

export const sourcePdfTargetSchema = z.object({
  kind: z.enum(["table_cell", "narrative", "page"]),
  page_no: z.number().int().positive(),
  bbox: z.array(z.number()).length(4).nullable().optional(),
  raw_text: z.string().nullable().optional(),
  precision: z.enum(["region", "page"]),
  bbox_source: z.enum(["citation", "block", "none"]),
});

export const sourcePdfSchema = z.object({
  schema_version: z.literal("p7-source-pdf-v1"),
  renderer_version: z.literal("p7-safe-pdf-v1"),
  run_id: z.string().uuid(),
  report_key: z.string().min(1),
  report_artifact_id: z.string().uuid(),
  report_published_sha256: z.string().length(64),
  report_bytes_sha256: z.string().length(64),
  doc_id: z.string().uuid(),
  file_sha256: z.string().length(64),
  filename: z.string().nullable().optional(),
  source_kind: z.enum(["native_pdf", "scanned_pdf"]),
  citation_no: z.number().int().positive(),
  citation_id: z.string().uuid(),
  supports: z.string(),
  page_count: z.number().int().positive(),
  page: sourcePdfPageSchema,
  target: sourcePdfTargetSchema,
  notes: z.array(z.string()).default([]),
});

export type SourcePdf = z.infer<typeof sourcePdfSchema>;
export type SourcePdfTarget = z.infer<typeof sourcePdfTargetSchema>;

export const sourceHtmlSchema = z.object({
  schema_version: z.literal("p7-source-html-v1"),
  renderer_version: z.literal("p7-safe-json-v1"),
  run_id: z.string().uuid(),
  report_key: z.string().min(1),
  report_artifact_id: z.string().uuid(),
  report_published_sha256: z.string().length(64),
  report_bytes_sha256: z.string().length(64),
  doc_id: z.string().uuid(),
  file_sha256: z.string().regex(/^[0-9a-f]{64}$/),
  filename: z.string().nullable().optional(),
  source_kind: z.string(),
  citation_no: z.number().int(),
  citation_id: z.string().uuid(),
  supports: z.string(),
  target: z.discriminatedUnion("kind", [
    sourceTableTargetSchema,
    sourceTextTargetSchema,
    sourceNarrativeTargetSchema,
  ]),
  table: sourceTableSchema.nullable().optional(),
  paragraphs: z.array(sourceParagraphSchema).default([]),
});

export type ReportDocument = z.infer<typeof reportDocumentSchema>;
export type ClaimMetric = z.infer<typeof claimMetricSchema>;
export type DocumentName = z.infer<typeof documentNameSchema>;
export type ClaimInputView = z.infer<typeof claimInputViewSchema>;
export type ClaimView = z.infer<typeof claimViewSchema>;
export type CitationView = z.infer<typeof citationViewSchema>;
export type ClaimDocument = z.infer<typeof claimDocumentSchema>;
export type SourceHtml = z.infer<typeof sourceHtmlSchema>;
export type SourceCell = z.infer<typeof sourceCellSchema>;
export type SourceTable = z.infer<typeof sourceTableSchema>;
export type SourceParagraph = z.infer<typeof sourceParagraphSchema>;

/* ---------- F3：费用、上下文审计、审批、签核 ---------- */

export const costUsageSchema = z.object({
  prompt_tokens: z.number().int().nullable().optional(),
  completion_tokens: z.number().int().nullable().optional(),
  reasoning_tokens: z.number().int().nullable().optional(),
  total_tokens: z.number().int().nullable().optional(),
  billable_tokens: z.string().nullable().optional(),
});

export const costCallSchema = z.object({
  step_id: z.string().uuid(),
  logical_step_id: z.string(),
  step_seq: z.number().int(),
  state_id: z.string().uuid().nullable().optional(),
  attempt: z.number().int(),
  attempt_index: z.number().int(),
  ref: z.string(),
  status: z.string(),
  usage: costUsageSchema,
  computed_cost: z.string().nullable().optional(),
  currency: z.string().nullable().optional(),
  cost_status: z.enum(["computed", "unknown_price", "unknown", "not_sent"]),
  price_basis_sha256: z.string().nullable().optional(),
  profile_sha256: z.string().nullable().optional(),
  model: z.string().nullable().optional(),
  provider: z.string().nullable().optional(),
  reason: z.string().nullable().optional(),
  budget_settled: z.record(z.string(), z.string()).default({}),
  budget_outstanding: z.record(z.string(), z.string()).default({}),
});

export const costCurrencyTotalSchema = z.object({
  currency: z.string(),
  computed_cost: z.string(),
  call_count: z.number().int(),
  unknown_calls: z.number().int(),
});

export const costStateSchema = z.object({
  state_id: z.string().uuid().nullable().optional(),
  call_count: z.number().int(),
  unknown_calls: z.number().int(),
  currency_totals: z.array(costCurrencyTotalSchema).default([]),
});

export const costBudgetSchema = z.object({
  limits: z.record(z.string(), z.string()),
  spent: z.record(z.string(), z.string()),
  reserved: z.record(z.string(), z.string()),
  available: z.record(z.string(), z.string()),
  reserve_total: z.record(z.string(), z.string()),
  settle_total: z.record(z.string(), z.string()),
  release_total: z.record(z.string(), z.string()),
  unknown_ref_count: z.number().int(),
  exposure: z.record(z.string(), z.string()),
});

export const costRelatedRunSchema = z.object({
  run_id: z.string().uuid(),
  relationship: z.enum(["source", "executor"]),
  kind: z.string(),
  status: z.string(),
});

export const costViewSchema = z.object({
  schema_version: z.literal("p7-cost-read-v1"),
  run_id: z.string().uuid(),
  calls: z.array(costCallSchema),
  currency_totals: z.array(costCurrencyTotalSchema),
  states: z.array(costStateSchema),
  unallocated: costStateSchema,
  budget: costBudgetSchema,
  unknown_calls: z.number().int(),
  zero_model_confirmed: z.boolean(),
  notes: z.array(z.string()),
  authority_run_id: z.string().uuid().nullable().optional(),
  related_runs: z.array(costRelatedRunSchema).default([]),
  cross_run_note: z.string().nullable().optional(),
});

export const contextRemovedSchema = z.object({
  item_id: z.string(),
  digest: z.string(),
  chars: z.number().int(),
  source_refs: z.array(z.string()).default([]),
});

export const contextAuditSchema = z.object({
  schema_version: z.literal("p7-context-audit-v1"),
  run_id: z.string().uuid(),
  state_id: z.string().uuid().nullable().optional(),
  step_id: z.string().uuid().nullable().optional(),
  policy_version: z.string(),
  template_version: z.string(),
  input_sha256: z.string(),
  output_sha256: z.string(),
  before_bytes: z.number().int(),
  after_bytes: z.number().int(),
  before_tokens: z.number().int().nullable().optional(),
  after_tokens: z.number().int().nullable().optional(),
  token_counter_id: z.string().nullable().optional(),
  token_counter_version: z.string().nullable().optional(),
  token_metrics_available: z.boolean().default(false),
  reduction_ratio: z.string(),
  status: z.enum(["unchanged", "compressed", "fallback", "rejected"]),
  protected_fields: z.array(z.string()).default([]),
  removed: z.array(contextRemovedSchema).default([]),
  notes: z.array(z.string()).default([]),
});

export const contextAuditPageSchema = z.object({
  schema_version: z.literal("p7-context-audit-v1"),
  run_id: z.string().uuid(),
  step_id: z.string().uuid(),
  items: z.array(contextAuditSchema),
});

export const approvalReportRefSchema = z.object({
  report_key: z.string(),
  source_run_id: z.string().uuid(),
  signoff_id: z.string().uuid().nullable().optional(),
  signoff_version: z.number().int().nullable().optional(),
  approver_id: z.string().nullable().optional(),
});

export const approvalGrantRefSchema = z.object({
  grant_id: z.string().uuid(),
  status: z.string(),
  expires_at: z.string(),
  attempts: z.number().int(),
});

export const approvalSummarySchema = z.object({
  approval_id: z.string().uuid(),
  run_id: z.string().uuid(),
  call_id: z.string().uuid(),
  status: z.string(),
  tool: z.string(),
  risk: z.string(),
  generation: z.number().int(),
  intent_sha256: z.string(),
  impact_summary: z.string(),
  resource_scope: z.record(z.string(), z.unknown()),
  target_scope: z.record(z.string(), z.unknown()),
  budget_scope: z.record(z.string(), z.unknown()),
  expires_at: z.string(),
  call_deadline_at: z.string().nullable().optional(),
  expected_version: z.number().int(),
  renewal_count: z.number().int(),
  created_at: z.string(),
  decided_by: z.string().nullable().optional(),
  decided_at: z.string().nullable().optional(),
  reason: z.string().nullable().optional(),
  call_status: z.string(),
  call_attempt: z.number().int(),
  call_version: z.number().int(),
  run_status: z.string(),
  run_kind: z.string(),
  is_expired: z.boolean(),
  can_decide: z.boolean(),
  report: approvalReportRefSchema.nullable().optional(),
  grant: approvalGrantRefSchema.nullable().optional(),
});

export const approvalHistorySchema = z.object({
  approval_id: z.string().uuid(),
  generation: z.number().int(),
  status: z.string(),
  risk: z.string(),
  expected_version: z.number().int(),
  created_at: z.string(),
  expires_at: z.string(),
  decided_by: z.string().nullable().optional(),
  decided_at: z.string().nullable().optional(),
  reason: z.string().nullable().optional(),
  renewal_count: z.number().int(),
});

export const approvalCallSchema = z.object({
  call_id: z.string().uuid(),
  step_id: z.string().uuid(),
  tool: z.string(),
  operation: z.string(),
  capability_family: z.string(),
  risk: z.string(),
  status: z.string(),
  attempt: z.number().int(),
  version: z.number().int(),
  args_preview: z.record(z.string(), z.unknown()),
  result_digest: z.string().nullable().optional(),
  receipt: z.record(z.string(), z.unknown()).nullable().optional(),
  error: z.string().nullable().optional(),
  created_at: z.string(),
  dispatched_at: z.string().nullable().optional(),
  finished_at: z.string().nullable().optional(),
  deadline_at: z.string().nullable().optional(),
});

export const approvalDetailSchema = z.object({
  schema_version: z.literal("p7-approval-read-v1"),
  server_time: z.string(),
  approval: approvalSummarySchema,
  call: approvalCallSchema,
  history: z.array(approvalHistorySchema),
  decision_blockers: z.array(z.string()).default([]),
});

export const approvalListPageSchema = z.object({
  schema_version: z.literal("p7-approval-read-v1"),
  server_time: z.string(),
  items: z.array(approvalSummarySchema),
  next_offset: z.number().int().nullable().optional(),
});

export const approvalDecisionResultSchema = z.looseObject({
  approval_id: z.string().uuid(),
  run_id: z.string().uuid(),
  status: z.string(),
  expected_version: z.number().int().optional(),
  reason: z.string().nullable().optional(),
});

export const signoffDecisionSchema = z.object({
  decision_id: z.string().uuid(),
  report_key: z.string(),
  version: z.number().int(),
  decision: z.string(),
  actor_id: z.string(),
  reason: z.string(),
  bytes_sha256: z.string(),
  serialization_version: z.string(),
  policy_version: z.string(),
  created_at: z.string(),
});

export const signoffSummarySchema = z.object({
  run_id: z.string().uuid(),
  report_key: z.string(),
  artifact_id: z.string().uuid(),
  published_sha256: z.string(),
  bytes_sha256: z.string().nullable().optional(),
  version: z.number().int(),
  decision_id: z.string().uuid().nullable().optional(),
  current_decision: z.string().nullable().optional(),
  can_read: z.boolean(),
  can_sign: z.boolean(),
  read_grant_version: z.number().int().nullable().optional(),
  signoff_grant_version: z.number().int().nullable().optional(),
  run_status: z.string(),
  run_kind: z.string(),
  latest: signoffDecisionSchema.nullable().optional(),
});

export const signoffListPageSchema = z.object({
  schema_version: z.literal("p7-signoff-read-v1"),
  server_time: z.string(),
  items: z.array(signoffSummarySchema),
  next_offset: z.number().int().nullable().optional(),
});

export const signoffDetailSchema = z.object({
  schema_version: z.literal("p7-signoff-read-v1"),
  server_time: z.string(),
  item: signoffSummarySchema,
  history: z.array(signoffDecisionSchema),
  blockers: z.array(z.string()).default([]),
});

export type CostView = z.infer<typeof costViewSchema>;
export type CostCall = z.infer<typeof costCallSchema>;
export type ContextAudit = z.infer<typeof contextAuditSchema>;
export type ContextAuditPage = z.infer<typeof contextAuditPageSchema>;
export type ApprovalSummary = z.infer<typeof approvalSummarySchema>;
export type ApprovalDetail = z.infer<typeof approvalDetailSchema>;
export type ApprovalListPage = z.infer<typeof approvalListPageSchema>;
export type ApprovalDecisionResult = z.infer<typeof approvalDecisionResultSchema>;
export type SignoffSummary = z.infer<typeof signoffSummarySchema>;
export type SignoffListPage = z.infer<typeof signoffListPageSchema>;
export type SignoffDetail = z.infer<typeof signoffDetailSchema>;
export type SignoffDecision = z.infer<typeof signoffDecisionSchema>;

/** 契约测试用：前端已接入的端点 → 对应后端 OpenAPI 组件名与本地 schema。 */
export const CONTRACT_BINDINGS = [
  { component: "RunListPage", schema: runListPageSchema },
  { component: "RunSummary", schema: runSummarySchema },
  { component: "RunSnapshot", schema: runSnapshotSchema },
  { component: "EventPage", schema: eventPageSchema },
  { component: "OperationAccepted", schema: operationAcceptedSchema },
  { component: "InputListPage", schema: inputListPageSchema },
  { component: "ReportDocument", schema: reportDocumentSchema },
  { component: "CitationView", schema: citationViewSchema },
  { component: "ClaimDocument", schema: claimDocumentSchema },
  { component: "SourceHtmlView", schema: sourceHtmlSchema },
  { component: "SourcePdfView", schema: sourcePdfSchema },
  { component: "ReplayPage", schema: replayPageSchema },
  { component: "ReplayAttemptsPage", schema: replayAttemptsSchema },
  { component: "CostView", schema: costViewSchema },
  { component: "ContextAuditPage", schema: contextAuditPageSchema },
  { component: "ApprovalListPage", schema: approvalListPageSchema },
  { component: "ApprovalDetail", schema: approvalDetailSchema },
  { component: "SignoffListPage", schema: signoffListPageSchema },
  { component: "SignoffDetail", schema: signoffDetailSchema },
] as const;

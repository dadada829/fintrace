/**
 * 已发布报告 payload 的运行时契约。
 *
 * 字段来源（不是猜测）：
 * - `backend/app/diligence/analysis.py` 的 `DiligenceAnalysis`（p5-diligence-report-v2/v3）；
 * - `backend/app/diligence/contracts.py` 的 NumericClaim / Citation / Finding / Hypothesis /
 *   ReportSection / AnalysisScope / InputGap；
 * - `backend/app/rules/engine.py` 的 RuleResult / Measure / PeerComparison；
 * - `backend/app/diligence/render_diligence` 产出的 `markdown` 正文。
 *
 * 约定：
 * - 金额、比率一律保持后端十进制字符串，本模块不把任何财务值转成 Number；
 * - 后端可省略的可选块（policy_changes / receivable_method / source_validation）按缺省处理；
 * - 未知的可忽略扩展字段在解析时剥离（与 F0 的运行时校验约定一致），不猜测语义。
 */
import { z } from "zod";

export const REPORT_PAYLOAD_V2 = "p5-diligence-report-v2" as const;
export const REPORT_PAYLOAD_V3 = "p5-diligence-report-v3" as const;
export const REPORT_PAYLOAD_VERSIONS = [REPORT_PAYLOAD_V2, REPORT_PAYLOAD_V3] as const;

const uuid = z.uuid();
const sha256 = z.string().regex(/^[0-9a-f]{64}$/, "应为 64 位十六进制摘要");
const name = z.string().min(1);
const decimal = z.string().regex(/^-?\d+(?:\.\d+)?$/, "财务值必须是十进制字符串");

export const periodSchema = z.object({
  kind: z.enum(["duration", "point_in_time", "average"]),
  start: z.string().nullable(),
  end: z.string(),
});
export type AnalysisPeriodView = z.infer<typeof periodSchema>;

export const gapReasonSchema = z.enum([
  "missing_input",
  "ambiguous",
  "source_conflict",
  "scope_mismatch",
  "period_incomparable",
  "source_mismatch",
  "source_unavailable",
  "policy_unconfigured",
  "resource_limit",
  "execution_error",
]);
export type GapReason = z.infer<typeof gapReasonSchema>;

export const inputGapSchema = z.object({
  reason: gapReasonSchema,
  detail: name,
  fact_id: uuid.nullable(),
});
export type InputGap = z.infer<typeof inputGapSchema>;

export const sectionSchema = z.object({
  name,
  status: z.enum(["completed", "unassessed", "not_applicable"]),
  gap: inputGapSchema.nullable(),
});
export type ReportSectionView = z.infer<typeof sectionSchema>;

export const formulaInputSchema = z.object({
  role: name,
  fact_id: uuid,
});
export type FormulaInput = z.infer<typeof formulaInputSchema>;

export const measureSchema = z.object({
  name,
  value: decimal,
  unit: z.enum(["currency", "ratio", "days"]),
  inputs: z.array(formulaInputSchema),
});
export type MeasureView = z.infer<typeof measureSchema>;

const peerValueSchema = z.object({
  entity_id: uuid,
  economic_group: name,
  snapshot_sha256: z.string(),
  value: decimal,
  inputs: z.array(formulaInputSchema),
});
const peerExclusionSchema = z.object({
  entity_id: uuid,
  snapshot_sha256: z.string(),
  reason: name,
});
export const peerComparisonSchema = z.object({
  period: periodSchema,
  values: z.array(peerValueSchema),
  exclusions: z.array(peerExclusionSchema),
  q1: decimal.nullable(),
  q3: decimal.nullable(),
  reason: name.nullable(),
});
export type PeerComparisonView = z.infer<typeof peerComparisonSchema>;

export const ruleSchema = z.object({
  code: name,
  version: z.string(),
  period: periodSchema,
  input_sha256: sha256,
  policy_sha256: sha256,
  outcome: z.enum(["triggered", "clear", "not_applicable", "unassessed"]),
  reason: name.nullable(),
  explanation: name,
  inputs: z.array(formulaInputSchema),
  measures: z.array(measureSchema),
  qualification_hashes: z.array(sha256).default([]),
  peer_comparison: peerComparisonSchema.nullable(),
});
export type RuleView = z.infer<typeof ruleSchema>;
export type RuleOutcome = RuleView["outcome"];

export const claimSchema = z.object({
  claim_id: uuid,
  snapshot_sha256: sha256,
  value: decimal,
  unit: name,
  scale: z.number().int(),
  currency: name,
  entity_id: uuid,
  scope: z.enum(["consolidated", "parent"]),
  period: periodSchema,
  source_kind: z.enum(["fact", "table_cell", "calculation"]),
  source_id: uuid.nullable(),
  formula_id: name.nullable(),
  formula_version: name.nullable(),
  inputs: z.array(formulaInputSchema),
});
export type ClaimPayload = z.infer<typeof claimSchema>;

export const normalizationSummarySchema = z.discriminatedUnion("transformation", [z.object({
  version: z.enum(["p5-b3-note-value-v1", "p5-b3-note-value-v2", "p5-b52-fee-expense-v1", "p5-b52-esef-fee-expense-v1"]),
  payload_sha256: sha256,
  transformation: z.literal("expense_deduction"),
  source_value: decimal,
  qualified_value: decimal,
}), z.object({
  version: z.literal("p5-b4-note-zero-v1"),
  payload_sha256: sha256,
  transformation: z.literal("fixed_zero"),
  source_value: decimal,
  qualified_value: decimal,
}), z.object({
  version: z.literal("p5-b52-esef-text-fee-v1"),
  payload_sha256: sha256,
  transformation: z.literal("text_amount"),
  source_value: decimal,
  qualified_value: decimal,
})]);

// 冻结报告仍保留原始证明；浏览器不解码原表或重算金额，详情接口返回摘要。
const frozenNormalizationSchema = z.object({
  version: z.enum(["p5-b3-note-value-v1", "p5-b3-note-value-v2", "p5-b4-note-zero-v1", "p5-b52-fee-expense-v1", "p5-b52-esef-fee-expense-v1", "p5-b52-esef-text-fee-v1"]),
  payload_sha256: sha256,
  payload_json: z.string().min(1).max(2 * 1024 * 1024),
}).strict().transform(() => undefined);

const cellSourceSchema = z.object({
  kind: z.literal("table_cell"),
  doc_id: uuid,
  file_sha256: sha256,
  table_id: uuid,
  table_ordinal: z.number().int(),
  cell_id: uuid,
  row: z.number().int(),
  col: z.number().int(),
  chunk_id: uuid,
  page: z.number().int().nullable(),
  bbox: z.array(decimal).nullable(),
  raw_text: z.string(),
  raw_sha256: sha256,
  header_path: z.array(z.string()),
  cell_value: decimal,
  normalization_proof: z.union([normalizationSummarySchema, frozenNormalizationSchema]).optional(),
});
export const textSourceLocatorSchema = z.object({
  disclosure_id: z.string().min(1),
  element_id: z.string().min(1),
  start: z.number().int().nonnegative(),
  end: z.number().int().positive(),
  row_text: z.string().min(1),
});
const textAmountSourceSchema = cellSourceSchema.extend({
  kind: z.literal("html_text"),
  text_locator: textSourceLocatorSchema,
});
const narrativeSourceSchema = z.object({
  kind: z.literal("narrative"),
  doc_id: uuid,
  file_sha256: sha256,
  chunk_id: uuid,
  block_ids: z.array(uuid).min(1),
  start: z.number().int(),
  end: z.number().int(),
  raw_text: z.string(),
  raw_sha256: sha256,
  page: z.number().int().nullable(),
  source_anchor: name.nullable(),
});
export const citationSourceSchema = z.discriminatedUnion("kind", [
  cellSourceSchema,
  textAmountSourceSchema,
  narrativeSourceSchema,
]);
export type CitationSource = z.infer<typeof citationSourceSchema>;

export const citationSchema = z.object({
  citation_id: uuid,
  source: citationSourceSchema,
  claim_ids: z.array(uuid),
  supports: name,
});
export type CitationViewPayload = z.infer<typeof citationSchema>;

export const evidenceLinkSchema = z.object({
  evidence_id: uuid,
  hypothesis_id: uuid,
  polarity: z.enum(["supports", "refutes"]),
  source_id: uuid,
  source_sha256: sha256,
  source_kind: z.enum(["fact", "table_cell", "narrative", "calculation", "peer_stat"]),
  citation_ids: z.array(uuid).min(1),
  judgment: name,
  judge_id: name,
  qualification_sha256: sha256,
});
export type EvidenceLink = z.infer<typeof evidenceLinkSchema>;

export const hypothesisSchema = z.object({
  hypothesis_id: uuid,
  revision: z.number().int(),
  predecessor_sha256: sha256.nullable(),
  kind: z.enum(["observation", "cause"]),
  statement: name,
  status: z.enum(["open", "low_confidence", "confirmed", "rejected"]),
  evidence: z.array(evidenceLinkSchema),
  reason: name,
});
export type HypothesisView = z.infer<typeof hypothesisSchema>;

export const findingSchema = z.object({
  finding_id: uuid,
  hypothesis_id: uuid,
  assertion: name,
  severity: z.enum(["low", "medium", "high", "critical"]),
  evidence_strength: z.enum(["insufficient", "qualified"]),
  verified: z.boolean(),
  claim_ids: z.array(uuid),
  citation_ids: z.array(uuid),
});
export type FindingView = z.infer<typeof findingSchema>;

export const riskRankSchema = z.object({
  finding_id: uuid,
  severity: z.enum(["low", "medium", "high", "critical"]),
  evidence_strength: z.literal("qualified"),
  impact_level: z.number().int(),
  reason: name,
});
export type RiskRank = z.infer<typeof riskRankSchema>;

export const documentRefSchema = z.object({
  doc_id: uuid,
  file_sha256: sha256,
  version: z.number().int(),
  source_kind: z.enum(["html_filing", "native_pdf", "scanned_pdf"]),
  original_bytes: z.number().int(),
  parser_version: name,
});
export type DocumentRef = z.infer<typeof documentRefSchema>;

export const subjectNameSchema = z.object({
  schema_version: z.literal("p5-subject-name-v1"),
  name: z.string().min(1).max(256),
  source: z.enum(["sec-registrant-name", "ifrs-entity-name", "cn-pdf-issuer-name"]),
  document_sha256: sha256,
});
export type SubjectName = z.infer<typeof subjectNameSchema>;

export const analysisScopeSchema = z.object({
  schema_version: z.literal("p5-analysis-scope-v1"),
  entity_id: uuid,
  scope: z.enum(["consolidated", "parent"]),
  currency: name,
  periods: z.array(periodSchema).min(1),
  documents: z.array(documentRefSchema).min(1),
  // 历史报告没有名称快照；缺失时阅读端明确提示，不以当前企业档案补写。
  subject_name: subjectNameSchema.optional().nullable(),
});
export type AnalysisScope = z.infer<typeof analysisScopeSchema>;

const policyChangeContextSchema = z.object({
  event_key: name,
  timing: z.enum(["effective_in_period", "announced_future"]),
  effective_period: periodSchema,
  impact_measurement: z.enum(["realized", "forecast"]),
  disclosed_on: z.string(),
  source_start: z.number().int(),
  source_end: z.number().int(),
  annotation_actor: name,
  annotation_version: name,
});
export const policyChangeSchema = z.object({
  disclosure_sha256: sha256,
  source_sha256: sha256,
  reporting_period: periodSchema,
  material: z.boolean().nullable(),
  context: policyChangeContextSchema,
  dependency_key: name,
  claim_ids: z.array(uuid),
});
export type PolicyChange = z.infer<typeof policyChangeSchema>;

const reviewNoteSchema = z.object({
  case_id: name,
  period: periodSchema,
  review_actor: name,
  notice_judgment: z.literal("worthy_of_separate_notice"),
  exact_answer: name,
  rule_gold_label: z.boolean().nullable(),
  review_file_sha256: sha256,
  review_record_sha256: sha256,
});
export const receivableMethodSchema = z.object({
  profile: z.literal("qualified_customer_receivables_v1"),
  information_cutoff: z.string(),
  statement_hashes: z.array(sha256),
  selection_hashes: z.array(sha256),
  reported_precision: z.array(z.tuple([uuid, name, z.number().int()])),
  review_notes: z.array(reviewNoteSchema).default([]),
});
export type ReceivableMethod = z.infer<typeof receivableMethodSchema>;

export const sourceValidationSchema = z.array(
  z.tuple([uuid, z.enum(["match", "mismatch", "rounding_diff", "no_data"])]),
);

export const reportSchema = z.object({
  schema_version: z.enum(REPORT_PAYLOAD_VERSIONS),
  input_sha256: sha256,
  policy_sha256: sha256,
  policy_basis: name,
  input_gaps: z.array(inputGapSchema),
  analysis_scope: analysisScopeSchema,
  status: z.enum(["completed", "degraded"]),
  sections: z.array(sectionSchema).min(1),
  rules: z.array(ruleSchema),
  claims: z.array(claimSchema),
  citations: z.array(citationSchema),
  hypotheses: z.array(hypothesisSchema),
  hypothesis_history: z.array(z.unknown()),
  findings: z.array(findingSchema),
  ranking: z.array(riskRankSchema),
  evidence_sha256: sha256,
  gaps: z.array(name),
  external_failures: z.array(name),
  policy_changes: z.array(policyChangeSchema).optional(),
  receivable_method: receivableMethodSchema.nullable().optional(),
  source_validation: sourceValidationSchema.optional(),
});
export type ReportViewPayload = z.infer<typeof reportSchema>;

/**
 * 受控报告成文（P7）。正文只在服务端完成结构、事实、数字和引用校验后发布；
 * 历史报告没有该块时，阅读端明确提示“正文未生成”，不以两段模板冒充完整正文。
 */
const readerSectionKeySchema = z.enum([
  "scope",
  "executive_summary",
  "financial_analysis",
  "checks_and_findings",
  "unresolved",
  "methodology",
]);
export const readerMetricSchema = z.object({
  metric_id: z.string().regex(/^m\d{2}$/),
  label: name,
  value: decimal,
  unit: name,
  display: name,
  period: periodSchema,
  formula: name,
  basis: name,
  claim_ids: z.array(uuid).min(1),
});
export type ReaderMetricView = z.infer<typeof readerMetricSchema>;

export const readerParagraphSchema = z.object({
  text: z.string().min(20),
  claim_ids: z.array(uuid).default([]),
  metric_ids: z.array(z.string()).default([]),
  citation_ids: z.array(uuid).default([]),
  rule_codes: z.array(name).default([]),
  hypothesis_ids: z.array(uuid).default([]),
});
export type ReaderParagraphView = z.infer<typeof readerParagraphSchema>;

export const readerSectionSchema = z.object({
  key: readerSectionKeySchema,
  title: name,
  paragraphs: z.array(readerParagraphSchema).min(1).max(4),
});
export type ReaderSectionView = z.infer<typeof readerSectionSchema>;

export const readerGenerationSchema = z.object({
  schema_version: z.literal("p7-report-reader-v1"),
  mode: z.literal("model"),
  status: z.literal("validated"),
  call_status: z.literal("succeeded"),
  configured_model: name,
  actual_model: name,
  provider: name,
  profile_sha256: sha256,
  request_hash: sha256,
  prompt_sha256: sha256,
  report_sha256: sha256,
  prompt_version: z.enum([
    "p7-report-writer-prompt-v1",
    "p7-report-writer-prompt-v2",
    "p7-report-writer-prompt-v3",
    "p7-report-writer-prompt-v4",
  ]),
  usage: z.object({
    prompt_tokens: z.number().int().nonnegative(),
    completion_tokens: z.number().int().nonnegative(),
    total_tokens: z.number().int().positive(),
  }),
});
export type ReaderGenerationView = z.infer<typeof readerGenerationSchema>;

export const readerSchema = z.object({
  schema_version: z.literal("p7-report-reader-v1"),
  report_sha256: sha256,
  generation: readerGenerationSchema,
  metrics: z.array(readerMetricSchema),
  sections: z.array(readerSectionSchema).length(6),
});
export type ReaderView = z.infer<typeof readerSchema>;

export const reportPayloadSchema = z.object({
  report: reportSchema,
  markdown: z.string().optional(),
  grounding: z.record(z.string(), z.unknown()).optional(),
  reader: readerSchema.optional(),
});
export type ReportPayloadView = z.infer<typeof reportPayloadSchema>;

/** 解析并校验 payload；结构不符时抛出 ZodError，由调用方转为“版本不兼容”。 */
export function parseReportPayload(payload: Record<string, unknown>): ReportPayloadView {
  return reportPayloadSchema.parse(payload);
}

/** 报告 payload 的声明版本（未识别时为 null），用于在解析前给出明确的版本错误。 */
export function reportPayloadVersion(payload: Record<string, unknown>): string | null {
  const report = payload.report;
  if (!report || typeof report !== "object") return null;
  const value = (report as Record<string, unknown>).schema_version;
  return typeof value === "string" ? value : null;
}

export function isSupportedReportPayloadVersion(version: string | null): boolean {
  return version === REPORT_PAYLOAD_V2 || version === REPORT_PAYLOAD_V3;
}

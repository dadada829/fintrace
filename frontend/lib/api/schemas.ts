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
export const CONTRACT_BINDINGS = [
  { component: "RunListPage", schema: runListPageSchema },
  { component: "RunSummary", schema: runSummarySchema },
] as const;

import { z } from "zod";

import { apiGet, apiPost, type RequestOptions } from "./client";
import { createdRunSchema } from "./schemas";

const sha = z.string().regex(/^[0-9a-f]{64}$/);
const budgetSchema = z.object({ tokens: z.string(), tool_calls: z.string(), replans: z.string() });
const ruleResultSchema = z.object({
  code: z.string(), outcome: z.string(), reason: z.string().nullable(), explanation: z.string(),
  period: z.object({ kind: z.string(), start: z.string().nullable(), end: z.string() }),
}).passthrough();
const documentSchema = z.object({ doc_id: z.string().uuid(), file_sha256: sha, version: z.number() }).passthrough();
const coverageSchema = z.object({
  required: z.array(z.object({
    code: z.string(), title: z.string(), period_end: z.string(),
    deliverable: z.boolean(), reason: z.string().nullable(), result: ruleResultSchema.nullable(),
  })),
  other_results: z.array(ruleResultSchema), input_gaps: z.array(z.unknown()), deliverable: z.boolean(),
}).superRefine((value, context) => {
  const expected = ["R01", "R02", "R03", "R04", "R06", "R09"];
  if (value.required.length !== expected.length ||
      value.required.map((item) => item.code).join(",") !== expected.join(",")) {
    context.addIssue({ code: "custom", message: "six-check mode requires its frozen rule set", path: ["required"] });
  }
  for (const [index, item] of value.required.entries()) {
    const assessed = item.result?.outcome === "clear" || item.result?.outcome === "triggered";
    if (item.deliverable !== assessed) {
      context.addIssue({ code: "custom", message: "coverage must match the P5 result", path: ["required", index] });
    }
  }
  if (value.deliverable !== (value.required.length === expected.length &&
      value.required.every((item) => item.deliverable))) {
    context.addIssue({ code: "custom", message: "delivery requires every required rule", path: ["deliverable"] });
  }
});

export const preparationOptionsSchema = z.object({
  modes: z.array(z.object({ id: z.literal("financial-six-checks-v1"), name: z.string(), rules: z.array(z.string()) })),
  companies: z.array(z.object({ issuer: z.string(), name: z.string(), fiscal_years: z.array(z.number().int()) })),
});

export const preparationSchema = z.object({
  preparation_id: z.string().uuid(),
  status: z.enum(["pending", "running", "waiting_dependency", "waiting_review", "ready", "failed"]),
  revision: z.number().int().positive(), checkpoint: z.string(), mode: z.literal("financial-six-checks-v1"),
  fiscal_year: z.number().int(), as_of: z.string(), revision_sha256: sha,
  coverage: coverageSchema.nullable(),
  gaps: z.array(z.object({ code: z.string(), blocking: z.boolean(), next_action: z.string(), responsibility: z.string() }).passthrough()),
  candidates: z.array(z.object({ candidate_id: z.string(), sha256: sha, subject_name: z.string(),
    target_end: z.string(), documents: z.array(documentSchema) })),
  sources: z.array(z.object({ doc_ids: z.array(z.string().uuid()), binding_sha256: sha })),
  input_sha256: sha.nullable(), selected: z.string().nullable().optional(),
  authorization: z.object({ version: z.number().int(), budget_limits: budgetSchema, evidence_sha256: sha }).passthrough().nullable(),
  authorization_required: z.boolean(),
  supplemental_evidence: z.array(z.object({ revision: z.number().int(), sha256: sha })).optional(),
  active_evidence_revision_count: z.number().int().optional(),
  launch: z.object({ run_id: z.string().uuid().nullable(), run_status: z.string().nullable(),
    report_sha256: sha.nullable() }).optional(),
  acquisition: z.object({ acquisition_id: z.string().uuid().optional(), stage: z.string().optional(),
    version: z.number().int().optional(), candidates: z.array(z.object({ candidate_id: z.string(),
      source_record_sha256: sha, title: z.string(), disclosed_at: z.string(),
      revision_kind: z.string(), report_type: z.string() }).passthrough()).optional() }).passthrough().nullable().optional(),
  fact_job_id: z.string().uuid().nullable().optional(),
});

export type PreparationOptions = z.infer<typeof preparationOptionsSchema>;
export type Preparation = z.infer<typeof preparationSchema>;
export type PreparationBudget = z.infer<typeof budgetSchema>;

export function preparationOptions(options: RequestOptions) {
  return apiGet("/p7/preparation-options", preparationOptionsSchema, options);
}

export function createPreparation(input: { request_id: string; issuer: string; fiscal_year: number; mode: "financial-six-checks-v1" }, options: RequestOptions) {
  return apiPost("/p7/preparations", input, preparationSchema, options);
}

export function getPreparation(id: string, options: RequestOptions) {
  return apiGet(`/p7/preparations/${id}`, preparationSchema, options);
}

export function confirmPreparation(id: string, input: { revision: number; item_id: "document_selection" | "authorization" | "evidence_revision" | "acquisition_candidate"; evidence_sha256: string; candidate_id?: string; evidence_revision?: number }, options: RequestOptions) {
  return apiPost(`/p7/preparations/${id}/confirm`, input, preparationSchema, options);
}

export function startPreparation(id: string, input: { revision: number; budget_limits: PreparationBudget }, options: RequestOptions) {
  return apiPost(`/p7/preparations/${id}/start`, input, createdRunSchema, options);
}

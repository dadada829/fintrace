import { z } from "zod";

import { apiGet, apiPost, type RequestOptions } from "./client";
import { runStatusSchema } from "./schemas";

const issuerSchema = z.object({
  namespace: z.enum(["cn-sse", "cn-szse", "cn-bse"]),
  value: z.string(),
});
export const acquisitionSchema = z.object({
  acquisition_id: z.uuid(),
  request_id: z.uuid(),
  run_id: z.uuid(),
  issuer_name: z.string(),
  intent: z.object({
    issuer: issuerSchema,
    fiscal_year: z.number().int(),
    as_of: z.string(),
  }),
  stage: z.string(),
  reason: z.string().nullable(),
  version: z.number().int().positive(),
  run_status: runStatusSchema,
  cancel_requested: z.boolean(),
  created_at: z.string(),
  processing_policy: z.literal("parse_only"),
  access_granted: z.boolean(),
  consumption_allowed: z.boolean(),
  consumption_reason: z.string().nullable(),
  confirmation: z
    .object({ actor: z.string(), reason: z.string(), confirmed_at: z.string() })
    .nullable(),
  doc_id: z.uuid().nullable(),
  ingest_job_id: z.uuid().nullable(),
  binding_status: z.string().nullable(),
  verification: z.record(z.string(), z.unknown()).nullable(),
});
export const candidateSchema = z.object({
  candidate_id: z.string(),
  source_record_sha256: z.string(),
  title: z.string(),
  fiscal_year: z.number().int().nullable(),
  disclosed_at: z.string(),
  revision_kind: z.enum(["original", "revised"]),
  attachment_id: z.string(),
  source_id: z.literal("cninfo").optional(),
});
export const candidatesSchema = z.object({
  acquisition_id: z.uuid(),
  version: z.number().int(),
  discovery: z
    .object({
      coverage_complete: z.boolean(),
      candidates: z.array(candidateSchema),
    })
    .nullable(),
  eligible: z.array(candidateSchema),
  selection: z
    .object({
      status: z.enum([
        "selected",
        "not_found",
        "awaiting_confirmation",
        "coverage_incomplete",
      ]),
      reason: z.string(),
    })
    .nullable(),
});
export const acquisitionEventsSchema = z.object({
  events: z.array(
    z.object({
      event_id: z.number().int(),
      event_type: z.string(),
      data: z.record(z.string(), z.unknown()),
      created_at: z.string(),
    }),
  ),
  next_cursor: z.number().int(),
});
const acceptedSchema = z.object({
  request_id: z.uuid(),
  acquisition_id: z.uuid(),
  operation: z.enum(["confirm", "resume"]),
  accepted_version: z.number().int(),
  expected_version: z.number().int(),
  stage: z.string(),
  ingest_job_id: z.uuid().nullable(),
});
export type Acquisition = z.infer<typeof acquisitionSchema>;
export type Candidates = z.infer<typeof candidatesSchema>;
export type AcquisitionEvents = z.infer<typeof acquisitionEventsSchema>;
export interface AcquisitionInput {
  request_id: string;
  issuer: z.infer<typeof issuerSchema>;
  fiscal_year: number;
  as_of?: string;
}
export interface AcquisitionControl {
  request_id: string;
  expected_version: number;
  candidate_id?: string;
  source_record_sha256?: string;
  reason?: string;
  retry_ingest?: boolean;
}
export const listAcquisitions = (options: RequestOptions) =>
  apiGet(
    "/report-acquisitions?limit=50",
    z.object({
      acquisitions: z.array(acquisitionSchema),
      limit: z.number().int(),
    }),
    options,
  );
export const createAcquisition = (
  input: AcquisitionInput,
  options: RequestOptions,
) => apiPost("/report-acquisitions", input, acquisitionSchema, options);
export const getAcquisition = (id: string, options: RequestOptions) =>
  apiGet(`/report-acquisitions/${id}`, acquisitionSchema, options);
export const getCandidates = (id: string, options: RequestOptions) =>
  apiGet(`/report-acquisitions/${id}/candidates`, candidatesSchema, options);
export const getAcquisitionEvents = (
  id: string,
  after: number,
  options: RequestOptions,
) =>
  apiGet(
    `/report-acquisitions/${id}/events?after=${after}&limit=100`,
    acquisitionEventsSchema,
    options,
  );
export const controlAcquisition = (
  id: string,
  operation: "confirm" | "resume",
  body: AcquisitionControl,
  options: RequestOptions,
) =>
  apiPost(
    `/report-acquisitions/${id}/${operation}`,
    body,
    acceptedSchema,
    options,
  );
export const cancelAcquisition = (id: string, options: RequestOptions) =>
  apiPost(
    `/report-acquisitions/${id}/cancel`,
    undefined,
    acquisitionSchema,
    options,
  );

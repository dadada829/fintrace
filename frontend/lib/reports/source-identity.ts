/**
 * 报告、引用、定位元数据与原件必须属于同一阅读快照。
 *
 * 后端的发布身份是不可变的：`report_authorities.source_run_id` 唯一，且数据库
 * 守卫禁止改写 `artifact_id` / `published_sha256`（backend/app/db/report_guards.py）。
 * 因此同一 run 不会在读取过程中“发布出第二个版本”；这里仍逐项核对，防止
 * 旧页面、错误 run、错误 doc 或代理拼接把不同来源混在一起显示。
 */
import { ApiError } from "@/lib/api/errors";

export interface ReportIdentity {
  source_run_id: string;
  report_key: string;
  artifact_id: string;
  published_sha256: string;
  bytes_sha256: string;
}

export interface CitationIdentity {
  citation_id: string;
}

export interface DocumentIdentity {
  doc_id: string;
  file_sha256: string;
}

export interface SourceIdentity {
  run_id: string;
  report_key: string;
  report_artifact_id: string;
  report_published_sha256: string;
  report_bytes_sha256: string;
  doc_id: string;
  file_sha256: string;
  citation_no: number;
  citation_id: string;
}

export function sourceIdentityMismatch(input: {
  report: ReportIdentity;
  citation: CitationIdentity;
  document: DocumentIdentity;
  source: SourceIdentity;
  citationNo: number;
}): string | null {
  const { report, citation, document, source, citationNo } = input;
  if (source.run_id !== report.source_run_id) return "run_id";
  if (source.report_key !== report.report_key) return "report_key";
  if (source.report_artifact_id !== report.artifact_id) return "artifact_id";
  if (source.report_published_sha256 !== report.published_sha256) return "published_sha256";
  if (source.report_bytes_sha256 !== report.bytes_sha256) return "bytes_sha256";
  if (source.citation_no !== citationNo) return "citation_no";
  if (source.citation_id !== citation.citation_id) return "citation_id";
  if (source.doc_id !== document.doc_id) return "doc_id";
  if (source.file_sha256 !== document.file_sha256) return "file_sha256";
  return null;
}

export function assertSourceIdentity(input: {
  report: ReportIdentity;
  citation: CitationIdentity;
  document: DocumentIdentity;
  source: SourceIdentity;
  citationNo: number;
}): void {
  const mismatch = sourceIdentityMismatch(input);
  if (mismatch) {
    throw new ApiError({
      kind: "conflict",
      status: 409,
      message: `报告、引用与来源不是同一发布版本（${mismatch}），已停止混合显示；请重新加载。`,
      details: { mismatch },
    });
  }
}

export async function sha256Hex(data: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(digest)]
    .map((value) => value.toString(16).padStart(2, "0"))
    .join("");
}

export async function assertSourceBytes(
  data: ArrayBuffer,
  expected: string,
): Promise<void> {
  const actual = await sha256Hex(data);
  if (actual !== expected) {
    throw new ApiError({
      kind: "conflict",
      status: 409,
      message: "原件摘要与报告登记不一致，已停止显示；请重新加载。",
      details: { expected, actual },
    });
  }
}

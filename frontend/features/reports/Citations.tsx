"use client";

/**
 * 证据与引用：文档依据、引用位置与原文片段。
 *
 * 不展示文档 UUID、原件摘要、引用 UUID；文档用“申报文件 N”标识，
 * 并在名称缺失时明确说明。精确单元格/坐标定位属 F1b/F1c。
 */
import Link from "next/link";

import {
  citationAnchorId,
  claimAnchorId,
  documentLabel,
  formulaLabel,
  sourceHref,
  type ReportIndexes,
} from "@/lib/reports/business";
import type { ClaimMetric } from "@/lib/api/schemas";
import { DOCUMENT_SOURCE_KIND_LABELS, citationLocator } from "@/lib/reports/labels";
import type { ReportViewPayload } from "@/lib/reports/payload";

export function Citations({
  payload,
  indexes,
  claimMetrics,
  nameByDoc,
  runId,
}: {
  payload: ReportViewPayload;
  indexes: ReportIndexes;
  claimMetrics: Map<string, ClaimMetric>;
  nameByDoc: Map<string, string | null>;
  runId: string;
}) {
  const documents = payload.analysis_scope.documents;
  const claimLabel = (claimId: string): string => {
    const number = indexes.claimNumber.get(claimId);
    if (!number) return "数值";
    const metric = claimMetrics.get(claimId);
    if (metric?.metric_name) return `数值 ${number} · ${metric.metric_name}`;
    const claim = payload.claims.find((item) => item.claim_id === claimId);
    return claim?.source_kind === "calculation"
      ? `数值 ${number} · ${formulaLabel(claim.formula_id)}`
      : `数值 ${number}`;
  };

  return (
    <section
      className="report-section"
      id="report-citations"
      aria-labelledby="report-citations-title"
    >
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-citations-title">
          证据与引用
        </h2>
        <span className="report-section__count">共 {payload.citations.length} 条</span>
      </div>

      <div className="report-block">
        <h3 className="report-subtitle">分析依据（{documents.length} 份申报文件）</h3>
        <ul className="rule-inputs">
          {documents.map((document, index) => {
            const filename = nameByDoc.get(document.doc_id);
            return (
              <li key={document.doc_id}>
                申报文件 {index + 1}：{filename ?? "文件名未登记"} ·{" "}
                {DOCUMENT_SOURCE_KIND_LABELS[document.source_kind]} · 版本 {document.version} ·
                原件 {(document.original_bytes / 1024 / 1024).toFixed(1)} MB
              </li>
            );
          })}
        </ul>
      </div>

      {payload.citations.length === 0 ? (
        <p className="report-note">该报告没有登记引用。</p>
      ) : (
        payload.citations.map((citation) => {
          const number = indexes.citationNumber.get(citation.citation_id);
          if (!number) return null;
          return (
            <article className="citation" id={citationAnchorId(number)} key={citation.citation_id}>
              <div className="citation__head">
                <span className="citation__id">引用 {number}</span>
                <span className="badge badge--note">
                  {citation.source.kind === "html_text" ? "原文金额" : citation.source.kind === "table_cell"
                    ? citation.source.page !== null
                      ? "PDF 表格区域"
                      : "表格单元格"
                    : citation.source.page !== null
                      ? "PDF 原文片段"
                      : "原文片段"}
                </span>
              </div>
              <p className="report-note">{citation.supports}</p>
              <div className="citation__meta">
                <span>
                  {documentLabel(citation.source.doc_id, documents, nameByDoc)} ·{" "}
                  {citationLocator(citation.source)}
                </span>
                {["html_filing", "native_pdf", "scanned_pdf"].includes(
                  documents.find((document) => document.doc_id === citation.source.doc_id)
                    ?.source_kind ?? "",
                ) ? (
                  <Link
                    className="button button--small"
                    href={
                      sourceHref(runId, citation.source.doc_id, documents, number, {
                        kind: "citation",
                        number,
                      }) ?? "#"
                    }
                  >
                    查看原文
                  </Link>
                ) : (
                  <span className="report-note">该来源类型暂不支持原文阅读</span>
                )}
              </div>
              <blockquote className="quote">{citation.source.raw_text}</blockquote>
              <div className="citation__meta">
                <span>关联数值：</span>
                {citation.claim_ids.map((claimId) => {
                  const claimNumber = indexes.claimNumber.get(claimId);
                  return claimNumber ? (
                    <a key={claimId} href={`#${claimAnchorId(claimNumber)}`}>
                      {claimLabel(claimId)}
                    </a>
                  ) : null;
                })}
              </div>
            </article>
          );
        })
      )}
      <p className="report-note">
        HTML 表格/段落与 PDF 页面/区域可通过“查看原文”进入来源页；缺少可验证区域时只展示真实页码，
        不按相似文本或猜测坐标补充定位。
      </p>
    </section>
  );
}

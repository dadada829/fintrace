"use client";

/**
 * 证据与引用：报告内 Citation 的引用身份、所属来源、定位信息与原文片段。
 *
 * F1a 只展示报告自带的来源身份与基础定位；精确单元格映射与 PDF 坐标高亮
 * 分别属于 F1b/F1c，本页不承诺也不伪造。
 */
import { citationAnchor, citationLocator } from "@/lib/reports/labels";
import type { ReportViewPayload } from "@/lib/reports/payload";

const SOURCE_KIND_LABELS = {
  table_cell: "表格单元格",
  narrative: "原文片段",
} as const;

export function Citations({ payload }: { payload: ReportViewPayload }) {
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

      {payload.citations.length === 0 ? (
        <p className="report-note">该报告没有登记引用。</p>
      ) : (
        payload.citations.map((citation) => (
          <article
            className="citation"
            id={citationAnchor(citation.citation_id)}
            key={citation.citation_id}
          >
            <div className="citation__head">
              <span className="citation__id mono">引用 {citation.citation_id}</span>
              <span className="badge badge--note">
                {SOURCE_KIND_LABELS[citation.source.kind]}
              </span>
            </div>
            <p className="report-note">{citation.supports}</p>
            <div className="citation__meta">
              <span>{citationLocator(citation.source)}</span>
              <span className="mono">文档 {citation.source.doc_id}</span>
              <span className="mono">原件摘要 {citation.source.file_sha256}</span>
            </div>
            <blockquote className="quote">{citation.source.raw_text}</blockquote>
            <div className="citation__meta">
              <span>关联数值 {citation.claim_ids.length}：</span>
              {citation.claim_ids.map((claimId) => (
                <a key={claimId} href={`#claim-${claimId}`} className="mono">
                  {claimId.slice(0, 8)}
                </a>
              ))}
            </div>
          </article>
        ))
      )}
      <p className="report-note">
        本阶段展示来源身份与原文片段；表格单元格/PDF 坐标精确定位属 F1b/F1c，尚未实现。
      </p>
    </section>
  );
}

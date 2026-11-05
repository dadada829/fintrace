"use client";

/**
 * 数值与计算依据：报告内全部数值声明，按报告顺序编号展示。
 *
 * 金额保持后端十进制字符串；展开后由 `ClaimDetails` 读取输入事实与来源。
 */
import type { ClaimMetric } from "@/lib/api/schemas";
import type { ReportIndexes } from "@/lib/reports/business";
import type { ReportViewPayload } from "@/lib/reports/payload";

import { ClaimView } from "./ClaimView";

export function Claims({
  payload,
  indexes,
  runId,
  claimMetrics,
  nameByDoc,
}: {
  payload: ReportViewPayload;
  indexes: ReportIndexes;
  runId: string;
  claimMetrics: Map<string, ClaimMetric>;
  nameByDoc: Map<string, string | null>;
}) {
  const citationIdsByClaim = new Map<string, string[]>();
  for (const citation of payload.citations) {
    for (const claimId of citation.claim_ids) {
      const existing = citationIdsByClaim.get(claimId) ?? [];
      citationIdsByClaim.set(claimId, [...existing, citation.citation_id]);
    }
  }
  const derived = payload.claims.filter((claim) => claim.source_kind === "calculation").length;

  return (
    <section className="report-section" id="report-claims" aria-labelledby="report-claims-title">
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-claims-title">
          数值与依据
        </h2>
        <span className="report-section__count">
          共 {payload.claims.length} 项 · 直接值 {payload.claims.length - derived} · 派生值{" "}
          {derived}
        </span>
      </div>

      {payload.claims.length === 0 ? (
        <p className="report-note">该报告没有数值声明。</p>
      ) : (
        <div className="claim-list">
          {payload.claims.map((claim, index) => (
            <ClaimView
              key={claim.claim_id}
              claim={claim}
              claimNumber={index + 1}
              runId={runId}
              citationIds={citationIdsByClaim.get(claim.claim_id) ?? []}
              citationNumbers={indexes.citationNumber}
              documents={payload.analysis_scope.documents}
              metricName={claimMetrics.get(claim.claim_id)?.metric_name ?? null}
              nameByDoc={nameByDoc}
            />
          ))}
        </div>
      )}
      <p className="report-note">
        直接值按原文单位展示；派生金额按基础货币单位（绝对额）展示，比率不带货币单位。页面不做换算或重新计算。
      </p>
    </section>
  );
}

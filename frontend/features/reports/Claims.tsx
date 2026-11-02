"use client";

/**
 * 数值与计算依赖：报告内全部 NumericClaim，按后端顺序展示。
 *
 * 金额/比例保持后端十进制字符串；展开后由 `ClaimDetails` 读取 /claims/{id}
 * 取得输入事实与直接来源。
 */
import type { ReportViewPayload } from "@/lib/reports/payload";

import { ClaimView } from "./ClaimView";

export function Claims({
  payload,
  runId,
}: {
  payload: ReportViewPayload;
  runId: string;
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
          数值与依赖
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
          {payload.claims.map((claim) => (
            <ClaimView
              key={claim.claim_id}
              claim={claim}
              runId={runId}
              citationIds={citationIdsByClaim.get(claim.claim_id) ?? []}
            />
          ))}
        </div>
      )}
      <p className="report-note">
        数值、单位、单位倍数与期间均来自已发布报告；本页只做显示分组，不做乘法换算或重新计算。
      </p>
    </section>
  );
}

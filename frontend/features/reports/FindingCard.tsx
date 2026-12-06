"use client";

import { useState } from "react";
/**
 * 单个已核实发现：断言、严重度、证据强度、关联命题、数值与证据引用。
 */
import {
  citationAnchorId,
  citationNumberLabel,
  claimAnchorId,
  claimNumberLabel,
  findingAnchorId,
  formulaLabel,
  type ReportIndexes,
} from "@/lib/reports/business";
import {
  EVIDENCE_STRENGTH_LABELS,
  HYPOTHESIS_STATUS_LABELS,
  SEVERITY_LABELS,
  SEVERITY_TONES,
  valueText,
} from "@/lib/reports/labels";
import type { ClaimPayload, DocumentRef, FindingView, HypothesisView } from "@/lib/reports/payload";
import { ClaimDetails } from "./ClaimDetails";

export function FindingCard({
  finding,
  number,
  hypothesis,
  indexes,
  r06,
}: {
  finding: FindingView;
  number: number;
  hypothesis?: HypothesisView;
  indexes: ReportIndexes;
  r06?: { runId: string; nameByDoc: Map<string, string | null>; documents: DocumentRef[]; claims: ClaimPayload[] };
}) {
  const [showInputs, setShowInputs] = useState(false);
  const check = r06?.claims.find((claim) => claim.formula_id === "p5-rule:R06:growth_divergence") ?? r06?.claims[0];
  return (
    <article
      className="report-card"
      id={findingAnchorId(number)}
      aria-labelledby={`finding-title-${number}`}
    >
      <div className="report-card__head">
        <h3 className="report-card__title" id={`finding-title-${number}`}>
          发现 {number}：{finding.assertion}
        </h3>
        <div className="report-badges">
          <span className={`badge badge--${SEVERITY_TONES[finding.severity]}`}>
            严重度：{SEVERITY_LABELS[finding.severity]}
          </span>
          <span className={`badge badge--${finding.verified ? "ok" : "warning"}`}>
            {finding.verified ? "已核实" : "未核实"}
          </span>
          <span className="badge badge--note">
            {EVIDENCE_STRENGTH_LABELS[finding.evidence_strength]}
          </span>
        </div>
      </div>

      {hypothesis ? (
        <p className="report-note">
          对应命题：{hypothesis.statement}（{HYPOTHESIS_STATUS_LABELS[hypothesis.status]}）
        </p>
      ) : null}
      {finding.verified && hypothesis?.kind === "observation" ? (
        <p className="report-note">已核实的是财务观察。成因的核实情况见待核实事项及其证据。</p>
      ) : null}
      {!finding.verified ? (
        <p className="report-note">
          该断言未核实，不作为已核实发现；重大断言须留作待核实命题。
        </p>
      ) : null}

      {r06?.claims.length ? (
        <details className="report-block" onToggle={(event) => setShowInputs(event.currentTarget.open)}>
          <summary>查看 R06 数值与计算原格</summary>
          {r06.claims.map((claim) => (
            <div key={claim.claim_id} className="report-block">
              <p><strong>{formulaLabel(claim.formula_id)}</strong> · {valueText(claim.value, claim.unit, claim.currency)}</p>
            </div>
          ))}
          {showInputs && check ? <ClaimDetails runId={r06.runId} claimId={check.claim_id}
            claimNumber={indexes.claimNumber.get(check.claim_id)!}
            documents={r06.documents} citationNumbers={indexes.citationNumber} nameByDoc={r06.nameByDoc} /> : null}
        </details>
      ) : null}

      <div className="report-block">
        <h4 className="report-subtitle">相关数值（{finding.claim_ids.length}）</h4>
        {finding.claim_ids.length === 0 ? (
          <p className="report-note">未登记数值。</p>
        ) : (
          <ul className="chips">
            {finding.claim_ids.map((claimId) => (
              <li key={claimId}>
                <a className="chip" href={`#${claimAnchorId(indexes.claimNumber.get(claimId) ?? 0)}`}>
                  {claimNumberLabel(indexes, claimId)}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="report-block">
        <h4 className="report-subtitle">证据引用（{finding.citation_ids.length}）</h4>
        {finding.citation_ids.length === 0 ? (
          <p className="report-note">未登记引用。</p>
        ) : (
          <ul className="chips">
            {finding.citation_ids.map((citationId) => (
              <li key={citationId}>
                <a
                  className="chip"
                  href={`#${citationAnchorId(indexes.citationNumber.get(citationId) ?? 0)}`}
                >
                  {citationNumberLabel(indexes, citationId)}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
    </article>
  );
}

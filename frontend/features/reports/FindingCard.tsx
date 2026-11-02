"use client";

/**
 * 单个已核实发现：断言、严重度、证据强度、关联命题、数值与引用。
 *
 * 字段严格对应后端 `Finding`（assertion/severity/verified/claim_ids/citation_ids），
 * 不使用不存在的 title/evidence_ids 等字段。
 */
import {
  EVIDENCE_STRENGTH_LABELS,
  HYPOTHESIS_STATUS_LABELS,
  SEVERITY_LABELS,
  SEVERITY_TONES,
  citationAnchor,
  citationLocator,
  claimAnchor,
} from "@/lib/reports/labels";
import type {
  CitationViewPayload,
  ClaimPayload,
  FindingView,
  HypothesisView,
} from "@/lib/reports/payload";

export function FindingCard({
  finding,
  hypothesis,
  claimById,
  citationById,
  claimLabel,
}: {
  finding: FindingView;
  hypothesis?: HypothesisView;
  claimById: Map<string, ClaimPayload>;
  citationById: Map<string, CitationViewPayload>;
  claimLabel: (claim: ClaimPayload | undefined, claimId: string) => string;
}) {
  return (
    <article
      className="report-card"
      id={`finding-${finding.finding_id}`}
      aria-labelledby={`finding-title-${finding.finding_id}`}
    >
      <div className="report-card__head">
        <h3 className="report-card__title" id={`finding-title-${finding.finding_id}`}>
          {finding.assertion}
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
          命题：{hypothesis.statement}（{HYPOTHESIS_STATUS_LABELS[hypothesis.status]}）
        </p>
      ) : null}
      {!finding.verified ? (
        <p className="report-note">
          该断言未核实，不作为已核实发现；重大断言须留作待核实命题。
        </p>
      ) : null}

      <div className="report-block">
        <h4 className="report-subtitle">相关数值（{finding.claim_ids.length}）</h4>
        {finding.claim_ids.length === 0 ? (
          <p className="report-note">未登记数值。</p>
        ) : (
          <ul className="chips">
            {finding.claim_ids.map((claimId) => (
              <li key={claimId}>
                <a className="chip" href={`#${claimAnchor(claimId)}`}>
                  {claimLabel(claimById.get(claimId), claimId)}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="report-block">
        <h4 className="report-subtitle">引用（{finding.citation_ids.length}）</h4>
        {finding.citation_ids.length === 0 ? (
          <p className="report-note">未登记引用。</p>
        ) : (
          <ul className="chips">
            {finding.citation_ids.map((citationId) => {
              const citation = citationById.get(citationId);
              return (
                <li key={citationId}>
                  <a className="chip" href={`#${citationAnchor(citationId)}`}>
                    {citation
                      ? citationLocator(citation.source)
                      : `引用 ${citationId.slice(0, 8)}`}
                  </a>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </article>
  );
}

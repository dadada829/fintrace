"use client";

/**
 * 单个已核实发现：断言、严重度、证据强度、关联命题、数值与证据引用。
 */
import {
  citationAnchorId,
  citationNumberLabel,
  claimAnchorId,
  claimNumberLabel,
  findingAnchorId,
  type ReportIndexes,
} from "@/lib/reports/business";
import {
  EVIDENCE_STRENGTH_LABELS,
  HYPOTHESIS_STATUS_LABELS,
  SEVERITY_LABELS,
  SEVERITY_TONES,
} from "@/lib/reports/labels";
import type { FindingView, HypothesisView } from "@/lib/reports/payload";

export function FindingCard({
  finding,
  number,
  hypothesis,
  indexes,
}: {
  finding: FindingView;
  number: number;
  hypothesis?: HypothesisView;
  indexes: ReportIndexes;
}) {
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

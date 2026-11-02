"use client";

/**
 * 结论与发现：已核实发现、待核实/被排除命题（含支持证据与反证）、风险排序。
 *
 * 后端在规则全部未触发或未评估时可能没有任何 finding/hypothesis；
 * 此时必须如实说明“未形成已核实发现”，不能把空列表当成“无风险”。
 */
import {
  EVIDENCE_SOURCE_KIND_LABELS,
  HYPOTHESIS_STATUS_LABELS,
  HYPOTHESIS_STATUS_TONES,
  SEVERITY_LABELS,
  SEVERITY_TONES,
  citationLocator,
  citationAnchor,
  valueText,
} from "@/lib/reports/labels";
import type {
  CitationViewPayload,
  ClaimPayload,
  HypothesisView,
  ReportViewPayload,
} from "@/lib/reports/payload";

import { FindingCard } from "./FindingCard";

function claimLabel(claim: ClaimPayload | undefined, id: string): string {
  return claim ? valueText(claim.value, claim.unit, claim.currency) : id.slice(0, 8);
}

function HypothesisCard({
  hypothesis,
  citationById,
}: {
  hypothesis: HypothesisView;
  citationById: Map<string, CitationViewPayload>;
}) {
  const groups = [
    { key: "supports", title: "支持证据", className: "evidence-item--supports" },
    { key: "refutes", title: "反证", className: "evidence-item--refutes" },
  ] as const;

  return (
    <article className="hypothesis" aria-labelledby={`hypothesis-${hypothesis.hypothesis_id}`}>
      <div className="hypothesis__head">
        <h4 id={`hypothesis-${hypothesis.hypothesis_id}`}>
          {hypothesis.statement}
        </h4>
        <span
          className={`badge badge--${HYPOTHESIS_STATUS_TONES[hypothesis.status]}`}
        >
          {HYPOTHESIS_STATUS_LABELS[hypothesis.status]}
        </span>
      </div>
      <p className="report-note">
        类型：{hypothesis.kind === "cause" ? "成因" : "观察"}；判断：{hypothesis.reason}
      </p>
      {groups.map((group) => {
        const links = hypothesis.evidence.filter((item) => item.polarity === group.key);
        if (links.length === 0) return null;
        return (
          <div className="evidence-group" key={group.key}>
            <h5 className="evidence-group__title">
              {group.title}（{links.length}）
            </h5>
            <ul className="evidence-list">
              {links.map((link) => (
                <li
                  key={link.evidence_id}
                  className={`evidence-item ${group.className}`}
                >
                  <div>{link.judgment}</div>
                  <div className="claim-input__meta">
                    来源类型：{EVIDENCE_SOURCE_KIND_LABELS[link.source_kind]}；判断者：
                    {link.judge_id}
                  </div>
                  <ul className="chips">
                    {link.citation_ids.map((citationId) => {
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
                </li>
              ))}
            </ul>
          </div>
        );
      })}
      {hypothesis.status === "open" && hypothesis.evidence.length === 0 ? (
        <p className="report-note">尚无登记证据；待核实命题不作为已核实发现。</p>
      ) : null}
    </article>
  );
}

export function FindingsList({ payload }: { payload: ReportViewPayload }) {
  const claimById = new Map(payload.claims.map((claim) => [claim.claim_id, claim]));
  const citationById = new Map(
    payload.citations.map((citation) => [citation.citation_id, citation]),
  );
  const hypothesisById = new Map(
    payload.hypotheses.map((hypothesis) => [hypothesis.hypothesis_id, hypothesis]),
  );
  const findingById = new Map(payload.findings.map((finding) => [finding.finding_id, finding]));

  return (
    <section
      className="report-section"
      id="report-findings"
      aria-labelledby="report-findings-title"
    >
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-findings-title">
          结论与发现
        </h2>
        <span className="report-section__count">
          已核实发现 {payload.findings.length} · 待核实及被排除命题 {payload.hypotheses.length}
        </span>
      </div>

      {payload.findings.length === 0 ? (
        <p className="report-note" role="status">
          本报告未形成已核实发现；未评估规则不属于已排除风险。
        </p>
      ) : (
        payload.findings.map((finding) => (
          <FindingCard
            key={finding.finding_id}
            finding={finding}
            hypothesis={hypothesisById.get(finding.hypothesis_id)}
            claimById={claimById}
            citationById={citationById}
            claimLabel={claimLabel}
          />
        ))
      )}

      <h3 className="report-subtitle">待核实及被排除假设（{payload.hypotheses.length}）</h3>
      {payload.hypotheses.length === 0 ? (
        <p className="report-note">本报告没有待核实或已排除的命题。</p>
      ) : (
        payload.hypotheses.map((hypothesis) => (
          <HypothesisCard
            key={hypothesis.hypothesis_id}
            hypothesis={hypothesis}
            citationById={citationById}
          />
        ))
      )}

      {payload.ranking.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">风险排序（{payload.ranking.length}）</h3>
          <div className="table-scroll" role="region" aria-label="风险排序" tabIndex={0}>
            <table className="table">
              <caption className="visually-hidden">按后端风险政策排序的发现</caption>
              <thead>
                <tr>
                  <th scope="col">发现</th>
                  <th scope="col">严重度</th>
                  <th scope="col" className="num">
                    影响级别
                  </th>
                  <th scope="col">依据</th>
                </tr>
              </thead>
              <tbody>
                {payload.ranking.map((rank) => {
                  const finding = findingById.get(rank.finding_id);
                  return (
                    <tr key={rank.finding_id}>
                      <td className="wrap">
                        {finding ? (
                          <a href={`#finding-${rank.finding_id}`}>{finding.assertion}</a>
                        ) : (
                          rank.finding_id
                        )}
                      </td>
                      <td>
                        <span className={`badge badge--${SEVERITY_TONES[rank.severity]}`}>
                          {SEVERITY_LABELS[rank.severity]}
                        </span>
                      </td>
                      <td className="num">{rank.impact_level}</td>
                      <td className="wrap">{rank.reason}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </section>
  );
}

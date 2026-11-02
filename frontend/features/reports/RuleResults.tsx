"use client";

/**
 * 规则结果：后端 `RuleResult[]` 的 code/period/outcome/reason/explanation/measures。
 *
 * 只展示服务端结论与指标，不在前端重算；未评估规则必须显示原因，
 * 不能因为“没有 finding”就被当成通过。
 */
import {
  GAP_REASON_LABELS,
  measureName,
  measureText,
  periodText,
} from "@/lib/reports/labels";
import type { ReportViewPayload, RuleOutcome } from "@/lib/reports/payload";

import { EvaluationBadge } from "./EvaluationBadge";

const OUTCOME_ORDER: RuleOutcome[] = ["triggered", "clear", "not_applicable", "unassessed"];

function countOutcomes(rules: ReportViewPayload["rules"]): Record<RuleOutcome, number> {
  const counts: Record<RuleOutcome, number> = {
    triggered: 0,
    clear: 0,
    not_applicable: 0,
    unassessed: 0,
  };
  for (const rule of rules) counts[rule.outcome] += 1;
  return counts;
}

export function RuleResults({ payload }: { payload: ReportViewPayload }) {
  const counts = countOutcomes(payload.rules);
  const claimByFactId = new Map<string, string>();
  for (const claim of payload.claims) {
    if (claim.source_kind !== "calculation" && claim.source_id) {
      claimByFactId.set(claim.source_id, claim.claim_id);
    }
  }

  return (
    <section className="report-section" id="report-rules" aria-labelledby="report-rules-title">
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-rules-title">
          规则结果
        </h2>
        <span className="report-section__count">
          {OUTCOME_ORDER.map(
            (outcome) => `${outcome === "clear" ? "未触发" : outcome === "triggered" ? "触发" : outcome === "not_applicable" ? "不适用" : "未评估"} ${counts[outcome]}`,
          ).join(" · ")}
        </span>
      </div>

      {payload.rules.length === 0 ? (
        <p className="report-note">该报告没有规则结果记录。</p>
      ) : (
        <div className="table-scroll" role="region" aria-label="规则结果" tabIndex={0}>
          <table className="table">
            <caption className="visually-hidden">
              规则编号、期间、结果、说明与财务指标
            </caption>
            <thead>
              <tr>
                <th scope="col">规则</th>
                <th scope="col">期间</th>
                <th scope="col">结果</th>
                <th scope="col" className="wrap">
                  说明
                </th>
                <th scope="col">指标</th>
              </tr>
            </thead>
            <tbody>
              {payload.rules.map((rule) => (
                <tr
                  key={`${rule.code}-${rule.period.kind}-${rule.period.start ?? ""}-${rule.period.end}`}
                  className={rule.outcome === "triggered" ? "rule-row--triggered" : undefined}
                >
                  <th scope="row" className="nowrap">
                    <code>{rule.code}</code>
                    <span className="muted"> v{rule.version}</span>
                  </th>
                  <td className="nowrap">{periodText(rule.period)}</td>
                  <td>
                    <EvaluationBadge outcome={rule.outcome} reason={rule.reason} />
                    {rule.outcome === "unassessed" && rule.reason ? (
                      <div className="claim-input__meta">
                        {GAP_REASON_LABELS[rule.reason as keyof typeof GAP_REASON_LABELS] ??
                          rule.reason}
                      </div>
                    ) : null}
                  </td>
                  <td className="wrap">
                    {rule.explanation}
                    {rule.inputs.length > 0 ? (
                      <details>
                        <summary>输入角色（{rule.inputs.length}）</summary>
                        <ul className="rule-inputs">
                          {rule.inputs.map((input) => {
                            const claimId = claimByFactId.get(input.fact_id);
                            return (
                              <li key={`${input.role}-${input.fact_id}`}>
                                {input.role}：
                                {claimId ? (
                                  <a href={`#claim-${claimId}`} className="mono">
                                    {input.fact_id.slice(0, 8)}
                                  </a>
                                ) : (
                                  <span className="mono">{input.fact_id.slice(0, 8)}</span>
                                )}
                              </li>
                            );
                          })}
                        </ul>
                      </details>
                    ) : null}
                  </td>
                  <td>
                    {rule.measures.length === 0 ? (
                      <span className="muted">未提供</span>
                    ) : (
                      <ul className="measure-list">
                        {rule.measures.map((measure) => (
                          <li key={`${rule.code}-${measure.name}`}>
                            <span>{measureName(measure.name)}</span>
                            <span className="num">{measureText(measure.value, measure.unit)}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                    {rule.peer_comparison ? (
                      <details>
                        <summary>同业比较</summary>
                        <div className="claim-input__meta">
                          第一四分位 {rule.peer_comparison.q1 ?? "未提供"}；第三四分位{" "}
                          {rule.peer_comparison.q3 ?? "未提供"}
                          {rule.peer_comparison.reason
                            ? `；说明：${rule.peer_comparison.reason}`
                            : ""}
                        </div>
                        <ul className="rule-inputs">
                          {rule.peer_comparison.values.map((value) => (
                            <li key={value.entity_id}>
                              <span className="mono">{value.entity_id.slice(0, 8)}</span>：
                              {value.economic_group} = {value.value}
                            </li>
                          ))}
                          {rule.peer_comparison.exclusions.map((exclusion) => (
                            <li key={exclusion.entity_id}>
                              排除 <span className="mono">{exclusion.entity_id.slice(0, 8)}</span>：
                              {exclusion.reason}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="report-note">
        规则结果由服务端按冻结输入与政策计算；本页只展示结果与指标，不重新计算规则。
      </p>
    </section>
  );
}

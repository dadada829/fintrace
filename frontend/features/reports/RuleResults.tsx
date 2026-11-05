"use client";

/**
 * 规则结果：按规则种类分组，再列出每个期间的检查项。
 *
 * 这样“12 类规则、32 个期间检查项”不会被读成“32 种规则”。
 * 不展示规则版本、输入事实 ID、同业主体 ID 或内部代码；
 * 未评估规则显示业务原因，不能因为“没有发现”被当成通过。
 */
import {
  businessText,
  claimNumberLabel,
  reasonLabel,
  roleName,
  type ReportIndexes,
} from "@/lib/reports/business";
import { measureName, measureText, periodText } from "@/lib/reports/labels";
import type { ReportViewPayload } from "@/lib/reports/payload";
import { summarizeReport, kindOutcomeText } from "@/lib/reports/summary";
import { groupDecimal } from "@/lib/ui/format";

import { EvaluationBadge } from "./EvaluationBadge";

export function RuleResults({
  payload,
  indexes,
}: {
  payload: ReportViewPayload;
  indexes: ReportIndexes;
}) {
  const summary = summarizeReport(payload);
  const claimByFactId = new Map<string, string>();
  for (const claim of payload.claims) {
    if (claim.source_kind !== "calculation" && claim.source_id) {
      claimByFactId.set(claim.source_id, claim.claim_id);
    }
  }
  const measureNames = new Set(payload.rules.flatMap((rule) => rule.measures.map((m) => m.name)));
  const hasEquationMeasures = measureNames.has("residual") || measureNames.has("tolerance");

  return (
    <section className="report-section" id="report-rules" aria-labelledby="report-rules-title">
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-rules-title">
          规则结果
        </h2>
        <span className="report-section__count">
          规则 {summary.totalKinds} 类 · 期间检查项 {summary.totalItems} 个（触发{" "}
          {summary.triggeredItems} · 未触发 {summary.clearItems} · 未评估{" "}
          {summary.unassessedItems} · 不适用 {summary.notApplicableItems}）
        </span>
      </div>

      {payload.rules.length === 0 ? (
        <p className="report-note">该报告没有规则结果记录。</p>
      ) : (
        <details className="report-rule-details" open={summary.triggeredItems > 0}>
          <summary>按期间查看规则明细（{summary.totalItems} 项）</summary>
          <div className="table-scroll" role="region" aria-label="规则结果" tabIndex={0}>
            <table className="table">
              <caption className="visually-hidden">
                按规则种类分组的期间检查项、结果、说明与财务指标
              </caption>
              <thead>
                <tr>
                  <th scope="col">期间</th>
                  <th scope="col">结果</th>
                  <th scope="col" className="wrap">
                    说明
                  </th>
                  <th scope="col">指标（派生值）</th>
                </tr>
              </thead>
              {summary.kinds.map((kind) => {
                const rules = payload.rules.filter((rule) => rule.code === kind.code);
                return (
                  <tbody key={kind.code}>
                    <tr className="rule-group">
                      <th scope="colgroup" colSpan={4}>
                        <span className="rule-code">{kind.code}</span>
                        {kind.name}
                        <span className="rule-group__count">
                          {kind.items} 个期间检查项 · {kindOutcomeText(kind)}
                          {kind.reasons.length > 0 ? ` · ${kind.reasons.join("、")}` : ""}
                        </span>
                      </th>
                    </tr>
                    {rules.map((rule) => (
                      <tr
                        key={`${rule.code}-${rule.period.kind}-${rule.period.start ?? ""}-${rule.period.end}`}
                        className={rule.outcome === "triggered" ? "rule-row--triggered" : undefined}
                      >
                        <th scope="row" className="nowrap">
                          {periodText(rule.period)}
                        </th>
                        <td>
                          <EvaluationBadge outcome={rule.outcome} />
                          {rule.outcome === "unassessed" &&
                          rule.reason &&
                          kind.reasons.length > 1 ? (
                            <div className="claim-input__meta">{reasonLabel(rule.reason)}</div>
                          ) : null}
                        </td>
                        <td className="wrap">
                          {rule.code === "R13" ? (
                            businessText(rule.explanation)
                          ) : rule.outcome === "clear" || rule.outcome === "unassessed" ? (
                            <span className="muted">—</span>
                          ) : (
                            businessText(rule.explanation)
                          )}
                          {rule.inputs.length > 0 ? (
                            <details>
                              <summary>涉及的输入（{rule.inputs.length}）</summary>
                              <ul className="rule-inputs">
                                {rule.inputs.map((input) => {
                                  const claimId = claimByFactId.get(input.fact_id);
                                  return (
                                    <li key={`${input.role}-${input.fact_id}`}>
                                      {roleName(input.role)}
                                      {claimId ? (
                                        <>
                                          {"："}
                                          <a href={`#claim-${indexes.claimNumber.get(claimId)}`}>
                                            {claimNumberLabel(indexes, claimId)}
                                          </a>
                                        </>
                                      ) : null}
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
                                  <span className="num">
                                    {measure.unit === "currency"
                                      ? `${groupDecimal(measure.value)} ${payload.analysis_scope.currency}`
                                      : measureText(measure.value, measure.unit)}
                                  </span>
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
                                    {value.economic_group}：{value.value}
                                  </li>
                                ))}
                                {rule.peer_comparison.exclusions.map((exclusion) => (
                                  <li key={exclusion.entity_id}>
                                    排除同业样本：{exclusion.reason}
                                  </li>
                                ))}
                              </ul>
                            </details>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                );
              })}
            </table>
          </div>
        </details>
      )}
      <p className="report-note">
        规则结果按已登记输入与已确定的分析标准计算；本页只展示结果与派生指标，不重新计算。
        直接输入按原文单位列示，派生金额按基础货币单位（{payload.analysis_scope.currency}
        ，绝对额）列示，比率不带货币单位；页面不做换算。
      </p>
      {hasEquationMeasures ? (
        <p className="report-note">
          “残差”是勾稽的实际差异，“容差”是允许差异上限；两者都是绝对金额，不表示风险等级。
        </p>
      ) : null}
    </section>
  );
}

"use client";

/**
 * 主要结论：把读者最需要判断的三件事分开呈现：
 *
 * 1. 已完成的检查——按规则种类列出来自真实规则记录的业务检查；
 * 2. 检查结果——已评估的期间检查项、触发情况和已核实发现；
 * 3. 尚无法判断的事项——未评估的规则种类、期间检查项和已知原因。
 *
 * 规则种类与按期间展开的检查项分开计数，不把“32 个检查项”写成“32 种规则”。
 * 没有 finding/hypothesis 时如实说明“未形成已核实发现”，不把空列表当成“无风险”。
 */
import {
  citationAnchorId,
  citationNumberLabel,
  findingAnchorId,
  hypothesisAnchorId,
  type ReportIndexes,
} from "@/lib/reports/business";
import {
  EVIDENCE_SOURCE_KIND_LABELS,
  HYPOTHESIS_STATUS_LABELS,
  HYPOTHESIS_STATUS_TONES,
  SEVERITY_LABELS,
  SEVERITY_TONES,
} from "@/lib/reports/labels";
import type { HypothesisView, ReportViewPayload } from "@/lib/reports/payload";
import { kindOutcomeText, summarizeReport } from "@/lib/reports/summary";

import { FindingCard } from "./FindingCard";

function HypothesisCard({
  hypothesis,
  number,
  indexes,
}: {
  hypothesis: HypothesisView;
  number: number;
  indexes: ReportIndexes;
}) {
  const groups = [
    { key: "supports", title: "支持证据", className: "evidence-item--supports" },
    { key: "refutes", title: "反证", className: "evidence-item--refutes" },
  ] as const;

  return (
    <article className="hypothesis" id={hypothesisAnchorId(number)}>
      <div className="hypothesis__head">
        <h4>
          待核实事项 {number}：{hypothesis.statement}
        </h4>
        <span className={`badge badge--${HYPOTHESIS_STATUS_TONES[hypothesis.status]}`}>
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
                <li key={link.evidence_id} className={`evidence-item ${group.className}`}>
                  <div>{link.judgment}</div>
                  <div className="claim-input__meta">
                    来源类型：{EVIDENCE_SOURCE_KIND_LABELS[link.source_kind]}
                  </div>
                  <ul className="chips">
                    {link.citation_ids.map((citationId) => (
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
                </li>
              ))}
            </ul>
          </div>
        );
      })}
      {hypothesis.status === "open" && hypothesis.evidence.length === 0 ? (
        <p className="report-note">尚无登记证据；待核实事项不作为已核实发现。</p>
      ) : null}
    </article>
  );
}

function resultSentence(payload: ReportViewPayload, summary: ReturnType<typeof summarizeReport>) {
  if (summary.evaluatedItems === 0) return "本次没有已完成评估的期间检查项。";
  const parts: string[] = [];
  if (summary.triggeredItems > 0) parts.push(`触发 ${summary.triggeredItems} 项`);
  if (summary.clearItems > 0) parts.push(`未触发 ${summary.clearItems} 项`);
  if (summary.notApplicableItems > 0) parts.push(`不适用 ${summary.notApplicableItems} 项`);
  const outcomes =
    summary.triggeredItems === 0 && summary.notApplicableItems === 0
      ? "均未触发"
      : parts.join("、");
  const findings =
    payload.findings.length === 0
      ? "未形成已核实发现"
      : `已形成 ${payload.findings.length} 条已核实发现`;
  const hypotheses =
    payload.hypotheses.length === 0
      ? "没有待核实或已排除事项"
      : `另有 ${payload.hypotheses.length} 条待核实或已排除事项`;
  return `${summary.evaluatedItems} 个期间检查项已评估，${outcomes}；${findings}，${hypotheses}。`;
}

export function FindingsList({
  payload,
  indexes,
  runId,
  nameByDoc,
}: {
  payload: ReportViewPayload;
  indexes: ReportIndexes;
  runId?: string;
  nameByDoc?: Map<string, string | null>;
}) {
  const summary = summarizeReport(payload);
  const findingById = new Map(payload.findings.map((finding) => [finding.finding_id, finding]));
  const hypothesisById = new Map(
    payload.hypotheses.map((hypothesis) => [hypothesis.hypothesis_id, hypothesis]),
  );

  return (
    <section
      className="report-section"
      id="report-findings"
      aria-labelledby="report-findings-title"
    >
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-findings-title">
          主要结论
        </h2>
        <span className="report-section__count">
          规则 {summary.totalKinds} 类 · 期间检查项 {summary.totalItems} 个
        </span>
      </div>

      <div className="report-conclusions">
        <article className="conclusion-block">
          <h3 className="conclusion-block__title">已完成的检查</h3>
          {summary.evaluatedKinds.length === 0 ? (
            <p>本次没有已完成评估的检查。</p>
          ) : (
            <>
              <p className="conclusion-block__summary">
                {summary.completedKinds.length} 类业务检查已完成全部期间评估
                {summary.partialKinds.length > 0
                  ? `；${summary.partialKinds.length} 类仍有未评估项`
                  : ""}
                。
              </p>
              <ul className="check-list">
                {summary.evaluatedKinds.map((kind) => (
                  <li key={kind.code}>
                    <span className="check-list__name">
                      <span className="rule-code">{kind.code}</span>
                      {kind.name}
                    </span>
                    <span className="check-list__result">
                      {kind.items} 个期间检查项 · {kindOutcomeText(kind)}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </article>

        <article className="conclusion-block">
          <h3 className="conclusion-block__title">检查结果</h3>
          <p className="conclusion-block__lead">{resultSentence(payload, summary)}</p>
          <p className="report-note">
            报告结构已生成 {summary.totalSections} 节（{summary.unassessedSections} 节未评估）；
            章节已生成不等于业务检查已完成。
          </p>
        </article>

        <article className="conclusion-block">
          <h3 className="conclusion-block__title">尚无法判断的事项</h3>
          {summary.unassessedItems === 0 ? (
            <p>本次没有未评估的期间检查项。</p>
          ) : (
            <>
              <p className="conclusion-block__lead">
                {summary.unassessedKinds.length} 类业务检查、{summary.unassessedItems}{" "}
                个期间检查项尚未评估。
              </p>
              <ul className="gap-list">
                {summary.unassessedByReason.map((group) => (
                  <li key={group.reason}>
                    <span className="gap-list__reason">{group.label}</span>
                    <span className="gap-list__count">{group.items} 个期间检查项</span>
                    <p className="gap-list__kinds">
                      {group.kinds.map((kind) => kind.name).join("、")}
                    </p>
                  </li>
                ))}
              </ul>
              <p className="report-note">
                已评估项未触发只表示在现有检查规则和证据范围内未发现问题；未评估不等于没有风险，相关部分不能据此排除。
                详细原因见“未评估事项”。
              </p>
            </>
          )}
        </article>
      </div>

      {payload.findings.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">已核实发现（{payload.findings.length}）</h3>
          {payload.findings.map((finding) => {
            const number = indexes.findingNumber.get(finding.finding_id) ?? 0;
            return (
              <FindingCard
                key={finding.finding_id}
                finding={finding}
                number={number}
                hypothesis={hypothesisById.get(finding.hypothesis_id)}
                indexes={indexes}
                r06={runId && nameByDoc ? {
                  runId,
                  nameByDoc,
                  documents: payload.analysis_scope.documents,
                  claims: payload.claims.filter((claim) => finding.claim_ids.includes(claim.claim_id) &&
                    claim.formula_id?.startsWith("p5-rule:R06:")),
                } : undefined}
              />
            );
          })}
        </div>
      ) : null}

      {payload.hypotheses.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">待核实与被排除事项（{payload.hypotheses.length}）</h3>
          {payload.hypotheses.map((hypothesis) => (
            <HypothesisCard
              key={hypothesis.hypothesis_id}
              hypothesis={hypothesis}
              number={indexes.hypothesisNumber.get(hypothesis.hypothesis_id) ?? 0}
              indexes={indexes}
            />
          ))}
        </div>
      ) : null}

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
                  const number = indexes.findingNumber.get(rank.finding_id);
                  return (
                    <tr key={rank.finding_id}>
                      <td className="wrap">
                        {finding && number ? (
                          <a href={`#${findingAnchorId(number)}`}>
                            发现 {number}：{finding.assertion}
                          </a>
                        ) : (
                          "未登记发现"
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

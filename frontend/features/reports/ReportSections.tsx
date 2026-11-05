"use client";

/**
 * 未评估事项与限制：只保留未被主要结论和规则结果覆盖的细节。
 *
 * 概览与主要结论已经给出“为什么不能判断”的一句话说明，这里不再重复风险
 * 免责段落；只列未评估章节、输入缺口、完整缺口记录及政策/应收方法。
 * 全部使用业务语言，不展示事实 ID、依赖键或原件摘要。
 */
import {
  claimAnchorId,
  gapTokenLabel,
  sectionLabel,
  type ReportIndexes,
} from "@/lib/reports/business";
import {
  GAP_REASON_LABELS,
  receivablePrecisionText,
} from "@/lib/reports/labels";
import type { ReportViewPayload } from "@/lib/reports/payload";
import { summarizeReport } from "@/lib/reports/summary";

export function ReportSections({
  payload,
  indexes,
}: {
  payload: ReportViewPayload;
  indexes: ReportIndexes;
}) {
  const summary = summarizeReport(payload);
  const unassessed = payload.sections.filter((section) => section.status === "unassessed");
  const generated = payload.sections.filter((section) => section.status === "completed");

  const groups = new Map<string, string[]>();
  for (const section of unassessed) {
    const label = section.gap
      ? section.gap.reason === "missing_input"
        ? "输入、判断标准或核验证据不足"
        : GAP_REASON_LABELS[section.gap.reason]
      : "原因未登记";
    groups.set(label, [...(groups.get(label) ?? []), sectionLabel(section.name)]);
  }

  return (
    <section className="report-section" id="report-limits" aria-labelledby="report-limits-title">
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-limits-title">
          未评估事项与限制
        </h2>
        <span className="report-section__count">
          未评估 {summary.unassessedSections} 节 · 已生成 {summary.completedSections} 节
        </span>
      </div>

      {unassessed.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">未评估章节</h3>
          <ul className="gap-list">
            {[...groups.entries()].map(([reason, sections]) => (
              <li key={reason}>
                <span className="gap-list__reason">{reason}</span>
                <p className="gap-list__kinds">{sections.join("、")}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="report-note">本次没有未评估章节。</p>
      )}

      {generated.length > 0 ? (
        <details className="report-generated">
          <summary>已生成的其他 {generated.length} 节</summary>
          <ul className="report-list">
            {generated.map((section) => (
              <li key={section.name}>{sectionLabel(section.name)}</li>
            ))}
          </ul>
        </details>
      ) : null}

      {payload.input_gaps.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">输入缺口（{payload.input_gaps.length}）</h3>
          <ul className="rule-inputs">
            {payload.input_gaps.map((gap, index) => (
              <li key={`${gap.reason}-${index}`}>
                {GAP_REASON_LABELS[gap.reason]}：{gap.detail}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {payload.gaps.length > 0 ? (
        <details className="report-generated">
          <summary>完整缺口记录（{payload.gaps.length}）</summary>
          <ul className="rule-inputs">
            {payload.gaps.map((gap) => (
              <li key={gap}>{gapTokenLabel(gap)}</li>
            ))}
          </ul>
        </details>
      ) : null}

      {payload.external_failures.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">外部任务失败（{payload.external_failures.length}）</h3>
          <p className="report-note">
            外部任务失败，诊断记录已保留在后台；本页不把失败当作业务结论。
          </p>
        </div>
      ) : null}

      {payload.policy_changes && payload.policy_changes.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">会计政策变更（{payload.policy_changes.length}）</h3>
          {payload.policy_changes.map((change) => (
            <article className="hypothesis" key={change.dependency_key}>
              <div className="hypothesis__head">
                <span>
                  {change.context.timing === "announced_future"
                    ? "已宣布未来变更"
                    : "当期生效变更"}
                </span>
                <span className="badge badge--note">
                  {change.material === null
                    ? "重要性未判定"
                    : change.material
                      ? "重大"
                      : "非重大"}
                </span>
              </div>
              <p className="report-note">
                报告期末 {change.reporting_period.end}；生效期间{" "}
                {change.context.effective_period.start ?? "—"} 至{" "}
                {change.context.effective_period.end}；
                {change.context.impact_measurement === "forecast"
                  ? "预测影响，尚未实现"
                  : "已实现影响"}
              </p>
              <div className="citation__meta">
                <span>相关数值：</span>
                {change.claim_ids.length === 0 ? (
                  <span>未登记</span>
                ) : (
                  change.claim_ids.map((claimId) => {
                    const number = indexes.claimNumber.get(claimId);
                    return number ? (
                      <a key={claimId} href={`#${claimAnchorId(number)}`}>
                        数值 {number}
                      </a>
                    ) : null;
                  })
                )}
              </div>
            </article>
          ))}
        </div>
      ) : null}

      {payload.receivable_method ? (
        <div className="report-block">
          <h3 className="report-subtitle">客户应收方法</h3>
          <p className="report-note">
            信息截止 {payload.receivable_method.information_cutoff}；已登记报表{" "}
            {payload.receivable_method.statement_hashes.length} 份、样本选择记录{" "}
            {payload.receivable_method.selection_hashes.length} 份。
          </p>
          <ul className="rule-inputs">
            {receivablePrecisionText(payload.receivable_method).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          {payload.receivable_method.review_notes.length > 0 ? (
            <ul className="evidence-list">
              {payload.receivable_method.review_notes.map((note) => (
                <li className="evidence-item" key={note.case_id}>
                  <div>
                    {note.period.end}：{note.exact_answer}
                  </div>
                  <div className="claim-input__meta">
                    复核者 {note.review_actor}；判断：值得单独提醒
                  </div>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

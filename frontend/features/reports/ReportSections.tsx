"use client";

/**
 * 章节状态与适用限制：未评估章节、输入缺口、外部失败、政策变更与应收方法。
 *
 * 空章节、未评估与外部失败都要如实呈现；空白不等于“无风险”。
 */
import {
  GAP_REASON_LABELS,
  SECTION_STATUS_LABELS,
  SECTION_STATUS_TONES,
  receivablePrecisionText,
} from "@/lib/reports/labels";
import type { ReportViewPayload } from "@/lib/reports/payload";

export function ReportSections({ payload }: { payload: ReportViewPayload }) {
  const counts = payload.sections.reduce<Record<string, number>>((acc, section) => {
    acc[section.status] = (acc[section.status] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <section className="report-section" id="report-limits" aria-labelledby="report-limits-title">
      <div className="report-section__head">
        <h2 className="report-section__title" id="report-limits-title">
          未评估与适用限制
        </h2>
        <span className="report-section__count">
          已完成 {counts.completed ?? 0} · 未评估 {counts.unassessed ?? 0} · 不适用{" "}
          {counts.not_applicable ?? 0}
        </span>
      </div>

      <div className="table-scroll" role="region" aria-label="章节状态" tabIndex={0}>
        <table className="table">
          <caption className="visually-hidden">报告章节状态与未评估原因</caption>
          <thead>
            <tr>
              <th scope="col">章节</th>
              <th scope="col">状态</th>
              <th scope="col" className="wrap">
                原因与说明
              </th>
            </tr>
          </thead>
          <tbody>
            {payload.sections.map((section) => (
              <tr key={section.name}>
                <th scope="row">{section.name}</th>
                <td>
                  <span className={`badge badge--${SECTION_STATUS_TONES[section.status]}`}>
                    {SECTION_STATUS_LABELS[section.status]}
                  </span>
                </td>
                <td className="wrap">
                  {section.gap ? (
                    <>
                      <div>{GAP_REASON_LABELS[section.gap.reason]}</div>
                      <div className="report-note">{section.gap.detail}</div>
                      {section.gap.fact_id ? (
                        <div className="claim-input__meta mono">{section.gap.fact_id}</div>
                      ) : null}
                    </>
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {payload.input_gaps.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">输入缺口（{payload.input_gaps.length}）</h3>
          <ul className="rule-inputs">
            {payload.input_gaps.map((gap, index) => (
              <li key={`${gap.reason}-${gap.fact_id ?? index}`}>
                {GAP_REASON_LABELS[gap.reason]}：{gap.detail}
                {gap.fact_id ? <span className="mono">（事实 {gap.fact_id}）</span> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {payload.gaps.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">未评估与外部失败（{payload.gaps.length}）</h3>
          <ul className="rule-inputs">
            {payload.gaps.map((gap) => (
              <li key={gap} className="mono">
                {gap}
              </li>
            ))}
          </ul>
          <p className="report-note">
            缺口标识由服务端生成（规则:期间:原因）；本页不把它解析成猜测结论。
          </p>
        </div>
      ) : null}

      {payload.external_failures.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">外部任务失败（{payload.external_failures.length}）</h3>
          <p className="report-note">
            外部任务失败，诊断记录在结构化产物中；本页不展示供应商正文，也不把失败当作业务结论。
          </p>
        </div>
      ) : null}

      {payload.policy_changes && payload.policy_changes.length > 0 ? (
        <div className="report-block">
          <h3 className="report-subtitle">政策变更（{payload.policy_changes.length}）</h3>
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
                <span>关联数值：</span>
                {change.claim_ids.length === 0 ? (
                  <span>未登记</span>
                ) : (
                  change.claim_ids.map((claimId) => (
                    <a key={claimId} href={`#claim-${claimId}`} className="mono">
                      {claimId.slice(0, 8)}
                    </a>
                  ))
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
            信息截止 {payload.receivable_method.information_cutoff}；
            已登记报表摘要 {payload.receivable_method.statement_hashes.length} 项、选择摘要{" "}
            {payload.receivable_method.selection_hashes.length} 项。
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
                    复核者 {note.review_actor}；判断 {note.notice_judgment}；
                    规则金标 {note.rule_gold_label === null ? "未登记" : note.rule_gold_label ? "是" : "否"}
                  </div>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      <p className="report-note">
        规则的“未触发/未评估”不等于风险已排除；本页保留服务端给出的原因与限制。
      </p>
    </section>
  );
}

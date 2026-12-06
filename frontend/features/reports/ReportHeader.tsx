"use client";

import Link from "next/link";
/**
 * 报告首屏：分析对象、报告期间、可用状态与一句结论。
 *
 * 详细覆盖统计放在可展开的“覆盖统计与说明”中，避免首屏堆叠数字和长解释。
 * 不展示哈希、内部 UUID、制品 ID、契约版本、政策标识或解析器版本。
 */
import type { DocumentName } from "@/lib/api/schemas";
import { SCOPE_LABELS, periodText } from "@/lib/reports/labels";
import { documentLabel } from "@/lib/reports/business";
import type { ReportViewPayload } from "@/lib/reports/payload";
import { summarizeReport } from "@/lib/reports/summary";

export function ReportHeader({
  payload,
  documentNames = [],
  delivery,
}: {
  payload: ReportViewPayload;
  documentNames?: DocumentName[];
  delivery?: { runId: string; version: number; hasReader: boolean };
}) {
  const scope = payload.analysis_scope;
  const summary = summarizeReport(payload);
  const durations = scope.periods.filter((period) => period.kind !== "point_in_time");
  const primary =
    [...(durations.length > 0 ? durations : scope.periods)].sort((left, right) =>
      right.end.localeCompare(left.end),
    )[0] ?? scope.periods[0]!;
  const otherPeriods = scope.periods.length - 1;
  const name = scope.subject_name?.name ?? null;
  const nameByDoc = new Map(documentNames.map((item) => [item.doc_id, item.filename ?? null]));
  const firstDocument = scope.documents[0];
  const documentText = firstDocument
    ? documentLabel(firstDocument.doc_id, scope.documents, nameByDoc)
    : "申报文件未登记";

  const completedText =
    summary.partialKinds.length === 0
      ? `已完成 ${summary.completedKinds.length} 类业务检查、${summary.evaluatedItems} 个期间检查项`
      : `已评估 ${summary.evaluatedKinds.length} 类业务检查、${summary.evaluatedItems} 个期间检查项（其中 ${summary.partialKinds.length} 类仍有未评估项）`;
  const resultText =
    summary.totalItems === 0
      ? "该报告没有规则检查记录"
      : summary.triggeredItems > 0
        ? `${completedText}，其中触发 ${summary.triggeredItems} 项`
        : `${completedText}，均未触发`;
  const findingsText =
    summary.findings === 0
      ? "未形成已核实发现"
      : `已形成 ${summary.findings} 条已核实发现`;
  const cannotText =
    summary.totalItems === 0
      ? "没有可用的检查项，无法判断检查结果。"
      : summary.unassessedItems > 0
        ? `另有 ${summary.unassessedKinds.length} 类业务检查、${summary.unassessedItems} 个期间检查项因判断标准或核验证据不足，暂无法判断。`
        : "全部检查均已评估。";

  return (
    <>
      <header className="v1-page-header report-heading">
        <div>
          <p className="page-kicker">{delivery?.hasReader === false ? "PUBLISHED WORKSHEET" : "PUBLISHED REPORT"}</p>
          <h1 className="report-title" id="report-title">{delivery?.hasReader === false ? "规则核查底稿" : "财务尽调报告"}</h1>
          <p><span className="visually-hidden">分析对象 </span>{name ?? "本报告未记录企业名称"} · <span className="visually-hidden">报告期间 </span>{periodText(primary)} · {delivery ? `版本 ${delivery.version} · ` : ""}{SCOPE_LABELS[scope.scope]} · {scope.currency}</p>
        </div>
        {delivery ? <div className="page-header__actions">
          <Link className="button" href={`/tasks/${delivery.runId}`}>返回任务</Link>
          <Link className="button" href={`/approvals?run_id=${delivery.runId}#signoffs-title`}>查看签核</Link>
        </div> : null}
      </header>
      <section className="report-delivery-summary" aria-label="范围与覆盖">
        <span className={`badge badge--${summary.unassessedItems ? "warning" : "ok"}`}>{summary.unassessedItems ? "已发布 · 部分未评估" : "已发布"}</span>
        <h2>{findingsText}{summary.unassessedItems ? "，部分检查缺少评估条件" : ""}</h2>
        <p className="report-lede">{resultText}。{cannotText}</p>
        <details className="report-coverage">
          <summary>覆盖统计与说明</summary>
        <div className="report-heading__top">
          <div className="report-heading__identity">
            <dl className="report-meta">
              <div className="report-meta__item">
                <dt>分析对象</dt>
                <dd>
                  <strong className={name ? "report-subject__name" : "report-subject__missing"}>
                    {name ?? "本报告未记录企业名称"}
                  </strong>
                  <span className="report-meta__detail">
                    {SCOPE_LABELS[scope.scope]} · {scope.currency} · 分析文件：
                    {documentText}
                  </span>
                </dd>
              </div>
              <div className="report-meta__item">
                <dt>报告期间</dt>
                <dd>
                  {periodText(primary)}
                  {otherPeriods > 0 ? (
                    <span className="report-meta__detail">另含 {otherPeriods} 个比较期间</span>
                  ) : null}
                </dd>
              </div>
            </dl>
          </div>
        </div>

          {name ? (
            <p className="report-name-source">名称取自本报告使用的申报文件。</p>
          ) : null}
          <dl className="report-facts report-facts--compact">
            <div>
              <dt>业务检查</dt>
              <dd>
                {summary.completedKinds.length} / {summary.totalKinds} 类
              </dd>
              <p className="report-fact__note">
                {summary.evaluatedItems} / {summary.totalItems} 个期间检查项已评估
              </p>
            </div>
            <div>
              <dt>报告章节</dt>
              <dd>{summary.totalSections} 节已生成</dd>
              <p className="report-fact__note">{summary.unassessedSections} 节未评估</p>
            </div>
            <div>
              <dt>已核实发现</dt>
              <dd>{summary.findings}</dd>
              <p className="report-fact__note">
                {summary.findings === 0 ? "本次未形成" : "已登记结论"}
              </p>
            </div>
            <div>
              <dt>数值声明</dt>
              <dd>{summary.claims}</dd>
              <p className="report-fact__note">均可展开计算依据</p>
            </div>
            <div>
              <dt>证据引用</dt>
              <dd>{summary.citations}</dd>
              <p className="report-fact__note">含原文片段与位置</p>
            </div>
          </dl>
          <p className="report-note">
            {summary.status === "completed"
              ? "报告状态为完整：全部章节和检查均已完成评估。"
              : "报告状态为降级（部分分析未完成）：部分检查因缺少判断标准、输入或合格核验证据而未评估。"}
          </p>
        </details>
      </section>
    </>
  );
}

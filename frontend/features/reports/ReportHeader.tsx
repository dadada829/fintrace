"use client";

/**
 * 报告身份与分析范围：run、发布制品、版本、摘要、读取契约、载荷契约、输入/政策身份。
 *
 * 所有身份字段直接来自 `GET /p7/runs/{runId}/report` 的响应与已发布 payload，
 * 不由前端推算；金额类内容不在这里格式化。
 */
import type { ReactNode } from "react";

import type { ReportDocument } from "@/lib/api/schemas";
import {
  DOCUMENT_SOURCE_KIND_LABELS,
  SCOPE_LABELS,
  periodText,
} from "@/lib/reports/labels";
import type { ReportViewPayload } from "@/lib/reports/payload";

function Field({
  label,
  children,
  mono,
}: {
  label: string;
  children: ReactNode;
  mono?: boolean;
}) {
  return (
    <div className="report-field">
      <dt>{label}</dt>
      <dd className={mono ? "mono" : undefined}>{children}</dd>
    </div>
  );
}

export function ReportHeader({
  report,
  payload,
}: {
  report: ReportDocument;
  payload: ReportViewPayload;
}) {
  const scope = payload.analysis_scope;
  return (
    <>
      <section
        className="report-card"
        id="report-identity"
        aria-labelledby="report-identity-title"
      >
        <div className="report-card__head">
          <div>
            <h2 className="report-card__title" id="report-identity-title">
              报告身份
            </h2>
            <p className="muted">
              已发布的最终报告。页面只读取这一个固定发布版本，不把中间产物当作报告。
            </p>
          </div>
          <div className="report-badges">
            <span
              className={`badge badge--${payload.status === "completed" ? "ok" : "warning"}`}
            >
              {payload.status === "completed" ? "报告完整" : "报告降级"}
            </span>
            <span className={`badge badge--${report.decision_id ? "info" : "note"}`}>
              {report.decision_id ? "已登记内容决定" : "未登记内容决定"}
            </span>
          </div>
        </div>
        <dl className="report-grid">
          <Field label="Run" mono>
            {report.source_run_id}
          </Field>
          <Field label="报告键" mono>
            {report.report_key}
          </Field>
          <Field label="制品 ID" mono>
            {report.artifact_id}
          </Field>
          <Field label="报告版本">v{report.version}</Field>
          <Field label="读取契约" mono>
            {report.schema_version}
          </Field>
          <Field label="载荷契约" mono>
            {payload.schema_version}
          </Field>
          <Field label="发布摘要" mono>
            {report.published_sha256}
          </Field>
          <Field label="字节摘要" mono>
            {report.bytes_sha256}
          </Field>
          <Field label="字节大小">{report.byte_size.toLocaleString("zh-CN")} 字节</Field>
          {report.decision_id ? (
            <Field label="决定 ID" mono>
              {report.decision_id}
            </Field>
          ) : null}
          <Field label="冻结输入身份" mono>
            {payload.input_sha256}
          </Field>
          <Field label="政策身份" mono>
            {payload.policy_sha256}
          </Field>
          <Field label="政策依据">{payload.policy_basis}</Field>
          <Field label="证据摘要" mono>
            {payload.evidence_sha256}
          </Field>
        </dl>
      </section>

      <section className="report-card" id="report-scope" aria-labelledby="report-scope-title">
        <h2 className="report-card__title" id="report-scope-title">
          分析范围
        </h2>
        <dl className="report-grid">
          <Field label="主体" mono>
            {scope.entity_id}
          </Field>
          <Field label="口径">{SCOPE_LABELS[scope.scope]}</Field>
          <Field label="币种">{scope.currency}</Field>
        </dl>
        <div className="report-block">
          <h3 className="report-subtitle">期间（{scope.periods.length}）</h3>
          <ul className="chips">
            {scope.periods.map((period) => (
              <li key={`${period.kind}-${period.end}-${period.start ?? ""}`} className="chip">
                {periodText(period)}
              </li>
            ))}
          </ul>
        </div>
        <div className="report-block">
          <h3 className="report-subtitle">依据文档（{scope.documents.length}）</h3>
          <div className="table-scroll" role="region" aria-label="依据文档" tabIndex={0}>
            <table className="table">
              <caption className="visually-hidden">报告依据的原始文档身份</caption>
              <thead>
                <tr>
                  <th scope="col">文档 ID</th>
                  <th scope="col">来源类型</th>
                  <th scope="col" className="num">
                    版本
                  </th>
                  <th scope="col" className="num">
                    原件字节
                  </th>
                  <th scope="col">原件摘要</th>
                  <th scope="col">解析器版本</th>
                </tr>
              </thead>
              <tbody>
                {scope.documents.map((document) => (
                  <tr key={document.doc_id}>
                    <td className="mono">{document.doc_id}</td>
                    <td className="nowrap">{DOCUMENT_SOURCE_KIND_LABELS[document.source_kind]}</td>
                    <td className="num">{document.version}</td>
                    <td className="num">{document.original_bytes.toLocaleString("zh-CN")}</td>
                    <td className="mono">{document.file_sha256}</td>
                    <td className="mono">{document.parser_version}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <p className="report-note">
          原件字节与精确单元格/坐标定位属于 F1b/F1c；本阶段只展示报告内登记的来源身份与摘要。
        </p>
      </section>
    </>
  );
}

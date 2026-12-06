"use client";

/**
 * 报告主视图：先校验 payload 契约，再渲染面向读者的报告内容。
 *
 * 不支持的 payload 版本或结构偏差会显式停止渲染；错误信息不展示哈希、
 * 制品 ID 或版本号，避免把内部标识带给普通读者。
 */
import { useMemo } from "react";
import { ZodError } from "zod";

import { StatusView } from "@/components/StatusView";
import { useStudyCard } from "@/components/StudyContext";
import type { ReportDocument } from "@/lib/api/schemas";
import {
  isSupportedReportPayloadVersion,
  parseReportPayload,
  reportPayloadVersion,
  type ReportPayloadView,
} from "@/lib/reports/payload";

import { ReportHeader } from "./ReportHeader";
import { ReportPayload } from "./ReportPayload";

type ParsedPayload =
  | { kind: "ok"; data: ReportPayloadView }
  | { kind: "unsupported" }
  | { kind: "invalid" };

export function ReportView({ report }: { report: ReportDocument }) {
  const parsed = useMemo<ParsedPayload>(() => {
    const version = reportPayloadVersion(report.payload);
    if (!isSupportedReportPayloadVersion(version)) return { kind: "unsupported" };
    try {
      return { kind: "ok", data: parseReportPayload(report.payload) };
    } catch (error) {
      if (error instanceof ZodError) return { kind: "invalid" };
      return { kind: "invalid" };
    }
  }, [report.payload]);
  const scope = parsed.kind === "ok" ? parsed.data.report.analysis_scope : null;
  const latest = scope?.periods.reduce((end, period) => period.end > end ? period.end : end, "");
  useStudyCard(scope?.subject_name?.name,
    latest ? `截至 ${latest} · 版本 ${report.version}` : `版本 ${report.version}`);

  if (parsed.kind !== "ok") {
    return (
      <div className="report-view">
        <header className="report-heading">
          <h1 className="report-title" id="report-title">
            财务尽调报告
          </h1>
          <p className="report-period">分析对象与期间：报告内容暂不可读</p>
        </header>
        <StatusView
          state="incompatible"
          detail={
            parsed.kind === "unsupported"
              ? "该报告的内容版本不受当前页面支持，请联系系统管理员或改用最新页面。"
              : "该报告的内容结构不完整，暂时无法展示；请联系系统管理员核查。"
          }
        />
      </div>
    );
  }

  return (
    <div className="report-view">
      <ReportHeader payload={parsed.data.report} documentNames={report.document_names} delivery={{
        runId: report.source_run_id, version: report.version, hasReader: Boolean(parsed.data.reader),
      }} />
      <ReportPayload
        payload={parsed.data}
        runId={report.source_run_id}
        claimMetrics={report.claim_metrics}
        documentNames={report.document_names}
      />
    </div>
  );
}

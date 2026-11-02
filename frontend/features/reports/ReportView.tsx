"use client";

/**
 * 报告主视图：先校验 payload 契约，再渲染身份、内容与未评估/限制。
 *
 * 不支持的 payload 版本或结构偏差都会显式停止渲染（不猜字段、不继续错位展示），
 * 与 F0 的“未知 schema_version → 版本不兼容”约定一致。
 */
import { useMemo } from "react";
import { ZodError } from "zod";

import { StatusView } from "@/components/StatusView";
import type { ReportDocument } from "@/lib/api/schemas";
import {
  REPORT_PAYLOAD_V2,
  REPORT_PAYLOAD_V3,
  isSupportedReportPayloadVersion,
  parseReportPayload,
  reportPayloadVersion,
  type ReportPayloadView,
} from "@/lib/reports/payload";

import { ReportHeader } from "./ReportHeader";
import { ReportPayload } from "./ReportPayload";

type ParsedPayload =
  | { kind: "ok"; data: ReportPayloadView }
  | { kind: "unsupported"; version: string | null }
  | { kind: "invalid"; issues: string[] };

export function ReportView({ report }: { report: ReportDocument }) {
  const parsed = useMemo<ParsedPayload>(() => {
    const version = reportPayloadVersion(report.payload);
    if (!isSupportedReportPayloadVersion(version)) {
      return { kind: "unsupported", version };
    }
    try {
      return { kind: "ok", data: parseReportPayload(report.payload) };
    } catch (error) {
      if (error instanceof ZodError) {
        return {
          kind: "invalid",
          issues: error.issues
            .slice(0, 5)
            .map((issue) => `${issue.path.join(".") || "payload"}：${issue.message}`),
        };
      }
      return { kind: "invalid", issues: ["报告载荷无法解析"] };
    }
  }, [report.payload]);

  if (parsed.kind !== "ok") {
    const detail =
      parsed.kind === "unsupported"
        ? `报告载荷版本为 ${parsed.version ?? "未知"}；本页只支持 ${REPORT_PAYLOAD_V2} 与 ${REPORT_PAYLOAD_V3}。`
        : `报告载荷结构与前端契约不符：${parsed.issues.join("；")}`;
    return (
      <div className="report">
        <header>
          <h1 className="report-title" id="report-title">
            已发布财务尽调报告
          </h1>
          <p className="report-title__meta">
            Run <span className="mono">{report.source_run_id}</span> · 版本 v{report.version} ·
            发布摘要 <span className="mono">{report.published_sha256}</span>
          </p>
        </header>
        <StatusView state="incompatible" detail={detail} />
      </div>
    );
  }

  return (
    <div className="report">
      <header>
        <h1 className="report-title" id="report-title">
          已发布财务尽调报告
        </h1>
        <p className="report-title__meta">
          Run <span className="mono">{report.source_run_id}</span> · 版本 v{report.version} ·
          阅读契约 {report.schema_version}
        </p>
      </header>
      <ReportHeader report={report} payload={parsed.data.report} />
      <ReportPayload payload={parsed.data} runId={report.source_run_id} />
    </div>
  );
}

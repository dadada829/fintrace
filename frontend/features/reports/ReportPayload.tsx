"use client";

/**
 * 报告载荷编排：正文优先，随后是检查、规则、数值、证据和未评估事项。
 *
 * 正文来自服务端已校验的 reader；结构化章节保留为可展开的核查依据。
 */
import { buildIndexes } from "@/lib/reports/business";
import type { ClaimMetric, DocumentName } from "@/lib/api/schemas";
import type { ReportPayloadView } from "@/lib/reports/payload";

import { Citations } from "./Citations";
import { Claims } from "./Claims";
import { FindingsList } from "./FindingsList";
import { ReportBody } from "./ReportBody";
import { ReportSections } from "./ReportSections";
import { RuleResults } from "./RuleResults";

const TOC = [
  { id: "report-body", label: "报告正文" },
  { id: "report-findings", label: "检查与发现" },
  { id: "report-rules", label: "规则结果" },
  { id: "report-claims", label: "数值与依据" },
  { id: "report-citations", label: "证据与引用" },
  { id: "report-limits", label: "未评估事项" },
] as const;

export function ReportPayload({
  payload,
  runId,
  claimMetrics,
  documentNames,
}: {
  payload: ReportPayloadView;
  runId: string;
  claimMetrics: ClaimMetric[];
  documentNames: DocumentName[];
}) {
  const indexes = buildIndexes(payload.report);
  const metricByClaim = new Map(claimMetrics.map((metric) => [metric.claim_id, metric]));
  const nameByDoc = new Map(
    documentNames.map((document) => [document.doc_id, document.filename ?? null]),
  );

  return (
    <div className="report__layout">
      <nav className="report__toc" aria-label="报告目录">
        <ul className="report-nav">
          {TOC.map((item) => (
            <li key={item.id}>
              <a href={`#${item.id}`}>{item.label}</a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="report__content">
        <ReportBody reader={payload.reader} indexes={indexes} />
        <FindingsList payload={payload.report} indexes={indexes} />
        <RuleResults payload={payload.report} indexes={indexes} />
        <Claims
          payload={payload.report}
          indexes={indexes}
          runId={runId}
          claimMetrics={metricByClaim}
          nameByDoc={nameByDoc}
        />
        <Citations
          payload={payload.report}
          indexes={indexes}
          claimMetrics={metricByClaim}
          nameByDoc={nameByDoc}
          runId={runId}
        />
        <ReportSections payload={payload.report} indexes={indexes} />
      </div>
    </div>
  );
}

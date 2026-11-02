"use client";

/**
 * 报告载荷编排：章节目录 + 结论/规则/数值/引用/限制/正文。
 *
 * 组件本身不取数、不计算；所有内容来自已通过 zod 校验的已发布 payload。
 */
import type { ReportPayloadView } from "@/lib/reports/payload";

import { Citations } from "./Citations";
import { Claims } from "./Claims";
import { FindingsList } from "./FindingsList";
import { ReportBody } from "./ReportBody";
import { ReportSections } from "./ReportSections";
import { RuleResults } from "./RuleResults";

const TOC = [
  { id: "report-findings", label: "结论与发现" },
  { id: "report-rules", label: "规则结果" },
  { id: "report-claims", label: "数值与依赖" },
  { id: "report-citations", label: "证据与引用" },
  { id: "report-limits", label: "未评估与限制" },
  { id: "report-body", label: "报告正文" },
] as const;

export function ReportPayload({
  payload,
  runId,
}: {
  payload: ReportPayloadView;
  runId: string;
}) {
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
        <FindingsList payload={payload.report} />
        <RuleResults payload={payload.report} />
        <Claims payload={payload.report} runId={runId} />
        <Citations payload={payload.report} />
        <ReportSections payload={payload.report} />
        <ReportBody markdown={payload.markdown} />
      </div>
    </div>
  );
}

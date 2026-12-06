"use client";

import { useEffect, useState } from "react";
/**
 * 报告载荷编排：正文与结论优先，随后是数值、证据、规则和未评估事项。
 *
 * 正文来自服务端已校验的 reader；结构化章节保留为可展开的核查依据。
 */
import { buildIndexes, readerSectionAnchorId } from "@/lib/reports/business";
import type { ClaimMetric, DocumentName } from "@/lib/api/schemas";
import type { ReportPayloadView } from "@/lib/reports/payload";

import { Citations } from "./Citations";
import { Claims } from "./Claims";
import { FindingsList } from "./FindingsList";
import { READER_CHAPTERS, ReportBody } from "./ReportBody";
import { ReportSections } from "./ReportSections";
import { RuleResults } from "./RuleResults";

const TOC = [
  { id: "report-body", label: "报告正文" },
  { id: "report-findings", label: "发现与待核实" },
  { id: "report-rules", label: "规则检查" },
  { id: "report-limits", label: "范围与限制" },
  { id: "report-claims", label: "数字与来源" },
] as const;
type PanelId = (typeof TOC)[number]["id"];

function panelForAnchor(anchor: string): PanelId {
  if (/^(report-claims|report-citations|claim-|citation-)/.test(anchor)) return "report-claims";
  if (/^(report-findings|finding-|hypothesis-)/.test(anchor)) return "report-findings";
  if (anchor === "report-rules" || anchor === "report-limits") return anchor;
  return "report-body";
}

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
  const [tab, setTab] = useState<PanelId>("report-body");
  const [target, setTarget] = useState("");
  const indexes = buildIndexes(payload.report);
  const metricByClaim = new Map(claimMetrics.map((metric) => [metric.claim_id, metric]));
  const nameByDoc = new Map(
    documentNames.map((document) => [document.doc_id, document.filename ?? null]),
  );
  useEffect(() => {
    function updateAnchor() {
      const hash = window.location.hash.slice(1);
      if (!hash) return;
      setTab(panelForAnchor(hash));
      setTarget(hash);
    }
    updateAnchor();
    window.addEventListener("hashchange", updateAnchor);
    return () => window.removeEventListener("hashchange", updateAnchor);
  }, []);
  useEffect(() => {
    if (!target) return;
    const node = document.getElementById(target);
    if (!node) return;
    if (!node.hasAttribute("tabindex")) node.tabIndex = -1;
    node.focus({ preventScroll: true });
    node.scrollIntoView({ block: "start" });
  }, [tab, target]);

  return (
    <div className="report-workspace">
      <nav className="report-tabs" aria-label="报告目录">
        {TOC.map((item) => (
          <a href={`#${item.id}`} aria-current={tab === item.id ? "location" : undefined} key={item.id}
            onClick={(event) => { event.preventDefault(); window.history.replaceState(window.history.state, "", `#${item.id}`); setTab(item.id); setTarget(""); }}>{item.label}</a>
        ))}
      </nav>
      <div className="report__content">
        <div className={`report-reader-frame${payload.reader ? " has-reader" : ""}`} hidden={tab !== "report-body"}>
          {payload.reader ? <nav className="report-reader-rail" aria-label="正文章节">
            <p className="page-kicker">REPORT CONTENTS</p>
            {payload.reader.sections.map((section, index) =>
              <a href={`#${readerSectionAnchorId(section.key)}`} key={section.key}><span aria-hidden="true">{String(index + 1).padStart(2, "0")}</span>{READER_CHAPTERS[section.key].label}</a>
            )}
          </nav> : null}
          <div className="report-reader-paper"><ReportBody reader={payload.reader} indexes={indexes} /></div>
        </div>
        <div className="report-tab-panel" hidden={tab !== "report-findings"}>
          <FindingsList payload={payload.report} indexes={indexes} runId={runId} nameByDoc={nameByDoc} />
        </div>
        <div className="report-tab-panel" hidden={tab !== "report-rules"}>
          <RuleResults payload={payload.report} indexes={indexes} />
        </div>
        <div className="report-tab-panel" hidden={tab !== "report-claims"}>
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
        </div>
        <div className="report-tab-panel" hidden={tab !== "report-limits"}>
          <ReportSections payload={payload.report} indexes={indexes} />
        </div>
      </div>
    </div>
  );
}

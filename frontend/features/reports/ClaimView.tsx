"use client";

/**
 * 单个数值声明：编号、值、单位、期间与来源类型；可就地展开计算依据。
 *
 * 全部使用后端字符串，不把 `value × scale` 交给 JavaScript 计算。
 */
import { useState } from "react";

import {
  businessUnit,
  citationAnchorId,
  formulaLabel,
} from "@/lib/reports/business";
import { periodText, valueText } from "@/lib/reports/labels";
import type { ClaimPayload, DocumentRef } from "@/lib/reports/payload";

import { ClaimDetails } from "./ClaimDetails";

export function ClaimView({
  claim,
  claimNumber,
  runId,
  citationIds,
  citationNumbers,
  documents,
  metricName,
  nameByDoc,
}: {
  claim: ClaimPayload;
  claimNumber: number;
  runId: string;
  citationIds: string[];
  citationNumbers: Map<string, number>;
  documents: DocumentRef[];
  metricName: string | null;
  nameByDoc: Map<string, string | null>;
}) {
  const [expanded, setExpanded] = useState(false);
  const panelId = `claim-details-${claimNumber}`;
  const derived = claim.source_kind === "calculation";
  const label = derived ? formulaLabel(claim.formula_id) : (metricName ?? "指标名称未登记");
  const basis = derived
    ? `${claim.currency}（绝对额）`
    : businessUnit(claim.unit) || claim.currency;

  return (
    <article
      className="claim"
      id={`claim-${claimNumber}`}
      aria-labelledby={`claim-value-${claimNumber}`}
    >
      <div className="claim__head">
        <div>
          <div className="claim__label">数值 {claimNumber}</div>
          <div
            className="claim__value"
            id={`claim-value-${claimNumber}`}
            title={`原始值：${claim.value}`}
          >
            {valueText(claim.value, claim.unit, claim.currency)}
          </div>
          <div className="claim__meta">
            <span>{periodText(claim.period)}</span>
            <span>{label}</span>
            <span>{derived ? "派生值" : "直接值"}</span>
            <span>{derived && claim.unit === "ratio" ? "比率（无量纲）"
              : derived && claim.unit === "days" ? "期间单位：天"
              : derived ? `金额口径：${basis}` : `原文单位：${basis}`}</span>
          </div>
        </div>
        <div className="claim__actions">
          <button
            type="button"
            className="button button--small"
            aria-expanded={expanded}
            aria-controls={panelId}
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? "收起计算依据" : "展开计算依据"}
          </button>
        </div>
      </div>

      {citationIds.length > 0 ? (
        <div className="claim__meta">
          <span>证据：</span>
          {citationIds.map((citationId) => {
            const number = citationNumbers.get(citationId);
            return number ? (
              <a key={citationId} href={`#${citationAnchorId(number)}`}>
                引用 {number}
              </a>
            ) : null;
          })}
        </div>
      ) : null}

      {expanded ? (
        <div className="claim__panel" id={panelId}>
          <ClaimDetails
            runId={runId}
            claimId={claim.claim_id}
            claimNumber={claimNumber}
            documents={documents}
            citationNumbers={citationNumbers}
            nameByDoc={nameByDoc}
          />
        </div>
      ) : null}
    </article>
  );
}

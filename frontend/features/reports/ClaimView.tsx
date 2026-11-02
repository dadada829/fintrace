"use client";

/**
 * 单个数值声明：值、单位、币种、期间、来源类型；可就地展开计算依赖。
 *
 * 全部使用后端字符串，不把 `value × scale` 交给 JavaScript 计算。
 */
import { useState } from "react";

import {
  CLAIM_SOURCE_KIND_LABELS,
  citationAnchor,
  periodText,
  scaleText,
  valueText,
} from "@/lib/reports/labels";
import type { ClaimPayload } from "@/lib/reports/payload";

import { ClaimDetails } from "./ClaimDetails";

export function ClaimView({
  claim,
  runId,
  citationIds,
}: {
  claim: ClaimPayload;
  runId: string;
  citationIds: string[];
}) {
  const [expanded, setExpanded] = useState(false);
  const panelId = `claim-details-${claim.claim_id}`;
  const scale = scaleText(claim.scale);

  return (
    <article
      className="claim"
      id={`claim-${claim.claim_id}`}
      aria-labelledby={`claim-value-${claim.claim_id}`}
    >
      <div className="claim__head">
        <div>
          <div
            className="claim__value"
            id={`claim-value-${claim.claim_id}`}
            title={`原始值：${claim.value}`}
          >
            {valueText(claim.value, claim.unit, claim.currency)}
          </div>
          <div className="claim__meta">
            <span>{periodText(claim.period)}</span>
            <span>来源：{CLAIM_SOURCE_KIND_LABELS[claim.source_kind]}</span>
            {scale ? <span>{scale}</span> : null}
            {claim.formula_id ? (
              <span className="mono">
                {claim.formula_id} v{claim.formula_version ?? "未标注"}
              </span>
            ) : null}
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
            {expanded ? "收起计算依赖" : "展开计算依赖"}
          </button>
        </div>
      </div>

      {citationIds.length > 0 ? (
        <div className="claim__meta">
          <span>引用：</span>
          {citationIds.map((citationId) => (
            <a key={citationId} href={`#${citationAnchor(citationId)}`} className="mono">
              {citationId.slice(0, 8)}
            </a>
          ))}
        </div>
      ) : null}

      {expanded ? (
        <div className="claim__panel" id={panelId}>
          <ClaimDetails runId={runId} claimId={claim.claim_id} />
        </div>
      ) : null}
    </article>
  );
}

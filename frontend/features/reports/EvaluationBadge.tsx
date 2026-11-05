"use client";

/**
 * 规则结果徽章：triggered / clear / not_applicable / unassessed。
 *
 * 后端字段是 `RuleResult.outcome`（不是布尔 `triggered`）；未评估必须同时给出原因。
 */
import { GAP_REASON_LABELS, OUTCOME_LABELS, OUTCOME_TONES } from "@/lib/reports/labels";
import type { GapReason, RuleOutcome } from "@/lib/reports/payload";

export function EvaluationBadge({
  outcome,
  reason,
}: {
  outcome: RuleOutcome;
  reason?: GapReason | string | null;
}) {
  const reasonLabel =
    reason && reason in GAP_REASON_LABELS
      ? GAP_REASON_LABELS[reason as GapReason]
      : (reason ?? null);
  return (
    <span
      className={`badge badge--${OUTCOME_TONES[outcome]}`}
      title={reasonLabel ? `原因：${reasonLabel}` : undefined}
    >
      {OUTCOME_LABELS[outcome]}
    </span>
  );
}

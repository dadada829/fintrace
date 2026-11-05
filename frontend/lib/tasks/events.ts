import {
  runKindLabel,
  stepStatusLabel,
  stopReasonLabel,
  workflowPhaseLabel,
} from "@/lib/ui/labels";

import type { LiveEvent } from "./live";

/**
 * 事件摘要只从事件 payload 中已有的字段提取，不推断业务含义。
 * 未登记的事件类型仍会显示（原样），并照常推进游标。
 */
export function eventDetail(event: Pick<LiveEvent, "payload">): string {
  const payload = event.payload;
  const parts: string[] = [];
  if (typeof payload.phase === "string") parts.push(`阶段 ${workflowPhaseLabel(payload.phase)}`);
  if (typeof payload.block_reason === "string" && payload.block_reason) {
    parts.push(`阻塞 ${stopReasonLabel(payload.block_reason)}`);
  } else if (typeof payload.reason === "string" && payload.reason) {
    parts.push(`原因 ${stopReasonLabel(payload.reason)}`);
  }
  if (typeof payload.logical_step_id === "string") parts.push(payload.logical_step_id);
  if (typeof payload.kind === "string" && payload.logical_step_id === undefined) {
    parts.push(runKindLabel(payload.kind));
  }
  if (typeof payload.status === "string" && payload.step_id !== undefined) {
    parts.push(`状态 ${stepStatusLabel(payload.status)}`);
  }
  if (typeof payload.attempt === "number" && payload.attempt > 1) {
    parts.push(`第 ${payload.attempt} 次尝试`);
  }
  if (typeof payload.ref === "string") parts.push(`引用 ${payload.ref}`);
  if (typeof payload.version === "number") parts.push(`版本 v${payload.version}`);
  if (typeof payload.error === "string" && payload.error) parts.push(payload.error);
  return parts.join(" · ");
}

/**
 * 业务枚举的展示标签。只做展示映射；未知值原样显示，不猜语义。
 */
import type { RunStatus } from "@/lib/api/schemas";

export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  pending: "排队中",
  running: "执行中",
  succeeded: "已成功",
  failed: "已失败",
  canceled: "已取消",
};

const RUN_KIND_LABELS: Record<string, string> = {
  due_diligence: "财务尽调",
};

export function runKindLabel(kind: string): string {
  return RUN_KIND_LABELS[kind] ?? kind;
}

const WORKFLOW_PHASE_LABELS: Record<string, string> = {
  done: "已完成",
};

export function workflowPhaseLabel(phase: string): string {
  return WORKFLOW_PHASE_LABELS[phase] ?? phase;
}

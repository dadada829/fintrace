/**
 * 写命令的界面语义（F2）。
 *
 * 服务端的 202 只表示“命令已登记/已受理”，不等于最终状态。响应丢失时也不能
 * 根据按钮点击或客户端超时推断命令是否执行：创建用同一 `create_request_id`
 * 重提并由服务端返回原任务；取消/恢复先重读权威快照或用同一 `request_id` 重提，
 * 再以后续状态为准。
 */
import type { ApiError } from "@/lib/api/errors";
import type { OperationAccepted } from "@/lib/api/schemas";

export type CommandAction = "create" | "cancel" | "resume";

export type CommandOutcome =
  | { kind: "accepted"; result: OperationAccepted }
  | { kind: "failed"; error: ApiError };

export function cancelAcceptedMessage(result: OperationAccepted): string {
  if (result.duplicate) {
    return "该任务此前已登记取消；仍在等待服务端收敛到最终状态，未完成前不显示“已取消”。";
  }
  return result.cancel_requested_at
    ? "取消意图已登记（服务端 202），任务尚未进入终态；页面会按权威状态更新。"
    : "服务端已受理取消请求，但尚未报告取消时间；请以任务状态为准。";
}

export function resumeAcceptedMessage(
  result: OperationAccepted,
  expectedVersion: number | null,
): string {
  const version = expectedVersion === null ? null : `v${expectedVersion}`;
  const accepted = result.detail.accepted_version;
  const next = typeof accepted === "number" ? `，服务端版本推进到 v${accepted}` : "";
  const basis = version ? `（基线版本 ${version}${next}）` : "";
  return `恢复请求已受理${basis}；这不表示恢复成功，是否继续执行以任务状态为准。`;
}

/**
 * 失败文案按动作区分：创建/取消/恢复的重试语义不同，不能共用一个“重试”按钮。
 */
export function commandFailureMessage(action: CommandAction, error: ApiError): string {
  if (error.kind === "network" || error.kind === "unavailable") {
    if (action === "create") {
      return "创建请求未确认是否已被受理。不要重复新建：使用同一请求身份重新提交并查询服务端结果。";
    }
    if (action === "cancel") {
      return "取消请求未确认是否已登记。请重新读取服务器状态后再决定，不要假定取消已完成。";
    }
    return "恢复请求未确认是否已受理。使用同一请求身份重试查询，不要假定恢复已成功。";
  }
  if (error.kind === "conflict") {
    if (action === "cancel") {
      return "取消未被受理：任务已进入终态或状态已变化。请重新读取任务状态。";
    }
    if (action === "resume") {
      return "恢复未被受理：任务状态、版本、租约或审批条件已变化。请重新读取任务后再操作。";
    }
    return "服务器拒绝了该请求：请求身份已绑定不同的输入或预算。";
  }
  if (error.kind === "forbidden") {
    return "当前身份没有执行该命令的权限。";
  }
  if (error.kind === "unauthorized") {
    return "会话已失效，请重新认证。";
  }
  if (error.kind === "not_found") {
    return "任务不存在，或已不在当前身份的授权范围内。";
  }
  if (error.kind === "validation") {
    return `服务器拒绝了请求参数：${error.message}`;
  }
  if (error.kind === "incompatible") {
    return "服务响应版本与页面契约不一致，已停止该命令。";
  }
  return error.message;
}

/** 取消/恢复按钮的禁用状态：只依据服务端快照，不依据本地乐观状态。 */
export function actionAvailability(snapshot: {
  allowed_operations: string[];
  cancel_requested_at?: string | null;
  status: string;
}): { cancel: boolean; resume: boolean; cancelRegistered: boolean } {
  const allowed = new Set(snapshot.allowed_operations);
  return {
    cancel: allowed.has("cancel"),
    resume: allowed.has("resume"),
    cancelRegistered: Boolean(snapshot.cancel_requested_at),
  };
}

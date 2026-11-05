/**
 * 统一状态规范（方案 §3）。每个状态都有文字标签，颜色只作辅助；
 * 错误类状态以 role=alert 播报，进行中/空状态以 role=status 播报。
 * “服务不可用”与“无可见记录”严格分开，服务错误不能显示为没有数据。
 */
import type { ApiError, ApiErrorKind } from "../api/errors";

export type ViewState =
  | "loading"
  | "empty"
  | "not_published"
  | "forbidden"
  | "session_expired"
  | "not_found"
  | "unavailable"
  | "not_enabled"
  | "disconnected"
  | "source_unavailable"
  | "incomplete"
  | "incompatible"
  | "invalid_request"
  | "conflict";

export type Tone = "neutral" | "info" | "warning" | "danger";

export interface StateSpec {
  title: string;
  description: string;
  tone: Tone;
  role: "status" | "alert";
  retryable: boolean;
}

export const STATE_SPECS: Record<ViewState, StateSpec> = {
  loading: {
    title: "加载中",
    description: "正在读取服务器数据。",
    tone: "neutral",
    role: "status",
    retryable: false,
  },
  empty: {
    title: "无可见记录",
    description: "当前身份没有可见的记录。",
    tone: "neutral",
    role: "status",
    retryable: false,
  },
  not_published: {
    title: "尚未发布",
    description: "该任务尚无已发布报告。",
    tone: "info",
    role: "status",
    retryable: true,
  },
  forbidden: {
    title: "权限不足",
    description: "当前身份缺少执行该操作所需的权限。",
    tone: "warning",
    role: "alert",
    retryable: false,
  },
  session_expired: {
    title: "会话失效",
    description: "令牌无效、已撤销或已过期，请重新认证。",
    tone: "warning",
    role: "alert",
    retryable: false,
  },
  not_found: {
    title: "不存在或无权访问",
    description: "资源不存在，或不在当前身份的授权范围内。",
    tone: "warning",
    role: "alert",
    retryable: false,
  },
  unavailable: {
    title: "服务不可用",
    description: "服务或其依赖暂时不可用，这不代表没有数据。",
    tone: "danger",
    role: "alert",
    retryable: true,
  },
  not_enabled: {
    title: "读取面未启用",
    description: "服务端尚未启用 P7 读取面或治理运行时。",
    tone: "danger",
    role: "alert",
    retryable: true,
  },
  disconnected: {
    title: "连接中断",
    description: "无法连接服务；已显示的内容停留在最后同步状态。",
    tone: "danger",
    role: "alert",
    retryable: true,
  },
  source_unavailable: {
    title: "来源不可用",
    description: "原件缺失、哈希不符或不可读取。",
    tone: "warning",
    role: "alert",
    retryable: false,
  },
  incomplete: {
    title: "历史信息不完整",
    description: "部分历史字段缺失，未补造。",
    tone: "warning",
    role: "status",
    retryable: false,
  },
  incompatible: {
    title: "版本不兼容",
    description: "服务响应版本与本页面契约不一致，已停止渲染。",
    tone: "danger",
    role: "alert",
    retryable: false,
  },
  invalid_request: {
    title: "请求无效",
    description: "请求参数未通过服务端校验。",
    tone: "warning",
    role: "alert",
    retryable: false,
  },
  conflict: {
    title: "状态冲突",
    description: "资源当前状态不允许该操作，请刷新后以服务器状态为准。",
    tone: "warning",
    role: "alert",
    retryable: true,
  },
};

const KIND_TO_STATE: Record<Exclude<ApiErrorKind, "aborted">, ViewState> = {
  unauthorized: "session_expired",
  forbidden: "forbidden",
  not_found: "not_found",
  validation: "invalid_request",
  conflict: "conflict",
  not_enabled: "not_enabled",
  unavailable: "unavailable",
  network: "disconnected",
  incompatible: "incompatible",
};

export function stateForError(error: ApiError): ViewState | null {
  if (error.kind === "aborted") return null;
  return KIND_TO_STATE[error.kind];
}

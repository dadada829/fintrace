/**
 * 前端统一错误分类。分类依据是 HTTP 状态 + 后端结构化错误码（backend/app/errors/codes.py），
 * 不是文案；服务错误永远不能落成“没有数据”。
 */
export type ApiErrorKind =
  | "unauthorized" // 401：未认证/凭证失效 → 停止重试，要求重新认证
  | "forbidden" // 403：缺少全局能力
  | "not_found" // 404：不存在或不在授权范围（两者刻意不区分）
  | "validation" // 422：请求参数非法
  | "conflict" // 409：状态冲突
  | "not_enabled" // 500 + SYS_1007：P7 读取面未启用/缺治理运行时
  | "unavailable" // 5xx / INF_*：服务或依赖不可用
  | "network" // 请求未到达服务器或连接中断
  | "incompatible" // 响应版本或结构与前端契约不符
  | "aborted"; // 会话切换/页面切换主动取消，调用方应丢弃

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string | null;
  readonly traceId: string | null;
  readonly details: Record<string, unknown> | null;

  constructor(init: {
    kind: ApiErrorKind;
    message: string;
    status?: number | null;
    code?: string | null;
    traceId?: string | null;
    details?: Record<string, unknown> | null;
  }) {
    super(init.message);
    this.name = "ApiError";
    this.kind = init.kind;
    this.status = init.status ?? null;
    this.code = init.code ?? null;
    this.traceId = init.traceId ?? null;
    this.details = init.details ?? null;
  }
}

export function classifyFailure(status: number, code: string | null): ApiErrorKind {
  if (status === 401 || code === "SYS_1004") return "unauthorized";
  if (status === 403 || code === "SYS_1005") return "forbidden";
  if (status === 404) return "not_found";
  if (status === 409) return "conflict";
  if (status === 422 || code === "SYS_1001") return "validation";
  if (code === "SYS_1007") return "not_enabled";
  return "unavailable";
}

export function isApiError(value: unknown): value is ApiError {
  return value instanceof ApiError;
}

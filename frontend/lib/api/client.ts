/**
 * 类型化同源请求。只访问本站 `/api/v1`，令牌放在 Authorization header，
 * 不进入 URL、不使用 Cookie、不允许缓存与重定向。
 */
import type { z } from "zod";

import { ApiError, classifyFailure } from "./errors";
import { envelopeSchema } from "./schemas";

export const API_PREFIX = "/api/v1";

export interface RequestOptions {
  token: string;
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
}

function schemaVersionOf(data: unknown): string | null {
  if (data && typeof data === "object" && "schema_version" in data) {
    const value = (data as { schema_version: unknown }).schema_version;
    return typeof value === "string" ? value : null;
  }
  return null;
}

/** 解析信封并校验业务数据；任何结构偏差都显式失败。 */
export function parseEnvelope<T extends z.ZodType>(
  status: number,
  body: unknown,
  schema: T,
): z.infer<T> {
  const envelope = envelopeSchema.safeParse(body);
  if (!envelope.success) {
    throw new ApiError({
      kind: status >= 500 || status === 0 ? "unavailable" : "incompatible",
      status,
      message: "服务返回了无法识别的响应",
    });
  }
  const { code, message, data, trace_id: traceId, details } = envelope.data;
  if (status < 200 || status >= 300 || code !== "OK") {
    throw new ApiError({
      kind: classifyFailure(status, code),
      status,
      code,
      message,
      traceId: traceId ?? null,
      details: details ?? null,
    });
  }
  const parsed = schema.safeParse(data);
  if (!parsed.success) {
    const version = schemaVersionOf(data);
    throw new ApiError({
      kind: "incompatible",
      status,
      code,
      traceId: traceId ?? null,
      message: version
        ? `响应版本或结构与前端契约不符（${version}）`
        : "响应结构与前端契约不符",
      details: { issues: parsed.error.issues.slice(0, 5).map((issue) => issue.path.join(".")) },
    });
  }
  return parsed.data;
}

export async function apiGet<T extends z.ZodType>(
  path: string,
  schema: T,
  options: RequestOptions,
): Promise<z.infer<T>> {
  if (!path.startsWith("/") || path.includes("://")) {
    throw new Error("API 路径必须是同源相对路径");
  }
  const fetchImpl = options.fetchImpl ?? fetch;
  let response: Response;
  try {
    response = await fetchImpl(`${options.baseUrl ?? ""}${API_PREFIX}${path}`, {
      method: "GET",
      headers: { Accept: "application/json", Authorization: `Bearer ${options.token}` },
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: options.signal,
    });
  } catch (error) {
    if (options.signal?.aborted) {
      throw new ApiError({ kind: "aborted", message: "请求已取消" });
    }
    throw new ApiError({
      kind: "network",
      message: "无法连接服务",
      details: { cause: error instanceof Error ? error.name : "unknown" },
    });
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    if (options.signal?.aborted) {
      throw new ApiError({ kind: "aborted", message: "请求已取消" });
    }
    throw new ApiError({
      kind: response.status >= 500 ? "unavailable" : "incompatible",
      status: response.status,
      message: response.status >= 500 ? "服务暂不可用" : "服务返回了非 JSON 响应",
    });
  }
  return parseEnvelope(response.status, body, schema);
}

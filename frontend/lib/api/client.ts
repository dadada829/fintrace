/**
 * 类型化同源请求。只访问本站 `/api/v1`，令牌放在 Authorization header，
 * 不进入 URL、不允许缓存与重定向。上传材料交接可携带同源产品会话。
 */
import { z } from "zod";

import { ApiError, classifyFailure } from "./errors";
import { envelopeSchema } from "./schemas";

export const API_PREFIX = "/api/v1";

export interface RequestOptions {
  token: string;
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
  productSession?: boolean;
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
  return requestJson("GET", path, undefined, schema, options);
}

/**
 * 幂等写命令（创建/取消/恢复）。**不自动重试**：请求超时或响应丢失后，由调用方
 * 使用同一 `create_request_id`/`request_id` 重新提交或读取权威快照再决定界面状态。
 * 相同 request id 的重复提交由服务端按既有幂等协议收敛，不会重复执行。
 */
export async function apiPost<T extends z.ZodType>(
  path: string,
  body: unknown,
  schema: T,
  options: RequestOptions,
): Promise<z.infer<T>> {
  return requestJson("POST", path, body, schema, options);
}

async function requestJson<T extends z.ZodType>(
  method: "GET" | "POST",
  path: string,
  body: unknown,
  schema: T,
  options: RequestOptions,
): Promise<z.infer<T>> {
  if (!path.startsWith("/") || path.includes("://")) {
    throw new Error("API 路径必须是同源相对路径");
  }
  const fetchImpl = options.fetchImpl ?? fetch;
  const headers: Record<string, string> = {
    Accept: "application/json",
    Authorization: `Bearer ${options.token}`,
  };
  if (method === "POST") headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetchImpl(`${options.baseUrl ?? ""}${API_PREFIX}${path}`, {
      method,
      headers,
      body: method === "POST" ? JSON.stringify(body ?? {}) : undefined,
      cache: "no-store",
      credentials: options.productSession ? "same-origin" : "omit",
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
  let payload: unknown;
  try {
    payload = await response.json();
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
  return parseEnvelope(response.status, payload, schema);
}

/** 单段范围默认 4 MiB；服务端上限 8 MiB（source_reader.MAX_SOURCE_RANGE_BYTES）。 */
export const DEFAULT_RANGE_CHUNK_BYTES = 4 * 1024 * 1024;
/** 服务端单原件上限 64 MiB；客户端不偷偷读取更大的原件。 */
export const MAX_SOURCE_BYTES = 64 * 1024 * 1024;
const MAX_RANGE_CHUNK_BYTES = 8 * 1024 * 1024;

interface ContentRange {
  start: number;
  end: number;
  total: number;
}

function parseContentRange(value: string | null): ContentRange | null {
  const match = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(value?.trim() ?? "");
  if (!match) return null;
  const start = Number(match[1]);
  const end = Number(match[2]);
  const total = Number(match[3]);
  if (
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    !Number.isSafeInteger(total) ||
    start < 0 ||
    end < start ||
    total <= 0 ||
    end >= total
  ) {
    return null;
  }
  return { start, end, total };
}

async function discard(response: Response): Promise<void> {
  try {
    await response.body?.cancel();
  } catch {
    // 已关闭/已消费的流无法再取消；不掩盖原始错误。
  }
}

async function bytesError(response: Response, message: string): Promise<ApiError> {
  try {
    const body: unknown = await response.json();
    parseEnvelope(response.status, body, z.never());
  } catch (error) {
    if (error instanceof ApiError) return error;
  }
  return new ApiError({
    kind: response.status >= 500 ? "unavailable" : "incompatible",
    status: response.status,
    message,
  });
}

/**
 * 读取受保护的二进制原件。Authorization 只放在请求头；不构造带令牌的 URL，
 * 也不进入浏览器缓存。使用服务端既有单段 Range（默认 4 MiB/段），逐段拼装并
 * 核对 Content-Range、ETag、字节数和类型；取消时中止在途请求，不保留半成品。
 *
 * 服务端忽略 Range 返回 200 时按完整响应接受；仍受 64 MiB 上限约束。
 */
export async function apiGetBytes(
  path: string,
  options: RequestOptions,
  expectedType: string,
  chunkSize: number = DEFAULT_RANGE_CHUNK_BYTES,
): Promise<ArrayBuffer> {
  if (!path.startsWith("/") || path.includes("://")) {
    throw new Error("API 路径必须是同源相对路径");
  }
  if (!Number.isSafeInteger(chunkSize) || chunkSize < 1) {
    throw new Error("Range 分段大小必须是正整数");
  }
  const requestedChunk = Math.min(chunkSize, MAX_RANGE_CHUNK_BYTES);
  const fetchImpl = options.fetchImpl ?? fetch;
  const url = `${options.baseUrl ?? ""}${API_PREFIX}${path}`;
  const parts: Uint8Array[] = [];
  let offset = 0;
  let total: number | null = null;
  let etag: string | null = null;

  while (total === null || offset < total) {
    const end = total === null ? requestedChunk - 1 : Math.min(offset + requestedChunk - 1, total - 1);
    let response: Response;
    try {
      response = await fetchImpl(url, {
        method: "GET",
        headers: {
          Accept: expectedType,
          Authorization: `Bearer ${options.token}`,
          Range: `bytes=${offset}-${end}`,
        },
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

    if (!response.ok) {
      throw await bytesError(response, response.status >= 500 ? "服务暂不可用" : "无法读取原件");
    }
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.toLowerCase().startsWith(expectedType.toLowerCase())) {
      await discard(response);
      throw new ApiError({
        kind: "incompatible",
        status: response.status,
        message: "服务返回的原件类型与预期不符",
      });
    }
    const currentEtag = response.headers.get("etag");
    if (etag !== null && currentEtag !== etag) {
      await discard(response);
      throw new ApiError({
        kind: "conflict",
        status: response.status,
        message: "原件在分段读取过程中发生变化，已停止拼装；请重新加载。",
      });
    }
    if (etag === null) etag = currentEtag;

    if (response.status === 200) {
      if (offset !== 0) {
        await discard(response);
        throw new ApiError({ kind: "incompatible", message: "分段读取被意外重置为完整响应" });
      }
      const buffer = await response.arrayBuffer();
      if (buffer.byteLength > MAX_SOURCE_BYTES) {
        throw new ApiError({ kind: "validation", status: 413, message: "原件超过客户端读取上限" });
      }
      return buffer;
    }
    if (response.status !== 206) {
      await discard(response);
      throw new ApiError({
        kind: "incompatible",
        status: response.status,
        message: "原件分段响应状态非法",
      });
    }
    const range = parseContentRange(response.headers.get("content-range"));
    if (range === null) {
      await discard(response);
      throw new ApiError({ kind: "incompatible", message: "原件分段响应缺少有效 Content-Range" });
    }
    if (range.start !== offset) {
      await discard(response);
      throw new ApiError({ kind: "incompatible", message: "原件分段起点不连续" });
    }
    if (range.total > MAX_SOURCE_BYTES) {
      await discard(response);
      throw new ApiError({
        kind: "validation",
        status: 413,
        message: "原件超过客户端读取上限",
        details: { total: range.total, max_bytes: MAX_SOURCE_BYTES },
      });
    }
    if (range.end - range.start + 1 > requestedChunk) {
      await discard(response);
      throw new ApiError({ kind: "incompatible", message: "服务端返回的分段超过请求范围" });
    }
    if (total === null) total = range.total;
    else if (total !== range.total) {
      await discard(response);
      throw new ApiError({ kind: "conflict", message: "原件总长度在分段读取过程中发生变化" });
    }
    let buffer: ArrayBuffer;
    try {
      buffer = await response.arrayBuffer();
    } catch {
      if (options.signal?.aborted) {
        throw new ApiError({ kind: "aborted", message: "请求已取消" });
      }
      throw new ApiError({ kind: "network", message: "原件读取中断" });
    }
    if (buffer.byteLength !== range.end - range.start + 1) {
      throw new ApiError({ kind: "incompatible", message: "原件分段字节数与 Content-Range 不一致" });
    }
    parts.push(new Uint8Array(buffer));
    offset = range.end + 1;
  }

  if (total === null || offset !== total) {
    throw new ApiError({ kind: "incompatible", message: "原件分段未完整读取" });
  }
  const output = new Uint8Array(total);
  let cursor = 0;
  for (const part of parts) {
    output.set(part, cursor);
    cursor += part.byteLength;
  }
  return output.buffer;
}

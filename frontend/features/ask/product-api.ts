import { API_PREFIX } from "@/lib/api/client";

export class ProductError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export async function productApi<T>(path: string, method = "GET", body?: unknown, signal?: AbortSignal): Promise<T> {
  const multipart = body instanceof FormData;
  const response = await fetch(API_PREFIX + path, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "X-FinTrace-Answer-View": "1",
      ...(method === "GET" ? {} : { "X-FinTrace-Request": "1" }),
      ...(body === undefined || multipart ? {} : { "Content-Type": "application/json" }),
    },
    body: multipart ? body : body === undefined ? undefined : JSON.stringify(body),
    signal,
    redirect: "error",
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok || payload?.code !== "OK") {
    throw new ProductError(payload?.message || "服务暂不可用。", response.status);
  }
  return payload.data as T;
}

export function productPdf(docId: string, sha256: string, signal: AbortSignal) {
  return fetch(`${API_PREFIX}/product-documents/${encodeURIComponent(docId)}/source-pdf?${new URLSearchParams({ sha256 })}`, {
    credentials: "same-origin",
    cache: "no-store",
    signal,
  });
}

const apiPrefix = "/api/v1";

export class ProductError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export async function productApi<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(apiPrefix + path, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "X-FinTrace-Answer-View": "1",
      ...(method === "GET" ? {} : { "X-FinTrace-Request": "1" }),
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok || payload?.code !== "OK") {
    throw new ProductError(payload?.message || "服务暂不可用。", response.status);
  }
  return payload.data as T;
}

export function productPdf(docId: string, sha256: string, signal: AbortSignal) {
  return fetch(`${apiPrefix}/product-documents/${encodeURIComponent(docId)}/source-pdf?${new URLSearchParams({ sha256 })}`, {
    credentials: "same-origin",
    cache: "no-store",
    signal,
  });
}

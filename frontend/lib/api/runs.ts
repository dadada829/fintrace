import { apiGet, type RequestOptions } from "./client";
import { runListPageSchema, type RunListPage, type RunStatus } from "./schemas";

export const MAX_RUN_PAGE_SIZE = 100;

export interface ListRunsQuery {
  status?: RunStatus;
  cursor?: string | null;
  limit?: number;
}

/** GET /api/v1/p7/runs：服务端已按当前主体过滤可见范围。 */
export function listRuns(query: ListRunsQuery, options: RequestOptions): Promise<RunListPage> {
  const params = new URLSearchParams();
  if (query.status) params.set("status", query.status);
  if (query.cursor) params.set("cursor", query.cursor);
  const limit = Math.min(Math.max(query.limit ?? 50, 1), MAX_RUN_PAGE_SIZE);
  params.set("limit", String(limit));
  return apiGet(`/p7/runs?${params.toString()}`, runListPageSchema, options);
}

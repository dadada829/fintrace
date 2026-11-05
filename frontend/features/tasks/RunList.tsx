"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useMemo, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { ApiError, isApiError } from "@/lib/api/errors";
import { listRuns } from "@/lib/api/runs";
import { runStatusSchema, type RunStatus, type RunSummary } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { RUN_STATUS_LABELS, runKindLabel } from "@/lib/ui/labels";
import { stateForError, type ViewState } from "@/lib/ui/states";

import { RunTable } from "./RunTable";

const PAGE_SIZE = 100;
const KINDS = ["due_diligence", "linear_audit", "governed_tools"] as const;
type ReportFilter = "all" | "yes" | "no";

type Load =
  | { phase: "loading" }
  | { phase: "ready"; items: RunSummary[]; nextCursor: string | null }
  | { phase: "error"; state: ViewState; error: ApiError };

function asApiError(error: unknown): ApiError {
  return isApiError(error)
    ? error
    : new ApiError({ kind: "unavailable", message: "页面处理响应时出错" });
}

export function RunList() {
  const store = useSessionStore();
  const filterId = useId();
  const [status, setStatus] = useState<RunStatus | "">("");
  const [kind, setKind] = useState<string>("");
  const [reportFilter, setReportFilter] = useState<ReportFilter>("all");
  const [reloadKey, setReloadKey] = useState(0);
  // 结果绑定产生它的查询键；键变化（过滤/重试）时视为加载中，旧结果不再展示。
  const queryKey = `${status}|${kind}|${reportFilter}|${reloadKey}`;
  const reportAvailable =
    reportFilter === "all" ? undefined : reportFilter === "yes" ? true : false;
  const [result, setResult] = useState<{ key: string; load: Load } | null>(null);
  const [moreState, setMoreState] = useState<{
    key: string;
    busy: boolean;
    error: ApiError | null;
  } | null>(null);
  const load: Load = useMemo(
    () => (result?.key === queryKey ? result.load : { phase: "loading" }),
    [result, queryKey],
  );
  const more =
    moreState?.key === queryKey ? moreState : { key: queryKey, busy: false, error: null };
  const setLoad = useCallback(
    (update: Load | ((current: Load) => Load)) =>
      setResult((current) => {
        const base: Load = current?.key === queryKey ? current.load : { phase: "loading" };
        return { key: queryKey, load: typeof update === "function" ? update(base) : update };
      }),
    [queryKey],
  );
  const setMore = useCallback(
    (value: { busy: boolean; error: ApiError | null }) =>
      setMoreState({ key: queryKey, ...value }),
    [queryKey],
  );

  useEffect(() => {
    // 过滤条件变化或重试时重新从第一页读取；旧请求在清理时中止，迟到响应被丢弃。
    const controller = new AbortController();
    store
      .run(
        (session) =>
          listRuns(
            {
              status: status || undefined,
              kind: kind || undefined,
              reportAvailable,
              limit: PAGE_SIZE,
            },
            session,
          ),
        controller.signal,
      )
      .then((page) =>
        setLoad({ phase: "ready", items: page.items, nextCursor: page.next_cursor ?? null }),
      )
      .catch((error: unknown) => {
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) setLoad({ phase: "error", state, error: apiError });
      });
    return () => controller.abort();
  }, [store, status, kind, reportAvailable, setLoad]);

  const loadMore = useCallback(() => {
    if (load.phase !== "ready" || !load.nextCursor) return;
    const cursor = load.nextCursor;
    setMore({ busy: true, error: null });
    store
      .run((session) =>
        listRuns(
          {
            status: status || undefined,
            kind: kind || undefined,
            reportAvailable,
            cursor,
            limit: PAGE_SIZE,
          },
          session,
        ),
      )
      .then((page) => {
        setLoad((current) => {
          if (current.phase !== "ready" || current.nextCursor !== cursor) return current;
          const seen = new Set(current.items.map((item) => item.run_id));
          const appended = page.items.filter((item) => !seen.has(item.run_id));
          return {
            phase: "ready",
            items: [...current.items, ...appended],
            nextCursor: page.next_cursor ?? null,
          };
        });
        setMore({ busy: false, error: null });
      })
      .catch((error: unknown) => {
        const apiError = asApiError(error);
        if (apiError.kind !== "aborted") setMore({ busy: false, error: apiError });
      });
  }, [load, status, kind, reportAvailable, store, setLoad, setMore]);

  const retry = useCallback(() => setReloadKey((key) => key + 1), []);
  const kindId = `${filterId}-kind`;
  const reportId = `${filterId}-report`;

  return (
    <section className="tasks-page" aria-labelledby={`${filterId}-title`}>
      <div className="page-header">
        <div>
          <h1 id={`${filterId}-title`}>任务</h1>
          <p className="page-description">发起财务分析、跟踪进度，完成后在这里阅读报告。</p>
        </div>
        <div className="page-header__actions">
          <Link className="button button--primary" href="/tasks/new">
            创建任务
          </Link>
        </div>
      </div>

      <div className="filters task-filters" role="group" aria-label="筛选任务">
        <div className="filter-field">
          <label htmlFor={filterId}>执行状态</label>
          <select
            id={filterId}
            value={status}
            onChange={(event) => {
              const parsed = runStatusSchema.safeParse(event.target.value);
              setStatus(parsed.success ? parsed.data : "");
            }}
          >
            <option value="">全部</option>
            {runStatusSchema.options.map((value) => (
              <option key={value} value={value}>
                {RUN_STATUS_LABELS[value]}
              </option>
            ))}
          </select>
        </div>
        <div className="filter-field">
          <label htmlFor={kindId}>任务类型</label>
          <select id={kindId} value={kind} onChange={(event) => setKind(event.target.value)}>
            <option value="">全部</option>
            {KINDS.map((value) => (
              <option key={value} value={value}>
                {runKindLabel(value)}
              </option>
            ))}
          </select>
        </div>
        <div className="filter-field">
          <label htmlFor={reportId}>报告</label>
          <select
            id={reportId}
            value={reportFilter}
            onChange={(event) => {
              const value = event.target.value;
              setReportFilter(value === "yes" || value === "no" ? value : "all");
            }}
          >
            <option value="all">全部</option>
            <option value="yes">已发布报告</option>
            <option value="no">未发布报告</option>
          </select>
        </div>
        <button type="button" className="button" onClick={retry}>
          刷新
        </button>
      </div>

      {load.phase === "loading" ? <StatusView state="loading" /> : null}
      {load.phase === "error" ? (
        <StatusView
          state={load.state}
          detail={load.error.message}
          traceId={load.error.traceId}
          onRetry={retry}
        />
      ) : null}
      {load.phase === "ready" && load.items.length === 0 ? <StatusView state="empty" /> : null}
      {load.phase === "ready" && load.items.length > 0 ? (
        <>
          <p className="task-list-count" role="status">
            当前显示 {load.items.length} 个任务{load.nextCursor ? "，可继续加载" : ""}。
          </p>
          <RunTable items={load.items} statusLabels={RUN_STATUS_LABELS} />
          {more.error && stateForError(more.error) ? (
            <StatusView
              state={stateForError(more.error) ?? "unavailable"}
              detail={more.error.message}
              traceId={more.error.traceId}
              onRetry={loadMore}
            />
          ) : null}
          {load.nextCursor ? (
            <button
              type="button"
              className="button"
              onClick={loadMore}
              disabled={more.busy}
              aria-busy={more.busy}
            >
              {more.busy ? "加载中…" : "加载更多"}
            </button>
          ) : null}
        </>
      ) : null}
    </section>
  );
}

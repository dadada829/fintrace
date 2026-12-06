"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { ApiError, isApiError } from "@/lib/api/errors";
import { listRuns } from "@/lib/api/runs";
import type { RunStatus, RunSummary } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { formatDateTime } from "@/lib/ui/format";
import { reportReadAccessLabel, runKindLabel } from "@/lib/ui/labels";
import { stateForError } from "@/lib/ui/states";

import { RunStatusBadge } from "./RunStatusBadge";
import { TaskRun } from "./TaskRun";

const GROUPS = [
  { label: "全部", statuses: [undefined] },
  { label: "进行中", statuses: ["pending", "running"] },
  { label: "需处理", statuses: ["running", "failed", "canceled"] },
  { label: "已完成", statuses: ["succeeded"] },
] as const satisfies readonly { label: string; statuses: readonly (RunStatus | undefined)[] }[];

type Group = (typeof GROUPS)[number];

type Query = { status?: RunStatus; cursor?: string };
type Result = { key: string; items: RunSummary[]; queries: Query[] };

function mergeRows(previous: RunSummary[], next: RunSummary[]): RunSummary[] {
  const rows = new Map(previous.map((run) => [run.run_id, run]));
  for (const run of next) rows.set(run.run_id, run);
  return [...rows.values()].sort((a, b) => b.created_at.localeCompare(a.created_at) || b.run_id.localeCompare(a.run_id));
}

export function RunList() {
  const store = useSessionStore();
  const [group, setGroup] = useState<Group>(GROUPS[0]);
  const [revision, setRevision] = useState(0);
  const [selection, setSelection] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [failure, setFailure] = useState<{ key: string; error: ApiError } | null>(null);
  const [more, setMore] = useState<string | null>(null);
  const key = `${group.label}:${revision}`;
  const data = result?.key === key ? result : null;
  const error = failure?.key === key ? failure.error : null;
  const viewState = error ? stateForError(error) : null;
  const selected = data?.items.find((item) => item.run_id === selection) ?? data?.items[0];

  useEffect(() => {
    const controller = new AbortController();
    const statuses = group.statuses;
    void read(statuses.map((status) => ({ status })));
    async function read(queries: Query[]) {
      try {
        const page = await store.run((session) => fetchPages(queries, group, session), controller.signal);
        setResult({ key, ...page });
      } catch (cause) {
        if (!controller.signal.aborted) setFailure({ key, error: asApiError(cause) });
      }
    }
    return () => controller.abort();

  }, [store, group, key]);

  async function loadMore() {
    if (!data?.queries.length || more === key) return;
    setMore(key);
    setFailure(null);
    try {
      const page = await store.run((session) => fetchPages(data.queries, group, session));
      setResult((prior) => prior?.key === key ? {
        key,
        items: mergeRows(prior.items, page.items),
        queries: page.queries,
      } : prior);
    } catch (cause) {
      setFailure({ key, error: asApiError(cause) });
    } finally {
      setMore((prior) => prior === key ? null : prior);
    }
  }

  return (
    <section className="tasks-page" aria-labelledby="tasks-title">
      <header className="v1-page-header">
        <div>
          <p className="page-kicker">DUE DILIGENCE WORKSPACE</p>
          <h1 id="tasks-title">任务与报告</h1>
          <p className="page-description">跟踪尽调进度、处理异常，查看已交付的报告。</p>
        </div>
        <Link className="button button--primary" href="/tasks/new">＋ 创建尽调</Link>
      </header>
      <div className="task-workbench">
        <section className="panel task-list-panel" aria-labelledby="task-list-title">
          <header className="task-panel-header">
            <h2 id="task-list-title">尽调任务</h2>
            <div className="actions">
              {data ? <span className="badge badge--note">{data.items.length} 条</span> : null}
              <button type="button" className="button button--small" onClick={() => setRevision((value) => value + 1)}>刷新</button>
            </div>
          </header>
          <div className="task-view-switch" role="group" aria-label="按任务状态筛选">
            {GROUPS.map((option) => (
              <button type="button" className="button button--small" key={option.label} aria-pressed={group === option}
                onClick={() => { setGroup(option); setSelection(null); }}>{option.label}</button>
            ))}
          </div>
          <label className="task-search">
            <span className="visually-hidden">搜索公司、代码或财年</span>
            <input type="search" placeholder="搜索公司、代码或财年" disabled />
            <small className="muted">任务接口暂未提供公司、代码或财年查询。</small>
          </label>
          {!data && !error ? <StatusView state="loading" /> : null}
          {error && viewState ? <StatusView state={viewState} detail={error.message} traceId={error.traceId}
            onRetry={data ? loadMore : () => setRevision((value) => value + 1)} /> : null}
          {data && data.items.length === 0 ? (
            <p role="status" className="muted">{data.queries.length ? "已载入的记录暂无匹配，可继续加载。" : "没有匹配的尽调任务。"}</p>
          ) : null}
          <ul className="task-card-list">
            {data?.items.map((run) => (
              <li key={run.run_id}>
                <button className="task-card-row" type="button" aria-pressed={run.run_id === selected?.run_id}
                  onClick={() => setSelection(run.run_id)}>
                  <span className="task-glyph" aria-hidden="true">财</span>
                  <span><strong>{runKindLabel(run.kind)}</strong><small>{formatDateTime(run.created_at)} · {run.run_id.slice(0, 8)}</small></span>
                  <RunStatusBadge status={run.status} />
                  <small className="task-card-report">报告 · {reportReadAccessLabel(run.report_read_access)}</small>
                </button>
              </li>
            ))}
          </ul>
          {data?.queries.length ? <button type="button" className="button" disabled={more === key} onClick={() => void loadMore()}>
            {more === key ? "加载中…" : "加载更多"}
          </button> : null}
        </section>
        {selected ? <TaskRun key={selected.run_id} runId={selected.run_id} embedded /> : (
          <section className="panel task-empty-detail" aria-label="任务详情">
            <h2>交付概览</h2><p className="muted">选择任务后查看报告状态与执行进度。</p>
          </section>
        )}
      </div>
    </section>
  );
}

function asApiError(error: unknown): ApiError {
  return isApiError(error) ? error : new ApiError({ kind: "unavailable", message: "任务记录暂时无法读取。" });
}

async function fetchPages(queries: Query[], group: Group, session: Parameters<typeof listRuns>[1]) {
  const pages = await Promise.all(queries.map(async (query) => ({
    status: query.status,
    page: await listRuns({ ...query, kind: "due_diligence", limit: 40 }, session),
  })));
  return {
    items: mergeRows([], pages.flatMap(({ page }) => page.items).filter((run) =>
      group.label !== "需处理" || run.status !== "running" || run.workflow_phase === "suspended" || Boolean(run.cancel_requested_at),
    )),
    queries: pages.flatMap(({ page, status }) => page.next_cursor ? [{ status, cursor: page.next_cursor }] : []),
  };
}

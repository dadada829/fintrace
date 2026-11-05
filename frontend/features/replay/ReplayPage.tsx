"use client";

/**
 * F3 运行回放：冻结水位历史、全部尝试、费用与上下文审计。
 *
 * 回放只读取持久事件和只读投影；浏览、筛选、刷新、展开都不会启动 worker、
 * 供应商或工具。恢复任务仍从任务详情页的独立命令入口发起。
 */
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { ApiError, isApiError } from "@/lib/api/errors";
import {
  getReplayAttempts,
  getReplayPage,
  getRunCost,
  getStepContextAudits,
} from "@/lib/api/replay";
import { getRunSnapshot } from "@/lib/api/runs";
import type {
  ContextAudit,
  CostView,
  ReplayAttempt,
  ReplayPage,
  RunEvent,
  RunSnapshot,
} from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { eventDetail } from "@/lib/tasks/events";
import { formatTimestamp } from "@/lib/ui/format";
import {
  eventTypeLabel,
  reportReadAccessLabel,
  workflowPhaseLabel,
} from "@/lib/ui/labels";
import { stateForError, type ViewState } from "@/lib/ui/states";
import { RunStatusBadge } from "@/features/tasks/RunStatusBadge";

type Load<T> =
  | { phase: "loading" }
  | { phase: "ready"; value: T }
  | { phase: "error"; state: ViewState; error: ApiError };

function asApiError(error: unknown): ApiError {
  return isApiError(error)
    ? error
    : new ApiError({ kind: "unavailable", message: "处理响应时发生未知错误" });
}

function shortId(value: string): string {
  return value.slice(0, 8);
}

function ErrorView({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  const state = stateForError(error) ?? "unavailable";
  return (
    <StatusView
      state={state}
      detail={error.message}
      traceId={error.traceId}
      onRetry={onRetry}
    />
  );
}

function CurrentStatePanel({ snapshot }: { snapshot: RunSnapshot }) {
  return (
    <section className="panel" aria-labelledby="current-state-title">
      <h2 id="current-state-title">当前状态</h2>
      <p className="muted">这是 run 的当前值，不是某个历史水位的历史结论。</p>
      <dl className="kv">
        <div className="kv__item">
          <dt>状态</dt>
          <dd>
            <RunStatusBadge status={snapshot.status} />
          </dd>
        </div>
        <div className="kv__item">
          <dt>当前阶段</dt>
          <dd>
            {snapshot.workflow?.phase
              ? workflowPhaseLabel(snapshot.workflow.phase)
              : "未提供"}
          </dd>
        </div>
        <div className="kv__item">
          <dt>更新时间</dt>
          <dd>{formatTimestamp(snapshot.updated_at)}</dd>
        </div>
        <div className="kv__item">
          <dt>事件水位</dt>
          <dd>{snapshot.event_watermark}</dd>
        </div>
        <div className="kv__item">
          <dt>报告</dt>
          <dd>{reportReadAccessLabel(snapshot.report.read_access)}</dd>
        </div>
      </dl>
    </section>
  );
}

export function AttemptsPanel({
  load,
  watermark,
}: {
  load: Load<{
    attempts: ReplayAttempt[];
    incomplete: boolean;
    incomplete_reasons: string[];
    event_total: number;
  }>;
  watermark: number;
}) {
  return (
    <section className="panel" aria-labelledby="attempts-title">
      <h2 id="attempts-title">全部尝试</h2>
      <p className="muted">
        由冻结水位内的持久事件重建；失败后成功的尝试分别保留，不用当前步骤行覆盖历史。
      </p>
      {load.phase === "loading" ? <StatusView state="loading" /> : null}
      {load.phase === "error" ? <ErrorView error={load.error}  /> : null}
      {load.phase === "ready" && load.value.incomplete ? (
        <div className="notice notice--warning" role="status">
          <p>历史信息不完整：部分事件缺少可归属的尝试字段，未补造。</p>
          <ul className="plain-list">
            {load.value.incomplete_reasons.slice(0, 8).map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {load.phase === "ready" && load.value.attempts.length === 0 ? (
        <p className="muted">该冻结水位内没有可重建的步骤尝试。</p>
      ) : null}
      {load.phase === "ready" && load.value.attempts.length > 0 ? (
        <div className="table-scroll" role="region" aria-label="历史尝试" tabIndex={0}>
          <table className="table">
            <caption className="visually-hidden">
              冻结水位 {watermark} 内的全部步骤尝试
            </caption>
            <thead>
              <tr>
                <th scope="col">步骤</th>
                <th scope="col">尝试</th>
                <th scope="col">结果</th>
                <th scope="col">事件</th>
                <th scope="col">引用/错误</th>
                <th scope="col">时间</th>
              </tr>
            </thead>
            <tbody>
              {load.value.attempts.map((attempt) => (
                <tr key={`${attempt.step_id}-${attempt.attempt}`}>
                  <th scope="row">
                    {attempt.logical_step_id ?? "未提供"}
                    <div className="muted">
                      #{attempt.step_seq ?? "?"} · {shortId(attempt.step_id)}
                    </div>
                  </th>
                  <td>第 {attempt.attempt} 次</td>
                  <td>
                    <span className={`badge badge--${attempt.status}`}>{attempt.status}</span>
                    {!attempt.complete ? (
                      <span className="badge badge--note">不完整</span>
                    ) : null}
                  </td>
                  <td className="nowrap">
                    {attempt.event_ids.length > 0
                      ? `#${attempt.event_ids[0]}–#${attempt.event_ids.at(-1)}`
                      : "未提供"}
                  </td>
                  <td className="wrap">
                    {attempt.refs.length > 0 ? (
                      <div>引用 {attempt.refs.join("、")}</div>
                    ) : null}
                    {attempt.errors.length > 0 ? (
                      <div className="error-text">{attempt.errors.join("；")}</div>
                    ) : null}
                    {attempt.refs.length === 0 && attempt.errors.length === 0 ? "未提供" : null}
                  </td>
                  <td className="nowrap">
                    {attempt.started_at ? formatTimestamp(attempt.started_at) : "未提供"}
                    {attempt.finished_at ? ` → ${formatTimestamp(attempt.finished_at)}` : ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

export function CostPanel({ load }: { load: Load<CostView> }) {
  return (
    <section className="panel" aria-labelledby="cost-title">
      <h2 id="cost-title">费用与预算</h2>
      <p className="muted">
        预算上限、预留、已结算用量、实际费用和未知消费分列；金额保持后端十进制字符串，
        不同币种不合计，缺失价格或回执不补零。
      </p>
      {load.phase === "loading" ? <StatusView state="loading" /> : null}
      {load.phase === "error" ? <ErrorView error={load.error}  /> : null}
      {load.phase === "ready" ? (
        <>
          <h3>预算敞口</h3>
          <div className="table-scroll" role="region" aria-label="预算账本" tabIndex={0}>
            <table className="table">
              <caption className="visually-hidden">预算上限、结算、预留与可用量</caption>
              <thead>
                <tr>
                  <th scope="col">维度</th>
                  <th scope="col">上限</th>
                  <th scope="col">已结算</th>
                  <th scope="col">预留</th>
                  <th scope="col">可用</th>
                </tr>
              </thead>
              <tbody>
                {Object.keys(load.value.budget.limits)
                  .sort()
                  .map((dimension) => (
                    <tr key={dimension}>
                      <th scope="row">{dimension}</th>
                      <td>{load.value.budget.limits[dimension] ?? "未提供"}</td>
                      <td>{load.value.budget.spent[dimension] ?? "未提供"}</td>
                      <td>{load.value.budget.reserved[dimension] ?? "未提供"}</td>
                      <td>{load.value.budget.available[dimension] ?? "未提供"}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            未闭合引用 {load.value.budget.unknown_ref_count} 个；未知调用 {load.value.unknown_calls} 个。
          </p>

          <h3>币种费用</h3>
          {load.value.currency_totals.length === 0 ? (
            <p className="muted">没有可计算的币种费用；缺失价格/回执不补零。</p>
          ) : (
            <div className="cost-currency-list">
              {load.value.currency_totals.map((total) => (
                <div className="cost-currency" key={total.currency}>
                  <span className="cost-currency__code">{total.currency}</span>
                  <span className="cost-currency__amount">{total.computed_cost}</span>
                  <span className="muted">
                    {total.call_count} 次调用，{total.unknown_calls} 个未知
                  </span>
                </div>
              ))}
            </div>
          )}

          {load.value.calls.length > 0 ? (
            <>
              <h3>逐调用</h3>
              <div className="table-scroll" role="region" aria-label="逐调用费用" tabIndex={0}>
                <table className="table">
                  <caption className="visually-hidden">模型调用用量与费用</caption>
                  <thead>
                    <tr>
                      <th scope="col">步骤</th>
                      <th scope="col">状态</th>
                      <th scope="col">用量</th>
                      <th scope="col">费用</th>
                      <th scope="col">币种</th>
                      <th scope="col">说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {load.value.calls.map((call) => (
                      <tr key={`${call.ref}-${call.attempt_index}`}>
                        <th scope="row">
                          {call.logical_step_id}
                          <div className="muted">第 {call.attempt} 次尝试</div>
                        </th>
                        <td>{call.status}</td>
                        <td>
                          {call.usage.total_tokens != null
                            ? `${call.usage.total_tokens} tokens`
                            : "用量未提供"}
                          {call.usage.billable_tokens != null
                            ? `（计费 ${call.usage.billable_tokens}）`
                            : ""}
                        </td>
                        <td>{call.computed_cost ?? "未知"}</td>
                        <td>{call.currency ?? "未知"}</td>
                        <td className="wrap">
                          {call.cost_status === "computed"
                            ? "由冻结价格与已结算用量计算"
                            : call.cost_status === "unknown_price"
                              ? "缺适用价格，不估算"
                              : call.cost_status === "not_sent"
                                ? "未发送，无业务费用"
                                : (call.reason ?? "未知消费")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}

          {load.value.related_runs.length > 0 ? (
            <>
              <h3>跨 run 关联</h3>
              <ul className="plain-list">
                {load.value.related_runs.map((related) => (
                  <li key={related.run_id}>
                    <Link href={`/tasks/${related.run_id}`}>
                      {related.relationship === "source" ? "来源任务" : "执行任务"}{" "}
                      {shortId(related.run_id)}
                    </Link>{" "}
                    · {related.kind} · {related.status}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {load.value.cross_run_note ? (
            <p className="notice">{load.value.cross_run_note}</p>
          ) : null}
          {load.value.notes.length > 0 ? (
            <details className="diagnostics">
              <summary>费用口径说明</summary>
              <ul className="plain-list">
                {load.value.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </details>
          ) : null}
        </>
      ) : null}
    </section>
  );
}

function ContextAuditPanel({ snapshot, runId }: { snapshot: RunSnapshot; runId: string }) {
  const store = useSessionStore();
  const [selectedStep, setSelectedStep] = useState<string>("");
  const [audits, setAudits] = useState<Load<ContextAudit[]> | null>(null);
  const summary = snapshot.context_audit;
  const step = snapshot.steps.find((item) => item.step_id === selectedStep);

  const loadAudits = useCallback(async () => {
    if (!selectedStep) return;
    setAudits({ phase: "loading" });
    try {
      const page = await store.run((session) =>
        getStepContextAudits(runId, selectedStep, session),
      );
      setAudits({ phase: "ready", value: page.items });
    } catch (error: unknown) {
      const apiError = asApiError(error);
      if (apiError.kind === "not_found") {
        setAudits({ phase: "ready", value: [] });
        return;
      }
      const state = stateForError(apiError);
      if (state) setAudits({ phase: "error", state, error: apiError });
    }
  }, [runId, selectedStep, store]);

  return (
    <section className="panel" aria-labelledby="context-title">
      <h2 id="context-title">上下文审计</h2>
      {summary ? (
        <dl className="kv">
          <div className="kv__item">
            <dt>审计开关</dt>
            <dd>
              {summary.enabled == null
                ? "历史运行未登记"
                : summary.enabled
                  ? "已启用"
                  : "未启用"}
            </dd>
          </div>
          <div className="kv__item">
            <dt>策略版本</dt>
            <dd>{summary.policy_version ?? "未提供"}</dd>
          </div>
          <div className="kv__item">
            <dt>模板版本</dt>
            <dd>{summary.template_version ?? "未提供"}</dd>
          </div>
          <div className="kv__item">
            <dt>审计产物</dt>
            <dd>{summary.audit_count} 条</dd>
          </div>
        </dl>
      ) : null}
      <p className="muted">
        当前材料只做原文审计；没有 `compressed` 结果时不宣称启用了压缩或节省了费用。
      </p>
      <div className="filters">
        <label htmlFor="context-step">步骤</label>
        <select
          id="context-step"
          value={selectedStep}
          onChange={(event) => {
            setSelectedStep(event.target.value);
            setAudits(null);
          }}
        >
          <option value="">选择一个步骤</option>
          {snapshot.steps.map((item) => (
            <option key={item.step_id} value={item.step_id}>
              #{item.step_seq} {item.logical_step_id}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="button"
          disabled={!selectedStep || audits?.phase === "loading"}
          onClick={() => void loadAudits()}
        >
          加载该步骤审计
        </button>
      </div>
      {!selectedStep ? <p className="muted">详情按需加载，不一次读取全部审计产物。</p> : null}
      {audits?.phase === "loading" ? <StatusView state="loading" /> : null}
      {audits?.phase === "error" ? <ErrorView error={audits.error} onRetry={() => void loadAudits()} /> : null}
      {audits?.phase === "ready" && audits.value.length === 0 ? (
        <p className="muted">
          该步骤没有上下文审计记录（可能未启用，或该步骤不涉及模型请求）。
        </p>
      ) : null}
      {audits?.phase === "ready" && audits.value.length > 0 ? (
        <ul className="audit-list">
          {audits.value.map((audit: ContextAudit) => (
            <li key={`${audit.policy_version}-${audit.input_sha256}`} className="audit-item">
              <dl className="kv">
                <div className="kv__item">
                  <dt>结果</dt>
                  <dd>
                    {audit.status === "unchanged"
                      ? "原文审计（未压缩）"
                      : audit.status === "compressed"
                        ? "已压缩"
                        : audit.status === "fallback"
                          ? "回退原文"
                          : "已拒绝"}
                  </dd>
                </div>
                <div className="kv__item">
                  <dt>策略/模板</dt>
                  <dd>
                    {audit.policy_version} / {audit.template_version}
                  </dd>
                </div>
                <div className="kv__item">
                  <dt>字节</dt>
                  <dd>
                    {audit.before_bytes} → {audit.after_bytes}
                  </dd>
                </div>
                <div className="kv__item">
                  <dt>理论缩减</dt>
                  <dd>{audit.reduction_ratio}</dd>
                </div>
                <div className="kv__item">
                  <dt>Token 计数</dt>
                  <dd>
                    {audit.token_metrics_available
                      ? `${audit.before_tokens ?? "?"} → ${audit.after_tokens ?? "?"}`
                      : "未注入 tokenizer，不显示 token 节省"}
                  </dd>
                </div>
                <div className="kv__item">
                  <dt>受保护字段</dt>
                  <dd>{audit.protected_fields.length > 0 ? audit.protected_fields.join("、") : "未提供"}</dd>
                </div>
                <div className="kv__item">
                  <dt>删除片段</dt>
                  <dd>{audit.removed.length} 条</dd>
                </div>
              </dl>
              {audit.notes.length > 0 ? (
                <details className="diagnostics">
                  <summary>审计说明</summary>
                  <ul className="plain-list">
                    {audit.notes.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </details>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {step ? (
        <p className="muted">
          当前选择：第 {step.step_seq} 步 {step.logical_step_id}。
        </p>
      ) : null}
    </section>
  );
}

export function ReplayPage({ runId }: { runId: string }) {
  const store = useSessionStore();
  const [reloadKey, setReloadKey] = useState(0);
  const [typeFilter, setTypeFilter] = useState("");
  const [stepFilter, setStepFilter] = useState("");
  const [watermark, setWatermark] = useState<number | null>(null);
  const filterKey = `${typeFilter}|${stepFilter}|${reloadKey}`;
  const snapshotKey = String(reloadKey);
  const [snapshotResult, setSnapshotResult] = useState<{
    key: string;
    load: Load<RunSnapshot>;
  } | null>(null);
  const snapshotLoad: Load<RunSnapshot> =
    snapshotResult?.key === snapshotKey ? snapshotResult.load : { phase: "loading" };

  type HistoryValue = { page: ReplayPage; timeline: RunEvent[] };
  const [historyResult, setHistoryResult] = useState<{
    key: string;
    load: Load<HistoryValue>;
  } | null>(null);
  const historyLoad: Load<HistoryValue> =
    historyResult?.key === filterKey ? historyResult.load : { phase: "loading" };
  const page = historyLoad.phase === "ready" ? historyLoad.value.page : null;
  const timeline = historyLoad.phase === "ready" ? historyLoad.value.timeline : [];
  const [moreState, setMoreState] = useState<{
    key: string;
    busy: boolean;
    error: ApiError | null;
  }>({ key: "", busy: false, error: null });
  const moreBusy = moreState.key === filterKey && moreState.busy;
  const moreError = moreState.key === filterKey ? moreState.error : null;

  const attemptsKey = watermark == null ? "none" : String(watermark);
  const [attemptsResult, setAttemptsResult] = useState<{
    key: string;
    load: Load<{
      attempts: ReplayAttempt[];
      incomplete: boolean;
      incomplete_reasons: string[];
      event_total: number;
    }>;
  } | null>(null);
  const attemptsLoad =
    attemptsResult?.key === attemptsKey
      ? attemptsResult.load
      : ({ phase: "loading" } as const);

  const costKey = String(reloadKey);
  const [costResult, setCostResult] = useState<{ key: string; load: Load<CostView> } | null>(
    null,
  );
  const costLoad: Load<CostView> =
    costResult?.key === costKey ? costResult.load : { phase: "loading" };

  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => getRunSnapshot(runId, session), controller.signal)
      .then((snapshot) => {
        if (controller.signal.aborted) return;
        setSnapshotResult({ key: snapshotKey, load: { phase: "ready", value: snapshot } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) {
          setSnapshotResult({
            key: snapshotKey,
            load: { phase: "error", state, error: apiError },
          });
        }
      });
    return () => controller.abort();
  }, [runId, store, snapshotKey]);

  useEffect(() => {
    const controller = new AbortController();
    store
      .run(
        (session) =>
          getReplayPage(
            runId,
            {
              watermark,
              after: 0,
              limit: 100,
              type: typeFilter || null,
              stepId: stepFilter || null,
            },
            session,
          ),
        controller.signal,
      )
      .then((first) => {
        if (controller.signal.aborted) return;
        setWatermark(first.watermark);
        setHistoryResult({
          key: filterKey,
          load: { phase: "ready", value: { page: first, timeline: first.timeline } },
        });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) {
          setHistoryResult({ key: filterKey, load: { phase: "error", state, error: apiError } });
        }
      });
    return () => controller.abort();
    // filterKey 绑定过滤与重试；watermark 只在首次成功后设置，不参与重复请求。
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, store, filterKey]);

  useEffect(() => {
    if (watermark == null) return;
    const controller = new AbortController();
    store
      .run((session) => getReplayAttempts(runId, watermark, session), controller.signal)
      .then((attempts) => {
        if (controller.signal.aborted) return;
        setAttemptsResult({
          key: String(watermark),
          load: { phase: "ready", value: attempts },
        });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) {
          setAttemptsResult({
            key: String(watermark),
            load: { phase: "error", state, error: apiError },
          });
        }
      });
    return () => controller.abort();
  }, [runId, store, watermark]);

  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => getRunCost(runId, session), controller.signal)
      .then((cost) => {
        if (controller.signal.aborted) return;
        setCostResult({ key: costKey, load: { phase: "ready", value: cost } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) {
          setCostResult({ key: costKey, load: { phase: "error", state, error: apiError } });
        }
      });
    return () => controller.abort();
  }, [runId, store, costKey]);

  const loadMore = useCallback(async () => {
    if (!page?.next_cursor || moreBusy) return;
    setMoreState({ key: filterKey, busy: true, error: null });
    try {
      const next = await store.run((session) =>
        getReplayPage(
          runId,
          {
            cursor: page.next_cursor,
            limit: 100,
          },
          session,
        ),
      );
      setHistoryResult((current) => {
        if (current?.key !== filterKey || current.load.phase !== "ready") return current;
        const seen = new Set(current.load.value.timeline.map((item) => item.event_id));
        return {
          key: filterKey,
          load: {
            phase: "ready",
            value: {
              page: next,
              timeline: [
                ...current.load.value.timeline,
                ...next.timeline.filter((item) => !seen.has(item.event_id)),
              ],
            },
          },
        };
      });
      setMoreState({ key: filterKey, busy: false, error: null });
    } catch (error: unknown) {
      const apiError = asApiError(error);
      if (apiError.kind !== "aborted") {
        setMoreState({ key: filterKey, busy: false, error: apiError });
      } else {
        setMoreState({ key: filterKey, busy: false, error: null });
      }
    }
  }, [page, moreBusy, filterKey, runId, store]);

  const retry = useCallback(() => {
    setWatermark(null);
    setReloadKey((value) => value + 1);
  }, []);

  const snapshot = snapshotLoad.phase === "ready" ? snapshotLoad.value : null;
  const eventTypes = page?.event_types ?? [];

  return (
    <div className="replay-page">
      <nav className="breadcrumb" aria-label="位置">
        <Link href="/tasks">任务</Link>
        <span aria-hidden="true">/</span>
        <Link href={`/tasks/${runId}`}>任务详情</Link>
        <span aria-hidden="true">/</span>
        <span>运行回放</span>
      </nav>
      <div className="page-header">
        <h1>
          运行回放 <code title={runId}>{shortId(runId)}</code>
        </h1>
        <div className="page-header__actions">
          <Link className="button button--small" href={`/tasks/${runId}`}>
            返回任务详情
          </Link>
          <Link className="button button--small" href={`/approvals?run_id=${runId}`}>
            审批与签核
          </Link>
          {snapshot?.report.readable ? (
            <Link className="button button--small button--primary" href={`/reports/${runId}`}>
              阅读报告
            </Link>
          ) : null}
          <button type="button" className="button button--small" onClick={retry}>
            刷新历史
          </button>
        </div>
      </div>
      <p className="notice">
        回放只读取持久事件与只读投影；浏览、筛选、刷新和展开不会启动 worker、供应商或外部工具。
        恢复任务仍从任务详情页的独立命令入口发起。
      </p>

      {snapshotLoad.phase === "loading" ? <StatusView state="loading" /> : null}
      {snapshotLoad.phase === "error" ? (
        <ErrorView error={snapshotLoad.error} onRetry={retry} />
      ) : null}
      {snapshot ? <CurrentStatePanel snapshot={snapshot} /> : null}

      <section className="panel" aria-labelledby="history-title">
        <h2 id="history-title">历史事件</h2>
        <p className="muted">
          冻结水位 {watermark ?? "尚未确定"}；
          {page
            ? `已加载 ${timeline.length} / ${page.event_total} 条（当前页 ${page.timeline.length} 条）`
            : "正在读取第一页"}
          。事件顺序与身份来自服务端。
        </p>
        <div className="filters">
          <label htmlFor="replay-type">事件类型</label>
          <select
            id="replay-type"
            value={typeFilter}
            onChange={(event) => setTypeFilter(event.target.value)}
          >
            <option value="">全部</option>
            {eventTypes.map((value) => (
              <option key={value} value={value}>
                {eventTypeLabel(value)}
              </option>
            ))}
          </select>
          <label htmlFor="replay-step">步骤</label>
          <select
            id="replay-step"
            value={stepFilter}
            onChange={(event) => setStepFilter(event.target.value)}
          >
            <option value="">全部</option>
            {snapshot?.steps.map((step) => (
              <option key={step.step_id} value={step.step_id}>
                #{step.step_seq} {step.logical_step_id}
              </option>
            )) ?? null}
          </select>
        </div>
        {historyLoad.phase === "loading" ? <StatusView state="loading" /> : null}
        {historyLoad.phase === "error" ? (
          <ErrorView error={historyLoad.error} onRetry={retry} />
        ) : null}
        {timeline.length === 0 && historyLoad.phase === "ready" ? (
          <p className="muted">该过滤条件下没有事件。</p>
        ) : null}
        {timeline.length > 0 ? (
          <ol className="event-list event-list--tall">
            {timeline.map((event) => {
              const detail = eventDetail(event);
              return (
                <li className="event" key={event.event_id}>
                  <code className="event__id">#{event.event_id}</code>
                  <span className="event__type">{eventTypeLabel(event.type)}</span>
                  {detail ? <span className="event__detail">{detail}</span> : null}
                  <span className="event__time">{formatTimestamp(event.created_at)}</span>
                  {Object.keys(event.payload).length > 0 ? (
                    <details className="event__payload">
                      <summary>事件字段</summary>
                      <pre>{JSON.stringify(event.payload, null, 2)}</pre>
                    </details>
                  ) : null}
                </li>
              );
            })}
          </ol>
        ) : null}
        {moreError ? (
          <div className="notice notice--warning" role="alert">
            <p>{moreError.message}</p>
            <button type="button" className="button button--small" onClick={() => void loadMore()}>
              重试加载下一页
            </button>
          </div>
        ) : null}
        {page?.next_cursor ? (
          <button
            type="button"
            className="button"
            disabled={moreBusy}
            aria-busy={moreBusy}
            onClick={() => void loadMore()}
          >
            {moreBusy ? "加载中…" : "加载更早/后续事件"}
          </button>
        ) : (
          <p className="muted">已到冻结水位末尾；后续追加事件不会混入这次历史页。</p>
        )}
      </section>

      <AttemptsPanel load={attemptsLoad} watermark={watermark ?? 0} />
      <CostPanel load={costLoad} />
      {snapshot ? <ContextAuditPanel snapshot={snapshot} runId={runId} /> : null}
    </div>
  );
}

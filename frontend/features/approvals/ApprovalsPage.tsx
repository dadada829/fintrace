"use client";

/**
 * F3 审批页：工具动作许可与报告内容签核分开。
 *
 * 页面只提交后端既有决定/签核命令；按钮是否出现依据服务端返回的 `can_decide`
 * 与授权状态。POST 不自动重试，结果不确定时重新读取权威详情，不用本地状态
 * 把“已提交”显示成“已批准/已执行”。
 */
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import {
  decideApproval,
  getApproval,
  getSignoff,
  listApprovals,
  listSignoffs,
  submitSignoff,
  type ApprovalDecisionInput,
  type SignoffInput,
} from "@/lib/api/approvals";
import { ApiError, isApiError } from "@/lib/api/errors";
import type {
  ApprovalDetail,
  ApprovalSummary,
  SignoffDetail,
  SignoffSummary,
} from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { formatTimestamp } from "@/lib/ui/format";
import {
  approvalStatusLabel,
  riskLabel,
  signoffDecisionLabel,
  toolCallStatusLabel,
  toolLabel,
} from "@/lib/ui/labels";
import { stateForError, type ViewState } from "@/lib/ui/states";

type ListLoad =
  | { phase: "loading" }
  | { phase: "ready"; pending: ApprovalSummary[]; history: ApprovalSummary[] }
  | { phase: "error"; state: ViewState; error: ApiError };

type DetailLoad =
  | { phase: "idle" }
  | { phase: "loading" }
  | { phase: "ready"; detail: ApprovalDetail }
  | { phase: "error"; state: ViewState; error: ApiError };

type SignoffListLoad =
  | { phase: "loading" }
  | { phase: "ready"; items: SignoffSummary[] }
  | { phase: "error"; state: ViewState; error: ApiError };

type SignoffDetailLoad =
  | { phase: "idle" }
  | { phase: "loading" }
  | { phase: "ready"; detail: SignoffDetail }
  | { phase: "error"; state: ViewState; error: ApiError };

function asApiError(error: unknown): ApiError {
  return isApiError(error)
    ? error
    : new ApiError({ kind: "unavailable", message: "处理响应时发生未知错误" });
}

function shortId(value: string): string {
  return value.slice(0, 8);
}

function formatScope(scope: Record<string, unknown>): string {
  const entries = Object.entries(scope).filter(([, value]) => value !== null && value !== "");
  if (entries.length === 0) return "未提供";
  return entries.map(([key, value]) => `${key}: ${String(value)}`).join("；");
}

function outcomeMessage(status: string): string {
  if (status === "pending") return "决定已提交，服务端仍显示待决定；请刷新确认。";
  if (status === "approved") return "服务端已记录最终决定：已批准。";
  if (status === "denied") return "服务端已记录最终决定：已拒绝。";
  return `服务端已记录决定：${approvalStatusLabel(status)}。`;
}

/* ------------------------------ 工具动作许可 ------------------------------ */

function ApprovalDecisionForm({
  approval,
  blockers,
  onChanged,
}: {
  approval: ApprovalSummary;
  blockers: string[];
  onChanged: () => void;
}) {
  const store = useSessionStore();
  const [reason, setReason] = useState("");
  const [confirmTarget, setConfirmTarget] = useState("");
  const [pending, setPending] = useState<"approve" | "deny" | null>(null);
  const [requestId, setRequestId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const canSubmit = approval.can_decide && blockers.length === 0 && reason.trim().length > 0;
  const targetName =
    typeof approval.target_scope.name === "string" ? approval.target_scope.name : "";

  async function submit(decision: "approve" | "deny"): Promise<void> {
    if (pending || !canSubmit) return;
    const id = requestId ?? crypto.randomUUID();
    setRequestId(id);
    setPending(decision);
    setMessage(null);
    setError(null);
    const payload: ApprovalDecisionInput = {
      decision_request_id: id,
      expected_version: approval.expected_version,
      intent_sha256: approval.intent_sha256,
      decision,
      reason: reason.trim(),
      confirm_target: decision === "approve" ? confirmTarget.trim() || null : null,
    };
    try {
      const result = await store.run((session) => decideApproval(approval.approval_id, payload, session));
      setMessage(outcomeMessage(result.status));
      setRequestId(null);
      onChanged();
    } catch (caught) {
      const apiError = asApiError(caught);
      if (apiError.kind === "conflict") {
        setMessage("审批已过期、已被另一窗口处理或版本已变化；正在重新读取权威状态。");
        setRequestId(null);
        onChanged();
      } else if (apiError.kind === "network" || apiError.kind === "unavailable") {
        // 响应丢失：先用权威详情确认决定是否已经落库，不假定成功或失败。
        try {
          const fresh = await store.run((session) =>
            getApproval(approval.approval_id, session),
          );
          if (fresh.approval.status !== "pending") {
            setMessage(outcomeMessage(fresh.approval.status));
            setRequestId(null);
          } else {
            setMessage("决定未确认是否已提交；服务端仍显示待决定。可用同一请求身份重试。");
          }
          onChanged();
        } catch {
          setMessage("决定未确认是否已提交；请稍后刷新列表，不要当作已完成。");
        }
        setError(apiError);
      } else {
        setError(apiError);
      }
    } finally {
      setPending(null);
    }
  }

  if (!approval.can_decide) {
    return (
      <div className="notice">
        <p>当前审批不可由本页提交决定。</p>
        {blockers.length > 0 ? (
          <ul className="plain-list">
            {blockers.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        ) : null}
      </div>
    );
  }

  return (
    <form
      className="decision-form"
      onSubmit={(event) => {
        event.preventDefault();
        void submit("approve");
      }}
    >
      <label htmlFor={`reason-${approval.approval_id}`}>决定理由（必填）</label>
      <textarea
        id={`reason-${approval.approval_id}`}
        name="reason"
        rows={3}
        maxLength={2000}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        required
      />
      {approval.risk === "L3" ? (
        <>
          <label htmlFor={`confirm-${approval.approval_id}`}>
            破坏性动作确认目标名称：<code>{targetName || "未提供"}</code>
          </label>
          <input
            id={`confirm-${approval.approval_id}`}
            name="confirm_target"
            value={confirmTarget}
            onChange={(event) => setConfirmTarget(event.target.value)}
            autoComplete="off"
          />
        </>
      ) : null}
      <div className="actions">
        <button type="submit" className="button button--primary" disabled={!canSubmit || pending !== null}>
          {pending === "approve" ? "提交中…" : "批准"}
        </button>
        <button
          type="button"
          className="button"
          onClick={() => void submit("deny")}
          disabled={!canSubmit || pending !== null}
        >
          {pending === "deny" ? "提交中…" : "拒绝"}
        </button>
      </div>
      {message ? (
        <p className="notice" role="status">
          {message}
        </p>
      ) : null}
      {error ? (
        <div className="notice notice--warning" role="alert">
          <p>{error.message}</p>
          {error.traceId ? <p className="muted">追踪号 {error.traceId}</p> : null}
        </div>
      ) : null}
    </form>
  );
}

function ApprovalDetailPanel({
  approvalId,
  onChanged,
}: {
  approvalId: string;
  onChanged: () => void;
}) {
  const store = useSessionStore();
  const [reloadKey, setReloadKey] = useState(0);
  const key = `${approvalId}|${reloadKey}`;
  const [result, setResult] = useState<{ key: string; load: DetailLoad } | null>(null);
  const load: DetailLoad = result?.key === key ? result.load : { phase: "loading" };

  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => getApproval(approvalId, session), controller.signal)
      .then((detail) => {
        if (!controller.signal.aborted) setResult({ key, load: { phase: "ready", detail } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) setResult({ key, load: { phase: "error", state, error: apiError } });
      });
    return () => controller.abort();
  }, [approvalId, key, store]);

  const refresh = useCallback(() => setReloadKey((value) => value + 1), []);
  const changeAndRefresh = useCallback(() => {
    refresh();
    onChanged();
  }, [onChanged, refresh]);

  if (load.phase === "loading") return <StatusView state="loading" />;
  if (load.phase === "error") {
    return (
      <StatusView
        state={load.state}
        detail={load.error.message}
        traceId={load.error.traceId}
        onRetry={refresh}
      />
    );
  }
  if (load.phase !== "ready") return <StatusView state="loading" />;
  const { approval, call, history, decision_blockers } = load.detail;
  return (
    <div className="approval-detail">
      <dl className="kv">
        <div className="kv__item">
          <dt>动作</dt>
          <dd>{toolLabel(approval.tool)}</dd>
        </div>
        <div className="kv__item">
          <dt>风险</dt>
          <dd>{riskLabel(approval.risk)}</dd>
        </div>
        <div className="kv__item">
          <dt>执行状态</dt>
          <dd>{toolCallStatusLabel(approval.call_status)}</dd>
        </div>
        <div className="kv__item">
          <dt>调用版本</dt>
          <dd>v{approval.expected_version}</dd>
        </div>
        <div className="kv__item">
          <dt>审批期限</dt>
          <dd>{formatTimestamp(approval.expires_at)}</dd>
        </div>
        <div className="kv__item">
          <dt>调用截止</dt>
          <dd>
            {approval.call_deadline_at
              ? formatTimestamp(approval.call_deadline_at)
              : "未登记绝对截止"}
          </dd>
        </div>
        <div className="kv__item">
          <dt>预算范围</dt>
          <dd>{formatScope(approval.budget_scope)}</dd>
        </div>
        <div className="kv__item">
          <dt>资源范围</dt>
          <dd>{formatScope(approval.resource_scope)}</dd>
        </div>
        <div className="kv__item">
          <dt>目标</dt>
          <dd>{formatScope(approval.target_scope)}</dd>
        </div>
        {approval.report ? (
          <div className="kv__item">
            <dt>关联报告</dt>
            <dd>
              版本 {approval.report.signoff_version ?? "未提供"}；仅展示关联，不重复累加
            </dd>
          </div>
        ) : null}
      </dl>
      <p className="approval-impact">{approval.impact_summary}</p>
      <details className="diagnostics">
        <summary>技术详情</summary>
        <dl className="kv">
          <div className="kv__item">
            <dt>审批标识</dt>
            <dd>
              <code>{approval.approval_id}</code>
            </dd>
          </div>
          <div className="kv__item">
            <dt>调用标识</dt>
            <dd>
              <code>{call.call_id}</code>
            </dd>
          </div>
          <div className="kv__item">
            <dt>意图摘要</dt>
            <dd>
              <code title={approval.intent_sha256}>{approval.intent_sha256.slice(0, 16)}…</code>
            </dd>
          </div>
          <div className="kv__item">
            <dt>参数预览</dt>
            <dd>
              <code>{JSON.stringify(call.args_preview)}</code>
            </dd>
          </div>
        </dl>
      </details>

      <h4>历史决定（只读）</h4>
      <ol className="history-list">
        {history.map((item) => (
          <li key={item.approval_id}>
            <span className={`badge badge--${item.status}`}>{approvalStatusLabel(item.status)}</span>
            <span>第 {item.generation} 代</span>
            <span>{formatTimestamp(item.created_at)}</span>
            {item.decided_by ? <span>决定者 {item.decided_by}</span> : null}
            {item.reason ? <span className="history-list__reason">{item.reason}</span> : null}
          </li>
        ))}
      </ol>

      <h4>当前待办</h4>
      {approval.status === "pending" && !approval.is_expired ? (
        <ApprovalDecisionForm
          approval={approval}
          blockers={decision_blockers}
          onChanged={changeAndRefresh}
        />
      ) : (
        <p className="muted">
          {approval.is_expired
            ? "审批已过期；历史决定只读，不能在这里重新执行。"
            : "该审批已有终态；历史决定只读，不能在这里重新执行。"}
        </p>
      )}
    </div>
  );
}

/* ------------------------------ 报告内容签核 ------------------------------ */

function SignoffDecisionForm({
  item,
  blockers,
  onChanged,
}: {
  item: SignoffSummary;
  blockers: string[];
  onChanged: () => void;
}) {
  const store = useSessionStore();
  const [reason, setReason] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [requestId, setRequestId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const canSubmit =
    item.can_sign &&
    blockers.length === 0 &&
    item.bytes_sha256 != null &&
    reason.trim().length > 0;

  async function submit(decision: "approve" | "reject" | "withdraw"): Promise<void> {
    if (pending || !canSubmit || item.bytes_sha256 == null) return;
    const id = requestId ?? crypto.randomUUID();
    setRequestId(id);
    setPending(decision);
    setMessage(null);
    setError(null);
    const payload: SignoffInput = {
      request_id: id,
      expected_version: item.version,
      published_sha256: item.published_sha256,
      bytes_sha256: item.bytes_sha256,
      decision,
      reason: reason.trim(),
    };
    try {
      const result = await store.run((session) => submitSignoff(item.run_id, payload, session));
      setMessage(
        `服务端已记录内容${signoffDecisionLabel(result.decision)}（版本 v${result.version}）。`,
      );
      setRequestId(null);
      onChanged();
    } catch (caught) {
      const apiError = asApiError(caught);
      if (apiError.kind === "conflict") {
        setMessage("报告版本或签核状态已变化；正在重新读取权威状态。");
        setRequestId(null);
        onChanged();
      } else if (apiError.kind === "network" || apiError.kind === "unavailable") {
        try {
          const fresh = await store.run((session) => getSignoff(item.run_id, session));
          setMessage(
            fresh.item.latest
              ? `服务端当前签核结果：${signoffDecisionLabel(fresh.item.latest.decision)}。`
              : "签核未确认是否已提交；服务端尚未显示新决定。",
          );
          onChanged();
        } catch {
          setMessage("签核未确认是否已提交；请稍后刷新，不要当作已完成。");
        }
        setError(apiError);
      } else {
        setError(apiError);
      }
    } finally {
      setPending(null);
    }
  }

  if (!item.can_sign) {
    return (
      <div className="notice">
        <p>当前身份没有该报告的内容签核能力。</p>
        {blockers.length > 0 ? (
          <ul className="plain-list">
            {blockers.map((value) => (
              <li key={value}>{value}</li>
            ))}
          </ul>
        ) : null}
      </div>
    );
  }
  if (item.bytes_sha256 == null) {
    return <p className="notice notice--warning">缺少已核验报告字节摘要，不能签核。</p>;
  }

  return (
    <form
      className="decision-form"
      onSubmit={(event) => {
        event.preventDefault();
        void submit("approve");
      }}
    >
      <label htmlFor={`signoff-reason-${item.run_id}`}>签核理由（必填）</label>
      <textarea
        id={`signoff-reason-${item.run_id}`}
        rows={3}
        maxLength={2000}
        value={reason}
        onChange={(event) => setReason(event.target.value)}
        required
      />
      <div className="actions">
        <button type="submit" className="button button--primary" disabled={!canSubmit || pending !== null}>
          {pending === "approve" ? "提交中…" : "批准内容"}
        </button>
        <button
          type="button"
          className="button"
          disabled={!canSubmit || pending !== null}
          onClick={() => void submit("reject")}
        >
          {pending === "reject" ? "提交中…" : "拒绝内容"}
        </button>
        {item.current_decision === "approve" ? (
          <button
            type="button"
            className="button"
            disabled={!canSubmit || pending !== null}
            onClick={() => void submit("withdraw")}
          >
            {pending === "withdraw" ? "提交中…" : "撤回批准"}
          </button>
        ) : null}
      </div>
      {message ? (
        <p className="notice" role="status">
          {message}
        </p>
      ) : null}
      {error ? (
        <div className="notice notice--warning" role="alert">
          <p>{error.message}</p>
          {error.traceId ? <p className="muted">追踪号 {error.traceId}</p> : null}
        </div>
      ) : null}
    </form>
  );
}

function SignoffDetailPanel({ runId }: { runId: string }) {
  const store = useSessionStore();
  const [reloadKey, setReloadKey] = useState(0);
  const key = `${runId}|${reloadKey}`;
  const [result, setResult] = useState<{ key: string; load: SignoffDetailLoad } | null>(null);
  const load: SignoffDetailLoad = result?.key === key ? result.load : { phase: "loading" };

  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => getSignoff(runId, session), controller.signal)
      .then((detail) => {
        if (!controller.signal.aborted) setResult({ key, load: { phase: "ready", detail } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) setResult({ key, load: { phase: "error", state, error: apiError } });
      });
    return () => controller.abort();
  }, [runId, key, store]);

  const refresh = useCallback(() => setReloadKey((value) => value + 1), []);
  if (load.phase === "loading") return <StatusView state="loading" />;
  if (load.phase === "error") {
    return (
      <StatusView
        state={load.state}
        detail={load.error.message}
        traceId={load.error.traceId}
        onRetry={refresh}
      />
    );
  }
  if (load.phase !== "ready") return <StatusView state="loading" />;
  const { item, history, blockers } = load.detail;
  return (
    <div className="approval-detail">
      <dl className="kv">
        <div className="kv__item">
          <dt>报告版本</dt>
          <dd>v{item.version}</dd>
        </div>
        <div className="kv__item">
          <dt>当前签核</dt>
          <dd>
            {item.current_decision
              ? signoffDecisionLabel(item.current_decision)
              : "尚未签核"}
          </dd>
        </div>
        <div className="kv__item">
          <dt>可读取发布产物</dt>
          <dd>{item.can_read ? "是" : "否"}</dd>
        </div>
        <div className="kv__item">
          <dt>可内容签核</dt>
          <dd>{item.can_sign ? "是" : "否"}</dd>
        </div>
      </dl>
      <div className="actions">
        <Link className="button button--small" href={`/tasks/${item.run_id}`}>
          查看交付概览
        </Link>
        <Link className="button button--small" href={`/tasks/${item.run_id}/replay`}>
          历史只读回放
        </Link>
      </div>

      <h4>签核历史（只读）</h4>
      {history.length === 0 ? (
        <p className="muted">尚无签核决定。</p>
      ) : (
        <ol className="history-list">
          {history.map((row) => (
            <li key={row.decision_id}>
              <span className="badge badge--note">{signoffDecisionLabel(row.decision)}</span>
              <span>v{row.version}</span>
              <span>{formatTimestamp(row.created_at)}</span>
              <span>{row.actor_id}</span>
              <span className="history-list__reason">{row.reason}</span>
            </li>
          ))}
        </ol>
      )}

      <SignoffDecisionForm item={item} blockers={blockers} onChanged={refresh} />
    </div>
  );
}

/* --------------------------------- 页面 --------------------------------- */

export function ApprovalsPage() {
  const store = useSessionStore();
  const searchParams = useSearchParams();
  const runFilterParam = searchParams.get("run_id");
  const runFilter =
    runFilterParam && /^[0-9a-f-]{36}$/i.test(runFilterParam) ? runFilterParam : null;
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedApproval, setSelectedApproval] = useState<string | null>(null);
  const [selectedSignoff, setSelectedSignoff] = useState<string | null>(null);
  const listKey = `${runFilter ?? ""}|${reloadKey}`;
  const signoffKey = `${runFilter ?? ""}|${reloadKey}`;
  const [listResult, setListResult] = useState<{ key: string; load: ListLoad } | null>(null);
  const [signoffResult, setSignoffResult] = useState<{
    key: string;
    load: SignoffListLoad;
  } | null>(null);
  const listLoad: ListLoad =
    listResult?.key === listKey ? listResult.load : { phase: "loading" };
  const signoffLoad: SignoffListLoad =
    signoffResult?.key === signoffKey ? signoffResult.load : { phase: "loading" };

  useEffect(() => {
    const controller = new AbortController();
    store
      .run(
        (session) =>
          listApprovals(
            {
              statuses: ["pending", "approved", "denied", "expired", "invalidated"],
              runId: runFilter,
              limit: 100,
            },
            session,
          ),
        controller.signal,
      )
      .then((page) => {
        if (controller.signal.aborted) return;
        setListResult({
          key: listKey,
          load: {
            phase: "ready",
            pending: page.items.filter((item) => item.status === "pending"),
            history: page.items.filter((item) => item.status !== "pending"),
          },
        });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) setListResult({ key: listKey, load: { phase: "error", state, error: apiError } });
      });
    return () => controller.abort();
  }, [store, listKey, runFilter]);

  useEffect(() => {
    const controller = new AbortController();
    store
      .run(async (session) => {
        if (runFilter) {
          try {
            return [(await getSignoff(runFilter, session)).item];
          } catch (cause) {
            if (isApiError(cause) && cause.kind === "not_found") return [];
            throw cause;
          }
        }
        return (await listSignoffs({ limit: 100 }, session)).items;
      }, controller.signal)
      .then((items) => {
        if (controller.signal.aborted) return;
        setSignoffResult({
          key: signoffKey,
          load: {
            phase: "ready",
            items,
          },
        });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) {
          setSignoffResult({
            key: signoffKey,
            load: { phase: "error", state, error: apiError },
          });
        }
      });
    return () => controller.abort();
  }, [store, signoffKey, runFilter]);

  const refresh = useCallback(() => setReloadKey((value) => value + 1), []);

  return (
    <section className="approvals-page" aria-labelledby="approvals-title">
      <header className="v1-page-header">
        <div>
          <p className="page-kicker">GOVERNANCE</p>
          <h1 id="approvals-title">审批与签核</h1>
          <p>查看工具动作许可和已发布报告的人工签核状态。</p>
        </div>
        <div className="page-header__actions">
          <button type="button" className="button" onClick={refresh}>
            刷新
          </button>
        </div>
      </header>
      {runFilter ? (
        <p className="notice">
          当前只显示任务 <code>{shortId(runFilter)}</code> 的审批与签核。{" "}
          <Link href="/approvals">查看全部</Link>
        </p>
      ) : null}

      <div className="v1-two-panels approvals-panels">
      <section className="panel" aria-labelledby="tool-approvals-title">
        <header className="v1-panel-head"><h2 id="tool-approvals-title">工具动作许可</h2></header>
        <div className="v1-panel-body">
        <p className="muted">
          {listLoad.phase === "ready" ? `本页待办 ${listLoad.pending.length} 项。 ` : ""}
          决定理由必填。工具执行状态以调用回执为准。
        </p>
        {listLoad.phase === "loading" ? <StatusView state="loading" /> : null}
        {listLoad.phase === "error" ? (
          <StatusView
            state={listLoad.state}
            detail={listLoad.error.message}
            traceId={listLoad.error.traceId}
            onRetry={refresh}
          />
        ) : null}
        {listLoad.phase === "ready" && listLoad.pending.length === 0 && listLoad.history.length === 0 ? (
          <StatusView state="empty" detail="当前身份没有可见的工具动作审批。" />
        ) : null}
        {listLoad.phase === "ready" && listLoad.pending.length > 0 ? (
          <div className="table-scroll" role="region" aria-label="待处理审批" tabIndex={0}>
            <table className="table">
              <caption className="visually-hidden">当前待处理的工具动作许可</caption>
              <thead>
                <tr>
                  <th scope="col">动作</th>
                  <th scope="col">风险</th>
                  <th scope="col">关联任务</th>
                  <th scope="col">期限</th>
                  <th scope="col">状态</th>
                  <th scope="col">操作</th>
                </tr>
              </thead>
              <tbody>
                {listLoad.pending.map((item) => (
                  <tr key={item.approval_id}>
                    <th scope="row">
                      {toolLabel(item.tool)}
                      <div className="muted">{item.impact_summary}</div>
                    </th>
                    <td>{riskLabel(item.risk)}</td>
                    <td>
                      <Link href={`/tasks/${item.run_id}`}>{shortId(item.run_id)}</Link>
                    </td>
                    <td>
                      {item.is_expired ? (
                        <span className="badge badge--expired">已过期</span>
                      ) : (
                        formatTimestamp(item.expires_at)
                      )}
                    </td>
                    <td>
                      <span className={`badge badge--${item.status}`}>
                        {approvalStatusLabel(item.status)}
                      </span>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="button button--small"
                        aria-expanded={selectedApproval === item.approval_id}
                        onClick={() =>
                          setSelectedApproval((current) =>
                            current === item.approval_id ? null : item.approval_id,
                          )
                        }
                      >
                        {selectedApproval === item.approval_id ? "收起" : "查看并决定"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {selectedApproval && listLoad.phase === "ready" && listLoad.pending.some((item) => item.approval_id === selectedApproval) ? (
          <section className="approval-panel" aria-label="审批详情与决定">
            <ApprovalDetailPanel approvalId={selectedApproval} onChanged={refresh} />
          </section>
        ) : null}

        {listLoad.phase === "ready" && listLoad.history.length > 0 ? (
          <details className="task-disclosure approval-history">
            <summary>历史决定（{listLoad.history.length}）</summary>
            <div className="table-scroll" role="region" aria-label="历史审批">
              <table className="table">
                <caption className="visually-hidden">已处理的工具动作许可</caption>
                <thead>
                  <tr>
                    <th scope="col">动作</th>
                    <th scope="col">关联任务</th>
                    <th scope="col">状态</th>
                    <th scope="col">决定者</th>
                    <th scope="col">决定时间</th>
                    <th scope="col">理由</th>
                    <th scope="col">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {listLoad.history.map((item) => (
                    <tr key={item.approval_id}>
                      <th scope="row">{toolLabel(item.tool)}</th>
                      <td>
                        <Link href={`/tasks/${item.run_id}`}>{shortId(item.run_id)}</Link>
                      </td>
                      <td>
                        <span className={`badge badge--${item.status}`}>
                          {approvalStatusLabel(item.status)}
                        </span>
                      </td>
                      <td>{item.decided_by ?? "未提供"}</td>
                      <td>{item.decided_at ? formatTimestamp(item.decided_at) : "未提供"}</td>
                      <td className="wrap">{item.reason ?? "未提供"}</td>
                      <td>
                        <button
                          type="button"
                          className="button button--small"
                          aria-expanded={selectedApproval === item.approval_id}
                          onClick={() =>
                            setSelectedApproval((current) =>
                              current === item.approval_id ? null : item.approval_id,
                            )
                          }
                        >
                          查看历史
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {selectedApproval &&
            listLoad.history.some((item) => item.approval_id === selectedApproval) ? (
              <section className="approval-panel" aria-label="审批详情与历史">
                <ApprovalDetailPanel approvalId={selectedApproval} onChanged={refresh} />
              </section>
            ) : null}
          </details>
        ) : null}
        </div>
      </section>

      <section className="panel" aria-labelledby="signoffs-title">
        <header className="v1-panel-head"><h2 id="signoffs-title">报告内容签核</h2></header>
        <div className="v1-panel-body">
        <p className="muted">
          只对已发布报告的固定版本作内容决定；阅读与签核不依赖启用导出执行，也不会触发外部发送。
        </p>
        {signoffLoad.phase === "loading" ? <StatusView state="loading" /> : null}
        {signoffLoad.phase === "error" ? (
          <StatusView
            state={signoffLoad.state}
            detail={signoffLoad.error.message}
            traceId={signoffLoad.error.traceId}
            onRetry={refresh}
          />
        ) : null}
        {signoffLoad.phase === "ready" && signoffLoad.items.length === 0 ? (
          <StatusView state="empty" detail="当前身份没有可审阅或签核的报告。" />
        ) : null}
        {signoffLoad.phase === "ready" && signoffLoad.items.length > 0 ? (
          <div className="table-scroll" role="region" aria-label="报告签核列表" tabIndex={0}>
            <table className="table">
              <caption className="visually-hidden">当前身份有授权的报告</caption>
              <thead>
                <tr>
                  <th scope="col">任务</th>
                  <th scope="col">报告版本</th>
                  <th scope="col">当前签核</th>
                  <th scope="col">阅读</th>
                  <th scope="col">签核</th>
                  <th scope="col">操作</th>
                </tr>
              </thead>
              <tbody>
                {signoffLoad.items.map((item) => (
                  <tr key={item.run_id}>
                    <th scope="row">
                      <Link href={`/tasks/${item.run_id}`}>{shortId(item.run_id)}</Link>
                    </th>
                    <td>v{item.version}</td>
                    <td>
                      {item.current_decision
                        ? signoffDecisionLabel(item.current_decision)
                        : "尚未签核"}
                    </td>
                    <td>{item.can_read ? "可阅读" : "暂无阅读权限"}</td>
                    <td>{item.can_sign ? "可签核" : "暂无签核权限"}</td>
                    <td>
                      <button
                        type="button"
                        className="button button--small"
                        aria-expanded={selectedSignoff === item.run_id}
                        onClick={() =>
                          setSelectedSignoff((current) =>
                            current === item.run_id ? null : item.run_id,
                          )
                        }
                      >
                        {selectedSignoff === item.run_id ? "收起" : "查看签核"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {selectedSignoff ? (
          <section className="approval-panel signoff-panel" aria-label="报告签核详情">
            <SignoffDetailPanel runId={selectedSignoff} />
          </section>
        ) : null}
        </div>
      </section>
      </div>
    </section>
  );
}

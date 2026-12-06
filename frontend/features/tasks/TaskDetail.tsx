"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { isApiError } from "@/lib/api/errors";
import { fetchReport } from "@/lib/api/reports";
import type { RunSnapshot } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { parseReportPayload, type ReportPayloadView } from "@/lib/reports/payload";
import { summarizeReport } from "@/lib/reports/summary";
import { actionAvailability, type CommandOutcome } from "@/lib/tasks/command-state";
import type { LiveState } from "@/lib/tasks/live";
import { reportReadAccessLabel, stepStatusLabel } from "@/lib/ui/labels";

import { BudgetPanel } from "./BudgetPanel";
import { EventTimeline } from "./EventTimeline";
import { LiveIndicator } from "./LiveIndicator";
import { RunActions } from "./RunActions";
import { StepsTable } from "./StepsTable";
import { TaskHeader } from "./TaskHeader";
import { WorkflowPanel } from "./WorkflowPanel";

type Delivery = { phase: "loading" } | { phase: "error"; message: string } | { phase: "ready"; payload: ReportPayloadView };

const PHASES = ["来源", "事实", "勾稽", "同业", "筛查", "证据", "排序", "报告"] as const;

export function TaskDetail({
  state,
  onReconnect,
  onCancel,
  onResume,
  embedded = false,
}: {
  state: LiveState;
  onReconnect: () => void;
  onCancel: () => Promise<CommandOutcome>;
  onResume: (requestId: string, expectedVersion: number) => Promise<CommandOutcome>;
  embedded?: boolean;
}) {
  const store = useSessionStore();
  const [view, setView] = useState<"delivery" | "execution">("delivery");
  const [result, setResult] = useState<{ key: string; delivery: Delivery } | null>(null);
  const [revision, setRevision] = useState(0);
  const snapshot = state.snapshot;
  const runId = snapshot?.run_id;
  const publishedHash = snapshot?.report.published_sha256;
  const shouldRead = snapshot?.status === "succeeded" && snapshot.report.readable;
  const key = `${runId}:${publishedHash}:${snapshot?.report.grant_version}:${revision}`;
  const confirmed = shouldRead ? result?.key === key ? result.delivery : { phase: "loading" as const } : null;

  useEffect(() => {
    if (!shouldRead || !runId) return;
    const controller = new AbortController();
    store.run((session) => fetchReport(runId, session), controller.signal).then((report) => {
      if (controller.signal.aborted) return;
      if (report.source_run_id !== runId || (publishedHash && report.published_sha256 !== publishedHash)) {
        throw new Error("发布版本与任务快照不一致，请刷新任务状态。");
      }
      try {
        setResult({ key, delivery: { phase: "ready", payload: parseReportPayload(report.payload) } });
      } catch {
        setResult({ key, delivery: { phase: "error", message: "已发布产物的内容结构暂不可读。请联系管理员核对发布版本。" } });
      }
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setResult({ key, delivery: { phase: "error", message: isApiError(error) && [403, 404].includes(error.status ?? 0)
        ? "当前身份无法读取发布版本，请核对报告授权。"
        : "暂时无法确认发布版本，请重试。" } });
    });
    return () => controller.abort();
  }, [store, shouldRead, runId, publishedHash, key]);

  if (!snapshot) return null;
  const access = actionAvailability(snapshot);
  const subject = confirmed?.phase === "ready" ? confirmed.payload.report.analysis_scope.subject_name?.name : null;

  return (
    <section className="panel task-detail" aria-label="任务详情">
      {!embedded ? <nav className="breadcrumb" aria-label="位置"><Link href="/tasks">任务与报告</Link><span>任务详情</span></nav> : null}
      <TaskHeader snapshot={snapshot} subject={subject} embedded={embedded} />
      <div className="task-view-switch" role="group" aria-label="任务详情视图">
        <button type="button" className="button button--small" aria-pressed={view === "delivery"} onClick={() => setView("delivery")}>交付概览</button>
        <button type="button" className="button button--small" aria-pressed={view === "execution"} onClick={() => setView("execution")}>执行明细</button>
      </div>
      <div className="task-detail-body">
        {view === "delivery" ? (
          <>
            <DeliveryOverview snapshot={snapshot} delivery={confirmed} onRetry={() => setRevision((value) => value + 1)} />
            <dl className="task-delivery-meta">
              <div><dt>任务执行</dt><dd>{snapshot.status === "succeeded" ? "已完成" : snapshot.status === "failed" ? "失败" : snapshot.status === "canceled" ? "已取消" : "等待执行结果"}</dd></div>
              <div><dt>报告状态</dt><dd>{reportReadAccessLabel(snapshot.report.read_access)}</dd></div>
              <div><dt>人工签核</dt><dd><Link href={`/approvals?run_id=${runId}#signoffs-title`}>查看签核</Link></dd></div>
            </dl>
            <div className="task-delivery-links">
              <button type="button" className="button button--small" onClick={() => setView("execution")}>查看阶段和事件</button>
              <Link className="button button--small" href={`/tasks/${runId}/replay`}>历史只读回放</Link>
              {embedded ? <Link className="button button--small" href={`/tasks/${runId}`}>独立任务页</Link> : null}
            </div>
          </>
        ) : (
          <div className="task-execution">
            {snapshot.kind === "due_diligence" ? <DiligencePhases snapshot={snapshot} /> : null}
            <LiveIndicator state={state} onReconnect={onReconnect} />
            <WorkflowPanel workflow={snapshot.workflow} />
            <StepsTable steps={snapshot.steps} />
            <EventTimeline events={state.events} watermark={state.watermark} historyLimitReached={state.historyLimitReached} />
          </div>
        )}
        {snapshot.consumption_stopped ? <p className="notice notice--warning">服务端已停止该任务的预算消耗。</p> : null}
        {state.phase === "stopped" && state.stopReason !== "terminal" && view === "delivery" ? (
          <LiveIndicator state={state} onReconnect={onReconnect} />
        ) : null}
        {access.cancel || access.resume ? (
          <details className="task-disclosure">
            <summary>任务操作</summary>
            <RunActions snapshot={snapshot} onCancel={onCancel} onResume={onResume} onRefresh={onReconnect} />
          </details>
        ) : null}
        <details className="task-disclosure">
          <summary>用量与预算</summary>
          <BudgetPanel snapshot={snapshot} />
        </details>
      </div>
    </section>
  );
}

export function DeliveryOverview({ snapshot, delivery, onRetry }: {
  snapshot: RunSnapshot;
  delivery: Delivery | null;
  onRetry?: () => void;
}) {
  const payload = snapshot.status === "succeeded" && snapshot.report.readable && delivery?.phase === "ready" ? delivery.payload : null;
  const reader = payload?.reader;
  const coverage = payload ? summarizeReport(payload.report) : null;
  const failedStep = snapshot.steps.filter((step) => step.status === "failed").at(-1);
  const title = reader
    ? coverage?.unassessedItems ? "报告已发布，部分检查未评估" : "报告已发布"
    : payload ? "已发布规则底稿 · 未交付模型正文"
    : delivery?.phase === "loading" ? "正在核对发布产物"
    : delivery?.phase === "error" ? "发布产物暂不可读"
    : snapshot.status === "failed" ? "任务未完成，正文尚未发布"
    : snapshot.status === "canceled" ? "任务已取消"
    : snapshot.status === "succeeded" ? "任务已完成" : "报告尚未交付";

  return (
    <section className="task-delivery" aria-label="交付概览" data-issue={snapshot.status === "failed" || delivery?.phase === "error"}>
      <p className="page-kicker">REPORT DELIVERY</p>
      <h3>{title}</h3>
      <p>{delivery?.phase === "error" ? delivery.message
        : coverage ? `已核实发现 ${coverage.findings} 条，${coverage.unassessedItems} 个期间检查项未评估。`
        : snapshot.status === "failed" ? failedStep?.error ?? "请在执行明细查看服务端记录。"
        : reportReadAccessLabel(snapshot.report.read_access)}</p>
      {reader ? <Link className="button button--primary" href={`/reports/${snapshot.run_id}`}>打开报告</Link> : null}
      {payload && !reader ? <Link className="button" href={`/reports/${snapshot.run_id}`}>查看规则底稿</Link> : null}
      {delivery?.phase === "error" && onRetry ? <button className="button" type="button" onClick={onRetry}>重试读取</button> : null}
    </section>
  );
}

function DiligencePhases({ snapshot }: { snapshot: RunSnapshot }) {
  // The fixed initial P5 plan materializes local steps in this order. Later steps may be evidence revisions.
  const local = snapshot.steps.filter((step) => step.operation === "p5.local@2").sort((a, b) => a.step_seq - b.step_seq);
  const initial = local.length >= PHASES.length ? local.slice(0, PHASES.length) : [];
  return (
    <section className="panel" aria-label="P5 阶段">
      <h3>尽调阶段</h3>
      <ol className="diligence-phases">
        {PHASES.map((label, index) => {
          const step = initial[index];
          return <li key={label} aria-current={step?.status === "running" ? "step" : undefined} data-status={step?.status}>
            <strong>{label}</strong>
            <small>{step ? stepStatusLabel(step.status) : "等待阶段记录"}</small>
          </li>;
        })}
      </ol>
      <p className="muted">阶段完成仅代表执行到达检查点。规则覆盖以报告中的逐项记录为准。</p>
    </section>
  );
}

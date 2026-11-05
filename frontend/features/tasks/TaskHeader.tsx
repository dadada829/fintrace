import Link from "next/link";

import type { RunSnapshot } from "@/lib/api/schemas";
import { formatTimestamp } from "@/lib/ui/format";
import { reportReadAccessLabel, runKindLabel, workflowPhaseLabel } from "@/lib/ui/labels";

import { RunStatusBadge } from "./RunStatusBadge";

/**
 * 任务身份与当前状态。报告入口与状态严格按快照里的发布/个人读取状态显示，
 * 未发布、未登记、无授权或已撤权时不给出会失败的链接。
 */
export function TaskHeader({ snapshot }: { snapshot: RunSnapshot }) {
  const shortId = snapshot.run_id.slice(0, 8);
  const terminal = ["succeeded", "failed", "canceled"].includes(snapshot.status);
  const waitingForCall = !terminal && snapshot.workflow?.block_reason === "unconfirmed_calls";
  return (
    <header className="task-head">
      <div className="task-head__title">
        <h1>
          {runKindLabel(snapshot.kind)}任务
        </h1>
        <RunStatusBadge status={snapshot.status} />
        {waitingForCall ? <span className="badge badge--warning">等待调用核对</span> : null}
        {snapshot.cancel_requested_at && snapshot.status !== "canceled" ? (
          <span className="badge badge--note">已登记取消</span>
        ) : null}
      </div>

      <p className="task-outcome">
        {snapshot.status === "succeeded"
          ? snapshot.report.readable
            ? "分析任务已完成，报告可阅读。具体覆盖范围与待补材料请查看报告说明。"
            : "任务执行已完成。报告是否发布及读取权限见下方说明。"
          : snapshot.status === "failed"
            ? "本次任务未能完成。请展开执行详情查看原因，或联系管理员处理。"
            : snapshot.status === "canceled"
              ? "任务已取消。尚未发布的结果不会作为报告提供。"
              : snapshot.workflow?.phase
                ? `当前进度：${workflowPhaseLabel(snapshot.workflow.phase)}。完成后可在此查看报告是否可读。`
                : "正在等待任务进度，请稍候。"}
      </p>
      {waitingForCall ? (
        <p className="status status--warning" role="status">
          模型调用结果尚未确认，任务正在等待核对，报告尚未生成。相关额度仍为预留，
          不是已确认用量。请联系管理员核对，避免重复创建同一任务。
        </p>
      ) : null}
      <div className="task-head__links">
        {snapshot.report.readable ? (
          <Link className="button button--primary" href={`/reports/${snapshot.run_id}`}>
            阅读已发布报告
          </Link>
        ) : <span className="muted">报告：{reportReadAccessLabel(snapshot.report.read_access)}</span>}
        <Link className="button" href={`/tasks/${snapshot.run_id}/replay`}>运行回放</Link>
        <Link className="button" href={`/approvals?run_id=${snapshot.run_id}`}>审批与签核</Link>
      </div>

      <details className="task-metadata">
        <summary>任务信息 · {shortId}</summary>
        <dl className="kv">
        <div className="kv__item">
          <dt>类型</dt>
          <dd>{runKindLabel(snapshot.kind)}</dd>
        </div>
        <div className="kv__item">
          <dt>创建时间</dt>
          <dd>
            <time dateTime={snapshot.created_at} title={snapshot.created_at}>
              {formatTimestamp(snapshot.created_at)}
            </time>
          </dd>
        </div>
        <div className="kv__item">
          <dt>更新时间</dt>
          <dd>
            <time dateTime={snapshot.updated_at} title={snapshot.updated_at}>
              {formatTimestamp(snapshot.updated_at)}
            </time>
          </dd>
        </div>
        <div className="kv__item">
          <dt>结束时间</dt>
          <dd>
            {snapshot.finished_at ? (
              <time dateTime={snapshot.finished_at} title={snapshot.finished_at}>
                {formatTimestamp(snapshot.finished_at)}
              </time>
            ) : (
              <span className="muted">尚未结束</span>
            )}
          </dd>
        </div>
        {snapshot.trace_id ? (
          <div className="kv__item">
            <dt>追踪号</dt>
            <dd>
              <code title={snapshot.trace_id}>{snapshot.trace_id}</code>
            </dd>
          </div>
        ) : null}
        <div className="kv__item">
          <dt>报告</dt>
          <dd>
            {snapshot.report.readable ? (
              <Link className="button button--small" href={`/reports/${snapshot.run_id}`}>
                阅读已发布报告
                {snapshot.report.version != null ? ` v${snapshot.report.version}` : ""}
              </Link>
            ) : (
              <span className="muted">
                {reportReadAccessLabel(snapshot.report.read_access)}
              </span>
            )}
          </dd>
        </div>
        </dl>
      </details>

      {snapshot.consumption_stopped ? (
        <p className="notice notice--warning">服务端已停止该任务的预算消耗。</p>
      ) : null}
      {snapshot.lease_held && !terminal ? (
        <p className="notice">系统正在处理此任务，可用的取消或恢复操作见下方。</p>
      ) : null}
    </header>
  );
}

import Link from "next/link";

import type { CommandOutcome } from "@/lib/tasks/command-state";
import type { LiveState } from "@/lib/tasks/live";

import { BudgetPanel } from "./BudgetPanel";
import { EventTimeline } from "./EventTimeline";
import { LiveIndicator } from "./LiveIndicator";
import { RunActions } from "./RunActions";
import { StepsTable } from "./StepsTable";
import { TaskHeader } from "./TaskHeader";
import { WorkflowPanel } from "./WorkflowPanel";

/**
 * 任务详情：身份/状态、业务阶段与步骤、预算、事件与写命令。
 * 所有数据来自快照与持久事件；断线时保留最后同步内容并标注时效。
 */
export function TaskDetail({
  state,
  onReconnect,
  onCancel,
  onResume,
}: {
  state: LiveState;
  onReconnect: () => void;
  onCancel: () => Promise<CommandOutcome>;
  onResume: (requestId: string, expectedVersion: number) => Promise<CommandOutcome>;
}) {
  const snapshot = state.snapshot;
  if (!snapshot) return null;
  return (
    <div className="task-detail">
      <nav className="breadcrumb" aria-label="位置">
        <Link href="/tasks">任务</Link>
        <span aria-hidden="true">/</span>
        <span>任务详情</span>
      </nav>

      <TaskHeader snapshot={snapshot} />
      <LiveIndicator state={state} onReconnect={onReconnect} />

      {!["succeeded", "failed", "canceled"].includes(snapshot.status) ? (
        <RunActions
          snapshot={snapshot}
          onCancel={onCancel}
          onResume={onResume}
          onRefresh={onReconnect}
        />
      ) : null}
      <details className="task-disclosure">
        <summary>用量与预算</summary>
        <BudgetPanel snapshot={snapshot} />
      </details>
      <details className="task-disclosure" open={snapshot.status === "failed" ? true : undefined}>
        <summary>执行详情与事件记录</summary>
        <div className="detail-grid">
        <WorkflowPanel workflow={snapshot.workflow} />
        <StepsTable steps={snapshot.steps} />
        <EventTimeline
          events={state.events}
          watermark={state.watermark}
          historyLimitReached={state.historyLimitReached}
        />
        </div>
      </details>
    </div>
  );
}

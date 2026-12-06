import type { RunSnapshot } from "@/lib/api/schemas";
import { formatDateTime } from "@/lib/ui/format";

import { RunStatusBadge } from "./RunStatusBadge";
import { runKindLabel, workflowPhaseLabel } from "@/lib/ui/labels";

export function TaskHeader({ snapshot, subject, embedded }: {
  snapshot: RunSnapshot;
  subject?: string | null;
  embedded?: boolean;
}) {
  const Heading = embedded ? "h2" : "h1";
  const terminal = ["succeeded", "failed", "canceled"].includes(snapshot.status);
  const waitingForCall = !terminal && snapshot.workflow?.block_reason === "unconfirmed_calls";

  return (
    <header className="task-panel-header">
      <div>
        <p className="page-kicker">TASK DETAIL</p>
        <Heading>{subject ? `${subject} · ${runKindLabel(snapshot.kind)}` : `${runKindLabel(snapshot.kind)}任务`}</Heading>
        <p className="muted task-heading-meta">
          {formatDateTime(snapshot.created_at)} · 任务 {snapshot.run_id.slice(0, 8)}
          {!terminal && snapshot.workflow?.phase ? ` · ${workflowPhaseLabel(snapshot.workflow.phase)}` : ""}
        </p>
        {waitingForCall ? (
          <p className="status status--warning" role="status">
            等待调用核对。报告尚未发布，预留额度不是已确认用量。请联系管理员核对，避免重复创建同一任务。
          </p>
        ) : null}
      </div>
      <div>
        <RunStatusBadge status={snapshot.status} />
        {snapshot.cancel_requested_at && snapshot.status !== "canceled"
          ? <span className="badge badge--note">已登记取消</span> : null}
      </div>
    </header>
  );
}

import Link from "next/link";

import type { RunStatus, RunSummary } from "@/lib/api/schemas";
import { formatDateTime } from "@/lib/ui/format";
import { reportReadAccessLabel, runKindLabel, workflowPhaseLabel } from "@/lib/ui/labels";

/**
 * 只展示接口实际提供的字段；企业/期间等业务元数据接口尚未提供（F0 缺口 B-01）。
 * 已发布报告通过 `/reports/{runId}` 进入，授权仍由服务端逐请求判定。
 */
export function RunTable({
  items,
  statusLabels,
}: {
  items: RunSummary[];
  statusLabels: Record<RunStatus, string>;
}) {
  return (
    <div className="table-scroll task-list-scroll" role="region" aria-label="任务列表" tabIndex={0}>
      <table className="table task-table">
        <caption className="visually-hidden">当前身份可见的任务</caption>
        <thead>
          <tr>
            <th scope="col">任务</th>
            <th scope="col">进度</th>
            <th scope="col">报告</th>
            <th scope="col">创建时间</th>
            <th scope="col">更新时间</th>
          </tr>
        </thead>
        <tbody>
          {items.map((run) => (
            <tr key={run.run_id}>
              <th scope="row" className="nowrap">
                <Link
                  href={`/tasks/${run.run_id}`}
                  title={run.run_id}
                  aria-label={`查看任务 ${run.run_id.slice(0, 8)}`}
                >
                  <strong>{runKindLabel(run.kind)}任务</strong>
                  <span className="task-row__secondary">编号 {run.run_id.slice(0, 8)}</span>
                </Link>
              </th>
              <td className="nowrap" data-label="进度">
                <span className={`badge badge--${run.status}`}>{statusLabels[run.status]}</span>
                {run.cancel_requested_at && run.status !== "canceled" ? (
                  <span className="badge badge--note">已登记取消</span>
                ) : null}
                {run.workflow_phase && !["succeeded", "failed", "canceled"].includes(run.status) ? (
                  <span className="task-row__secondary" title={run.workflow_phase}>
                    {workflowPhaseLabel(run.workflow_phase)}
                  </span>
                ) : null}
              </td>
              <td className="nowrap task-row__report" data-label="报告">
                {run.report_readable ? (
                  <>
                    <Link className="button button--small" href={`/reports/${run.run_id}`}>
                      阅读报告
                    </Link>
                  </>
                ) : (
                  <span className="muted">{reportReadAccessLabel(run.report_read_access)}</span>
                )}
              </td>
              <td className="nowrap" data-label="创建时间">
                <time dateTime={run.created_at} title={run.created_at}>
                  {formatDateTime(run.created_at)}
                </time>
              </td>
              <td className="nowrap task-row__updated" data-label="更新时间">
                <time dateTime={run.updated_at} title={run.updated_at}>
                  {formatDateTime(run.updated_at)}
                </time>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

import Link from "next/link";

import type { RunStatus, RunSummary } from "@/lib/api/schemas";
import { formatDateTime } from "@/lib/ui/format";
import { runKindLabel, workflowPhaseLabel } from "@/lib/ui/labels";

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
    <div className="table-scroll" role="region" aria-label="任务列表" tabIndex={0}>
      <table className="table">
        <caption className="visually-hidden">当前身份可见的任务</caption>
        <thead>
          <tr>
            <th scope="col">任务</th>
            <th scope="col">类型</th>
            <th scope="col">执行状态</th>
            <th scope="col">当前阶段</th>
            <th scope="col">报告</th>
            <th scope="col">创建时间</th>
            <th scope="col">更新时间</th>
          </tr>
        </thead>
        <tbody>
          {items.map((run) => (
            <tr key={run.run_id}>
              <th scope="row" className="nowrap">
                <code title={run.run_id}>{run.run_id.slice(0, 8)}</code>
              </th>
              <td className="nowrap">{runKindLabel(run.kind)}</td>
              <td className="nowrap">
                <span className={`badge badge--${run.status}`}>{statusLabels[run.status]}</span>
                {run.cancel_requested_at ? (
                  <span className="badge badge--note">已登记取消</span>
                ) : null}
              </td>
              <td className="nowrap">
                {run.workflow_phase ? (
                  <span title={run.workflow_phase}>
                    {workflowPhaseLabel(run.workflow_phase)}
                  </span>
                ) : (
                  <span className="muted">未提供</span>
                )}
              </td>
              <td className="nowrap">
                {run.report_available ? (
                  <>
                    <Link className="button button--small" href={`/reports/${run.run_id}`}>
                      阅读报告
                    </Link>
                    {run.report_version != null ? (
                      <span className="muted"> v{run.report_version}</span>
                    ) : null}
                  </>
                ) : (
                  <span className="muted">尚未发布</span>
                )}
              </td>
              <td className="nowrap">
                <time dateTime={run.created_at} title={run.created_at}>
                  {formatDateTime(run.created_at)}
                </time>
              </td>
              <td className="nowrap">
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

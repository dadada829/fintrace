import type { RunStatus, RunSummary } from "@/lib/api/schemas";
import { formatTimestamp } from "@/lib/ui/format";

/** 只展示接口实际提供的字段；企业/期间等业务元数据接口尚未提供，不在前端补造。 */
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
              <th scope="row">
                <code title={run.run_id}>{run.run_id.slice(0, 8)}</code>
              </th>
              <td>{run.kind}</td>
              <td>
                <span className={`badge badge--${run.status}`}>{statusLabels[run.status]}</span>
                {run.cancel_requested_at ? (
                  <span className="badge badge--note">已登记取消</span>
                ) : null}
              </td>
              <td>{run.workflow_phase ?? <span className="muted">未提供</span>}</td>
              <td>
                {run.report_available ? (
                  <span>已发布{run.report_version != null ? ` v${run.report_version}` : ""}</span>
                ) : (
                  <span className="muted">尚未发布</span>
                )}
              </td>
              <td>
                <time dateTime={run.created_at} title={run.created_at}>
                  {formatTimestamp(run.created_at)}
                </time>
              </td>
              <td>
                <time dateTime={run.updated_at} title={run.updated_at}>
                  {formatTimestamp(run.updated_at)}
                </time>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

import type { RunWorkflow } from "@/lib/api/schemas";
import {
  innerPhaseLabel,
  stateKindLabel,
  stateStatusLabel,
  stopReasonLabel,
  workflowPhaseLabel,
} from "@/lib/ui/labels";

/**
 * 服务端工作流进度。只显示实际返回的阶段/状态行，不计算“整体完成百分比”，
 * 也不把动态计划外推成确定进度。
 */
export function WorkflowPanel({ workflow }: { workflow: RunWorkflow | null | undefined }) {
  if (!workflow) {
    return (
      <section className="panel" aria-labelledby="workflow-title">
        <h2 id="workflow-title">执行阶段</h2>
        <p className="muted">该任务类型没有提供服务端工作流进度。</p>
      </section>
    );
  }
  const states = workflow.states ?? [];
  return (
    <section className="panel" aria-labelledby="workflow-title">
      <h2 id="workflow-title">执行阶段</h2>
      <dl className="kv">
        <div className="kv__item">
          <dt>当前阶段</dt>
          <dd>{workflowPhaseLabel(workflow.phase)}</dd>
        </div>
        <div className="kv__item">
          <dt>进度版本</dt>
          <dd>{workflow.version != null ? `v${workflow.version}` : "未提供"}</dd>
        </div>
        <div className="kv__item">
          <dt>活动计划修订</dt>
          <dd>
            {workflow.active_plan_revision != null ? workflow.active_plan_revision : "未提供"}
          </dd>
        </div>
      </dl>
      {workflow.block_reason ? (
        <p className="notice notice--warning">
          当前阻塞原因：{stopReasonLabel(workflow.block_reason)}
          <span className="muted">（{workflow.block_reason}）</span>
        </p>
      ) : null}

      {states.length === 0 ? (
        <p className="muted">服务端尚未返回工作流状态行。</p>
      ) : (
        <div className="table-scroll" role="region" aria-label="工作流状态行" tabIndex={0}>
          <table className="table">
            <caption className="visually-hidden">按服务端返回顺序展示的工作流状态行</caption>
            <thead>
              <tr>
                <th scope="col">状态</th>
                <th scope="col">类别</th>
                <th scope="col">内层阶段</th>
                <th scope="col">状态标识</th>
              </tr>
            </thead>
            <tbody>
              {states.map((state) => (
                <tr key={state.state_id}>
                  <th scope="row" className="nowrap">
                    {stateStatusLabel(state.status)}
                  </th>
                  <td className="nowrap">{stateKindLabel(state.kind)}</td>
                  <td className="nowrap">{innerPhaseLabel(state.inner_phase)}</td>
                  <td className="nowrap">
                    <code title={state.state_id}>{state.state_id.slice(0, 8)}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

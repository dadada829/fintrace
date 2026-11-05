import type { RunStepState } from "@/lib/api/schemas";
import { formatTimestamp } from "@/lib/ui/format";
import { stepStatusLabel } from "@/lib/ui/labels";

/** 服务端当前步骤行；不把最后一步的尝试次数包装成整体进度。 */
export function StepsTable({ steps }: { steps: RunStepState[] }) {
  return (
    <section className="panel" aria-labelledby="steps-title">
      <h2 id="steps-title">实际步骤</h2>
      {steps.length === 0 ? (
        <p className="muted">服务端尚未返回步骤记录。</p>
      ) : (
        <div className="table-scroll" role="region" aria-label="任务步骤" tabIndex={0}>
          <table className="table">
            <caption className="visually-hidden">服务端当前步骤行，按 step_seq 排序</caption>
            <thead>
              <tr>
                <th scope="col">序号</th>
                <th scope="col">逻辑步骤</th>
                <th scope="col">操作</th>
                <th scope="col">状态</th>
                <th scope="col">尝试</th>
                <th scope="col">开始</th>
                <th scope="col">结束</th>
                <th scope="col">错误</th>
              </tr>
            </thead>
            <tbody>
              {steps.map((step) => (
                <tr key={step.step_id}>
                  <td className="num">{step.step_seq}</td>
                  <th scope="row" className="wrap">
                    <code title={step.logical_step_id}>{step.logical_step_id}</code>
                  </th>
                  <td className="wrap">
                    <code title={step.operation}>{step.operation}</code>
                  </td>
                  <td className="nowrap">
                    <span className={`badge badge--${step.status}`}>
                      {stepStatusLabel(step.status)}
                    </span>
                  </td>
                  <td className="num">{step.attempt}</td>
                  <td className="nowrap">
                    {step.started_at ? (
                      <time dateTime={step.started_at} title={step.started_at}>
                        {formatTimestamp(step.started_at)}
                      </time>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td className="nowrap">
                    {step.finished_at ? (
                      <time dateTime={step.finished_at} title={step.finished_at}>
                        {formatTimestamp(step.finished_at)}
                      </time>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td className="wrap">
                    {step.error ? <span className="error-text">{step.error}</span> : "—"}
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

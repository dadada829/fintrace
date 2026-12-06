import { formatTimestamp } from "@/lib/ui/format";

import type { LiveState } from "@/lib/tasks/live";
import { isStale, livePhaseLabel } from "@/lib/tasks/live";

/**
 * 实时连接状态。断线时保留最后同步内容，但必须明确标注其时效，
 * 不能把“最后同步的状态”显示成实时状态。
 */
export function LiveIndicator({
  state,
  onReconnect,
}: {
  state: LiveState;
  onReconnect?: () => void;
}) {
  const label = livePhaseLabel(state);
  const stale = isStale(state);
  const complete =
    state.phase === "stopped" &&
    state.stopReason === "terminal" &&
    state.cursor >= state.watermark;
  const canReconnect =
    state.phase === "stopped" &&
    state.stopReason !== "terminal" &&
    state.stopReason !== "authorization_changed" &&
    state.stopReason !== "unauthorized" &&
    onReconnect !== undefined;
  return (
    <div
      className={`live live--${state.phase}${complete ? " live--complete" : ""}${
        stale ? " live--stale" : ""
      }`}
      role="status"
      aria-live="polite"
      data-phase={state.phase}
    >
      <span className="live__dot" aria-hidden="true" />
      <span className="live__label">{label}</span>
      <details className="live__details">
      <summary>同步详情</summary>
      <span className="live__meta">
        已应用事件 {state.cursor} / 水位 {state.watermark}
        {state.lastSyncedAt ? ` · 最后同步 ${formatTimestamp(state.lastSyncedAt)}` : ""}
      </span>
      </details>
      {stale ? (
        <p className="live__warning">
          当前显示的是最后同步状态，不是实时状态；重连成功前不会自称“实时”。
        </p>
      ) : null}
      {state.phase === "reconnecting" && state.failure ? (
        <p className="live__warning">最近一次失败：{state.failure.message}</p>
      ) : null}
      {state.cleared ? (
        <p className="live__warning">服务端已撤销访问权限，本页已清除该任务内容。</p>
      ) : null}
      {canReconnect ? (
        <button type="button" className="button button--small" onClick={onReconnect}>
          继续接收事件
        </button>
      ) : null}
    </div>
  );
}

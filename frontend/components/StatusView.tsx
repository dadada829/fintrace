import type { ReactNode } from "react";

import { STATE_SPECS, type ViewState } from "@/lib/ui/states";

export function StatusView({
  state,
  detail,
  traceId,
  onRetry,
  children,
}: {
  state: ViewState;
  detail?: string | null;
  traceId?: string | null;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  const spec = STATE_SPECS[state];
  return (
    <div className={`status status--${spec.tone}`} role={spec.role} data-state={state}>
      <p className="status__title">{spec.title}</p>
      <p className="status__description">{spec.description}</p>
      {detail ? <p className="status__detail">服务器说明：{detail}</p> : null}
      {traceId ? (
        <p className="status__trace">
          追踪号 <code>{traceId}</code>
        </p>
      ) : null}
      {children}
      {spec.retryable && onRetry ? (
        <button type="button" className="button" onClick={onRetry}>
          重试
        </button>
      ) : null}
    </div>
  );
}

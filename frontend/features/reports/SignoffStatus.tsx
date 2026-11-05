"use client";

/**
 * 报告阅读页的内容签核状态：只读展示固定版本、当前决定与历史，
 * 真正的签核动作在审批页提交。阅读正文不依赖导出开关。
 */
import Link from "next/link";
import { useEffect, useState } from "react";

import { getSignoff } from "@/lib/api/approvals";
import { ApiError, isApiError } from "@/lib/api/errors";
import type { SignoffDetail } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { formatTimestamp } from "@/lib/ui/format";
import { signoffDecisionLabel } from "@/lib/ui/labels";

export function SignoffStatus({ runId }: { runId: string }) {
  const store = useSessionStore();
  const [detail, setDetail] = useState<SignoffDetail | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => getSignoff(runId, session), controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setDetail(value);
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (isApiError(caught) && caught.kind === "not_found") return;
        setError(
          isApiError(caught)
            ? caught
            : new ApiError({ kind: "unavailable", message: "读取签核状态失败" }),
        );
      });
    return () => controller.abort();
  }, [runId, store]);

  if (error) {
    return (
      <section className="panel" aria-labelledby="signoff-status-title">
        <h2 id="signoff-status-title">内容签核</h2>
        <p className="muted">签核状态暂不可读：{error.message}</p>
      </section>
    );
  }
  if (!detail) return null;
  const item = detail.item;
  return (
    <details className="panel report-signoff">
      <summary>报告签核与版本 · {item.current_decision ? signoffDecisionLabel(item.current_decision) : "尚未签核"}</summary>
      <p className="muted">
        在这里查看本版本的人工审阅记录。具备签核权限时，可前往审批页面提交决定。
      </p>
      <dl className="kv">
        <div className="kv__item">
          <dt>报告版本</dt>
          <dd>v{item.version}</dd>
        </div>
        <div className="kv__item">
          <dt>当前签核</dt>
          <dd>
            {item.current_decision
              ? signoffDecisionLabel(item.current_decision)
              : "尚未签核"}
          </dd>
        </div>
        <div className="kv__item">
          <dt>签核能力</dt>
          <dd>{item.can_sign ? "可签核" : "可阅读，暂无签核权限"}</dd>
        </div>
      </dl>
      {detail.history.length > 0 ? (
        <ol className="history-list">
          {detail.history.map((row) => (
            <li key={row.decision_id}>
              <span className="badge badge--note">{signoffDecisionLabel(row.decision)}</span>
              <span>v{row.version}</span>
              <span>{formatTimestamp(row.created_at)}</span>
              <span>{row.actor_id}</span>
              <span className="history-list__reason">{row.reason}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="muted">尚无签核决定。</p>
      )}
      <div className="actions">
        <Link className="button button--small" href={`/approvals?run_id=${runId}`}>
          前往审批与签核
        </Link>
        <Link className="button button--small" href={`/tasks/${runId}/replay`}>
          查看运行回放
        </Link>
      </div>
    </details>
  );
}

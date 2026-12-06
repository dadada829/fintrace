"use client";

import { useState } from "react";

import type { RunSnapshot } from "@/lib/api/schemas";
import {
  actionAvailability,
  cancelAcceptedMessage,
  commandFailureMessage,
  resumeAcceptedMessage,
  type CommandOutcome,
} from "@/lib/tasks/command-state";

/**
 * 取消/恢复操作。按钮是否出现只依据服务端快照的 `allowed_operations`；
 * 202 只显示“已登记/已受理”，最终状态由实时状态或重新读取确认。
 */
export function RunActions({
  snapshot,
  onCancel,
  onResume,
  onRefresh,
}: {
  snapshot: RunSnapshot;
  onCancel: () => Promise<CommandOutcome>;
  onResume: (requestId: string, expectedVersion: number) => Promise<CommandOutcome>;
  onRefresh: () => void;
}) {
  const availability = actionAvailability(snapshot);
  const expectedVersion = snapshot.workflow?.version ?? null;
  const [pending, setPending] = useState<"cancel" | "resume" | null>(null);
  const [last, setLast] = useState<{
    action: "cancel" | "resume";
    outcome: CommandOutcome;
  } | null>(null);
  const [resumeRequestId, setResumeRequestId] = useState<string | null>(null);

  async function submitCancel(): Promise<void> {
    if (pending) return;
    setPending("cancel");
    try {
      setLast({ action: "cancel", outcome: await onCancel() });
    } finally {
      setPending(null);
    }
  }

  async function submitResume(requestId: string): Promise<void> {
    if (pending || expectedVersion === null) return;
    setPending("resume");
    try {
      setLast({ action: "resume", outcome: await onResume(requestId, expectedVersion) });
    } finally {
      setPending(null);
    }
  }

  function startResume(): void {
    const requestId = resumeRequestId ?? crypto.randomUUID();
    setResumeRequestId(requestId);
    void submitResume(requestId);
  }

  const hasOperation = availability.cancel || availability.resume;
  const failure =
    last?.outcome.kind === "failed" ? last.outcome.error : null;
  const failedAction = last?.action;

  return (
    <section className="panel" aria-labelledby="actions-title">
      <h2 id="actions-title">可用操作</h2>
      <p className="muted">
        提交后将持续更新任务状态。取消或恢复是否完成，请以最终显示的状态为准。
      </p>

      {!hasOperation && !last ? (
        <p className="muted">
          {snapshot.status === "succeeded" ||
          snapshot.status === "failed" ||
          snapshot.status === "canceled"
            ? "该任务已进入终态，没有可用的写操作。"
            : "当前身份或任务状态不提供可用的写操作。"}
        </p>
      ) : null}

      <div className="actions">
        {availability.cancel ? (
          <button
            type="button"
            className="button"
            onClick={() => void submitCancel()}
            disabled={pending !== null || availability.cancelRegistered}
            aria-busy={pending === "cancel"}
          >
            {availability.cancelRegistered
              ? "已登记取消，等待确认"
              : pending === "cancel"
                ? "提交中…"
                : "取消任务"}
          </button>
        ) : null}
        {availability.resume && expectedVersion !== null ? (
          <button
            type="button"
            className="button"
            onClick={startResume}
            disabled={pending !== null}
            aria-busy={pending === "resume"}
          >
            {pending === "resume" ? "提交中…" : "恢复后台任务"}
          </button>
        ) : null}
      </div>

      {availability.resume && expectedVersion === null ? (
        <p className="notice notice--warning">
          服务端建议可恢复，但没有返回工作流版本，无法安全提交恢复请求。
        </p>
      ) : null}

      {last?.outcome.kind === "accepted" ? (
        <p className="notice" role="status">
          {last.action === "cancel"
            ? cancelAcceptedMessage(last.outcome.result)
            : resumeAcceptedMessage(last.outcome.result, expectedVersion)}
        </p>
      ) : null}

      {failure && failedAction ? (
        <div className="notice notice--warning" role="alert">
          <p>{commandFailureMessage(failedAction, failure)}</p>
          <p className="muted">
            服务端说明：{failure.message}
            {failure.traceId ? `（追踪号 ${failure.traceId}）` : ""}
          </p>
          <div className="actions">
            <button type="button" className="button button--small" onClick={onRefresh}>
              重新读取任务状态
            </button>
            {failedAction === "resume" &&
            resumeRequestId !== null &&
            (failure.kind === "network" || failure.kind === "unavailable") ? (
              <button
                type="button"
                className="button button--small"
                onClick={() => void submitResume(resumeRequestId)}
                disabled={pending !== null}
              >
                用同一请求身份重新查询
              </button>
            ) : null}
            {failedAction === "cancel" &&
            (failure.kind === "network" || failure.kind === "unavailable") ? (
              <button
                type="button"
                className="button button--small"
                onClick={() => void submitCancel()}
                disabled={pending !== null}
              >
                再次登记取消（服务端去重）
              </button>
            ) : null}
          </div>
        </div>
      ) : null}
    </section>
  );
}

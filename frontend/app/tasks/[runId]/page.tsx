"use client";

/**
 * P7 任务详情页：快照 + 持久事件 + 认证 SSE。
 *
 * 浏览本身是只读的：自动建立的是事件订阅，不会触发恢复或其他写命令。
 * 取消/恢复只在用户明确点击后提交，且只显示服务端受理语义。
 */
import { useParams } from "next/navigation";
import { useCallback } from "react";

import { StatusView } from "@/components/StatusView";
import { TaskDetail } from "@/features/tasks/TaskDetail";
import { ApiError, isApiError } from "@/lib/api/errors";
import { cancelRun, resumeRun } from "@/lib/api/runs";
import { useSessionStore } from "@/lib/auth/session";
import type { CommandOutcome } from "@/lib/tasks/command-state";
import { useRunLive } from "@/lib/tasks/useRunLive";
import { stateForError, type ViewState } from "@/lib/ui/states";

function asApiError(error: unknown): ApiError {
  return isApiError(error)
    ? error
    : new ApiError({ kind: "unavailable", message: "命令执行时发生未知错误" });
}

export default function TaskDetailPage() {
  const params = useParams();
  const runId = typeof params.runId === "string" ? params.runId : null;
  const store = useSessionStore();
  const { state, reconnect } = useRunLive(runId);

  const onCancel = useCallback(async (): Promise<CommandOutcome> => {
    if (!runId) {
      return {
        kind: "failed",
        error: new ApiError({ kind: "validation", message: "URL 缺少任务标识" }),
      };
    }
    try {
      const result = await store.run((session) => cancelRun(runId, session));
      return { kind: "accepted", result };
    } catch (error) {
      return { kind: "failed", error: asApiError(error) };
    }
  }, [runId, store]);

  const onResume = useCallback(
    async (requestId: string, expectedVersion: number): Promise<CommandOutcome> => {
      if (!runId) {
        return {
          kind: "failed",
          error: new ApiError({ kind: "validation", message: "URL 缺少任务标识" }),
        };
      }
      try {
        const result = await store.run((session) =>
          resumeRun(
            runId,
            { request_id: requestId, expected_version: expectedVersion },
            session,
          ),
        );
        return { kind: "accepted", result };
      } catch (error) {
        return { kind: "failed", error: asApiError(error) };
      }
    },
    [runId, store],
  );

  if (!runId) {
    return (
      <div className="task-detail-page">
        <StatusView state="invalid_request" detail="URL 缺少或无法解析任务标识。" />
      </div>
    );
  }

  if (!state || (state.phase === "loading" && !state.snapshot)) {
    return (
      <div className="task-detail-page">
        <StatusView state="loading" />
      </div>
    );
  }

  if (!state.snapshot) {
    const failure = state.failure;
    const viewState: ViewState = state.cleared
      ? "forbidden"
      : failure
        ? (stateForError(
            new ApiError({
              kind: failure.kind,
              message: failure.message,
              traceId: failure.traceId,
            }),
          ) ?? "unavailable")
        : "unavailable";
    return (
      <div className="task-detail-page">
        <StatusView
          state={viewState}
          detail={
            state.cleared
              ? "服务端已撤销该任务的访问权限，本页已清除内容。"
              : (failure?.message ?? "任务快照尚未可用。")
          }
          traceId={failure?.traceId ?? null}
          onRetry={viewState === "unavailable" || viewState === "disconnected" ? reconnect : undefined}
        />
      </div>
    );
  }

  return (
    <div className="task-detail-page">
      <TaskDetail
        state={state}
        onReconnect={reconnect}
        onCancel={onCancel}
        onResume={onResume}
      />
    </div>
  );
}

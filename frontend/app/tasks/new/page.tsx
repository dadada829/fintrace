"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { CreateRunForm } from "@/features/tasks/CreateRunForm";
import { CompanyPreparation } from "@/features/tasks/CompanyPreparation";
import { ApiError, isApiError } from "@/lib/api/errors";
import { createDueDiligenceRun, type CreateRunInput } from "@/lib/api/runs";
import type { InputSummary } from "@/lib/api/schemas";
import { fetchInputs } from "@/lib/api/reports";
import { useSession, useSessionStore } from "@/lib/auth/session";
import { stateForError, type ViewState } from "@/lib/ui/states";

type Load =
  | { phase: "loading" }
  | { phase: "error"; state: ViewState; error: ApiError }
  | { phase: "ready"; inputs: InputSummary[] };

function asApiError(error: unknown): ApiError {
  return isApiError(error)
    ? error
    : new ApiError({ kind: "unavailable", message: "创建任务时发生未知错误" });
}

export default function NewTaskPage() {
  const store = useSessionStore();
  const session = useSession();
  const router = useRouter();
  const [reloadKey, setReloadKey] = useState(0);
  // 结果绑定产生它的查询键；键变化时视为加载中，旧结果不再展示。
  const [result, setResult] = useState<{ key: number; load: Load } | null>(null);
  const load: Load = result?.key === reloadKey ? result.load : { phase: "loading" };

  useEffect(() => {
    const controller = new AbortController();
    const key = reloadKey;
    store
      .run((session) => fetchInputs(session), controller.signal)
      .then((inputs) => {
        if (controller.signal.aborted) return;
        setResult({ key, load: { phase: "ready", inputs } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) setResult({ key, load: { phase: "error", state, error: apiError } });
      });
    return () => controller.abort();
  }, [store, reloadKey]);

  const retry = useCallback(() => setReloadKey((value) => value + 1), []);

  const submit = useCallback(
    async (input: CreateRunInput) => {
      try {
        const created = await store.run((session) => createDueDiligenceRun(input, session));
        return { kind: "created" as const, runId: created.run_id };
      } catch (error) {
        return { kind: "failed" as const, error: asApiError(error) };
      }
    },
    [store],
  );

  return (
    <div className="create-page">
      <div className="page-header">
        <h1 id="create-title">创建任务</h1>
        <p className="muted">
          选择材料、确认交付内容和用量上限。提交后可跟踪分析进度，完成后在线阅读结果。
        </p>
      </div>


      {load.phase === "loading" ? <StatusView state="loading" /> : null}
      {load.phase === "error" ? (
        <StatusView
          state={load.state}
          detail={load.error.message}
          traceId={load.error.traceId}
          onRetry={retry}
        />
      ) : null}
      <CompanyPreparation
        key={session.epoch}
        onCreated={(runId) => router.push(`/tasks/${runId}`)}
      />
      <h2>从现有分析材料创建</h2>
      {load.phase === "ready" && load.inputs.length === 0 ? (
        <StatusView
          state="empty"
          detail="暂时没有可用的分析材料。请联系管理员登记文件并开通使用权限。"
        />
      ) : null}
      {load.phase === "ready" && load.inputs.length > 0 ? (
        <CreateRunForm
          inputs={load.inputs}
          onSubmit={submit}
          onCreated={(runId) => router.push(`/tasks/${runId}`)}
        />
      ) : null}
    </div>
  );
}

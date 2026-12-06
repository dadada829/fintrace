"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { CreateRunForm } from "@/features/tasks/CreateRunForm";
import { CompanyPreparation } from "@/features/tasks/CompanyPreparation";
import { ApiError, isApiError } from "@/lib/api/errors";
import { createDueDiligenceRun, type CreateRunInput } from "@/lib/api/runs";
import type { InputSummary } from "@/lib/api/schemas";
import { fetchInputs, isReportWriterConfigured, registerUploadedInput, uploadedSourceSchema, type UploadedInput, type UploadedSource } from "@/lib/api/reports";
import { useSession, useSessionStore } from "@/lib/auth/session";
import { stateForError, type ViewState } from "@/lib/ui/states";

type Load =
  | { phase: "loading" }
  | { phase: "error"; state: ViewState; error: ApiError }
  | { phase: "ready"; inputs: InputSummary[]; uploaded?: UploadedInput };

function asApiError(error: unknown): ApiError {
  return isApiError(error)
    ? error
    : new ApiError({ kind: "unavailable", message: "创建任务时发生未知错误" });
}

export default function NewTaskPage() {
  return <Suspense fallback={<StatusView state="loading" />}><TaskSource /></Suspense>;
}

function TaskSource() {
  const params = useSearchParams();
  const hasSource = ["doc", "sha", "version"].some((name) => params.has(name));
  const source = uploadedSourceSchema.safeParse({
    doc_id: params.get("doc"), source_sha256: params.get("sha"), source_version: Number(params.get("version")),
  });
  return <NewTaskWorkspace key={params.toString()} doc={source.success ? source.data : hasSource ? "invalid" : null} />;
}

function NewTaskWorkspace({ doc }: { doc: UploadedSource | "invalid" | null }) {
  const store = useSessionStore();
  const session = useSession();
  const router = useRouter();
  const [reloadKey, setReloadKey] = useState(0);
  const [requested, setRequested] = useState(false);
  const [writer, setWriter] = useState<{ key: number; problem: string | null } | null>(null);
  // 结果绑定产生它的查询键；键变化时视为加载中，旧结果不再展示。
  const [result, setResult] = useState<{ key: number; load: Load } | null>(null);
  const load: Load = result?.key === reloadKey ? result.load : { phase: "loading" };
  const writerProblem = writer?.key === reloadKey ? writer.problem : "正在检查服务端成文配置。";

  useEffect(() => {
    const controller = new AbortController();
    const key = reloadKey;
    store.run(isReportWriterConfigured, controller.signal).then((configured) => {
      if (!controller.signal.aborted) setWriter({ key, problem: configured ? null : "服务端缺少成文模型配置。请联系管理员确认模型、地址及凭证。" });
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setWriter({ key, problem: isApiError(error) && error.status === 403
        ? "当前部署限制读取成文配置。请管理员提供对当前身份可读的成文就绪状态。"
        : "暂时无法核对成文配置。请刷新，或联系管理员核对服务状态。" });
    });
    if (doc === "invalid" || (doc && !requested)) return () => controller.abort();
    store.run(async (options): Promise<Load> => {
      if (!doc) return { phase: "ready", inputs: await fetchInputs(options) };
      const uploaded = await registerUploadedInput(doc, options);
      return { phase: "ready", inputs: [uploaded.input], uploaded };
    }, controller.signal)
      .then((load) => {
        if (controller.signal.aborted) return;
        setResult({ key, load });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = asApiError(error);
        const state = stateForError(apiError);
        if (state) setResult({ key, load: { phase: "error", state, error: apiError } });
      });
    return () => controller.abort();
  }, [store, reloadKey, doc, requested]);

  const retry = useCallback(() => setReloadKey((value) => value + 1), []);

  const submit = useCallback(
    async (input: CreateRunInput) => {
      try {
        const created = await store.run(async (session) => {
          if (!await isReportWriterConfigured(session)) {
            throw new ApiError({ kind: "not_enabled", message: "服务端缺少成文模型配置。" });
          }
          return createDueDiligenceRun(input, session);
        });
        return { kind: "created" as const, runId: created.run_id };
      } catch (error) {
        return { kind: "failed" as const, error: asApiError(error) };
      }
    },
    [store],
  );

  return (
    <div className="create-page">
      <header className="v1-page-header">
        <div>
          <p className="page-kicker">CREATE A RUN</p>
          <h1 id="create-title">创建财务尽调任务</h1>
          <p>先确认分析材料、范围和用量上限，再提交。</p>
        </div>
        <Link className="button" href="/tasks">返回任务</Link>
      </header>


      <div className="v1-two-panels">
      <section className="panel" aria-labelledby="registered-title">
      <header className="v1-panel-head">
        <h2 id="registered-title">从已登记材料创建</h2>
        <p className="muted">这里只显示当前身份有权用于尽调的材料。</p>
      </header>
      <div className="v1-panel-body">
      {doc === "invalid" ? <p role="alert">缺少有效的材料编号、原件摘要或版本。请从导入页重新选择。</p> : null}
      {doc && doc !== "invalid" && !requested ? (
        <button type="button" className="button" onClick={() => setRequested(true)}>核对并登记此财报</button>
      ) : null}
      {load.phase === "loading" && doc !== "invalid" && (!doc || requested) ? <StatusView state="loading" /> : null}
      {load.phase === "error" ? (
        <StatusView
          state={load.state}
          detail={load.error.message}
          traceId={load.error.traceId}
          onRetry={retry}
        />
      ) : null}
      {writerProblem ? <p className="notice notice--warning" role="status">{writerProblem}
        {writer?.key === reloadKey ? <button type="button" className="button button--small" onClick={retry}>刷新配置</button> : null}
      </p> : null}
      {load.phase === "ready" && load.inputs.length === 0 ? (
        <StatusView
          state="empty"
          detail="暂时没有可用的分析材料。请联系管理员登记文件并开通使用权限。"
        />
      ) : null}
      {load.phase === "ready" && load.inputs.length > 0 ? (
        <>
          {load.uploaded ? <p>
            {load.uploaded.filename ?? "年报 PDF"} · {load.uploaded.ticker} · {load.uploaded.fiscal_year} 财年
            {" · 版本 "}{load.uploaded.source.source_version}
            <br /><span className="muted" style={{ overflowWrap: "anywhere" }}>PDF SHA-256 {load.uploaded.source.source_sha256}</span>
          </p> : null}
          <CreateRunForm
            inputs={load.inputs}
            writerProblem={writerProblem}
            onSubmit={submit}
            onCreated={(runId) => router.push(`/tasks/${runId}`)}
          />
        </>
      ) : null}
      {doc ? <p><Link href={doc === "invalid" ? "/acquisitions/import" : `/acquisitions/import?doc=${doc.doc_id}`}>返回导入页核对材料或登录</Link></p> : null}
      </div>
      </section>
      <section className="panel" aria-labelledby="company-prepare-title">
      <header className="v1-panel-head"><h2 id="company-prepare-title">从公司准备</h2></header>
      <div className="v1-panel-body">
      <CompanyPreparation
        key={session.epoch}
        writerProblem={writerProblem}
        onCreated={(runId) => router.push(`/tasks/${runId}`)}
      />
      </div>
      </section>
      </div>
    </div>
  );
}

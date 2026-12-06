"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { ProductAccess, type ProductMaterial } from "@/components/ProductAccess";
import { ProductError, productApi } from "@/features/ask/product-api";
import { MARKET_LABELS } from "./model";

type Ingest = { job_id: string; doc_id: string | null; status: string; error: string | null };
type Stage = { status: string; reason?: string | null };
type Processing = {
  doc_id: string;
  parse: Stage & { warnings?: string[] };
  indexing: Stage & { processed?: number; total?: number };
  facts: Stage & {
    job_id?: string;
    entity_id?: string | null;
    entity_value?: string | null;
    error?: string | null;
    issuer_evidence?: { evidence?: { kind: string; value?: string; page?: number }[] } | null;
    result?: {
      commit?: { written: number; gaps: number; rejected_conflicts: number };
      independent_source_validation?: string;
    } | null;
  };
};

const statuses: Record<string, string> = {
  pending: "排队中", running: "处理中", succeeded: "已完成", failed: "失败",
  canceled: "已取消", not_requested: "待发起", awaiting_entity: "待确认主体", paused_budget: "额度不足，已暂停",
};
const statusText = (status: string) => statuses[status] ?? status;
const active = (status: string) => status === "pending" || status === "running";

export function ImportPage({ requestedDoc }: { requestedDoc?: string }) {
  return (
    <section aria-labelledby="import-title">
      <header className="v1-page-header">
        <div>
          <p className="page-kicker">IMPORT A FILING</p>
          <h1 id="import-title">导入财报</h1>
          <p className="page-description">上传 A 股非金融公司 PDF 或 HTML 年报，查看解析、索引、主体和事实状态。</p>
        </div>
        <Link className="button" href="/acquisitions">返回财报</Link>
      </header>
      <ProductAccess>
        {(documents, onExpired) => <ImportWorkspace documents={documents} requestedDoc={requestedDoc} onExpired={onExpired} />}
      </ProductAccess>
    </section>
  );
}

function ImportWorkspace({ documents, requestedDoc, onExpired }: {
  documents: ProductMaterial[];
  requestedDoc?: string;
  onExpired: () => void;
}) {
  const [materials, setMaterials] = useState(documents);
  const [doc, setDoc] = useState(documents.some((item) => item.doc_id === requestedDoc) ? requestedDoc! : "");
  const [job, setJob] = useState<Ingest | null>(null);
  const [processing, setProcessing] = useState<Processing | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const current = processing?.doc_id === doc ? processing : null;
  const selected = materials.find((material) => material.doc_id === doc);
  const taskQuery = selected?.source_sha256 && selected.source_version
    ? new URLSearchParams({ doc, sha: selected.source_sha256, version: String(selected.source_version) })
    : null;

  useEffect(() => {
    if (!job?.job_id) return;
    const id = job.job_id;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const next = await productApi<Ingest>(`/ingest-jobs/${id}`, "GET", undefined, controller.signal);
        if (next.doc_id && next.status === "succeeded") {
          const { documents: updated } = await productApi<{ documents: ProductMaterial[] }>("/product-documents", "GET", undefined, controller.signal);
          if (controller.signal.aborted) return;
          setMaterials(updated);
          if (updated.some((item) => item.doc_id === next.doc_id)) setDoc(next.doc_id);
        }
        if (controller.signal.aborted) return;
        setJob(next);
        if (active(next.status)) timer = setTimeout(load, 1500);
      } catch (cause) {
        if (controller.signal.aborted) return;
        if (cause instanceof ProductError && cause.status === 401) onExpired();
        else setError(cause instanceof Error ? cause.message : "暂时无法读取摄取状态。");
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [job?.job_id, refresh, onExpired]);

  useEffect(() => {
    if (!doc) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const path = `/documents/${doc}/processing`;
    async function load() {
      try {
        const next = await productApi<Processing>(path, "GET", undefined, controller.signal);
        if (controller.signal.aborted) return;
        setProcessing(next);
        if (active(next.indexing.status) || active(next.facts.status)) timer = setTimeout(load, 2000);
      } catch (cause) {
        if (controller.signal.aborted) return;
        setProcessing(null);
        if (cause instanceof ProductError && cause.status === 401) onExpired();
        else setError(cause instanceof Error ? cause.message : "暂时无法读取处理状态。");
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [doc, refresh, onExpired]);

  async function mutate(task: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await task();
      setRefresh((value) => value + 1);
    } catch (cause) {
      if (cause instanceof ProductError && cause.status === 401) onExpired();
      else setError(cause instanceof Error ? cause.message : "处理请求失败。");
    } finally {
      setBusy(false);
    }
  }

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void mutate(async () => {
      const next = await productApi<Ingest>("/documents", "POST", data);
      setJob(next);
    });
  }

  function confirmIssuer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!current?.facts.job_id) return;
    const body = Object.fromEntries(new FormData(event.currentTarget));
    void mutate(async () => {
      await productApi(`/fact-production-jobs/${current.facts.job_id}/confirm-entity`, "POST", { ...body, actor: "product-session" });
    });
  }

  const processingStages = current ? [
    { label: "文档解析", status: current.parse.status, detail: current.parse.warnings?.join("；") },
    { label: "检索索引", status: current.indexing.status, detail: current.indexing.total == null ? current.indexing.reason : `${current.indexing.processed ?? 0} / ${current.indexing.total} 切片` },
    { label: "发行主体", status: current.facts.entity_id ? "succeeded" : current.facts.status === "awaiting_entity" ? "awaiting_entity" : "待核对", detail: current.facts.entity_value ?? current.facts.reason },
    { label: "财务事实", status: current.facts.status, detail: current.facts.error ?? current.facts.reason },
  ] : [];

  return (
    <div className="material-workspace">
      <section className="panel" aria-labelledby="upload-title">
        <h2 id="upload-title">选择文件</h2>
        <form className="material-form" onSubmit={upload}>
          <label>年报文件<input type="file" name="file" accept=".pdf,.html,.htm" required disabled={busy} /></label>
          <button type="submit" className="button button--primary" disabled={busy || Boolean(job && active(job.status))}>上传并处理</button>
        </form>
        {job ? (
          <div role="status">
            <p>摄取状态 · {statusText(job.status)}{job.error ? ` · ${job.error}` : ""}</p>
            {job.status === "failed" ? <button type="button" className="button" disabled={busy}
              onClick={() => void mutate(async () => setJob(await productApi<Ingest>(`/ingest-jobs/${job.job_id}/resume`, "POST")))}>重试解析</button> : null}
          </div>
        ) : null}
      </section>
      <section className="panel" aria-labelledby="processing-title">
        <h2 id="processing-title">授权财报与处理进度</h2>
        {requestedDoc && !materials.some((item) => item.doc_id === requestedDoc) ? (
          <p role="status">当前产品身份的授权清单未包含这份原件。请核对产品授权或切换身份。</p>
        ) : null}
        <label className="material-form">已授权财报
          <select value={doc} disabled={busy} onChange={(event) => { setDoc(event.target.value); setError(""); }}>
            <option value="">选择财报</option>
            {materials.map((item) => <option key={item.doc_id} value={item.doc_id}>{item.filename ?? item.doc_id}</option>)}
          </select>
        </label>
        {materials.length === 0 ? <p role="status">当前身份还没有已授权财报。</p> : null}
        {doc && !current && !error ? <p role="status">正在读取处理状态…</p> : null}
        {current ? (
          <>
            <dl className="material-stages">
              {processingStages.map((stage) => <div key={stage.label}>
                <dt>{stage.label}</dt><dd>{statusText(stage.status)}{stage.detail ? <small>{stage.detail}</small> : null}</dd>
              </div>)}
            </dl>
            <p className="muted">问答授权已在当前产品清单中确认。尽调登记及授权请在创建页核对。</p>
            {current.facts.result?.independent_source_validation ? (
              <p>独立来源核验 · {current.facts.result.independent_source_validation === "completed" ? "已完成" : "尚未完成"}</p>
            ) : null}
            {current.facts.result?.commit ? (
              <p>事实写入 {current.facts.result.commit.written} · 缺口 {current.facts.result.commit.gaps} · 冲突 {current.facts.result.commit.rejected_conflicts}</p>
            ) : null}
            <div className="actions">
              <Link className="button" href={`/ask?doc=${doc}`}>选择此财报提问</Link>
              {current.facts.status === "succeeded" && taskQuery ? (
                <Link className="button" href={`/tasks/new?${taskQuery}`}>核对尽调登记</Link>
              ) : <p className="muted">事实和原件版本就绪后可核对尽调登记。</p>}
              {["not_requested", "failed", "paused_budget"].includes(current.indexing.status) ? <button type="button" className="button"
                disabled={busy} onClick={() => void mutate(async () => { await productApi(`/documents/${doc}/indexing`, "POST"); })}>
                {current.indexing.status === "not_requested" ? "建立索引" : "重试索引"}
              </button> : null}
              {current.facts.status === "not_requested" || (current.facts.status === "failed" && current.facts.job_id) ? <button type="button"
                className="button" disabled={busy} onClick={() => void mutate(async () => {
                  await productApi(current.facts.status === "failed" ? `/fact-production-jobs/${current.facts.job_id}/resume` : `/documents/${doc}/fact-production`, "POST");
                })}>{current.facts.status === "failed" ? "重试事实生产" : "补产事实"}</button> : null}
            </div>
            {current.facts.status === "awaiting_entity" && current.facts.job_id ? (
              <form className="material-form" onSubmit={confirmIssuer}>
                <h3>确认发行主体</h3>
                {current.facts.issuer_evidence?.evidence?.map((item, index) => <p className="muted" key={index}>
                  {item.kind} · {item.value}{item.page ? ` · 第 ${item.page} 页` : ""}
                </p>)}
                <label>证券市场<select name="namespace">{Object.entries(MARKET_LABELS).map(([key, label]) =>
                  <option key={key} value={key}>{label}</option>)}</select></label>
                <label>证券代码<input name="value" required pattern="[0-9]{6}" inputMode="numeric" /></label>
                <label>发行人正式名称<input name="name" required /></label>
                <label>原件核对依据<input name="reason" required /></label>
                <button className="button button--primary" disabled={busy}>确认主体并继续</button>
              </form>
            ) : null}
          </>
        ) : null}
        {doc || job ? <button type="button" className="button button--small" disabled={busy}
          onClick={() => { setError(""); setRefresh((value) => value + 1); }}>刷新状态</button> : null}
      </section>
      {error ? <p role="alert" className="notice notice--warning">{error}</p> : null}
    </div>
  );
}

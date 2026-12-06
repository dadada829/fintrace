"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { isApiError } from "@/lib/api/errors";
import {
  confirmPreparation, createPreparation, getPreparation, preparationOptions, startPreparation,
  type Preparation, type PreparationBudget, type PreparationOptions,
} from "@/lib/api/preparations";
import { useSessionStore } from "@/lib/auth/session";
import { isReportWriterConfigured } from "@/lib/api/reports";
import { modelBudgetError, suggestedBudget } from "@/lib/tasks/create-options";

const STATUS = {
  pending: "准备已受理", running: "正在核对材料", waiting_dependency: "等待材料环境就绪",
  waiting_review: "等待确认或授权", ready: "材料已就绪", failed: "准备未完成",
} as const;
const DIMENSIONS = [
  { key: "tokens", label: "模型用量" }, { key: "tool_calls", label: "调用次数" },
  { key: "replans", label: "分析调整次数" },
] as const;

/** 每次查看最多轮询 5 分钟；用户可手动刷新。离开视图立即取消。 */
const ZERO_BUDGET = { tokens: "0", tool_calls: "0", replans: "0" };

export function CompanyPreparation({ onCreated, writerProblem }: { onCreated: (id: string) => void; writerProblem?: string | null }) {
  const store = useSessionStore();
  const [options, setOptions] = useState<PreparationOptions | null>(null);
  const [issuer, setIssuer] = useState("");
  const [year, setYear] = useState("");
  const [task, setTask] = useState<Preparation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [closed, setClosed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [paused, setPaused] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [editedBudget, setBudget] = useState<PreparationBudget | null>(null);
  const [uncertainStart, setUncertainStart] = useState(false);
  const [requestId, setRequestId] = useState<string | null>(null);
  const lifetime = useRef<AbortController | null>(null);
  const onCreatedRef = useRef(onCreated);
  const budget = editedBudget ?? suggestedBudget({ budget_limits: task?.authorization?.budget_limits ?? ZERO_BUDGET }, "model");
  const budgetUnavailable = !!modelBudgetError("model", task?.authorization?.budget_limits ?? ZERO_BUDGET);
  useEffect(() => { onCreatedRef.current = onCreated; }, [onCreated]);

  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    store.run((session) => preparationOptions(session), controller.signal).then((value) => {
      if (!controller.signal.aborted) setOptions(value);
    }).catch((failure: unknown) => {
      if (controller.signal.aborted) return;
      if (isApiError(failure) && failure.status === 404) setClosed(true);
      else setError(isApiError(failure) ? failure.message : "材料选项读取失败，请刷新页面重试。");
    });
    return () => controller.abort();
  }, [store]);

  const taskId = task?.preparation_id;
  useEffect(() => {
    if (!taskId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let count = 0;
    async function poll() {
      try {
        const value = await store.run((session) => getPreparation(taskId!, session), controller.signal);
        if (controller.signal.aborted) return;
        setTask(value);
        if (value.launch?.run_id) { onCreatedRef.current(value.launch.run_id); return; }
        count += 1;
        if (value.status === "failed" || (value.status === "ready" && !value.launch?.run_id)) return;
        if (count >= 60) { setPaused(true); return; }
        timer = setTimeout(() => void poll(), 5000);
      } catch (failure) {
        if (!controller.signal.aborted) {
          setError(isApiError(failure) ? failure.message : "状态读取失败，请手动刷新。");
          setPaused(true);
        }
      }
    }
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [store, taskId, refresh]);

  async function prepare() {
    if (busy || !issuer || !year) return;
    setBusy(true); setError(null);
    const key = requestId ?? crypto.randomUUID();
    setRequestId(key);
    try {
      const value = await store.run((session) => createPreparation({ request_id: key, issuer,
        fiscal_year: Number(year), mode: "financial-six-checks-v1" }, session), lifetime.current?.signal);
      setTask(value);
    } catch (failure) {
      if (!lifetime.current?.signal.aborted) setError(isApiError(failure) ? failure.message : "准备受理结果不明，请使用原请求重试。");
    } finally { setBusy(false); }
  }

  async function confirm(candidateId?: string, evidenceRevision?: { revision: number; sha256: string },
    acquisitionCandidate?: { candidate_id: string; source_record_sha256: string }) {
    if (!task || busy) return;
    const candidate = task.candidates.find((item) => item.candidate_id === candidateId);
    const evidence = acquisitionCandidate?.source_record_sha256 ?? evidenceRevision?.sha256 ?? candidate?.sha256 ?? task.authorization?.evidence_sha256;
    if (!evidence) return;
    setBusy(true); setError(null);
    try {
      const value = await store.run((session) => confirmPreparation(task.preparation_id, {
        revision: task.revision,
        item_id: acquisitionCandidate ? "acquisition_candidate" : evidenceRevision ? "evidence_revision" : candidate ? "document_selection" : "authorization",
        evidence_sha256: evidence,
        ...((candidateId ?? acquisitionCandidate?.candidate_id) ? { candidate_id: candidateId ?? acquisitionCandidate?.candidate_id } : {}),
        ...(evidenceRevision ? { evidence_revision: evidenceRevision.revision } : {}),
      }, session), lifetime.current?.signal);
      setTask(value); setPaused(false); setRefresh((v) => v + 1);
    } catch (failure) {
      if (!lifetime.current?.signal.aborted) setError(isApiError(failure) ? failure.message : "确认失败，请刷新当前修订。");
    } finally { setBusy(false); }
  }

  async function start() {
    if (!task || busy || task.status !== "ready" || writerProblem) return;
    for (const { key, label } of DIMENSIONS) {
      if (!/^\d+$/.test(budget[key])) { setError(`${label}须为非负整数。`); return; }
      if (BigInt(budget[key]) > BigInt(task.authorization?.budget_limits[key] ?? "0")) {
        setError(`${label}超过授权上限，请修改后重试。`); return;
      }
    }
    const problem = modelBudgetError("model", budget);
    if (problem) { setError(problem); return; }
    setBusy(true); setError(null);
    try {
      const run = await store.run(async (session) => {
        if (!await isReportWriterConfigured(session)) return null;
        return startPreparation(task.preparation_id, { revision: task.revision, budget_limits: budget }, session);
      }, lifetime.current?.signal);
      if (!run) { setError("服务端缺少成文模型配置。请联系管理员。"); return; }
      onCreated(run.run_id);
    } catch (failure) {
      if (!lifetime.current?.signal.aborted) {
        setUncertainStart(!isApiError(failure) || ["network", "unavailable", "aborted"].includes(failure.kind));
        setError(isApiError(failure) ? failure.message : "启动结果不明，请使用当前预算重试以找回原任务。");
        setRefresh((value) => value + 1);
      }
    } finally { setBusy(false); }
  }

  const company = options?.companies.find((item) => item.issuer === issuer);
  return <div className="create-form">
    <p className="muted">选择公司和财年，核对已有材料的六项财务核查覆盖。材料准备完成后，由你明确启动尽调。</p>
    {closed || (options && options.modes.length === 0) ? (
      <p className="notice notice--warning" role="status">当前尚无已开放的完整六项材料。可先<Link href="/acquisitions">准备官方年报或导入材料</Link>。</p>
    ) : null}
    {!options && !closed && !error ? <p role="status">正在读取可选公司…</p> : null}
    {options && options.modes.length > 0 && !task ? <form onSubmit={(event) => { event.preventDefault(); void prepare(); }}>
      <fieldset className="fieldset" disabled={busy || requestId !== null}>
        <legend>公司与财年</legend>
        <label className="budget-field">公司<select required value={issuer} onChange={(event) => { setIssuer(event.target.value); setYear(""); }}>
          <option value="">请选择公司</option>{options.companies.map((item) => <option key={item.issuer} value={item.issuer}>{item.name}</option>)}
        </select></label>
        <label className="budget-field">财年<select required value={year} onChange={(event) => setYear(event.target.value)}>
          <option value="">请选择财年</option>{company?.fiscal_years.map((item) => <option key={item} value={item}>{item}</option>)}
        </select></label>
        <p>六项财务核查：资产负债权益、资产组成、负债组成、收入成本毛利、营收与经营现金流跨期比较、商誉相对净资产。</p>
      </fieldset>
      <button className="button button--primary" type="submit" disabled={busy || !issuer || !year}>{busy ? "正在受理…" : requestId ? "重试原准备请求" : "准备已有材料"}</button>
    </form> : null}
    {task ? <div>
      <p role="status">{STATUS[task.status]} · {task.fiscal_year} 财年 · 修订 {task.revision}</p>
      {task.coverage ? <>
        <h3>六项覆盖</h3>
        <ul>{task.coverage.required.map((item) => <li key={item.code}>
          <strong>{item.code} {item.title}</strong>：{item.deliverable ? item.result?.outcome === "triggered" ? "已评估，有差异提醒" : "已评估" : "缺少必需证据"}
          <p className="muted">截至 {item.period_end} · {item.result?.explanation ?? item.reason}</p>
        </li>)}</ul>
        <details><summary>其他规则和比较期间的结果</summary><ul>{task.coverage.other_results.map((item, index) => <li key={`${item.code}-${index}`}>
          {item.code} · {item.period.end}：{item.outcome === "unassessed" ? "未评估" : "已有评估结果"} — {item.explanation}
        </li>)}</ul></details>
      </> : null}
      {task.gaps.length ? <><h3>待处理事项</h3><ul>{task.gaps.map((item, index) => <li key={`${item.code}-${index}`}>{item.next_action}</li>)}</ul></> : null}
      {task.checkpoint === "accepted" && task.status === "waiting_review" ? <fieldset className="fieldset" disabled={busy}>
        <legend>选择原件版本</legend>{task.candidates.map((item) => <div key={item.candidate_id}>
          <p>{item.subject_name} · 截至 {item.target_end} · {item.documents.length} 份文件</p>
          <p className="muted">{item.documents.map((doc) => `版本 ${doc.version} · ${doc.file_sha256.slice(0, 12)}`).join("；")}</p>
          <button type="button" className="button" onClick={() => void confirm(item.candidate_id)}>使用这组原件</button>
        </div>)}
      </fieldset> : null}
      {task.checkpoint === "acquisition_wait" && task.status === "waiting_review" && task.acquisition?.candidates?.length ? <fieldset className="fieldset" disabled={busy}>
        <legend>确认官方年报版本</legend>{task.acquisition.candidates.map((item) => <div key={item.candidate_id}>
          <p>{item.title} · 披露 {item.disclosed_at.slice(0, 10)} · {item.revision_kind === "revised" ? "修订版" : "原始版"}</p>
          <button type="button" className="button" onClick={() => void confirm(undefined, undefined, item)}>选择此版本</button>
        </div>)}
      </fieldset> : null}
      {task.acquisition?.acquisition_id ? <p role="status">获取任务 {task.acquisition.acquisition_id} · {task.acquisition.stage ?? "处理中"}</p> : null}
      {task.fact_job_id && task.checkpoint === "fact_wait" ? <p role="status">事实作业 {task.fact_job_id} 正在处理或等待主体确认。</p> : null}
      {task.authorization_required ? <p role="status">材料已登记，等待授权方开通使用权。授权完成后刷新状态。</p> : null}
      {task.checkpoint === "registered" && task.supplemental_evidence?.length ? <section>
        <h3>已登记补证</h3>
        <p>仅可按顺序启用已核验回执；输入变化后需重新授权。</p>
        {task.supplemental_evidence.filter((item) => item.revision === (task.active_evidence_revision_count ?? 1)).map((item) =>
          <button key={item.revision} type="button" className="button" disabled={busy || !["ready", "waiting_review"].includes(task.status)}
            onClick={() => void confirm(undefined, item)}>启用补证修订 {item.revision}</button>)}
      </section> : null}
      {task.authorization && task.status === "waiting_review" ? <button type="button" className="button" disabled={busy} onClick={() => void confirm()}>核验已有授权回执</button> : null}
      {task.status === "ready" ? <form onSubmit={(event) => { event.preventDefault(); void start(); }}>
        <fieldset className="fieldset" disabled={busy || uncertainStart}>
          <legend>确认材料与成文预算</legend>
          <p>财年 {task.fiscal_year} · 准备修订 {task.revision}。成文通过校验并发布后可在线阅读。</p>
          {budgetUnavailable ? <p role="status">当前授权缺少成文额度。请联系授权方核对。</p> : null}
          <div className="budget-grid">{DIMENSIONS.map(({ key, label }) => <label className="budget-field" key={key}>
            {label}（上限 {task.authorization?.budget_limits[key] ?? "0"}）
            <input type="text" inputMode="numeric" autoComplete="off" value={budget[key]} onChange={(event) => setBudget({ ...budget, [key]: event.target.value })} />
          </label>)}</div>
        </fieldset>
        <button type="submit" className="button button--primary" disabled={busy || !!writerProblem || budgetUnavailable}>{busy ? "正在提交启动…" : uncertainStart ? "重试并找回原任务" : "启动尽调并生成报告"}</button>
      </form> : null}
      <details><summary>查看冻结来源</summary><p>信息截止：{task.as_of}</p><ul>{task.candidates.filter((item) => item.candidate_id === task.selected).flatMap((item) => item.documents).map((doc) => <li key={doc.doc_id}>文档 {doc.doc_id} · 版本 {doc.version} · SHA-256 {doc.file_sha256}</li>)}</ul></details>
      {paused ? <p role="status">自动刷新已暂停。可手动刷新继续查看。</p> : null}
      <button type="button" className="button" disabled={busy} onClick={() => { setPaused(false); setRefresh((v) => v + 1); }}>刷新状态</button>
    </div> : null}
    {error ? <p className="notice notice--warning" role="alert">{error}</p> : null}
  </div>;
}

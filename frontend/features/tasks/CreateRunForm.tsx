"use client";

import Link from "next/link";
import { useState } from "react";

import type { ApiError } from "@/lib/api/errors";
import type { CreateRunInput } from "@/lib/api/runs";
import type { InputSummary } from "@/lib/api/schemas";
import {
  hasModelAllowance,
  modelBudgetError,
  suggestedBudget,
  type ReportMode,
  type TaskBudget,
} from "@/lib/tasks/create-options";

type SubmitResult =
  | { kind: "created"; runId: string }
  | { kind: "failed"; error: ApiError };

const DIMENSIONS = [
  { key: "tokens", label: "模型用量", hint: "以 tokens 计，限制本次任务的模型用量" },
  { key: "tool_calls", label: "调用次数", hint: "生成正文也占用一次调用额度" },
  { key: "replans", label: "分析调整次数", hint: "执行中允许调整分析计划的次数" },
] as const;

function periodText(input: InputSummary): string {
  const durations = input.periods.filter((period) => period.start);
  const latest = [...(durations.length ? durations : input.periods)]
    .sort((left, right) => right.end.localeCompare(left.end))[0];
  if (!latest) return "未提供";
  const primary = latest.start ? `${latest.start} 至 ${latest.end}` : `截至 ${latest.end}`;
  return `${primary}${input.periods.length > 1 ? ` · 另含 ${input.periods.length - 1} 个期间或时点` : ""}`;
}

function overBudgetDetail(error: ApiError): string | null {
  const over = error.details?.over_budget;
  if (!over || typeof over !== "object") return null;
  const parts = Object.entries(over as Record<string, unknown>).map(([key, value]) => {
    if (!value || typeof value !== "object") return key;
    const record = value as Record<string, unknown>;
    return `${key}：申请 ${String(record.requested)}，上限 ${String(record.ceiling)}`;
  });
  return parts.length > 0 ? parts.join("；") : null;
}

/**
 * 创建表单：只选择服务端登记且当前主体已授权的输入，预算不得超过服务端天花板。
 * 客户端校验只为即时反馈；最终授权、天花板与创建事务始终由服务端执行。
 */
export function CreateRunForm({
  inputs,
  onSubmit,
  onCreated,
}: {
  inputs: InputSummary[];
  onSubmit: (input: CreateRunInput) => Promise<SubmitResult>;
  onCreated: (runId: string) => void;
}) {
  const preferred = inputs.find((item) => item.subject_name && hasModelAllowance(item)) ??
    inputs.find(hasModelAllowance) ?? inputs[0];
  const [selected, setSelected] = useState(preferred?.input_sha256 ?? "");
  const [mode, setMode] = useState<ReportMode>("model");
  const [budget, setBudget] = useState<TaskBudget>(() => preferred
    ? suggestedBudget(preferred, "model")
    : { tokens: "0", tool_calls: "0", replans: "0" });
  const [requestId, setRequestId] = useState<string | null>(null);
  const [phase, setPhase] = useState<"idle" | "submitting" | "accepted">("idle");
  const [validation, setValidation] = useState<string | null>(null);
  const [result, setResult] = useState<SubmitResult | null>(null);

  const input = inputs.find((item) => item.input_sha256 === selected) ?? null;
  const ceiling = input?.budget_limits ?? null;

  function validate(): string | null {
    if (!input) return "请选择一个已登记输入。";
    for (const dimension of DIMENSIONS) {
      const raw = budget[dimension.key].trim();
      if (!/^\d+$/.test(raw)) return `${dimension.label} 必须是非负十进制整数。`;
      const ceilingText = ceiling?.[dimension.key];
      if (ceilingText && BigInt(raw) > BigInt(ceilingText)) {
        return `${dimension.label} 超过该输入的服务端上限 ${ceilingText}。`;
      }
    }
    return modelBudgetError(mode, budget);
  }

  async function submit(): Promise<void> {
    if (phase === "submitting" || !input) return;
    const problem = validate();
    setValidation(problem);
    if (problem) return;
    // 同一表单只生成一次请求身份：响应丢失后重提会命中服务端幂等记录，
    // 不会新建第二个 run。
    const id = requestId ?? crypto.randomUUID();
    setRequestId(id);
    setPhase("submitting");
    const outcome = await onSubmit({
      input_sha256: input.input_sha256,
      create_request_id: id,
      budget_limits: {
        tokens: budget.tokens.trim(),
        tool_calls: budget.tool_calls.trim(),
        replans: budget.replans.trim(),
      },
    });
    setResult(outcome);
    if (outcome.kind === "created") {
      setPhase("accepted");
      onCreated(outcome.runId);
      return;
    }
    if (outcome.error.kind !== "network" && outcome.error.kind !== "unavailable") {
      setRequestId(null);
    }
    setPhase("idle");
  }

  const failure = result?.kind === "failed" ? result.error : null;
  const over = failure ? overBudgetDetail(failure) : null;
  const retryable = failure?.kind === "network" || failure?.kind === "unavailable";
  const locked = phase !== "idle" || (retryable && requestId !== null);

  function changeMode(next: ReportMode) {
    setMode(next);
    if (input) setBudget(suggestedBudget(input, next));
    setValidation(null);
  }

  return (
    <form
      className="create-form"
      aria-labelledby="create-title"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <fieldset className="fieldset" disabled={locked}>
        <legend>1. 选择分析材料</legend>
        <p className="muted">
          请选择要分析的企业和期间。这里只显示你有权使用的材料。
        </p>
        {inputs.map((item) => {
          const periods = periodText(item);
          return (
            <label className="input-option" key={item.input_sha256}>
              <input
                type="radio"
                name="input"
                value={item.input_sha256}
                checked={selected === item.input_sha256}
                onChange={() => {
                  setSelected(item.input_sha256);
                  setBudget(suggestedBudget(item, mode));
                  setValidation(null);
                }}
              />
              <span className="input-option__body">
                <span className="input-option__title">
                  {item.subject_name ?? "企业名称未登记"}
                  <span className="muted">（{item.currency}）</span>
                </span>
                <span className="input-option__meta">
                  期间 {periods || "未提供"} · {item.document_count} 份文件
                </span>
                <span className="input-option__meta">
                  {hasModelAllowance(item) ? "有模型调用额度" : "当前仅支持规则检查"}
                  {" · 材料编号 "}{item.input_sha256.slice(0, 10)}
                </span>
              </span>
            </label>
          );
        })}
      </fieldset>

      {input && input.periods.length > 1 ? (
        <details className="material-periods">
          <summary>查看所选材料的全部期间</summary>
          <ul>{[...input.periods].sort((left, right) => right.end.localeCompare(left.end)).map((period, index) => (
            <li key={`${period.start}-${period.end}-${index}`}>
              {period.start ? `${period.start} 至 ${period.end}` : `截至 ${period.end}（时点）`}
            </li>
          ))}</ul>
        </details>
      ) : null}

      <fieldset className="fieldset" disabled={locked}>
        <legend>2. 选择交付内容</legend>
        <label className="input-option">
          <input type="radio" name="report-mode" value="model" checked={mode === "model"} onChange={() => changeMode("model")} />
          <span className="input-option__body">
            <strong>分析并生成报告正文</strong>
            <span className="muted">请求后台模型整理摘要、财务变化、检查结果和待补材料，完成后可在线阅读。</span>
          </span>
        </label>
        <label className="input-option">
          <input type="radio" name="report-mode" value="rules" checked={mode === "rules"} onChange={() => changeMode("rules")} />
          <span className="input-option__body">
            <strong>仅做规则检查</strong>
            <span className="muted">查看数值、勾稽结果和证据，不生成连贯的报告正文，不调用成文模型。</span>
          </span>
        </label>
      </fieldset>

      <fieldset className="fieldset" disabled={locked}>
        <legend>3. 确认用量上限</legend>
        <p className="muted">以下是本次任务最多允许使用的额度，不是费用报价。实际用量在任务完成后查看。</p>
        {mode === "model" && input && !hasModelAllowance(input) ? (
          <p className="notice notice--warning" role="status">这份材料没有模型调用额度。请选择其他材料，或切换为“仅做规则检查”。</p>
        ) : null}
        <div className="budget-grid">
          {DIMENSIONS.map((dimension) => (
            <label className="budget-field" key={dimension.key}>
              <span className="budget-field__label">
                {dimension.label}
                {ceiling ? <span className="muted">（上限 {ceiling[dimension.key]}）</span> : null}
              </span>
              <input
                id={`budget-${dimension.key}`}
                name={dimension.key}
                type="text"
                inputMode="numeric"
                autoComplete="off"
                value={budget[dimension.key]}
                readOnly={mode === "rules" && dimension.key !== "replans"}
                onChange={(event) => {
                  setBudget((current) => ({ ...current, [dimension.key]: event.target.value }));
                  setValidation(null);
                }}
                aria-describedby={`budget-${dimension.key}-hint`}
              />
              <span className="muted" id={`budget-${dimension.key}-hint`}>
                {dimension.hint}
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="create-review" aria-label="本次交付说明">
        <strong>{mode === "model" ? "本次请求：财务分析与报告正文" : "本次请求：规则检查结果"}</strong>
        <p>分析对象：{input?.subject_name ?? "企业名称未登记"}。材料不足的部分会在结果中说明；任务执行完成不代表全部尽调事项已完成。</p>
        {mode === "model" ? <p className="muted">模型用量上限 {budget.tokens} tokens · 调用上限 {budget.tool_calls} 次。生成仍需后台模型配置可用，额度不足可能导致任务失败。</p> : null}
      </div>

      {validation ? (
        <p className="notice notice--warning" role="alert">
          {validation}
        </p>
      ) : null}
      {failure ? (
        <div className="notice notice--warning" role="alert">
          <p>
            {failure.kind === "network" || failure.kind === "unavailable"
              ? "暂时没有收到创建结果。已保留本次选择，请点击“核对创建结果”，避免重复创建任务。"
              : `创建未被受理：${failure.message}`}
          </p>
          {over ? <p>超出上限的维度：{over}</p> : null}
          <p className="muted">
            服务端说明：{failure.message}
            {failure.traceId ? `（追踪号 ${failure.traceId}）` : ""}
          </p>
        </div>
      ) : null}
      {phase === "accepted" ? (
        <p className="notice" role="status">
          任务已创建，正在打开进度页面。分析完成后，可从任务页阅读结果。
        </p>
      ) : null}

      <div className="actions">
        <button type="submit" className="button button--primary" disabled={phase !== "idle"}>
          {phase === "submitting"
            ? "提交中…"
            : retryable && requestId
              ? "核对创建结果"
              : mode === "model" ? "开始分析并生成报告" : "开始规则检查"}
        </button>
        <Link className="button" href="/tasks">
          返回任务列表
        </Link>
      </div>
    </form>
  );
}

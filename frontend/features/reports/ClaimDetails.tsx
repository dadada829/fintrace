"use client";

/**
 * 计算依赖面板：读取 `/p7/runs/{runId}/claims/{claimId}`。
 *
 * 参数顺序固定为 (runId, claimId)；两者都是 UUID，传反不会报类型错误，
 * 只会请求到另一个 run 的资源。回归测试覆盖该顺序。
 */
import { useCallback, useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { ApiError, isApiError } from "@/lib/api/errors";
import { fetchClaim } from "@/lib/api/reports";
import type { ClaimDocument } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import {
  citationLocator,
  periodText,
  scaleText,
  valueText,
} from "@/lib/reports/labels";
import type { CitationSource } from "@/lib/reports/payload";
import { stateForError, type ViewState } from "@/lib/ui/states";

type DetailState =
  | { status: "loading" }
  | { status: "error"; state: ViewState; error: ApiError }
  | { status: "loaded"; data: ClaimDocument };

function SourceBlock({ label, source }: { label: string; source: CitationSource }) {
  return (
    <div className="claim-input">
      <div className="claim-input__head">
        <span className="claim-input__role">{label}</span>
        <span className="claim-input__meta">{citationLocator(source)}</span>
      </div>
      <div className="claim-input__meta mono">
        文档 {source.doc_id} · 原件摘要 {source.file_sha256}
      </div>
      <blockquote className="quote">{source.raw_text}</blockquote>
    </div>
  );
}

export function ClaimDetails({ runId, claimId }: { runId: string; claimId: string }) {
  const store = useSessionStore();
  const [reloadKey, setReloadKey] = useState(0);
  const key = `${runId}|${claimId}|${reloadKey}`;
  const [result, setResult] = useState<{ key: string; state: DetailState } | null>(null);
  const state: DetailState = result?.key === key ? result.state : { status: "loading" };

  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => fetchClaim(runId, claimId, session), controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setResult({ key, state: { status: "loaded", data } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = isApiError(error)
          ? error
          : new ApiError({ kind: "unavailable", message: "读取计算依赖失败" });
        const viewState = stateForError(apiError);
        if (!viewState) return;
        setResult({ key, state: { status: "error", state: viewState, error: apiError } });
      });
    return () => controller.abort();
  }, [runId, claimId, key, store]);

  const retry = useCallback(() => setReloadKey((value) => value + 1), []);

  if (state.status === "loading") {
    return (
      <p className="report-note" role="status">
        正在读取计算依赖…
      </p>
    );
  }

  if (state.status === "error") {
    return (
      <StatusView
        state={state.state}
        detail={state.error.message}
        traceId={state.error.traceId}
        onRetry={retry}
      />
    );
  }

  const claim = state.data.claim;
  const inputs = claim.inputs ?? [];

  return (
    <div>
      {claim.incomplete ? (
        <p className="report-note" role="alert">
          该数值的部分输入事实缺失，未补造数值：{claim.missing_fact_ids.join("、") || "未标注"}
        </p>
      ) : null}

      {claim.source ? <SourceBlock label="直接来源" source={claim.source} /> : null}
      {inputs.length > 0 ? (
        <div>
          <h5 className="report-subtitle">输入（{inputs.length}）</h5>
          {inputs.map((input) => (
            <div className="claim-input" key={`${input.role}-${input.fact_id}`}>
              <div className="claim-input__head">
                <span className="claim-input__role">{input.role}</span>
                <span className="claim-input__meta">
                  {input.metric_code || "未标注指标"}
                  {input.fact_kind ? ` · ${input.fact_kind}` : ""}
                  {input.source_kind ? ` · ${input.source_kind}` : ""}
                </span>
              </div>
              <div>
                {valueText(input.value, input.unit, input.currency ?? null)}
                {input.period ? `（${periodText(input.period)}）` : ""}
                {input.scale !== 1 ? ` · ${scaleText(input.scale)}` : ""}
              </div>
              {input.source ? (
                <>
                  <div className="claim-input__meta">{citationLocator(input.source)}</div>
                  <div className="claim-input__meta mono">
                    文档 {input.source.doc_id} · 原件摘要 {input.source.file_sha256}
                  </div>
                  <blockquote className="quote">{input.source.raw_text}</blockquote>
                </>
              ) : (
                <p className="report-note">该输入未返回原始来源片段。</p>
              )}
            </div>
          ))}
        </div>
      ) : claim.source ? null : (
        <p className="report-note">该数值没有可展开的输入依赖。</p>
      )}

      {claim.formula_id ? (
        <p className="report-note">
          公式：<span className="mono">{claim.formula_id}</span>
          {claim.formula_version ? ` · 版本 ${claim.formula_version}` : ""}
        </p>
      ) : null}
      {claim.citation_ids.length > 0 ? (
        <p className="report-note">
          引用：
          {claim.citation_ids.map((citationId) => (
            <a key={citationId} href={`#citation-${citationId}`} className="mono">
              {" "}
              {citationId.slice(0, 8)}
            </a>
          ))}
        </p>
      ) : null}
      <p className="report-note">
        输入值、单位与来源均来自服务端；页面不做单位换算或重新计算。
      </p>
    </div>
  );
}

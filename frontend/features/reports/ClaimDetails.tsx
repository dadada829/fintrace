"use client";

/**
 * 计算依据面板：读取 `/p7/runs/{runId}/claims/{claimId}`。
 *
 * 展示输入指标的中文名称、角色、数值、单位、期间与来源位置/原文；
 * 不展示文档 UUID、原件摘要、事实 ID 或公式内部标识。
 */
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";

import { StatusView } from "@/components/StatusView";
import { ApiError, isApiError } from "@/lib/api/errors";
import { fetchClaim } from "@/lib/api/reports";
import type { ClaimDocument, ClaimInputView } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import {
  citationAnchorId,
  documentLabel,
  formulaLabel,
  metricName,
  roleName,
  sourceHref,
} from "@/lib/reports/business";
import { citationLocator, periodText, valueText } from "@/lib/reports/labels";
import type { CitationSource, DocumentRef } from "@/lib/reports/payload";
import { stateForError, type ViewState } from "@/lib/ui/states";

import { NormalizationDetails } from "./NormalizationDetails";

type DetailState =
  | { status: "loading" }
  | { status: "error"; state: ViewState; error: ApiError }
  | { status: "loaded"; data: ClaimDocument };

function SourceAction({
  runId,
  docId,
  citationIds,
  documents,
  citationNumbers,
  claimNumber,
}: {
  runId: string;
  docId: string;
  citationIds: string[];
  documents: DocumentRef[];
  citationNumbers: Map<string, number>;
  claimNumber: number;
}) {
  const document = documents.find((item) => item.doc_id === docId);
  const citationNo = citationIds
    .map((citationId) => citationNumbers.get(citationId))
    .find((number): number is number => typeof number === "number");
  if (
    !document ||
    !["html_filing", "native_pdf", "scanned_pdf"].includes(document.source_kind) ||
    citationNo === undefined
  ) {
    return null;
  }
  const href = sourceHref(runId, docId, documents, citationNo, {
    kind: "claim",
    number: claimNumber,
  });
  return href ? (
    <Link className="button button--small" href={href}>
      查看原文
    </Link>
  ) : null;
}

function SourceBlock({
  label,
  source,
  documents,
  nameByDoc,
  runId,
  citationIds,
  citationNumbers,
  claimNumber,
}: {
  label: string;
  source: CitationSource;
  documents: DocumentRef[];
  nameByDoc: Map<string, string | null>;
  runId: string;
  citationIds: string[];
  citationNumbers: Map<string, number>;
  claimNumber: number;
}) {
  return (
    <div className="claim-input">
      <div className="claim-input__head">
        <span className="claim-input__role">{label}</span>
        <span className="claim-input__meta">
          {documentLabel(source.doc_id, documents, nameByDoc)} · {citationLocator(source)}
        </span>
        <SourceAction
          runId={runId}
          docId={source.doc_id}
          citationIds={citationIds}
          documents={documents}
          citationNumbers={citationNumbers}
          claimNumber={claimNumber}
        />
      </div>
      <blockquote className="quote">{source.raw_text}</blockquote>
      <NormalizationDetails source={source} />
    </div>
  );
}

function InputRow({
  input,
  documents,
  nameByDoc,
  runId,
  citationNumbers,
  claimNumber,
}: {
  input: ClaimInputView;
  documents: DocumentRef[];
  nameByDoc: Map<string, string | null>;
  runId: string;
  citationNumbers: Map<string, number>;
  claimNumber: number;
}) {
  const label = input.metric_name ?? metricName(input.metric_code);
  const primary = label === "指标名称未登记" ? roleName(input.role) : label;
  return (
    <div className="claim-input">
      <div className="claim-input__head">
        <span className="claim-input__role">{primary}</span>
        {input.period ? (
          <span className="claim-input__meta">{periodText(input.period)}</span>
        ) : null}
      </div>
      <div>{valueText(input.value, input.unit, input.currency ?? null)}</div>
      {input.source ? (
        <>
          <div className="claim-input__meta">
            {documentLabel(input.source.doc_id, documents, nameByDoc)} ·{" "}
            {citationLocator(input.source)}
          </div>
          <blockquote className="quote">{input.source.raw_text}</blockquote>
          <NormalizationDetails source={input.source} />
          <SourceAction
            runId={runId}
            docId={input.source.doc_id}
            citationIds={input.citation_ids}
            documents={documents}
            citationNumbers={citationNumbers}
            claimNumber={claimNumber}
          />
        </>
      ) : (
        <p className="report-note">该输入未提供原始来源片段。</p>
      )}
    </div>
  );
}

export function ClaimDetails({
  runId,
  claimId,
  claimNumber,
  documents,
  citationNumbers,
  nameByDoc,
}: {
  runId: string;
  claimId: string;
  claimNumber: number;
  documents: DocumentRef[];
  citationNumbers: Map<string, number>;
  nameByDoc: Map<string, string | null>;
}) {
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
          : new ApiError({ kind: "unavailable", message: "读取计算依据失败" });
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
        正在读取计算依据…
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
          该数值有 {claim.missing_fact_ids.length || "若干"} 项输入缺失，相关结论可能不完整；未补造数值。
        </p>
      ) : null}

      {claim.source_kind !== "calculation" ? (
        <p className="report-note">指标：{claim.metric_name ?? "指标名称未登记"}</p>
      ) : null}

      {claim.source ? (
        <SourceBlock
          label="直接来源"
          source={claim.source}
          documents={documents}
          nameByDoc={nameByDoc}
          runId={runId}
          citationIds={claim.citation_ids}
          citationNumbers={citationNumbers}
          claimNumber={claimNumber}
        />
      ) : null}

      {inputs.length > 0 ? (
        <div>
          <h5 className="report-subtitle">计算输入（{inputs.length}）</h5>
          {inputs.map((input) => (
            <InputRow
              key={`${input.role}-${input.fact_id}`}
              input={input}
              documents={documents}
              nameByDoc={nameByDoc}
              runId={runId}
              citationNumbers={citationNumbers}
              claimNumber={claimNumber}
            />
          ))}
        </div>
      ) : claim.source ? null : (
        <p className="report-note">该数值没有可展开的计算输入。</p>
      )}

      {claim.source_kind === "calculation" ? (
        <p className="report-note">计算依据：{formulaLabel(claim.formula_id)}</p>
      ) : null}
      {claim.citation_ids.length > 0 ? (
        <p className="report-note">
          相关证据：
          {claim.citation_ids.map((citationId) => {
            const number = citationNumbers.get(citationId);
            return number ? (
              <a key={citationId} href={`#${citationAnchorId(number)}`}>
                {" "}
                引用 {number}
              </a>
            ) : null;
          })}
        </p>
      ) : null}
      <p className="report-note">输入值、单位与来源均来自已发布报告；页面不做单位换算或重新计算。</p>
    </div>
  );
}

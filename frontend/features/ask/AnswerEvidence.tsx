"use client";

import { useEffect, useRef, useState } from "react";

import { PdfSourceViewer } from "@/features/reports/PdfSourceViewer";

import { productPdf } from "./product-api";

type Locator = {
  page_no: number | null;
  bbox: number[] | null;
  row_idx: number | null;
  col_idx: number | null;
  block_order?: number | null;
  source_anchor: string | null;
};

type Citation = {
  evidence_id: string;
  doc_id: string;
  document_hash: string;
  source_version: number;
  parser_version: string;
  locator_version: string;
  quote_normalization_version: string;
  quote_hash: string;
  locators: Locator[];
  quote: string;
};

type Source = Omit<Citation, "quote"> & { source_ref: string; label: string };
type Numeric = {
  evidence_id: string;
  value: string;
  exact_value: string;
  currency: string | null;
  unit: string;
  scale: number;
  scope: string | null;
  period_start: string | null;
  period_end: string | null;
  calc_formula: string | null;
  source_type: string;
};

export type Answer = {
  answer: string;
  gaps?: string[];
  warnings?: string[];
  citations?: Citation[];
  sources?: Source[];
  segments?: { text: string; source_refs: string[]; numeric?: Numeric }[];
  evidence?: {
    items: (Numeric & { source_fragments: Omit<Citation, "evidence_id">[] })[];
  };
  answer_view?: {
    version: string;
    sufficiency: string;
    health: string;
    requirements: { kind: string; detail: string; satisfied: boolean; gap: string | null }[];
    gaps: string[];
    numeric_segment_indexes: number[];
    source_refs: string[];
    pdf_source_refs: string[];
    preferred_locators?: Record<string, number>;
    candidate_evidence_ids: string[];
  };
};

export type EvidenceSelection = { source: Source; citation?: Citation; pdf: boolean; preferred?: number };

function locatorKind(locator?: Locator): "table_cell" | "narrative" | "page" {
  if (locator?.row_idx != null && locator.col_idx != null) return "table_cell";
  return locator?.block_order != null || locator?.source_anchor ? "narrative" : "page";
}

const locatorLabels = { table_cell: "数值原格", narrative: "段落定位", page: "整页定位" };

const statusLabels: Record<string, string> = {
  sufficient: "证据充分", insufficient: "证据不足", ambiguous: "待澄清", conflicting: "证据冲突",
};

function sourceCitation(source: Source, citations: Citation[]) {
  return citations.find((citation) => (
    citation.evidence_id === source.evidence_id &&
    citation.doc_id === source.doc_id && citation.document_hash === source.document_hash &&
    citation.source_version === source.source_version && citation.parser_version === source.parser_version &&
    citation.locator_version === source.locator_version &&
    citation.quote_normalization_version === source.quote_normalization_version &&
    citation.quote_hash === source.quote_hash &&
    JSON.stringify(citation.locators) === JSON.stringify(source.locators)
  ));
}

export function AnswerEvidence({ answer, onSource }: { answer: Answer; onSource: (selection: EvidenceSelection, trigger: HTMLButtonElement) => void }) {
  const view = answer.answer_view?.version === "answer-view-v1" ? answer.answer_view : undefined;
  const sources = new Map(answer.sources?.map((source) => [source.source_ref, source]));
  const citations = answer.citations ?? [];
  const gaps = [...new Set([...(view?.gaps ?? answer.gaps ?? []), ...(answer.warnings ?? [])])];
  const numbers = new Set(view?.numeric_segment_indexes);
  const candidates = new Set(view?.candidate_evidence_ids);

  function sourceButtons(refs: string[]) {
    const preferred = view?.preferred_locators ?? {};
    const ordered = [...refs.filter((ref) => ref in preferred), ...refs.filter((ref) => !(ref in preferred))];
    return ordered.map((ref) => {
      const source = sources.get(ref);
      if (!source || !view?.source_refs.includes(ref)) return null;
      const citation = sourceCitation(source, citations);
      const position = preferred[ref];
      const locator = source.locators[position ?? 0];
      const page = locator?.page_no ?? source.locators.find((item) => item.page_no !== null)?.page_no;
      return (
        <button key={ref} className="button button--quiet" type="button" onClick={(event) => onSource({ source, citation, pdf: view.pdf_source_refs.includes(ref), preferred: preferred[ref] }, event.currentTarget)}>
          {ref} · {page == null && !locator?.source_anchor ? "查看片段" : locatorLabels[locatorKind(locator)]}
          {page == null ? "" : ` · 文件第 ${page} 页`}
        </button>
      );
    });
  }

  return (
    <div className="ask-answer">
      {view && <small className="ask-status">{view.health === "failed" ? "检索失败" : statusLabels[view.sufficiency] ?? view.sufficiency}</small>}
      {view && answer.segments?.length ? answer.segments.map((segment, index) => (
        <section key={index}>
          <p>{segment.text}</p>
          {numbers.has(index) && segment.numeric && (
            <dl className="ask-numeric">
              <div><dt>原始值</dt><dd>{segment.numeric.value} {segment.numeric.currency} {segment.numeric.unit}（倍率 {segment.numeric.scale}）</dd></div>
              <div><dt>期间</dt><dd>{segment.numeric.period_start && <><time>{segment.numeric.period_start}</time> 至 </>}{segment.numeric.period_end ? <time>{segment.numeric.period_end}</time> : "未登记"}</dd></div>
              <div><dt>口径</dt><dd>{segment.numeric.scope === "consolidated" ? "合并" : segment.numeric.scope === "parent" ? "母公司" : segment.numeric.scope || "未登记"}</dd></div>
              <div><dt>来源</dt><dd>{segment.numeric.calc_formula || (segment.numeric.source_type === "table" ? "原表回退" : "财务事实")}</dd></div>
            </dl>
          )}
          {!!segment.source_refs.length && <div className="ask-actions">{sourceButtons(segment.source_refs)}</div>}
        </section>
      )) : <p>{answer.answer}</p>}
      {candidates.size > 0 && <details><summary>待核对的候选证据</summary><ul>
        {answer.evidence?.items.filter((item) => candidates.has(item.evidence_id)).map((item) => (
          <li key={item.evidence_id}>
            {item.value} {item.currency} {item.unit}（倍率 {item.scale}） · {item.scope || "口径未明"} · {item.period_end || "期间未明"}
            {item.source_fragments.map((fragment, index) => <blockquote key={index}>{fragment.quote}</blockquote>)}
          </li>
        ))}
      </ul></details>}
      {!view?.source_refs.length && citations.length > 0 && <details><summary>原文片段</summary>
        {citations.map((citation, index) => <blockquote key={index}>{citation.quote}</blockquote>)}
      </details>}
      {(gaps.length > 0 || !!view?.requirements.length) && <details open={gaps.length > 0}><summary>证据要求与缺口</summary><ul>
        {view?.requirements.map((requirement, index) => <li key={index}>{requirement.detail || requirement.kind} · {requirement.satisfied ? "已满足" : requirement.gap || "缺少证据"}</li>)}
        {gaps.map((gap) => <li key={gap}>{gap}</li>)}
      </ul></details>}
    </div>
  );
}

export function EvidenceReader({ selection, onClose, onExpired }: { selection: EvidenceSelection; onClose: () => void; onExpired: () => void }) {
  const { source, citation, pdf } = selection;
  const pages = source.locators.filter((locator) => (locator.page_no ?? 0) > 0);
  const [index, setIndex] = useState(() => Math.max(0, pages.findIndex((page) => page === source.locators[selection.preferred ?? 0])));
  const [data, setData] = useState<ArrayBuffer | null>(null);
  const [failed, setFailed] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const locator = pages[index];
  const kind = locatorKind(locator);
  const bbox = kind === "page" ? null : locator?.bbox ?? null;
  const preferred = source.locators[selection.preferred ?? 0];
  const htmlAnchors = new Set(source.locators.map((location) => location.source_anchor).filter(Boolean));

  useEffect(() => { heading.current?.focus(); }, []);

  useEffect(() => {
    if (!pdf) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const response = await productPdf(source.doc_id, source.document_hash, controller.signal);
        if (!controller.signal.aborted && response.status === 401) {
          onExpired();
          return;
        }
        if (response.status !== 200 || response.headers.get("ETag") !== `"${source.document_hash}"` || response.headers.get("Content-Type") !== "application/pdf") {
          throw new Error("PDF unavailable");
        }
        const raw = await response.arrayBuffer();
        if (!controller.signal.aborted) setData(raw);
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      }
    })();
    return () => controller.abort();
  }, [pdf, source.doc_id, source.document_hash, onExpired]);

  return (
    <aside className="ask-reader" aria-label="来源原文" onKeyDown={(event) => {
      if (event.key === "Escape" && !event.defaultPrevented) {
        event.preventDefault();
        onClose();
      }
    }}>
      <header><h2 ref={heading} tabIndex={-1}>{source.label}</h2><button type="button" className="button button--quiet" onClick={onClose}>关闭原文</button></header>
      {locator && <p>{locatorLabels[kind]}{bbox ? "" : " · 无区域坐标"}</p>}
      {citation && <blockquote>{citation.quote}</blockquote>}
      {!pages.length && [...htmlAnchors].map((anchor) => <p key={anchor}><small>源锚点 · {anchor}</small></p>)}
      {!pages.length && preferred?.row_idx != null && preferred.col_idx != null && (
        <p><small>原表第 {preferred.row_idx + 1} 行 · 第 {preferred.col_idx + 1} 列</small></p>
      )}
      {pdf && !failed && !data && <p role="status">正在读取已授权 PDF…</p>}
      {failed && <p role="status">原件目前不可读取，仍可核对已保存的引文。</p>}
      {!pdf && pages.length > 0 && <p>该引文的定位版本当前不可用。</p>}
      {data && locator && locator.page_no !== null && <>
        {pages.length > 1 && <label className="ask-field">引文位置
          <select value={index} onChange={(event) => setIndex(Number(event.target.value))}>
            {pages.map((position, positionIndex) => <option key={positionIndex} value={positionIndex}>
              文件第 {position.page_no} 页 · {locatorLabels[locatorKind(position)]}{position.row_idx === null ? "" : ` · 行 ${position.row_idx + 1}`}{position.col_idx === null ? "" : ` · 列 ${position.col_idx + 1}`} · 引文 {positionIndex + 1}
            </option>)}
          </select>
        </label>}
        <PdfSourceViewer key={index} data={data} source={{
          doc_id: source.doc_id, citation_no: index + 1, page_count: locator.page_no,
          target: { page_no: locator.page_no, bbox, precision: bbox ? "region" : "page", kind },
        }} summary={{ label: source.source_ref, period: "原文引文", value: null, unit: null }} />
      </>}
    </aside>
  );
}

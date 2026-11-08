"use client";

/**
 * F1b：HTML 来源阅读与精确引用定位。
 *
 * 只消费服务端结构化安全表示（JSON），不注入原始 HTML、脚本或外部链接。
 * 目标由报告内引用序号确定；URL 只带文档序号与引用序号，不带哈希或 UUID。
 */
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type MutableRefObject } from "react";

import { StatusView } from "@/components/StatusView";
import { PdfSourceViewer } from "@/features/reports/PdfSourceViewer";
import { TextAmountSource } from "@/features/reports/TextAmountSource";
import { ApiError, isApiError } from "@/lib/api/errors";
import {
  fetchReport,
  fetchSourceFile,
  fetchSourceHtml,
  fetchSourcePdf,
} from "@/lib/api/reports";
import type {
  ReportDocument,
  SourceCell,
  SourceHtml,
  SourceParagraph,
  SourcePdf,
} from "@/lib/api/schemas";
import { useSession, useSessionStore } from "@/lib/auth/session";
import { businessUnit, formulaLabel } from "@/lib/reports/business";
import { parseReportPayload, type ReportViewPayload } from "@/lib/reports/payload";
import {
  assertSourceBytes,
  assertSourceIdentity,
} from "@/lib/reports/source-identity";
import { stateForError, type ViewState } from "@/lib/ui/states";

type Load =
  | { phase: "loading" }
  | { phase: "error"; state: ViewState; message: string; traceId: string | null }
  | {
      phase: "ready";
      report: ReportDocument;
      payload: ReportViewPayload;
      citationNo: number;
      docOrdinal: number;
      kind: "html";
      source: SourceHtml;
    }
  | {
      phase: "ready";
      report: ReportDocument;
      payload: ReportViewPayload;
      citationNo: number;
      docOrdinal: number;
      kind: "pdf";
      source: SourcePdf;
      bytes: ArrayBuffer;
    };

function periodShort(period: ReportViewPayload["claims"][number]["period"]): string {
  return period.kind === "point_in_time"
    ? period.end
    : `${period.start ?? "—"} 至 ${period.end}`;
}

function PdfSourcePage({
  runId,
  report,
  payload,
  source,
  bytes,
  citationNo,
  docOrdinal,
  returnTo,
}: {
  runId: string;
  report: ReportDocument;
  payload: ReportViewPayload;
  source: SourcePdf;
  bytes: ArrayBuffer;
  citationNo: number;
  docOrdinal: number;
  returnTo: string;
}) {
  const citation = payload.citations[citationNo - 1]!;
  const claimNumbers = citation.claim_ids
    .map((claimId) => payload.claims.findIndex((item) => item.claim_id === claimId) + 1)
    .filter((number) => number > 0);
  const metricByClaim = new Map(
    report.claim_metrics.map((metric) => [metric.claim_id, metric.metric_name]),
  );
  const claimRefs = claimNumbers
    .map((number) => {
      const claim = payload.claims[number - 1]!;
      const metric = metricByClaim.get(claim.claim_id);
      const name =
        claim.source_kind === "calculation"
          ? formulaLabel(claim.formula_id)
          : (metric ?? "指标名称未登记");
      return {
        number,
        name,
        derived: claim.source_kind === "calculation",
        label: `${claim.source_kind === "calculation" ? "派生值" : "直接值"} · ${name} · ${periodShort(claim.period)}`,
        unit: claim.unit,
      };
    })
    .sort((left, right) => Number(left.derived) - Number(right.derived));
  const directLabels = [...new Set(claimRefs.filter((ref) => !ref.derived).map((ref) => ref.name))];
  const businessLabel =
    directLabels.length === 1
      ? directLabels[0]!
      : claimRefs.length === 0 && source.target.kind === "narrative"
        ? "披露段落"
        : "指标名称未登记";
  const periods = [...new Set(claimNumbers.map((number) => periodShort(payload.claims[number - 1]!.period)))];
  const targetPeriod =
    periods.length === 1
      ? periods[0]!
      : periods.length > 1
        ? "多个期间"
        : "未绑定数值期间";
  const directUnits = [
    ...new Set(claimRefs.filter((ref) => !ref.derived).map((ref) => ref.unit)),
  ];
  const unit = directUnits.length === 1 ? businessUnit(directUnits[0]!) : null;
  const counts = new Map<string, number>();
  for (const ref of claimRefs) counts.set(ref.label, (counts.get(ref.label) ?? 0) + 1);
  const pageLabel = `PDF 第 ${source.target.page_no} 页`;
  return (
    <div className="report source-page">
      <nav className="breadcrumb" aria-label="位置">
        <Link href="/tasks">任务</Link>
        <span aria-hidden="true">/</span>
        <Link href={`/reports/${runId}`}>报告</Link>
        <span aria-hidden="true">/</span>
        <span>来源</span>
      </nav>
      <header className="source-heading">
        <div>
          <h1 className="report-title">来源原文</h1>
          <p className="source-document">
            申报文件 {docOrdinal}（{source.filename ?? "文件名未登记"}） · PDF 原件
          </p>
        </div>
        <BackToReport runId={runId} returnTo={returnTo} />
      </header>
      <section className="source-context" aria-label="引用上下文">
        <p>
          <strong>引用 {citationNo}</strong> · {source.supports}
        </p>
        <p className="source-target">
          目标：<strong>{businessLabel} · {targetPeriod}</strong>
          {source.target.raw_text ? ` · ${source.target.raw_text.trim()}` : ""}
          {unit ? ` · 原文单位：${unit}` : ""}
        </p>
        <p className="report-note">
          引用位置：{pageLabel}
          {source.target.precision === "region" ? " · 区域定位" : " · 页级定位，暂无精确区域"}
        </p>
        {claimRefs.length > 0 ? (
          <p>
            相关数值：
            {claimRefs.map((ref) => (
              <Link key={ref.number} href={`/reports/${runId}#claim-${ref.number}`}>
                {counts.get(ref.label)! > 1 ? `${ref.label}（数值 ${ref.number}）` : ref.label}
              </Link>
            ))}
          </p>
        ) : null}
      </section>
      <PdfSourceViewer
        key={`${source.doc_id}:${source.citation_no}:${source.file_sha256}`}
        source={source}
        data={bytes}
        summary={{
          label: businessLabel,
          period: targetPeriod,
          value:
            source.target.kind === "table_cell"
              ? (source.target.raw_text?.trim() ?? null)
              : null,
          unit,
        }}
      />
    </div>
  );
}

function BackToReport({
  runId,
  returnTo,
}: {
  runId: string;
  returnTo: string;
}) {
  const label = returnTo.startsWith("claim-")
    ? `返回数值 ${returnTo.slice("claim-".length)}`
    : `返回引用 ${returnTo.slice("citation-".length)}`;
  return (
    <div className="status__actions">
      <Link className="button" href={`/reports/${runId}#${returnTo}`}>
        {label}
      </Link>
      <Link className="button button--ghost" href={`/reports/${runId}`}>
        返回报告
      </Link>
    </div>
  );
}

function SourceTable({ source, cellRefs }: {
  source: SourceHtml;
  cellRefs: MutableRefObject<Map<string, HTMLElement>>;
}) {
  const table = source.table;
  const target = source.target.kind === "table_cell" ? source.target : null;
  if (!table || !target) return null;
  const rows = new Map<number, SourceCell[]>();
  for (const cell of table.cells) {
    rows.set(cell.row, [...(rows.get(cell.row) ?? []), cell]);
  }
  const ordered = [...rows.entries()].sort(([left], [right]) => left - right);
  const headerRows = ordered.filter(
    ([rowNumber, cells]) =>
      rowNumber < table.header_rows &&
      cells.filter((cell) => cell.text.trim() !== "").length >= 2,
  );
  const bodyRows = ordered.filter(([rowNumber]) => rowNumber >= table.header_rows);
  const renderRow = ([rowNumber, cells]: [number, SourceCell[]]) => (
    <tr key={rowNumber}>
      {cells
        .sort((left, right) => left.col - right.col)
        .map((cell) => {
          const isTarget = cell.cell_id === target.cell_id;
          const Tag = cell.is_header ? "th" : "td";
          return (
            <Tag
              key={cell.cell_id}
              ref={(node) => {
                if (node) cellRefs.current.set(cell.cell_id, node);
                else cellRefs.current.delete(cell.cell_id);
              }}
              scope={cell.is_header ? "col" : undefined}
              rowSpan={cell.row_span > 1 ? cell.row_span : undefined}
              colSpan={cell.col_span > 1 ? cell.col_span : undefined}
              className={`source-cell${cell.is_header ? " source-cell--header" : ""}${
                cell.value_type === "number" ? " source-cell--number" : ""
              }${isTarget ? " source-cell--target" : ""}`}
              tabIndex={isTarget ? -1 : undefined}
              aria-label={
                isTarget
                  ? `目标单元格，第 ${cell.row + 1} 行第 ${cell.col + 1} 列`
                  : undefined
              }
              aria-current={isTarget ? "true" : undefined}
            >
              {isTarget ? <span className="source-cell__marker">目标单元格</span> : null}
              {cell.text}
            </Tag>
          );
        })}
    </tr>
  );
  return (
    <div className="source-table-scroll" role="region" aria-label="来源表格，可横向滚动" tabIndex={0}>
      <table className="source-table">
        <caption className="source-table__caption">
          表 {table.ordinal}
          {table.title ? ` · ${table.title}` : ""}
          {table.unit ? ` · 原文单位：${businessUnit(table.unit)}` : ""}
        </caption>
        {headerRows.length > 0 ? <thead>{headerRows.map(renderRow)}</thead> : null}
        <tbody>{bodyRows.map(renderRow)}</tbody>
      </table>
    </div>
  );
}

function SourceParagraphs({
  source,
  paragraphRefs,
}: {
  source: SourceHtml;
  paragraphRefs: MutableRefObject<Map<string, HTMLElement>>;
}) {
  return (
    <div className="source-paragraphs">
      {source.paragraphs.map((paragraph: SourceParagraph) => {
        const start = paragraph.highlight_start_utf16;
        const end = paragraph.highlight_end_utf16;
        const highlighted =
          paragraph.is_target && start !== null && end !== null && start !== undefined && end !== undefined;
        return (
          <article
            key={paragraph.block_id}
            ref={(node) => {
              if (node) paragraphRefs.current.set(paragraph.block_id, node);
              else paragraphRefs.current.delete(paragraph.block_id);
            }}
            className={`source-paragraph${paragraph.is_target ? " source-paragraph--target" : ""}`}
            tabIndex={paragraph.is_target ? -1 : undefined}
            aria-current={paragraph.is_target ? "true" : undefined}
            aria-label={paragraph.is_target ? "目标段落" : undefined}
          >
            <div className="source-paragraph__meta">
              <span>
                {paragraph.page_no !== null && paragraph.page_no !== undefined
                  ? `第 ${paragraph.page_no} 页`
                  : "无页码（HTML 段落）"}
              </span>
              {paragraph.source_anchor ? <span>锚点 {paragraph.source_anchor}</span> : null}
              {paragraph.is_target ? <span className="source-paragraph__marker">目标段落</span> : null}
            </div>
            <p>
              {highlighted ? (
                <>
                  {paragraph.text.slice(0, start)}
                  <mark className="source-highlight">{paragraph.text.slice(start, end)}</mark>
                  {paragraph.text.slice(end)}
                </>
              ) : (
                paragraph.text
              )}
            </p>
            {paragraph.is_target && !highlighted ? (
              <p className="report-note">
                已定位到该段落块，但冻结字符范围未落在可高亮区间；未用相似文本做近似高亮。
              </p>
            ) : null}
          </article>
        );
      })}
    </div>
  );
}


export default function SourcePage() {
  const params = useParams();
  const search = useSearchParams();
  const runId = typeof params.runId === "string" ? params.runId : null;
  const docOrdinal = Number(params.doc);
  const citationNo = Number(search.get("citation"));
  const from = search.get("from");
  const returnTo =
    from && /^(citation|claim)-\d+$/.test(from) ? from : `citation-${citationNo}`;
  const session = useSession();
  const store = useSessionStore();
  const [result, setResult] = useState<{ key: string; load: Load } | null>(null);
  const cellRefs = useRef(new Map<string, HTMLElement>());
  const paragraphRefs = useRef(new Map<string, HTMLElement>());
  const alignedKey = useRef<string | null>(null);
  const key = `${runId ?? "invalid"}|${docOrdinal}|${citationNo}|${session.epoch}`;
  const invalidCitation = !Number.isInteger(citationNo) || citationNo < 1;
  const load = useMemo<Load>(
    () =>
      invalidCitation
        ? {
            phase: "error",
            state: "invalid_request",
            message: "来源链接缺少有效的引用序号。",
            traceId: null,
          }
        : result?.key === key
          ? result.load
          : { phase: "loading" },
    [invalidCitation, key, result],
  );

  useEffect(() => {
    if (!runId || !Number.isInteger(docOrdinal) || docOrdinal < 1 || invalidCitation) return;
    if (!session.signedIn) return;
    const controller = new AbortController();
    store
      .run(async (sessionValue) => {
        const report = await fetchReport(runId, sessionValue);
        const payload = parseReportPayload(report.payload).report;
        const document = payload.analysis_scope.documents[docOrdinal - 1];
        if (!document)
          throw new ApiError({
            kind: "validation",
            status: 422,
            message: "报告没有该申报文件。",
          });
        if (citationNo > payload.citations.length) {
          throw new ApiError({ kind: "not_found", status: 404, message: "引用不属于该报告。" });
        }
        const citation = payload.citations[citationNo - 1]!;
        if (citation.source.doc_id !== document.doc_id) {
          throw new ApiError({ kind: "not_found", status: 404, message: "引用不属于该申报文件。" });
        }
        if (document.source_kind === "html_filing") {
          const source = await fetchSourceHtml(runId, document.doc_id, citationNo, sessionValue);
          assertSourceIdentity({ report, citation, document, source, citationNo });
          return { report, payload, source, citationNo, docOrdinal, kind: "html" as const };
        }
        if (document.source_kind === "native_pdf" || document.source_kind === "scanned_pdf") {
          const [source, bytes] = await Promise.all([
            fetchSourcePdf(runId, document.doc_id, citationNo, sessionValue),
            fetchSourceFile(runId, document.doc_id, sessionValue),
          ]);
          assertSourceIdentity({ report, citation, document, source, citationNo });
          await assertSourceBytes(bytes, source.file_sha256);
          return {
            report,
            payload,
            source,
            bytes,
            citationNo,
            docOrdinal,
            kind: "pdf" as const,
          };
        }
        throw new ApiError({
          kind: "validation",
          status: 422,
          message: "该来源类型暂不支持原文阅读。",
        });
      }, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setResult({ key, load: { phase: "ready", ...value } });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = isApiError(error)
          ? error
          : new ApiError({ kind: "unavailable", message: "读取来源时发生未知错误" });
        const state = stateForError(apiError) ?? "unavailable";
        if (!controller.signal.aborted) {
          setResult({ key, load: { phase: "error", state, message: apiError.message, traceId: apiError.traceId } });
        }
      });
    return () => controller.abort();
  }, [runId, docOrdinal, citationNo, key, invalidCitation, session.signedIn, session.epoch, store]);

  useLayoutEffect(() => {
    if (load.phase !== "ready" || load.kind !== "html" || alignedKey.current === key) return;
    const target = load.source.target;
    const frame = window.requestAnimationFrame(() => {
      const node =
        target.kind !== "narrative"
          ? cellRefs.current.get(target.cell_id)
          : paragraphRefs.current.get(target.block_ids[0]!);
      if (!node) return;
      if (target.kind === "table_cell") {
        const scroller = node.closest(".source-table-scroll");
        if (scroller instanceof HTMLElement) {
          const sticky = scroller.querySelector(
            "tbody td:first-child:not(.source-cell--target), tbody th:first-child:not(.source-cell--target)",
          );
          const stickyWidth = sticky instanceof HTMLElement ? sticky.getBoundingClientRect().width : 0;
          const header = scroller.querySelector("thead");
          const headerHeight = header instanceof HTMLElement ? header.getBoundingClientRect().height : 0;
          const box = scroller.getBoundingClientRect();
          const cellRect = node.getBoundingClientRect();
          scroller.scrollTop += cellRect.top - box.top - headerHeight - 8;
          scroller.scrollLeft += cellRect.left - box.left - stickyWidth - 16;
          const rightOverflow = cellRect.right - (box.right - 8);
          if (rightOverflow > 0) scroller.scrollLeft += rightOverflow;

          // 滚动容器移动后重新量目标，避免页面滚动与粘性区域叠加遮挡。
          const afterTable = node.getBoundingClientRect();
          const topbar = document.querySelector(".topbar");
          const visibleTop = topbar instanceof HTMLElement ? topbar.getBoundingClientRect().bottom + 8 : 8;
          if (afterTable.top < visibleTop) {
            window.scrollBy(0, afterTable.top - visibleTop);
          } else if (afterTable.bottom > window.innerHeight - 24) {
            window.scrollBy(0, afterTable.bottom - window.innerHeight + 72);
          }
          if (afterTable.left < box.left + stickyWidth + 8) {
            scroller.scrollLeft -= box.left + stickyWidth + 8 - afterTable.left;
          }
        }
      } else {
        node.scrollIntoView({ block: "center", behavior: "auto" });
      }
      node.focus({ preventScroll: true });
      alignedKey.current = key;
    });
    return () => window.cancelAnimationFrame(frame);
  }, [key, load]);

  if (!runId || !Number.isInteger(docOrdinal) || docOrdinal < 1) {
    return (
      <div className="report">
        <h1 className="report-title">来源原文</h1>
        <StatusView state="invalid_request" detail="来源链接缺少有效的申报文件。">
          <Link className="button" href="/tasks">返回任务列表</Link>
        </StatusView>
      </div>
    );
  }

  if (!session.signedIn) {
    return (
      <div className="report">
        <h1 className="report-title">来源原文</h1>
        <StatusView state="session_expired" detail="会话已失效，请返回任务页重新认证。">
          <Link className="button" href="/tasks">返回任务列表</Link>
        </StatusView>
      </div>
    );
  }

  if (load.phase === "loading") {
    return (
      <div className="report">
        <h1 className="report-title">来源原文</h1>
        <StatusView state="loading" />
      </div>
    );
  }

  if (load.phase === "error") {
    return (
      <div className="report">
        <nav className="breadcrumb" aria-label="位置">
          <Link href="/tasks">任务</Link>
          <span aria-hidden="true">/</span>
          <Link href={`/reports/${runId}`}>报告</Link>
          <span aria-hidden="true">/</span>
          <span>来源</span>
        </nav>
        <h1 className="report-title">来源原文</h1>
        <StatusView state={load.state} detail={load.message} traceId={load.traceId}>
          <BackToReport runId={runId} returnTo={returnTo} />
        </StatusView>
      </div>
    );
  }

  if (load.kind === "pdf") {
    return (
      <PdfSourcePage
        runId={runId}
        report={load.report}
        payload={load.payload}
        source={load.source}
        bytes={load.bytes}
        citationNo={load.citationNo}
        docOrdinal={load.docOrdinal}
        returnTo={returnTo}
      />
    );
  }

  const { payload, source } = load;
  const doc = payload.analysis_scope.documents[load.docOrdinal - 1]!;
  const citation = payload.citations[load.citationNo - 1]!;
  const target = source.target;
  const targetPosition =
    target.kind === "html_text" ? "原文金额 · 精确字符定位" : target.kind === "table_cell"
      ? `表 ${target.table_ordinal} · 第 ${target.row + 1} 行第 ${target.col + 1} 列`
      : `段落块${target.page ? ` · 第 ${target.page} 页` : ""}`;
  const claimNumbers = citation.claim_ids
    .map((claimId) => payload.claims.findIndex((item) => item.claim_id === claimId) + 1)
    .filter((number) => number > 0);
  const metricByClaim = new Map(
    load.report.claim_metrics.map((metric) => [metric.claim_id, metric.metric_name]),
  );
  const claimRefs = claimNumbers
    .map((number) => {
      const claim = payload.claims[number - 1]!;
      const metric = metricByClaim.get(claim.claim_id);
      const name =
        claim.source_kind === "calculation"
          ? formulaLabel(claim.formula_id)
          : (metric ?? "指标名称未登记");
      return {
        number,
        label: `${claim.source_kind === "calculation" ? "派生值" : "直接值"} · ${name} · ${periodShort(claim.period)}`,
        name,
        derived: claim.source_kind === "calculation",
      };
    })
    .sort((left, right) => Number(left.derived) - Number(right.derived));
  const labelCounts = new Map<string, number>();
  for (const ref of claimRefs) {
    labelCounts.set(ref.label, (labelCounts.get(ref.label) ?? 0) + 1);
  }
  const directLabels = [
    ...new Set(claimRefs.filter((ref) => !ref.derived).map((ref) => ref.name)),
  ];
  const businessLabel =
    directLabels.length === 1
      ? directLabels[0]!
      : target.kind !== "narrative"
        ? (target.row_label ?? "行标签未登记")
        : "目标段落";
  const originalRow = target.kind !== "narrative" ? target.row_label : null;
  const targetPeriods = [
    ...new Set(
      claimNumbers.map((number) => periodShort(payload.claims[number - 1]!.period)),
    ),
  ];
  const targetPeriod =
    targetPeriods.length === 1
      ? targetPeriods[0]!
      : targetPeriods.length > 1
        ? "多个期间"
        : "期间未登记";
  const targetValue = target.kind !== "narrative" ? target.raw_text.trim() : null;
  const targetUnit = source.table?.unit ? businessUnit(source.table.unit) : null;
  const columnHeader = target.kind !== "narrative" ? target.column_header : null;

  return (
    <div className="report source-page">
      <nav className="breadcrumb" aria-label="位置">
        <Link href="/tasks">任务</Link>
        <span aria-hidden="true">/</span>
        <Link href={`/reports/${runId}`}>报告</Link>
        <span aria-hidden="true">/</span>
        <span>来源</span>
      </nav>
      <header className="source-heading">
        <div>
          <h1 className="report-title">来源原文</h1>
          <p className="source-document">
            申报文件 {load.docOrdinal}（{source.filename ?? "文件名未登记"}） ·{" "}
            {doc.source_kind === "html_filing" ? "HTML 申报文件" : "原件"}
          </p>
        </div>
        <BackToReport runId={runId} returnTo={returnTo} />
      </header>

      <section className="source-context" aria-label="引用上下文">
        <p>
          <strong>引用 {load.citationNo}</strong> · {source.supports}
        </p>
        <p className="source-target">
          目标：<strong>{businessLabel} · {targetPeriod}</strong>
          {targetValue ? ` · ${targetValue}` : ""}
          {targetUnit ? ` · 原文单位：${targetUnit}` : ""}
        </p>
        <p className="report-note">
          引用位置：{targetPosition}
          {columnHeader ? ` · 表列标题：${columnHeader}` : ""}
          {originalRow && originalRow !== businessLabel ? ` · 原件行标签：${originalRow}` : ""}
        </p>
        {claimRefs.length > 0 ? (
          <p>
            相关数值：
            {claimRefs.map((ref) => (
              <Link key={ref.number} href={`/reports/${runId}#claim-${ref.number}`}>
                {labelCounts.get(ref.label)! > 1 ? `${ref.label}（数值 ${ref.number}）` : ref.label}
              </Link>
            ))}
          </p>
        ) : null}
      </section>

      {source.target.kind === "html_text" ? (
        <>
          <h2 className="source-section-title">原文金额</h2>
          <p className="report-note">已高亮原始行文中的对应金额，保留原文数字格式。</p>
          <TextAmountSource source={source} cellRefs={cellRefs} />
        </>
      ) : source.target.kind === "table_cell" ? (
        <>
          <h2 className="source-section-title">
            表格原文 · {source.table?.title ?? `表 ${source.target.table_ordinal}`}
          </h2>
          <p className="report-note">
            已标记引用位置；宽表可左右滑动。此处是原件表格的安全阅读视图，
            不是整份 HTML 原始版式。
          </p>
          <SourceTable source={source} cellRefs={cellRefs} />
        </>
      ) : (
        <>
          <h2 className="source-section-title">段落原文</h2>
          <p className="report-note">
            目标段落使用服务端冻结的块身份和字符范围高亮；未用重复文本搜索位置。
          </p>
          <SourceParagraphs source={source} paragraphRefs={paragraphRefs} />
        </>
      )}
    </div>
  );
}

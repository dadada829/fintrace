"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import type { SourcePdf } from "@/lib/api/schemas";
import {
  localBoxToViewportRect,
  viewMatchesCropbox,
  type PdfTransform,
  type PdfViewBox,
} from "@/lib/reports/pdf-geometry";

type ViewerSource = Pick<SourcePdf, "doc_id" | "citation_no" | "page_count"> & {
  page?: Pick<SourcePdf["page"], "width" | "height">;
  target: Pick<SourcePdf["target"], "bbox" | "precision" | "page_no" | "kind">;
};

interface Props {
  source: ViewerSource;
  data: ArrayBuffer;
  summary: {
    label: string;
    period: string;
    value: string | null;
    unit: string | null;
  };
}

interface PageState {
  pageNo: number;
  pageCount: number;
  ready: boolean;
}

const MIN_SCALE = 0.6;
const MAX_SCALE = 2.4;
/** 外描边 2px + offset 2px 之外还要留出的可见间距。 */
const STAGE_MARGIN = 12;

/**
 * 目标位于 `.pdf-stage` 内部滚动容器。`scrollIntoView` 只做到“最近可见”，
 * 目标刚好贴住横向裁切边时外描边会被切掉；这里按容器实际矩形滚动并强制留白。
 */
function scrollTargetIntoStage(stage: HTMLElement, target: HTMLElement, center: boolean) {
  let box = stage.getBoundingClientRect();
  let rect = target.getBoundingClientRect();
  if (center) {
    stage.scrollLeft += rect.left + rect.width / 2 - (box.left + stage.clientWidth / 2);
    stage.scrollTop += rect.top + rect.height / 2 - (box.top + stage.clientHeight / 2);
  } else {
    let dx = 0;
    let dy = 0;
    if (rect.left < box.left + STAGE_MARGIN) dx = rect.left - (box.left + STAGE_MARGIN);
    else if (rect.right > box.right - STAGE_MARGIN) dx = rect.right - (box.right - STAGE_MARGIN);
    if (rect.top < box.top + STAGE_MARGIN) dy = rect.top - (box.top + STAGE_MARGIN);
    else if (rect.bottom > box.bottom - STAGE_MARGIN) dy = rect.bottom - (box.bottom - STAGE_MARGIN);
    if (dx !== 0 || dy !== 0) stage.scrollBy({ left: dx, top: dy, behavior: "auto" });
  }
  // 居中后仍可能因页面边缘被夹住；再按四边检查一次，确保描边与目标都在容器内。
  for (let attempt = 0; attempt < 2; attempt += 1) {
    box = stage.getBoundingClientRect();
    rect = target.getBoundingClientRect();
    let dx = 0;
    let dy = 0;
    if (rect.left < box.left + STAGE_MARGIN) dx = rect.left - (box.left + STAGE_MARGIN);
    else if (rect.right > box.right - STAGE_MARGIN) dx = rect.right - (box.right - STAGE_MARGIN);
    if (rect.top < box.top + STAGE_MARGIN) dy = rect.top - (box.top + STAGE_MARGIN);
    else if (rect.bottom > box.bottom - STAGE_MARGIN) dy = rect.bottom - (box.bottom - STAGE_MARGIN);
    if (dx === 0 && dy === 0) break;
    stage.scrollBy({ left: dx, top: dy, behavior: "auto" });
  }
}

/** 内部容器已对准目标后，把容器本身从粘性摘要/顶栏下方挪出来。 */
function revealReaderStage(stage: HTMLElement) {
  const topbar = document.querySelector(".topbar");
  const summary = document.querySelector(".pdf-summary");
  const stageRect = stage.getBoundingClientRect();
  let visibleTop =
    topbar instanceof HTMLElement ? topbar.getBoundingClientRect().bottom + 8 : 8;
  if (summary instanceof HTMLElement) {
    const summaryRect = summary.getBoundingClientRect();
    if (summaryRect.bottom > stageRect.top) {
      visibleTop = Math.max(visibleTop, summaryRect.bottom + 8);
    }
  }
  if (stageRect.top < visibleTop) {
    window.scrollBy(0, stageRect.top - visibleTop);
  }
  const after = stage.getBoundingClientRect();
  const bottomLimit = window.innerHeight - 12;
  if (after.bottom > bottomLimit && after.height <= window.innerHeight - visibleTop - 24) {
    window.scrollBy(0, after.bottom - bottomLimit);
  }
}

function targetBox(source: ViewerSource): [number, number, number, number] | null {
  const bbox = source.target.bbox;
  if (source.target.precision !== "region" || !bbox) return null;
  const [x0, y0, x1, y1] = bbox;
  if (
    typeof x0 !== "number" ||
    typeof y0 !== "number" ||
    typeof x1 !== "number" ||
    typeof y1 !== "number" ||
    ![x0, y0, x1, y1].every(Number.isFinite) ||
    x0 >= x1 ||
    y0 >= y1
  ) {
    return null;
  }
  return [x0, y0, x1, y1];
}

export function PdfSourceViewer({ source, data, summary }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const pageRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const targetRef = useRef<HTMLDivElement>(null);
  const documentRef = useRef<import("pdfjs-dist").PDFDocumentProxy | null>(null);
  const renderTaskRef = useRef<{ cancel: () => void } | null>(null);
  const alignedKey = useRef<string | null>(null);
  const interactedRef = useRef(false);
  const explicitRelocateRef = useRef(false);
  const [relocateTick, setRelocateTick] = useState(0);
  const [pageState, setPageState] = useState<PageState>({
    pageNo: source.target.page_no,
    pageCount: source.page_count,
    ready: false,
  });
  const [scale, setScale] = useState<number | null>(null);
  const [rotation, setRotation] = useState(0);
  const [width, setWidth] = useState(0);
  const [documentReady, setDocumentReady] = useState(false);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState<string | null>(null);
  const [boxUnavailable, setBoxUnavailable] = useState(false);

  const initialScale =
    width > 0 && source.page ? Math.min(1.3, Math.max(1, width / source.page.width)) : 1;
  const effectiveScale = scale ?? initialScale;

  const box = useMemo(() => targetBox(source), [source]);
  const onTargetPage = pageState.pageNo === source.target.page_no;
  const key = `${source.doc_id}:${source.citation_no}:${pageState.pageNo}:${box ? "r" : "p"}`;

  useEffect(() => {
    const stage = containerRef.current;
    if (!stage) return;
    // 只把阅读器内部的真实操作视为“用户开始阅读”；工具栏按钮不触发自动定位抑制。
    const mark = () => {
      interactedRef.current = true;
    };
    const passive: AddEventListenerOptions = { passive: true };
    stage.addEventListener("pointerdown", mark, passive);
    stage.addEventListener("wheel", mark, passive);
    stage.addEventListener("touchstart", mark, passive);
    stage.addEventListener("keydown", mark);
    return () => {
      stage.removeEventListener("pointerdown", mark);
      stage.removeEventListener("wheel", mark);
      stage.removeEventListener("touchstart", mark);
      stage.removeEventListener("keydown", mark);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    let task: { destroy: () => Promise<void> } | null = null;
    void (async () => {
      try {
        const pdfjs = await import("pdfjs-dist");
        pdfjs.GlobalWorkerOptions.workerSrc = new URL(
          "pdfjs-dist/build/pdf.worker.min.mjs",
          import.meta.url,
        ).toString();
        task = pdfjs.getDocument({
          data: new Uint8Array(data.slice(0)),
          enableXfa: false,
          disableAutoFetch: true,
          disableStream: true,
        });
        const doc = await (task as import("pdfjs-dist").PDFDocumentLoadingTask).promise;
        if (cancelled) {
          return;
        }
        if (!source.page && (source.target.page_no < 1 || source.target.page_no > doc.numPages)) {
          setStatus("error");
          setError("引文页码超出该版本 PDF 的范围。");
          return;
        }
        documentRef.current = doc;
        setDocumentReady(true);
        setPageState((current) => ({
          ...current,
          pageCount: doc.numPages,
          pageNo: Math.min(Math.max(1, current.pageNo), doc.numPages),
        }));
      } catch {
        if (!cancelled) {
          setStatus("error");
          setError("PDF 未能加载；原件可能损坏或格式不受支持。");
        }
      }
    })();
    return () => {
      cancelled = true;
      renderTaskRef.current?.cancel();
      documentRef.current = null;
      if (task) void task.destroy();
    };
  }, [data, source.page, source.target.page_no]);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const observer = new ResizeObserver((entries) => {
      const next = entries[0]?.contentRect.width ?? 0;
      if (next > 0) setWidth(next);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const doc = documentRef.current;
    const canvas = canvasRef.current;
    const host = pageRef.current;
    if (!doc || !canvas || !host || width <= 0) return;
    let cancelled = false;
    void (async () => {
      try {
        const page = await doc.getPage(pageState.pageNo);
        if (cancelled) return;
        const pageView = page.view as unknown as PdfViewBox;
        // 定位元数据来自报告；PDF.js 从实际字节读出的 CropBox 必须与它一致。
        // 不一致时停止画框，不能把两份不同来源的内容叠在一起。
        if (source.page && !viewMatchesCropbox(pageView, source.page.width, source.page.height)) {
          setStatus("error");
          setError("PDF 页面几何与报告登记不一致，已停止高亮；请重新加载来源。");
          return;
        }
        const actualScale = scale ?? initialScale;
        const viewport = page.getViewport({ scale: actualScale, rotation: (page.rotate + rotation) % 360 });
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.floor(viewport.width * dpr);
        canvas.height = Math.floor(viewport.height * dpr);
        canvas.style.width = `${Math.floor(viewport.width)}px`;
        canvas.style.height = `${Math.floor(viewport.height)}px`;
        renderTaskRef.current?.cancel();
        const render = page.render({
          canvas,
          viewport,
          transform: [dpr, 0, 0, dpr, 0, 0],
        });
        renderTaskRef.current = render;
        await render.promise;
        if (cancelled) return;
        host.style.width = `${Math.floor(viewport.width)}px`;
        host.style.height = `${Math.floor(viewport.height)}px`;
        if (box && onTargetPage) {
          const marker = targetRef.current;
          const withinPage = source.page || (
            box[0] >= 0 && box[1] >= 0 &&
            box[2] <= pageView[2] - pageView[0] && box[3] <= pageView[3] - pageView[1]
          );
          setBoxUnavailable(!withinPage);
          if (marker && withinPage) {
            const rect = localBoxToViewportRect(
              pageView,
              viewport.transform as unknown as PdfTransform,
              box,
            );
            marker.style.left = `${rect.left}px`;
            marker.style.top = `${rect.top}px`;
            marker.style.width = `${rect.width}px`;
            marker.style.height = `${rect.height}px`;
          }
        }
        setPageState((current) => ({ ...current, ready: true }));
        setStatus("ready");
      } catch (cause) {
        if (cancelled) return;
        const name = cause instanceof Error ? cause.name : "";
        if (name === "RenderingCancelledException") return;
        setStatus("error");
        setError("PDF 页面渲染失败；未用其他位置替代。");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [
    box,
    documentReady,
    onTargetPage,
    pageState.pageNo,
    source.page,
    initialScale,
    width,
    scale,
    rotation,
  ]);

  useLayoutEffect(() => {
    if (!pageState.ready || !box || boxUnavailable || !onTargetPage) return;
    const explicit = explicitRelocateRef.current;
    // 自动定位只在首次进入/翻到目标页时做；用户明确点“回到目标”则必须执行，
    // 不受 interactedRef 影响，否则跨页滚动后要再点一次。
    if (!explicit && (alignedKey.current === key || interactedRef.current)) return;
    let second = 0;
    const align = () => {
      const stage = containerRef.current;
      const target = targetRef.current;
      if (!stage || !target) return;
      scrollTargetIntoStage(stage, target, explicit);
      revealReaderStage(stage);
      target.focus({ preventScroll: true });
      alignedKey.current = key;
      if (explicit) explicitRelocateRef.current = false;
    };
    const first = window.requestAnimationFrame(() => {
      align();
      // 页面 canvas 高度/滚动位置可能在首帧后稳定；仅自动定位时补一帧，显式请求已一次完成。
      second = window.requestAnimationFrame(() => {
        if (!explicit && !interactedRef.current) align();
      });
    });
    return () => {
      window.cancelAnimationFrame(first);
      if (second) window.cancelAnimationFrame(second);
    };
  }, [box, boxUnavailable, key, onTargetPage, pageState.ready, relocateTick]);

  const goToPage = useCallback(
    (next: number, explicit = false) => {
      const bounded = Math.min(Math.max(1, next), pageState.pageCount);
      if (bounded === pageState.pageNo) return;
      alignedKey.current = null;
      explicitRelocateRef.current = explicit;
      setPageState((current) => ({ ...current, pageNo: bounded, ready: false }));
      setStatus("loading");
    },
    [pageState.pageCount, pageState.pageNo],
  );

  const relocate = useCallback(() => {
    if (!onTargetPage) {
      goToPage(source.target.page_no, true);
      return;
    }
    // 已位于目标页：即使页面尚未 ready，也排一次显式定位；ready 后执行。
    explicitRelocateRef.current = true;
    setRelocateTick((value) => value + 1);
  }, [goToPage, onTargetPage, source.target.page_no]);

  return (
    <section className="pdf-reader" aria-label="PDF 原文阅读器">
      <div className="pdf-toolbar" role="toolbar" aria-label="PDF 翻页、缩放与旋转">
        <button
          type="button"
          className="button button--quiet"
          onClick={() => goToPage(pageState.pageNo - 1)}
          disabled={pageState.pageNo <= 1}
          aria-label="上一页"
        >
          上一页
        </button>
        <span className="pdf-page-count" aria-live="polite">
          第 {pageState.pageNo} / {pageState.pageCount} 页
        </span>
        <button
          type="button"
          className="button button--quiet"
          onClick={() => goToPage(pageState.pageNo + 1)}
          disabled={pageState.pageNo >= pageState.pageCount}
          aria-label="下一页"
        >
          下一页
        </button>
        <span className="pdf-toolbar__spacer" />
        <button
          type="button"
          className="button button--quiet"
          onClick={() => setScale(Math.max(MIN_SCALE, Number((effectiveScale - 0.2).toFixed(1))))}
          disabled={effectiveScale <= MIN_SCALE}
          aria-label="缩小"
        >
          缩小
        </button>
        <span className="pdf-zoom" aria-live="polite">
          {Math.round(effectiveScale * 100)}%
        </span>
        <button
          type="button"
          className="button button--quiet"
          onClick={() => setScale(Math.min(MAX_SCALE, Number((effectiveScale + 0.2).toFixed(1))))}
          disabled={effectiveScale >= MAX_SCALE}
          aria-label="放大"
        >
          放大
        </button>
        <button type="button" className="button button--quiet" onClick={relocate}>
          {onTargetPage ? "回到目标" : `回到第 ${source.target.page_no} 页`}
        </button>
        <button type="button" className="button button--quiet" onClick={() => setRotation((angle) => (angle + 90) % 360)} disabled={!documentReady}>
          顺时针旋转
        </button>
      </div>

      <div className="pdf-summary" aria-label="目标摘要">
        <span className="pdf-target-chip">{box && !boxUnavailable ? "目标区域" : "目标页"}</span>
        <strong>{summary.label}</strong>
        <span>· {summary.period}</span>
        {summary.value ? (
          <span>· {summary.value}</span>
        ) : source.page && source.target.kind === "table_cell" ? (
          <span>· 数值未登记</span>
        ) : null}
        {summary.unit ? <span>· 原文单位：{summary.unit}</span> : null}
        <span>· 第 {source.target.page_no} 页</span>
        <span>
          · {box && !boxUnavailable ? "区域定位" : "页级定位，暂无精确区域"}
        </span>
        {pageState.pageNo !== source.target.page_no ? (
          <span>· 当前在第 {pageState.pageNo} 页</span>
        ) : null}
      </div>

      <div className="pdf-stage" ref={containerRef}>
        {status === "loading" ? <p className="pdf-status">正在加载 PDF 页面…</p> : null}
        {status === "error" ? <p className="pdf-status pdf-status--error">{error}</p> : null}
        <div
          className="pdf-page"
          ref={pageRef}
        >
          <canvas ref={canvasRef} role="img" aria-label={`PDF 第 ${pageState.pageNo} 页`} />
          {box && onTargetPage ? (
            <div
              className="pdf-target"
              ref={targetRef}
              hidden={boxUnavailable || !pageState.ready}
              tabIndex={0}
              role="note"
              aria-label={`PDF 目标区域，第 ${source.target.page_no} 页`}
              data-pdf-target
            />
          ) : null}
        </div>
      </div>
      <p className="pdf-reader-note">原件 PDF 阅读视图 · 可用上方按钮翻页或缩放。</p>
    </section>
  );
}

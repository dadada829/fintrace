#!/usr/bin/env python
"""P1 前置验证：真实年报的线框表覆盖率与表头形态。

**要回答的问题**（决定 `tables` / `table_cells` 的表结构能否一次定对）：
1. `find_tables()` 的两种策略（lines / text）在真实年报上各覆盖多少张表？
2. 多级表头（"2024 / 2023"、"金额 / 占比"这种双层列头）在 PyMuPDF 里长什么样？
3. 三大表（资产负债表 / 利润表 / 现金流量表）能否被稳定识别？
4. 有数字列但没有边框的表（常见于附注）覆盖如何？

**方法**：把 SEC 的 HTML 年报用 PyMuPDF 的 Story 引擎渲染成 PDF（Story 会把 HTML
表格的 border 渲染成**矢量线**，与真实 PDF 年报的线框表同构），再跑 `find_tables()`。
这样得到的是"真实年报的排版复杂度" + "PyMuPDF 的真实判定能力"，
而不是合成简单表格得出的假结论。

用法：
    python scripts/p1_probe_tables.py              # 全部样本
    python scripts/p1_probe_tables.py --limit 2    # 只跑前 2 份
"""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = ROOT / "backend" / "var" / "samples"
HTML_DIR = SAMPLES_DIR / "html"
PDF_DIR = SAMPLES_DIR / "pdf"
OUT_DIR = SAMPLES_DIR / "probe"

# 页面尺寸与边距：接近真实 10-K（Letter，窄边距，正文双栏在 PDF 里常是单栏长文本）
PAGE_W, PAGE_H = 612, 792  # Letter @ 72dpi
MARGIN = 36


@dataclass
class ProbeResult:
    key: str
    pages: int = 0
    convert_s: float = 0.0
    pdf_bytes: int = 0
    tables_lines: int = 0
    tables_text: int = 0
    tables_both: int = 0
    cells_total: int = 0
    multirow_header_tables: int = 0
    empty_header_tables: int = 0
    max_cols: int = 0
    max_rows: int = 0
    extract_s: float = 0.0
    samples: list[dict[str, object]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def html_to_pdf(src: Path, dst: Path) -> tuple[int, float]:
    """把年报 HTML 渲染成 PDF。

    为什么用 Story 而不是浏览器打印：Story 是 PyMuPDF 自带的 HTML/CSS 子集引擎，
    不引入额外依赖（不需要 playwright/chromium），且它的表格边框会渲染成矢量线 ——
    这正是我们要测的东西。代价是 CSS 支持不全（复杂 float 布局会有偏差），
    但表格线框这一点是可靠的。
    """
    started = time.perf_counter()
    # 年报 HTML 常带 XML 声明与 XHTML 命名空间，Story 不认；剥掉后更稳
    raw = src.read_text(encoding="utf-8", errors="ignore")
    raw = re.sub(r"<\?xml[^>]*\?>", "", raw, count=1)
    raw = re.sub(r"\sxmlns(:\w+)?=\"[^\"]*\"", "", raw)

    writer = pymupdf.DocumentWriter(str(dst))
    # 用 CDATA 包裹整段 HTML，避免年报里的 `<` 与占位符被二次解析
    story = pymupdf.Story(html=raw, archive=None, em=9)

    media = pymupdf.paper_rect("letter")
    where = pymupdf.Rect(media.x0 + MARGIN, media.y0 + MARGIN, media.x1 - MARGIN, media.y1 - MARGIN)
    pages = 0
    while True:
        device = writer.begin_page(media)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
        pages += 1
        if not more:
            break
    writer.close()
    return pages, time.perf_counter() - started


def probe_pdf(pdf_path: Path, key: str, *, max_tables: int = 400) -> ProbeResult:
    """对一份 PDF 跑两种 find_tables 策略，收集覆盖率与形态统计。"""
    result = ProbeResult(key=key)
    started = time.perf_counter()
    with pymupdf.open(pdf_path) as doc:
        result.pages = doc.page_count
        for page_index in range(doc.page_count):
            page = doc[page_index]
            # strategy="lines"：靠矢量线判定（对应"线框表"）
            # strategy="text" ：靠文本对齐推断（对应"无边框但列对齐"的表）
            found_lines = page.find_tables(strategy="lines")
            found_text = page.find_tables(strategy="text")
            result.tables_lines += found_lines.tables
            result.tables_text += found_text.tables

            line_bboxes = {tuple(round(v, 1) for v in t.bbox) for t in found_lines}
            text_bboxes = {tuple(round(v, 1) for v in t.bbox) for t in found_text}
            result.tables_both += len(line_bboxes & text_bboxes)

            for table in found_lines.tables[:max_tables]:
                rows = table.extract()
                if not rows:
                    continue
                n_rows = len(rows)
                n_cols = max((len(r) for r in rows), default=0)
                result.cells_total += sum(len(r) for r in rows)
                result.max_rows = max(result.max_rows, n_rows)
                result.max_cols = max(result.max_cols, n_cols)

                header = rows[0] if rows else []
                # 多级表头的一种显式形态：首行含"年份/列维度"且第二行才是列名，
                # 或者首行只有部分列有内容（上面一层是合并单元格的上级标题）
                non_empty_header = [c for c in header if c and str(c).strip()]
                if header and len(non_empty_header) < len(header):
                    result.multirow_header_tables += 1
                if not non_empty_header:
                    result.empty_header_tables += 1

                if len(result.samples) < 12:
                    result.samples.append(
                        {
                            "page": page_index + 1,
                            "rows": n_rows,
                            "cols": n_cols,
                            "bbox": [round(v, 1) for v in table.bbox],
                            "header_raw": [str(c)[:24] if c else None for c in header[:8]],
                            "second_row": [
                                str(c)[:24] if c else None
                                for c in (rows[1] if n_rows > 1 else [])[:8]
                            ],
                        }
                    )
    result.extract_s = time.perf_counter() - started
    return result


def looks_like_financial_statement(text: str) -> dict[str, bool]:
    """粗略判断一段文本是否含三大表的关键词（用于"三大表是否被识别"的旁证）。"""
    lowered = text.lower()
    return {
        "balance_sheet": any(
            k in lowered
            for k in (
                "total assets",
                "total liabilities",
                "balance sheet",
                "stockholders' equity",
            )
        ),
        "income_statement": any(
            k in lowered
            for k in (
                "net sales",
                "total revenue",
                "net income",
                "income statement",
                "cost of revenue",
            )
        ),
        "cash_flow": any(
            k in lowered for k in ("cash flow", "operating activities", "investing activities")
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="真实年报线框表覆盖率探针")
    parser.add_argument("--limit", type=int, default=0, help="只处理前 N 份样本")
    parser.add_argument("--reuse-pdf", action="store_true", help="复用已转换的 PDF")
    args = parser.parse_args()

    PDF_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    sources = sorted(HTML_DIR.glob("*.htm"))
    if args.limit:
        sources = sources[: args.limit]
    if not sources:
        hint = Path(__file__).name.replace("probe_tables", "fetch_samples")
        print(f"未找到样本，请先运行：python scripts/{hint}")
        return 2

    results: list[ProbeResult] = []
    for src in sources:
        key = src.stem
        pdf_path = PDF_DIR / f"{key}.pdf"
        print(f"\n{'=' * 78}\n{key}\n{'=' * 78}")

        if args.reuse_pdf and pdf_path.exists():
            pages, convert_s = 0, 0.0
            print("  复用已转换 PDF")
        else:
            try:
                pages, convert_s = html_to_pdf(src, pdf_path)
            except Exception as exc:  # noqa: BLE001 -- 批量探针隔离单个文档的转换失败
                print(f"  [转换失败] {type(exc).__name__}: {str(exc)[:160]}")
                continue
            size_mb = pdf_path.stat().st_size / 1024 / 1024
            print(f"  转换：{pages} 页，{convert_s:.1f}s，{size_mb:.1f} MB")

        try:
            result = probe_pdf(pdf_path, key)
        except Exception as exc:  # noqa: BLE001 -- 批量探针隔离单个文档的解析失败
            print(f"  [解析失败] {type(exc).__name__}: {str(exc)[:160]}")
            continue
        result.convert_s = convert_s
        result.pdf_bytes = pdf_path.stat().st_size
        results.append(result)

        print(
            f"  表数量：lines={result.tables_lines}  text={result.tables_text}  "
            f"两者都有={result.tables_both}"
        )
        print(
            f"  形态：单元格 {result.cells_total}，"
            f"最大 {result.max_rows} 行 × {result.max_cols} 列，"
            f"疑似多级表头 {result.multirow_header_tables}，"
            f"首行全空 {result.empty_header_tables}"
        )
        print(f"  耗时：解析 {result.extract_s:.1f}s（{result.pages} 页）")

    if results:
        print(f"\n{'=' * 78}\n汇总\n{'=' * 78}")
        total_lines = sum(r.tables_lines for r in results)
        total_text = sum(r.tables_text for r in results)
        total_pages = sum(r.pages for r in results)
        print(f"样本 {len(results)} 份，共 {total_pages} 页")
        print(
            f"  lines 策略识别 {total_lines} 张表（{total_lines / max(total_pages, 1):.2f} 张/页）"
        )
        print(f"  text  策略识别 {total_text} 张表（{total_text / max(total_pages, 1):.2f} 张/页）")
        print(f"  两者交集 {sum(r.tables_both for r in results)} 张")
        print(f"  疑似多级表头 {sum(r.multirow_header_tables for r in results)} 张")
        print(f"  最大列数 {max((r.max_cols for r in results), default=0)}")
        print(f"  PDF 总体积 {sum(r.pdf_bytes for r in results) / 1024 / 1024:.1f} MB")

    report = OUT_DIR / "probe-report.json"
    report.write_text(
        json.dumps(
            [
                {
                    "key": r.key,
                    "pages": r.pages,
                    "convert_s": round(r.convert_s, 2),
                    "pdf_mb": round(r.pdf_bytes / 1024 / 1024, 2),
                    "tables_lines": r.tables_lines,
                    "tables_text": r.tables_text,
                    "tables_both": r.tables_both,
                    "cells_total": r.cells_total,
                    "multirow_header_tables": r.multirow_header_tables,
                    "empty_header_tables": r.empty_header_tables,
                    "max_rows": r.max_rows,
                    "max_cols": r.max_cols,
                    "extract_s": round(r.extract_s, 2),
                    "samples": r.samples,
                }
                for r in results
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n明细报告：{report}")
    return 0 if results else 1


if __name__ == "__main__":
    raise SystemExit(main())

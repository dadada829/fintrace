#!/usr/bin/env python
"""P1 抽取层实测：用**已落地的实现**（`app.ingest`）跑真实样本。

与已有四个探针的分工（避免重复劳动）：
- `p1_fetch_samples.py` / `p1_probe_tables.py` / `p1_compare_extractors.py` /
  `p1_statement_probe.py` 是**前置验证**：各自实现最小抽取逻辑，用来回答"该走哪条路"。
- 本脚本跑的是**生产代码路径**，回答"实现出来的东西在真实样本上到底是什么水平"。
  前置验证的数字（结构化源 14~15/15、`lines` 把 Apple 切成 34 列、JPMorgan 误报
  5275 张表）作为对照基线。

为什么必须单独实测一遍：**`find_tables` 的失败是静默的**（ADR-0014）——
它总会返回"表"，只是切错了。不实测就没有任何依据说这条路径"能跑"。
`pdf_tables.py` 写完后的第一次执行就发生在这里。

用法：
    python scripts/p1_ingest_probe.py                       # 全部样本 × HTML + PDF
    python scripts/p1_ingest_probe.py --source html          # 只跑主路径
    python scripts/p1_ingest_probe.py --keys aapl-10k
    python scripts/p1_ingest_probe.py --list                 # 只看样本清单
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import tracemalloc
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"
HTML_DIR = SAMPLES / "html"
PDF_DIR = SAMPLES / "pdf"
OUT = SAMPLES / "ingest-probe.json"

sys.path.insert(0, str(BACKEND))

# 三大表在 ADR-0014 前置验证里的 PDF 命中是 0/5，结构化源 14~15/15。
# 本脚本按 `statement_kind` 判定"定位到了没有"，与那份结论可直接对照。
MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")


@dataclass
class SampleReport:
    """单份样本 × 单个来源的实测结果。"""

    source: str
    path: str
    ok: bool = False
    error: str | None = None
    elapsed_s: float = 0.0
    n_pages: int = 0
    n_tables: int = 0
    tables_by_extractor: dict[str, int] = field(default_factory=dict)
    kinds: dict[str, int] = field(default_factory=dict)
    major_located: list[str] = field(default_factory=list)
    n_low_quality: int = 0
    n_non_rectangular: int = 0
    numeric_ratio_p50: float = 0.0
    numeric_ratio_max: float = 0.0
    multi_page_tables: int = 0
    peak_mib: float = 0.0
    warnings: list[str] = field(default_factory=list)
    # 落库前最该先看的东西：定位到的三大表的规模与质量
    major_tables: list[dict[str, object]] = field(default_factory=list)


def _load(key: str, source: str) -> tuple[bytes, str]:
    path = HTML_DIR / f"{key}.htm" if source == "html" else PDF_DIR / f"{key}.pdf"
    return path.read_bytes(), path.name


def _table_summary(table: object) -> dict[str, object]:
    """生产 `TableData` 的关键字段（脚本不依赖具体类型，按属性读）。"""
    quality = table.quality  # type: ignore[attr-defined]
    return {
        "ordinal": table.ordinal,  # type: ignore[attr-defined]
        "kind": str(table.statement_kind),  # type: ignore[attr-defined]
        "extractor": str(table.extractor),  # type: ignore[attr-defined]
        "n_rows": table.n_rows,  # type: ignore[attr-defined]
        "n_cols": table.n_cols,  # type: ignore[attr-defined]
        "data_col_range": list(table.data_col_range()),  # type: ignore[attr-defined]
        "header_rows": table.header_rows,  # type: ignore[attr-defined]
        "is_rectangular": quality.is_rectangular,
        "numeric_ratio": round(quality.numeric_ratio, 4),
        "anchor_hits": list(quality.anchor_hits),
        "is_low_quality": quality.is_low_quality,
        "pages": list(table.pages),  # type: ignore[attr-defined]
    }


def run_sample(key: str, source: str, *, track_memory: bool = False) -> SampleReport:
    from app.ingest import parse_document

    report = SampleReport(source=source, path=f"{source}/{key}")
    data, filename = _load(key, source)
    if track_memory:
        tracemalloc.start()
    started = time.perf_counter()
    try:
        result = parse_document(data, filename=filename)
    except Exception as exc:  # noqa: BLE001 -- 探针记录任意解析失败及资源统计后继续
        report.error = f"{type(exc).__name__}: {exc}"
        if track_memory:
            tracemalloc.stop()
        return report
    report.elapsed_s = round(time.perf_counter() - started, 2)
    if track_memory:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        report.peak_mib = round(peak / 1024 / 1024, 1)

    report.ok = True
    report.n_pages = len(result.pages)
    report.warnings = list(result.warnings)
    ratios: list[float] = []
    for table in result.tables:
        extractor = str(table.extractor)
        report.tables_by_extractor[extractor] = report.tables_by_extractor.get(extractor, 0) + 1
        kind = str(table.statement_kind)
        report.kinds[kind] = report.kinds.get(kind, 0) + 1
        ratios.append(table.quality.numeric_ratio)
        if table.quality.is_low_quality:
            report.n_low_quality += 1
        if not table.quality.is_rectangular:
            report.n_non_rectangular += 1
        if len(table.pages) > 1:
            report.multi_page_tables += 1
        if kind in MAJOR_KINDS:
            report.major_tables.append(_table_summary(table))
    report.n_tables = len(result.tables)
    if ratios:
        report.numeric_ratio_p50 = round(statistics.median(ratios), 4)
        report.numeric_ratio_max = round(max(ratios), 4)
    report.major_located = sorted({str(t["kind"]) for t in report.major_tables})
    return report


def _print_sample(key: str, report: SampleReport) -> None:
    if not report.ok:
        print(f"  [{report.source:4}] {key:12} 失败：{report.error}", flush=True)
        return
    kinds = " ".join(f"{k}={v}" for k, v in sorted(report.kinds.items()) if k != "other")
    print(
        f"  [{report.source:4}] {key:12} {report.elapsed_s:7.2f}s "
        f"{report.n_pages:4}页 {report.n_tables:5}表 "
        f"低质量 {report.n_low_quality:5} 非矩形 {report.n_non_rectangular:4} "
        f"数字占比 p50={report.numeric_ratio_p50:.2f} max={report.numeric_ratio_max:.2f} "
        f"峰值 {report.peak_mib:7.1f}MiB  {kinds}",
        flush=True,
    )
    for item in report.major_tables[:6]:
        print(
            f"          → {item['kind']:16} {item['n_rows']}x{item['n_cols']} "
            f"有效列 {item['data_col_range']} 表头行 {item['header_rows']} "
            f"数字占比 {item['numeric_ratio']:.2f} 锚点 {item['anchor_hits']}",
            flush=True,
        )
    if report.warnings:
        for warning in report.warnings:
            print(f"          ! {warning}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="P1 抽取层实测（走生产代码路径）")
    parser.add_argument("--source", choices=["both", "html", "pdf"], default="both")
    parser.add_argument("--keys", default="", help="逗号分隔的样本名；默认全部")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--list", action="store_true", help="只打印样本清单")
    parser.add_argument(
        "--tracemalloc",
        action="store_true",
        help="额外统计 Python 层峰值内存（会显著拖慢大 PDF，默认关）",
    )
    args = parser.parse_args()

    available = sorted(p.stem for p in PDF_DIR.glob("*.pdf"))
    keys = [k.strip() for k in args.keys.split(",") if k.strip()] or available
    missing = [k for k in keys if k not in available]
    if missing:
        print(f"未知样本：{missing}（可用：{available}）", file=sys.stderr)
        return 2
    if args.list:
        for key in keys:
            html_ok = (HTML_DIR / f"{key}.htm").exists()
            print(f"{key:12} html={'有' if html_ok else '无':2} pdf=有")
        return 0

    sources = [args.source] if args.source != "both" else ["html", "pdf"]
    report: dict[str, dict[str, object]] = {}
    args.out.parent.mkdir(parents=True, exist_ok=True)

    def flush() -> None:
        """每份样本落一次盘：大 PDF 一跑几十分钟，中途中断也要留下已得数据。"""
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"样本：{', '.join(keys)}    来源：{', '.join(sources)}")
    print("-" * 110)
    for key in keys:
        report[key] = {}
        for source in sources:
            if source == "html" and not (HTML_DIR / f"{key}.htm").exists():
                print(f"  [{source:4}] {key:12} 跳过（无 HTML 样本）", flush=True)
                continue
            item = run_sample(key, source, track_memory=args.tracemalloc)
            _print_sample(key, item)
            report[key][source] = asdict(item)
            flush()

    print("\n" + "=" * 110)
    print("汇总：三大表定位（对照 ADR-0014：结构化源 14~15/15，PDF 0/5）")
    print("=" * 110)
    for source in sources:
        for kind in MAJOR_KINDS:
            hits = sum(
                1
                for key in keys
                if report[key].get(source, {}).get("major_located")  # type: ignore[union-attr]
                and kind in report[key][source]["major_located"]  # type: ignore[index]
            )
            print(f"  {source:5} {kind:17} {hits}/{len(keys)}")
    for source in sources:
        total = sum(report[k].get(source, {}).get("n_tables", 0) for k in keys)  # type: ignore[union-attr]
        low = sum(report[k].get(source, {}).get("n_low_quality", 0) for k in keys)  # type: ignore[union-attr]
        elapsed = sum(report[k].get(source, {}).get("elapsed_s", 0.0) for k in keys)  # type: ignore[union-attr]
        print(f"  {source:5} 合计 {total} 表，其中被质量闸门拦下 {low}，累计耗时 {elapsed:.1f}s")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细：{args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python
"""P1 前置验证：三大表在两条路径下能否被稳定定位与还原。

前两轮探针得到的关键事实：
1. `find_tables(strategy="lines")` 在 HTML 渲染出的 PDF 上会被**行背景色斑马纹**
   误判成列分隔线（Apple 资产负债表被切成 34 列、文字被撕裂）。
2. 表头深度无法从纯行结构推断（封面页、目录页会被算成"6 级表头"）。

所以真正要回答的是**业务问题**，而不是"找到多少张表"：
> 给定一份真实年报，能不能稳定拿到三大表的**矩形矩阵**（行×列，含列标签）？

本脚本以"能否定位 + 还原质量"为判据，对同一批样本对比：
  A. PDF + find_tables(lines)
  B. HTML 表格结构解析（含 colspan 展开）
并输出：三大表命中情况、还原出的列数、列标签、以及一块可直接肉眼核对的内容。

用法：
    python scripts/p1_statement_probe.py
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "backend" / "var" / "samples"
HTML_DIR = SAMPLES / "html"
PDF_DIR = SAMPLES / "pdf"
OUT = SAMPLES / "statement-probe.json"

# 三大表的锚点。**这些词是从实测数据里抄下来的**，不是凭印象写的 ——
# 第一版锚点用 "total liabilities"，结果 Apple 的表用的是
# "Total liabilities and shareholders' equity"，导致明明找到了表却报"未命中"。
# 教训：锚点必须来自样本本身（先 grep 再定），否则"命中率"测的是锚点写得好不好，
# 而不是抽取器行不行。
ANCHORS: dict[str, tuple[tuple[str, ...], ...]] = {
    "balance_sheet": (
        ("total assets", "total liabilities"),
        ("total assets", "total current liabilities"),
        ("total assets", "stockholders"),  # MSFT: Total stockholders' equity
        ("total assets", "shareholders"),  # AAPL: shareholders' equity
    ),
    "income_statement": (
        ("net income", "total net sales"),  # AAPL
        ("net income", "total revenue"),  # MSFT / JPM
        ("net income", "total revenues"),
        ("net income", "revenue"),  # TSLA
    ),
    "cash_flow": (
        ("operating activities", "investing activities"),
        ("cash flows from operating", "cash flows from investing"),
        ("net cash provided by operating", "net cash used in investing"),
    ),
}

_NUM_RE = re.compile(r"^[\s$€£¥(]*[\d,]+(?:\.\d+)?[\s%)]*$")


def _flatten(rows: list[list[str | None]]) -> str:
    """把矩阵拼成一段用于锚点匹配的小写文本（None 安全）。

    注意：单元格可能是 None（colspan 补空），不能直接 join ——
    这也是第一版在 jpm-10k 上崩掉的原因。
    """
    return " ".join(str(c) for r in rows for c in r if c).lower()


@dataclass
class StatementHit:
    name: str
    found: bool = False
    n_rows: int = 0
    n_cols: int = 0
    numeric_ratio: float = 0.0
    header: list[str] = field(default_factory=list)
    sample_rows: list[list[str]] = field(default_factory=list)
    degenerate: bool = False  # 列数 > 15 视为被切碎
    source: str = ""


def _rows_stats(rows: list[list[str]]) -> tuple[int, int, float]:
    cells = [str(c).strip() for r in rows for c in r if c is not None]
    nums = sum(1 for c in cells if _NUM_RE.match(c))
    n_cols = max((len(r) for r in rows), default=0)
    return len(rows), n_cols, (nums / len(cells) if cells else 0.0)


def _find_in_html(key: str) -> list[StatementHit]:
    sys.path.insert(0, str(ROOT))
    from scripts.p1_compare_extractors import _TableGrabber  # type: ignore

    raw = (HTML_DIR / f"{key}.htm").read_text(encoding="utf-8", errors="ignore")
    raw = re.sub(r"<\?xml[^>]*\?>", "", raw, count=1)
    grabber = _TableGrabber()
    grabber.feed(raw)

    hits: list[StatementHit] = []
    for name, anchors in ANCHORS.items():
        hit = StatementHit(name=name, source="html")
        for table in grabber.tables:
            flat = _flatten(table)
            if not any(all(a in flat for a in combo) for combo in anchors):
                continue
            rows, cols, ratio = _rows_stats(table)
            # 取"数字占比最高"的那张（正文段落里也会出现这些词）
            if ratio < 0.2 or rows < 5:
                continue
            if not hit.found or ratio > hit.numeric_ratio:
                hit.found = True
                hit.n_rows, hit.n_cols, hit.numeric_ratio = rows, cols, ratio
                hit.header = [str(c)[:30] for c in (table[0] if table else []) if c]
                hit.sample_rows = [[(str(c)[:22] if c else "·") for c in r[:8]] for r in table[:6]]
                hit.degenerate = cols > 15
        hits.append(hit)
    return hits


def _find_in_pdf(key: str) -> list[StatementHit]:
    import pymupdf

    pdf = PDF_DIR / f"{key}.pdf"
    hits = [StatementHit(name=n, source="pdf") for n in ANCHORS]
    if not pdf.exists():
        return hits

    with pymupdf.open(pdf) as doc:
        for page in doc:
            finder = page.find_tables(strategy="lines")
            for table in finder.tables:
                rows = [[("" if c is None else str(c)) for c in r] for r in table.extract()]
                if len(rows) < 5:
                    continue
                flat = " ".join(" ".join(r) for r in rows).lower()
                n_rows, n_cols, ratio = _rows_stats(rows)
                for hit in hits:
                    if not any(all(a in flat for a in combo) for combo in ANCHORS[hit.name]):
                        continue
                    if ratio < 0.2:
                        continue
                    if not hit.found or ratio > hit.numeric_ratio:
                        hit.found = True
                        hit.n_rows, hit.n_cols, hit.numeric_ratio = (
                            n_rows,
                            n_cols,
                            ratio,
                        )
                        hit.header = [c[:30] for c in rows[0]]
                        hit.sample_rows = [[c[:22] for c in r[:8]] for r in rows[:6]]
                        hit.degenerate = n_cols > 15
    return hits


def main() -> int:
    keys = sorted(p.stem for p in HTML_DIR.glob("*.htm"))
    if not keys:
        print("未找到样本", file=sys.stderr)
        return 2

    report: dict[str, object] = {}
    print(f"{'样本':12} {'表':18} {'来源':6} {'命中':4} {'行':>5} {'列':>5} {'数字占比':>8}  退化")
    print("-" * 78)
    for key in keys:
        html_hits = _find_in_html(key)
        pdf_hits = _find_in_pdf(key)
        entry: dict[str, object] = {}
        for hit in [*html_hits, *pdf_hits]:
            entry[f"{hit.source}:{hit.name}"] = asdict(hit)
            flag = "  <-- 切碎" if hit.degenerate else ""
            print(
                f"{key:12} {hit.name:18} {hit.source:6} "
                f"{'是' if hit.found else '否':4} {hit.n_rows:5} {hit.n_cols:5} "
                f"{hit.numeric_ratio:8.1%}{flag}"
            )
        report[key] = entry

    print("\n" + "=" * 78)
    print("三大表命中率（按来源）")
    print("=" * 78)
    for source in ("html", "pdf"):
        for name in ANCHORS:
            found = sum(
                1
                for key in keys
                if isinstance(report[key], dict)
                and report[key].get(f"{source}:{name}", {}).get("found")  # type: ignore[union-attr]
            )
            degen = sum(
                1
                for key in keys
                if isinstance(report[key], dict)
                and report[key].get(f"{source}:{name}", {}).get("degenerate")  # type: ignore[union-attr]
            )
            print(f"  {source:5} {name:18} 命中 {found}/{len(keys)}   其中被切碎 {degen}")

    print("\n" + "=" * 78)
    print("肉眼核对样例：各家资产负债表（HTML 路径）前 6 行")
    print("=" * 78)
    for key in keys:
        entry = report[key]
        if not isinstance(entry, dict):
            continue
        hit = entry.get("html:balance_sheet")
        if not isinstance(hit, dict) or not hit.get("found"):
            print(f"\n[{key}] 未命中")
            continue
        print(
            f"\n[{key}] {hit['n_rows']} 行 × {hit['n_cols']} 列"
            f"（数字占比 {hit['numeric_ratio']:.1%}）"
        )
        for row in hit["sample_rows"]:
            print("   ", row)

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细：{OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

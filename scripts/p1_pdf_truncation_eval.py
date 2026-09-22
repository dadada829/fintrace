#!/usr/bin/env python
"""P1/TODO 5.7 PDF 回退路径的"文本完整性"评测（2026-09-22）。

## 这个脚本回答什么

质量闸门量的是"数字密度"与"行宽是否齐"，**量不出文字被截断或表格边界抓错**。
2026-09-19 的实现验证实测到两条证据：MSFT 的 PDF 版资产负债表通过了闸门，但
38 个长科目名只有 6 个（16%）完整出现；BABA 那张只抓到 37×8 的子区域，
79% 的科目名根本不出现。本脚本把这两条人工核对**自动化**，并覆盖全部样本。

## 为什么 HTML 孪生是免费的真值

`var/samples/{html,pdf}/` 是**同一份申报的两种形态**（PDF 由 HTML 渲染而来）。
所以 HTML 主路径抽出的三大表第 0 列科目名，可以直接当真值，
去量 PDF 路径同一张表的"标签完整率"——不需要任何人工标注。

## 两个候选判据的实测结论（详见 `docs/reviews/2026-09-22-pdf-truncation-rule-decision.md`）

- **切词签名**（相邻两格：左以字母结尾 + 右以小写字母开头 → 词被切开）：
  只覆盖两种碎法里的"水平切字"，10 张碎表里 5 张为 0（竖着拆行的那种抓不到）。
- **标签独行率**（只有第一列有字、其余全空的行占比）：对两种碎法都敏感
  （碎表 0.15~0.57，好表 0.00/0.07），**但健康 HTML 三大表本身就有 0.90 的**
  （jpm）—— 阈值不存在，**已被否决作为自动闸门**。这里仍然打印它，
  因为它描述碎法形态，且 P2 写下游结构校验时要拿它当反面例子。

用法：`python scripts/p1_pdf_truncation_eval.py`（PDF 全量解析约 17 分钟）
"""

from __future__ import annotations

import json
import sys
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"
OUT = SAMPLES / "pdf-truncation-eval.json"

sys.path.insert(0, str(BACKEND))

from app.ingest.parser import parse_html_filing, parse_pdf  # noqa: E402

MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")


def fragment_pairs(row: list[str | None]) -> int:
    """一行的"水平切词"签名：相邻两格，左边以字母结尾、右边以小写字母开头。

    实测形态：`Current assets:` 变成 `Current asset` + `s:`。
    """
    cells = [cell for cell in row if cell]
    return sum(1 for left, right in pairwise(cells) if left[-1].isalpha() and right[:1].islower())


def label_only_ratio(grid: list[list[str | None]]) -> float:
    """ "只有第一列有字、其余全空"的行占比。

    竖着拆行的碎法（标签一个词一行、数字只落在该组最后一行）会让它抬到 0.4~0.6。
    """
    if not grid:
        return 0.0
    hits = 0
    for row in grid:
        filled = [i for i, cell in enumerate(row) if cell and cell.strip()]
        if len(filled) == 1 and filled[0] == 0:
            hits += 1
    return hits / len(grid)


def evaluate(key: str) -> dict:
    html = parse_html_filing((SAMPLES / "html" / f"{key}.htm").read_bytes(), filename=key)
    truth: set[str] = set()
    healthy: list[float] = []
    for table in html.tables:
        if table.statement_kind.value in MAJOR_KINDS:
            truth.update(row[0] for row in table.grid if row and row[0])
            healthy.append(label_only_ratio(table.grid))

    pdf_path = SAMPLES / "pdf" / f"{key}.pdf"
    if not pdf_path.exists():
        return {"sample": key, "pdf": None}

    pdf = parse_pdf(pdf_path.read_bytes(), filename=pdf_path.name)
    passing: list[dict] = []
    for table in pdf.tables:
        if table.statement_kind.value not in MAJOR_KINDS:
            continue
        if table.quality.is_low_quality:
            continue
        col0 = [row[0] for row in table.grid if row and row[0]]
        complete = sum(1 for cell in col0 if cell in truth)
        passing.append(
            {
                "extractor": str(table.extractor.value),
                "shape": [table.n_rows, table.n_cols],
                "numeric_ratio": round(table.quality.numeric_ratio, 3),
                "fragment_pairs": sum(fragment_pairs(row) for row in table.grid),
                "label_only_ratio": round(label_only_ratio(table.grid), 3),
                "label_completeness": round(complete / len(col0), 3) if col0 else 1.0,
                "n_col0_labels": len(col0),
            }
        )

    return {
        "sample": key,
        "pdf": {
            "n_tables": len(pdf.tables),
            "n_low_quality": sum(1 for t in pdf.tables if t.quality.is_low_quality),
            "passing_major": passing,
        },
        "html_healthy_label_only": [round(r, 3) for r in healthy],
    }


def main() -> None:
    rows = [evaluate(p.stem) for p in sorted(SAMPLES.glob("html/*.htm"))]
    print(
        f"{'样本':10s} {'策略':10s} {'形状':>9s} {'数字占比':>7s} {'切词':>4s} "
        f"{'独行率':>6s} {'完整率':>6s}"
    )
    all_healthy: list[float] = []
    for row in rows:
        if not row.get("pdf"):
            continue
        pdf = row["pdf"]
        print(
            f"[{row['sample']}] PDF 表 {pdf['n_tables']}，低质量 {pdf['n_low_quality']}，"
            f"通过闸门的三大表 {len(pdf['passing_major'])}"
        )
        for item in pdf["passing_major"]:
            print(
                f"{'':10s} {item['extractor']:10s} {item['shape'][0]:4d}x{item['shape'][1]:<4d} "
                f"{item['numeric_ratio']:7.3f} {item['fragment_pairs']:4d} "
                f"{item['label_only_ratio']:6.2f} {item['label_completeness']:6.2f}"
            )
        all_healthy.extend(row["html_healthy_label_only"])

    all_healthy.sort()
    if all_healthy:
        print(
            f"\n健康参照集（HTML 主路径三大表 {len(all_healthy)} 张）标签独行率："
            f"中位 {all_healthy[len(all_healthy) // 2]:.2f}、"
            f"p95 {all_healthy[int(len(all_healthy) * 0.95)]:.2f}、"
            f"最大 {all_healthy[-1]:.2f}"
        )

    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细落盘：{OUT}")


if __name__ == "__main__":
    main()

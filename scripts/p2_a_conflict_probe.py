#!/usr/bin/env python
"""P2-1 探针：A 类冲突（同名不同数）在真实样本上的全量定位。

对本地 10 份 SEC 申报重新解析 → 通道 A 抽候选 → 按**唯一索引口径**
`(metric_code, period_end, scope, unit, scale)` 分组，把"同身份、多个不同值"
的组逐条打印出来（标签 / 值 / 表 ordinal / 源格坐标），并单独列出四个已知实例
（`total_assets` / `total_liabilities` / `total_loans` / `deposits`）的全部候选。

用途：P2-1 修复（`MetricDef.exclude`）前的现场快照 + 修复后的 A/B 对比。
本脚本只读样本、不碰库。

复跑：

    backend/.venv/Scripts/python.exe scripts/p2_a_conflict_probe.py
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.facts.extractor import extract_facts
from app.ingest.parser import parse_html_filing

# 2026-09-22 e2e 实测点名的四个指标（A 类冲突）。
_FOCUS = ("total_assets", "total_liabilities", "total_loans", "deposits")


def _identity(candidate) -> tuple:
    """与 `commit_facts` 唯一索引同口径（六列）。

    与 Committer 的有意差别：`scope=None` 的候选（VIE / 母公司未解析表）
    **自成一桶**，不默认成 consolidated —— 它们在库里 `is_complete()` 为假、
    进 `fact_gaps`，不会与合并口径的事实撞唯一索引。探针口径必须与
    **落库后**的语义一致，否则会把"没写进去的"算成冲突。
    """
    return (
        candidate.metric_code,
        candidate.period_end,
        candidate.scope.value if candidate.scope else "<未解析>",
        candidate.unit or "",
        candidate.scale or 0,
    )


def main() -> None:
    paths = sorted(SAMPLES.glob("html/*.htm")) + sorted(SAMPLES.glob("html-new/*.htm"))
    # identity -> [(value, label, ordinal, cell, sample, scope)]
    by_identity: dict[tuple, list[tuple]] = defaultdict(list)
    focus_rows: dict[str, list[tuple]] = defaultdict(list)

    for path in paths:
        result = parse_html_filing(path.read_bytes(), filename=path.name)
        candidates, _gaps = extract_facts(result.tables, result.blocks)
        for c in candidates:
            # 按**样本**分组：库里 entity 按申报分，跨公司的同名不是冲突。
            by_identity[(path.stem, _identity(c))].append(
                (
                    c.value,
                    c.label,
                    c.source_table_ordinal,
                    c.source_cell,
                    path.stem,
                    c.scope,
                )
            )
            if c.metric_code in _FOCUS:
                focus_rows[c.metric_code].append(
                    (
                        c.period_end,
                        c.value,
                        c.label,
                        c.source_table_ordinal,
                        c.source_cell,
                        path.stem,
                        c.scope,
                    )
                )

    print("=== A 类冲突：同一申报内、同身份多个不同值 ===")
    a_count = 0
    for (sample, identity), rows in sorted(by_identity.items(), key=lambda kv: str(kv[0])):
        distinct = sorted({r[0] for r in rows}, key=lambda v: (v is None, v))
        if len(rows) > 1 and len(distinct) > 1:
            a_count += 1
            code, period_end, scope, unit, scale = identity
            print(f"\n[{sample} {code}] {period_end} scope={scope} unit={unit}/{scale}")
            for value, label, ordinal, cell, _sample, _s in rows:
                print(f"    {value!s:>14s}  {label!r:60s} 表{ordinal} 格{cell}")
    print(f"\nA 类冲突组数：{a_count}")

    print("\n\n=== 四个点名指标的全部候选 ===")
    for code in _FOCUS:
        rows = focus_rows[code]
        print(f"\n--- {code}（{len(rows)} 条候选） ---")
        for period_end, value, label, ordinal, cell, sample, scope in sorted(
            rows, key=lambda r: (r[5], r[0], r[1] is None, r[1])
        ):
            print(
                f"    {sample:10s} {period_end} {value!s:>14s}  {label!r:60s} "
                f"表{ordinal} 格{cell} scope={scope}"
            )

    print("\n\n=== 汇总（A/B 对比用） ===")
    print(f"A 类冲突组数：{a_count}")
    for code in _FOCUS:
        print(f"{code:20s} 候选 {len(focus_rows[code]):3d}")
    print("\n=== 外部真值核对（e2e 记录 §1 的点名值） ===")
    # (样本, 指标, 值)。值必须作为候选存在且与源格一致才算过。
    # 2026-09-22 深夜起改口径：aapl 的 net_sales / cost_of_revenue 用**合计行**
    # 值（e2e 当年抽查的 307,003 / 194,116 是 Products 分部行的值 —— 值与源格
    # 相符但行选错了，P2-4 合计行优先修复后以合计行为准）。
    truth = (
        ("aapl-10k", "net_sales", "416161"),
        ("aapl-10k", "net_sales", "391035"),
        ("aapl-10k", "net_sales", "383285"),
        ("aapl-10k", "cost_of_revenue", "220960"),
        ("aapl-10k", "cost_of_revenue", "210352"),
        ("aapl-10k", "cost_of_revenue", "214137"),
        ("aapl-10k", "research_and_development", "34550"),
        ("aapl-10k", "total_assets", "359241"),
        ("aapl-10k", "net_income", "112010"),
        ("msft-10k", "total_revenue", "281724"),
        ("baba-20f", "total_assets", "1804227"),
        ("jpm-10k", "total_assets", "4424900"),
        ("jpm-10k", "deposits", "2559320"),
    )
    all_candidates: dict[str, list] = {}
    for path in paths:
        result = parse_html_filing(path.read_bytes(), filename=path.name)
        candidates, _gaps = extract_facts(result.tables, result.blocks)
        all_candidates[path.stem] = candidates
    for sample, code, expect in truth:
        hit = next(
            (
                c
                for c in all_candidates.get(sample, [])
                if c.metric_code == code and str(c.value) == expect
            ),
            None,
        )
        status = "OK " if hit else "MISS"
        scope = hit.scope if hit else "?"
        print(f"  {status} {sample:10s} {code:24s} 期望 {expect:>9s} scope={scope}")
    for path in paths:
        candidates = all_candidates[path.stem]
        focus = sum(1 for c in candidates if c.metric_code in _FOCUS)
        print(f"{path.stem:12s} 候选 {len(candidates):4d}（点名指标 {focus}）")


if __name__ == "__main__":
    main()

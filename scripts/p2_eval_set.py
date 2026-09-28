#!/usr/bin/env python
"""P2 最小评测集（v1）：**表内合计行优先**判据 × 18 份 SEC 年报样本。

## 它回答什么问题

P2-4 的 C 类问题：`Cost of sale Products`(194,116) 与 `Services`(26,844)
都匹配 `cost_of_revenue`，与合计行 `Total cost of sales`(220,960) 撞同一身份。
Facts Committer 的"先到者胜"让**分部行赢**（它在表里排在合计行前面），
`query_facts` 于是返回分部值。"要不要把分部行拆成独立指标"需要评测集判据，
本脚本就是那个判据的最小形态。

## 两个判据（分工不同，别混）

**§A 表内判据（本轮修复的对象，门）**：对每张表、每个 (指标, 期间)，
若该表内同时存在①该指标**自己的合计行**（原始标签以 `total <别名>` 开头，
`Total net sales` / `Total assets` 两种形态）与②其他行（分部行 / 节名污染行），
则抽取后**该表保留的候选值必须等于合计行的值**。合并行
（`Total cash, cash equivalents, and short-term investments`，头部名词不是
本指标）不算任何单科指标的合计行。

**§B 全流判据（残留报告，不设门）**：每个身份按 Committer 共用的
`candidate_order_key` 选择最高权威候选。低权威表的合计行不能推翻审计主表值；
若主表候选优先于唯一合计行，计入"由权威度正确优先"，而不是错报。仍无法
由权威度区分的候选才列为失败，供人工复核。

复跑：

    cd backend
    .venv/Scripts/python.exe ../scripts/p2_eval_set.py             # 全量
    .venv/Scripts/python.exe ../scripts/p2_eval_set.py aapl-10k    # 单样本
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"

sys.path.insert(0, str(BACKEND))

from app.facts.authority import candidate_order_key, candidate_rank  # noqa: E402
from app.facts.extractor import extract_facts, extract_table, resolve_scopes  # noqa: E402
from app.facts.metric_dict import by_code, normalize_label  # noqa: E402
from app.ingest.parser import parse_html_filing  # noqa: E402


def _identity_of(candidate) -> tuple:
    return (
        candidate.metric_code,
        candidate.period_end,
        candidate.scope.value if candidate.scope else "<未解析>",
        candidate.unit or "",
        candidate.scale or 0,
    )


def _is_own_total_row(label_norm: str, code: str) -> bool:
    """原始标签是不是这个指标自己的合计行（两种形态都认，合并行不算）。"""
    if not label_norm.startswith("total"):
        return False
    metric = by_code(code)
    if metric is None:
        return False
    for alias in metric.aliases:
        for candidate in (alias, f"total {alias}"):
            if not label_norm.startswith(candidate):
                continue
            tail = label_norm[len(candidate) :]
            # 与生产 extractor 同步：alias 后有另一段词的分部 subtotal 不算本指标合计。
            if not tail or tail == "s" or tail[0] in "(:;,）":
                return True
    return False


def _table_groups(result) -> tuple[dict[tuple, list], int]:
    """每张表的候选按 (表, 指标, 期间) 分组 + 被"合计行优先"丢弃的行数。

    判 total 用**原始行标签**（从源格回读网格）：带小节前缀的全标签
    `Net sales Total net sales` 不以 total 开头，会把真合计行全漏判。
    """
    scopes = resolve_scopes(result.tables, result.blocks)
    groups: dict[tuple, list] = defaultdict(list)
    dropped = 0
    for table in result.tables:
        if table.statement_kind.value == "other":
            continue
        table_result = extract_table(table, scope=scopes.get(table.ordinal))
        dropped += sum(1 for gap in table_result.gaps if "合计行优先" in gap.reason)
        for candidate in table_result.candidates:
            raw = ""
            if candidate.source_cell is not None:
                row_idx = candidate.source_cell[0]
                if row_idx < len(table.grid) and table.grid[row_idx]:
                    raw = table.grid[row_idx][0] or ""
            groups[(table.ordinal, candidate.metric_code, candidate.period_end)].append(
                (candidate, raw or candidate.label)
            )
    return dict(groups), dropped


def section_a(result) -> tuple[int, int, list[tuple]]:
    """表内判据。返回 `(适用组数, 丢弃行数, 失败列表)`。

    判定：该组合计行仍在的前提下，**组内每个存活候选的值都必须是合计行的值**
    （分部行/污染行一个都不能活）。修复前 aapl 的组是
    [Products 307,003, Services 109,158, Total 416,161] → 失败；修复后只剩
    [Total 416,161] → 通过。
    """
    groups, dropped = _table_groups(result)
    applicable = 0
    failures: list[tuple] = []
    for (ordinal, code, period_end), group in groups.items():
        total_values = {
            c.value for c, raw in group if _is_own_total_row(normalize_label(raw), code)
        }
        if not total_values:
            continue
        applicable += 1
        bad = [(str(c.value), c.label) for c, _raw in group if c.value not in total_values]
        if bad:
            failures.append((ordinal, code, str(period_end), sorted(total_values, key=str), bad))
    return applicable, dropped, failures


def section_b(result) -> tuple[int, int, list[tuple]]:
    """检查生产裁决是否选中权威合计；返回判定数、权威度化解数和失败列表。"""
    candidates, _gaps = extract_facts(result.tables, result.blocks)
    by_ordinal = {t.ordinal: t for t in result.tables}

    def _raw(candidate) -> str:
        table = by_ordinal.get(candidate.source_table_ordinal)
        if table is None or candidate.source_cell is None:
            return candidate.label
        row_idx = candidate.source_cell[0]
        if row_idx >= len(table.grid) or not table.grid[row_idx]:
            return candidate.label
        return table.grid[row_idx][0] or candidate.label

    by_identity: dict[tuple, list] = defaultdict(list)
    for candidate in candidates:
        by_identity[_identity_of(candidate)].append(candidate)

    judged = 0
    resolved_by_authority = 0
    failures: list[tuple] = []
    for identity, group in by_identity.items():
        total_candidates = [
            c for c in group if _is_own_total_row(normalize_label(_raw(c)), identity[0])
        ]
        total_values = {c.value for c in total_candidates}
        if not total_values or len(total_values) > 1:
            continue
        judged += 1
        # 复用 Committer 的完整排序键，防止评测结果受解析/插入顺序影响。
        picked = min(group, key=candidate_order_key)
        if picked.value not in total_values:
            best_total = min(total_candidates, key=candidate_order_key)
            # JPM 的分部表也会出现名为 Total 的行。若被选中的审计主表高于
            # 这类分部/附注表，恰好是来源权威度在起作用，不应当报成错值。
            if candidate_rank(picked) > candidate_rank(best_total):
                resolved_by_authority += 1
                continue
            failures.append(
                (
                    identity[0],
                    str(identity),
                    f"{best_total.value}（{best_total.label}）表{best_total.source_table_ordinal}",
                    f"{picked.value}（{picked.label}）表{picked.source_table_ordinal}",
                )
            )
    return judged, resolved_by_authority, failures


def run(stems: list[str] | None = None) -> int:
    paths = (
        sorted(SAMPLES.glob("html/*.htm"))
        + sorted(SAMPLES.glob("html-new/*.htm"))
        + sorted(SAMPLES.glob("holdout/*.htm"))
    )
    if stems:
        paths = [p for p in paths if p.stem in stems]

    total_applicable = 0
    total_dropped = 0
    total_judged_b = 0
    total_resolved_by_authority = 0
    a_failures: list[tuple[str, tuple]] = []
    b_failures: list[tuple[str, tuple]] = []
    for path in paths:
        result = parse_html_filing(path.read_bytes(), filename=path.name)
        applicable, dropped, failures = section_a(result)
        total_applicable += applicable
        total_dropped += dropped
        a_failures.extend((path.stem, f) for f in failures)
        judged_b, resolved_b, failures_b = section_b(result)
        total_judged_b += judged_b
        total_resolved_by_authority += resolved_b
        b_failures.extend((path.stem, f) for f in failures_b)

    print(f"=== P2 最小评测集 v1（{len(paths)} 份年报）===")
    print(
        f"\n§A 表内合计行优先（门）：适用组 {total_applicable}，"
        f"合计行优先丢弃 {total_dropped} 行，失败 {len(a_failures)}"
    )
    for sample, (ordinal, code, period_end, truth, bad) in a_failures:
        print(f"  FAIL {sample} 表{ordinal} {code} {period_end} 合计行值 {truth} 存活异值 {bad}")
    print(
        f"\n§B 全流权威度裁决（残留报告，不设门）：判定 {total_judged_b}，"
        f"低权威 Total 被正确压过 {total_resolved_by_authority}，失败 {len(b_failures)}"
    )
    for sample, (metric, _identity, truth, picked) in b_failures:
        print(f"  {sample:10s} {metric:22s} 合计行 {truth:12s} 实选 {picked}")
    return 1 if a_failures else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:] or None))

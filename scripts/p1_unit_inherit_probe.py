#!/usr/bin/env python
"""P1/TODO 5.6 单位继承规则 —— 拍板实测（2026-09-22）。

一次跑完三组测量，回答"单位要不要继承、按什么规则继承"：

  §1 覆盖率   R0 现状（只认表内 hint 行）/ R1 向前最近声明 / R2 文档级首个声明
  §2 精度     36 处"表自有单位 ≠ 向前声明"的冲突拆解（section 真换量级 vs 正文叙述误判）
  §3 带闸门   R1 + 闸门 A（单位声明的句式过滤）+ 闸门 B（文本内取位置最早的单位词）后的
              覆盖率与冲突数 —— 即**实际建议采用的规则**的实测

样本：`backend/var/samples/{html,html-new}/` 共 10 份真实 SEC 申报（1862 张表 / 102 张三大表）。
生产口径全部复用 `app.ingest`（`parse_html_filing` + `_UNIT_PATTERNS` + `detect_unit_scale`），
探针不另写一套识别逻辑，否则测出来的不是生产行为。

阅读顺序的重建：`blocks` 对每个 `<table>` 都发一个 `BlockKind.TABLE` 块，而 `tables_from`
会把不满 `MIN_ROWS`/`MIN_COLS` 的表过滤掉（jd-20f 实测 618 块 / 102 张表）。
正确键是 `TableData.ordinal` —— 过滤**前**的原始 `<table>` 序号，与 TABLE 块下标一一对应。
（"第 k 块配第 k 张表"是错的，jd-20f 会整体错位 516 个位置。）

用法：`python scripts/p1_unit_inherit_probe.py`（在仓库根跑；结果同时落盘 JSON）
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"
OUT = SAMPLES / "unit-inherit-probe.json"

sys.path.insert(0, str(BACKEND))

from app.ingest.models import BlockKind  # noqa: E402
from app.ingest.normalize import (  # noqa: E402
    _UNIT_PATTERNS,
    detect_unit_scale,
    normalize_text,
)
from app.ingest.parser import parse_html_filing  # noqa: E402

MAJOR_KINDS = ("balance_sheet", "income_statement", "cash_flow")
_GUIDE_RE = re.compile(r"(?:\bin|\bdollars\s+in|\bper|\busd|\brmb|\$)\s*$", re.I)


def declaration(text: str) -> tuple[str | None, int | None, str]:
    """带闸门的单位声明。

    闸门 A（句式）：单位词前必须紧跟引导词（`in` / `dollars in` / `per` / `$` …），
      否则是正文叙述（`how billions of people` / `contain thousands of parts`）。
    闸门 B（位置）：同一段里有多个单位词时取**出现位置最早**的那个 ——
      `(In millions, except number of shares, which are reflected in thousands...)`
      的主导单位是 millions（只有股数是 thousands），而按模式表顺序会判成 thousand。

    返回 `(unit, scale, reason)`，reason ∈ `ok` / `prose` / `none`。
    """
    normalized = normalize_text(text)
    best: tuple[int, str, int, str] | None = None
    for pattern, label, scale in _UNIT_PATTERNS:
        match = pattern.search(normalized)
        if match is None:
            continue
        prefix = normalized[max(0, match.start() - 24) : match.start()]
        reason = "ok" if _GUIDE_RE.search(prefix) else "prose"
        if best is None or match.start() < best[0]:
            best = (match.start(), label, scale, reason)
    if best is None:
        return None, None, "none"
    return best[1], best[2], best[3]


def merged_sequence(result) -> tuple[list[dict], int, int, int]:
    """blocks + tables 合成阅读顺序，`ordinal` 对齐（见模块 docstring）。"""
    by_ordinal = {t.ordinal: t for t in result.tables}
    seq: list[dict] = []
    table_blocks = 0
    orphans = 0
    for block in result.blocks:
        if block.block_type is BlockKind.TABLE:
            table = by_ordinal.get(table_blocks)
            if table is None:
                orphans += 1
                seq.append({"kind": "orphan"})
            else:
                seq.append({"kind": "table", "table": table})
            table_blocks += 1
        elif block.block_type in (BlockKind.TITLE, BlockKind.PARA):
            text = (block.text or "").strip()
            if text:
                seq.append({"kind": "text", "text": text})
    return seq, table_blocks, len(result.tables), orphans


def measure(sample_key: str, result) -> dict:
    seq, n_table_blocks, n_tables, orphans = merged_sequence(result)
    major_ids = {id(t) for t in result.tables if t.statement_kind.value in MAJOR_KINDS}

    # ---- §1 + §2：不带闸门的 R1（用生产口径的 detect_unit_scale），量冲突 ----
    plain_r1: list[str | None] = []
    plain_major: list[bool] = []
    conflicts = 0
    conflict_source: Counter[str] = Counter()
    prose_texts: list[str] = []
    current: str | None = None
    current_from_text = ""
    for item in seq:
        if item["kind"] == "text":
            unit, _scale = detect_unit_scale(item["text"])
            if unit is not None:
                current, current_from_text = unit, item["text"][:60]
            continue
        if item["kind"] == "orphan":
            continue
        table = item["table"]
        plain_r1.append(current)
        plain_major.append(id(table) in major_ids)
        if table.unit is not None:
            if current is not None and current != table.unit:
                conflicts += 1
                if current_from_text:
                    conflict_source["text_block"] += 1
                    if len(prose_texts) < 8:
                        prose_texts.append(current_from_text)
                else:
                    conflict_source["table_own"] += 1
            current, current_from_text = table.unit, ""
        elif current is not None and item["kind"] == "table":
            pass
    doc_first = None
    for item in seq:
        if item["kind"] == "text":
            unit, _scale = detect_unit_scale(item["text"])
            if unit is not None:
                doc_first = unit
                break

    # R2 的**风险**指标：采用文档级默认时，有多少"本来有正确自有单位"的表会被盖掉。
    # 覆盖率对 R2 天然有利（每张表都能拿到点什么），所以判它必须看这个数。
    r2_override = sum(
        1
        for t in result.tables
        if t.unit is not None and doc_first is not None and t.unit != doc_first
    )

    def cov(labels: list[str | None] | None, major: list[bool] | None) -> list[int]:
        hits = total = 0
        for index, table in enumerate(result.tables):
            if major is not None and not major[index]:
                continue
            total += 1
            if (
                table.unit is not None
                or (labels is not None and labels[index] is not None)
                or (labels is None and doc_first is not None)
            ):
                hits += 1
        return [hits, total]

    # ---- §3：带闸门的 R1 ----
    gated_hits = gated_major_hits = prose_blocked = 0
    gated_current: str | None = None
    gated_conflicts = 0
    for item in seq:
        if item["kind"] == "text":
            unit, _scale, reason = declaration(item["text"])
            if unit is None:
                continue
            if reason == "prose":
                prose_blocked += 1
                continue
            gated_current = unit
            continue
        if item["kind"] == "orphan":
            continue
        table = item["table"]
        is_major = id(table) in major_ids
        if table.unit is not None or gated_current is not None:
            gated_hits += 1
            if is_major:
                gated_major_hits += 1
        if table.unit is not None:
            if gated_current is not None and gated_current != table.unit:
                gated_conflicts += 1
            gated_current = table.unit

    n_with_unit = sum(1 for t in result.tables if t.unit is not None)
    major_with_unit = sum(1 for t in result.tables if id(t) in major_ids and t.unit is not None)
    return {
        "sample": sample_key,
        "table_blocks_vs_tables": [n_table_blocks, n_tables],
        "orphan_table_blocks": orphans,
        "n_tables": n_tables,
        "n_major": len(major_ids),
        "own_coverage": [n_with_unit, n_tables],
        "own_coverage_major": [major_with_unit, len(major_ids)],
        "R1_plain_coverage": cov(plain_r1, None),
        "R1_plain_coverage_major": cov(plain_r1, plain_major),
        "R2_doc_first_coverage": cov(None, None),
        "R2_doc_first_coverage_major": cov(None, plain_major),
        "R2_would_override_own": r2_override,
        "R1_gated_coverage": [gated_hits, n_tables],
        "R1_gated_coverage_major": [gated_major_hits, len(major_ids)],
        "conflicts_plain": conflicts,
        "conflict_source": dict(conflict_source),
        "conflict_texts": prose_texts,
        "conflicts_gated": gated_conflicts,
        "prose_blocked_by_gate_a": prose_blocked,
    }


def main() -> None:
    files = sorted(SAMPLES.glob("html/*.htm")) + sorted(SAMPLES.glob("html-new/*.htm"))
    rows = [
        measure(path.stem, parse_html_filing(path.read_bytes(), filename=path.name))
        for path in files
    ]

    print("=== §1 覆盖率（表内 hint 行现状 → R1 向前最近 → R2 文档级首个）===\n")
    print(
        f"{'sample':12s} {'表':>6s} {'三大表':>5s} {'自有':>6s} {'R1':>6s} {'R2':>6s} "
        f"{'自有(三)':>7s} {'R1(三)':>6s}"
    )
    for row in rows:
        print(
            f"{row['sample']:12s} {row['n_tables']:6d} {row['n_major']:5d} "
            f"{row['own_coverage'][0]:6d} {row['R1_plain_coverage'][0]:6d} "
            f"{row['R2_doc_first_coverage'][0]:6d} "
            f"{row['own_coverage_major'][0]:7d} {row['R1_plain_coverage_major'][0]:6d}"
        )
    total = {
        key: sum(row[key][0] for row in rows)
        for key in (
            "own_coverage",
            "R1_plain_coverage",
            "R2_doc_first_coverage",
            "own_coverage_major",
            "R1_plain_coverage_major",
            "R2_doc_first_coverage_major",
            "R1_gated_coverage",
            "R1_gated_coverage_major",
        )
    }
    n = len(files) and sum(r["n_tables"] for r in rows)
    nm = sum(r["n_major"] for r in rows)
    own, own_m = total["own_coverage"], total["own_coverage_major"]
    r1, r1_m = total["R1_plain_coverage"], total["R1_plain_coverage_major"]
    gated, gated_m = total["R1_gated_coverage"], total["R1_gated_coverage_major"]
    r2, r2_m = total["R2_doc_first_coverage"], total["R2_doc_first_coverage_major"]
    print(f"\n合计 表 {n} / 三大表 {nm}")
    print(f"  自有（R0）         {own}/{n}   三大表 {own_m}/{nm}")
    print(f"  R1 向前最近        {r1}/{n}   三大表 {r1_m}/{nm}")
    print(f"  R1 + 两道闸门      {gated}/{n}   三大表 {gated_m}/{nm}")
    print(f"  R2 文档级首个      {r2}/{n}   三大表 {r2_m}/{nm}")
    r2_over = sum(r["R2_would_override_own"] for r in rows)
    print(
        f"\n  R2 的代价：会把 {r2_over} 张本来有正确自有单位的表盖成文档级默认值"
        f"（R1 的对应数字是 0 —— 表自有永远赢）"
    )

    print("\n=== §2 精度：冲突拆解（表自有单位 ≠ 向前最近的声明）===\n")
    for row in rows:
        if row["conflicts_plain"]:
            print(f"[{row['sample']}] 冲突 {row['conflicts_plain']} 处 {row['conflict_source']}")
    print("\n冲突来源是文本块时的触发文本（人工判断是不是真的单位声明）：")
    seen: set[str] = set()
    for row in rows:
        for text in row["conflict_texts"]:
            if text not in seen:
                seen.add(text)
                print(f"  {text!r}")

    print("\n=== §3 闸门代价 ===\n")
    blocked = sum(r["prose_blocked_by_gate_a"] for r in rows)
    print(f"闸门 A（句式过滤）挡掉的正文叙述声明：{blocked} 处")
    print(
        f"带闸门后冲突数：{sum(r['conflicts_gated'] for r in rows)}（不带闸门 "
        f"{sum(r['conflicts_plain'] for r in rows)}）"
    )

    print("\n=== 表块 / 表数 对齐核对（ordinal 对齐的前提）===\n")
    for row in rows:
        flag = (
            "  ← 有孤立表块（被 MIN_ROWS/MIN_COLS 过滤掉的小表）"
            if row["orphan_table_blocks"]
            else ""
        )
        print(
            f"[{row['sample']}] TABLE 块 {row['table_blocks_vs_tables'][0]:5d} / 表 "
            f"{row['table_blocks_vs_tables'][1]:5d}  孤立 {row['orphan_table_blocks']:3d}{flag}"
        )

    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细落盘：{OUT}")


if __name__ == "__main__":
    main()

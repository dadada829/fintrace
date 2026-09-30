#!/usr/bin/env python
"""P1 chunker 切片策略对比（ADR-0017 补充实验）：行片之外有没有更好的方法。

前一版（三策略选型）结论：row 模板胜出（cell 成本 2.85 倍、summary 被否决）。
本轮在同一评测框架上测试行片的**确定性增强方向**（全部无 LLM）：

- row        ：ADR-0017 行片（基线）
- row_q      ：行片 + 模板化问法后缀（"常见问法：X 是多少？"）
- row_intro  ：row + 每表一张确定性"表头片"（期间/单位/列语义清单）
- row_is     ：row_intro + 段落聚合片（每个段落一张"构成"片，cap 12 科目）

查询三类，各策略的相关片按"能实际回答该查询的片"定义：
- row 级（科目数值）——所有策略都有相关片；
- section 级（段落构成）——row/row_q 用该段落下的行片，row_is 用段落聚合片；
- intro 级（表概况：期间/单位/列构成）——只有带表头片的策略有相关片，
  row/row_q **无可答片**，按未命中计（这就是增强方向要补的盲区）。

BM25 为检索的词汇代理（BGE-M3 未接入），绝对值不代表生产水平，
只用于策略间相对比较。明细落盘 var/samples/chunk-eval-extended.json。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SAMPLES = BACKEND / "var" / "samples"
sys.path.insert(0, str(BACKEND))

MAJOR = ("balance_sheet", "income_statement", "cash_flow")
KIND_CN = {
    "balance_sheet": "资产负债表",
    "income_statement": "利润表",
    "cash_flow": "现金流量表",
    "other": "报表附注表",
}
COMPANY = {
    "aapl-10k": "Apple",
    "msft-10k": "Microsoft",
    "tsla-10k": "Tesla",
    "jpm-10k": "JPMorgan",
    "baba-20f": "Alibaba",
    "nvda-10k": "NVIDIA",
    "amzn-10k": "Amazon",
    "ko-10k": "Coca-Cola",
    "gs-10k": "Goldman Sachs",
    "jd-20f": "JD.com",
}

_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


# ---------------------------------------------------------------------------
# 表预处理：一次计算，各策略共用
# ---------------------------------------------------------------------------


def _fmt(value) -> str:
    return format(value.normalize(), "f")


def _table_context(table) -> str:
    if table.title:
        return table.title
    return KIND_CN[str(table.statement_kind)]


def _split_path(path: list[str]) -> tuple[list[str], str]:
    """层级划分（本轮实验改用"是否含年份"判据）：
    含 4 位年份 → 期间层；否则 → 段落层。实测冒号规则太窄——
    KO 的 Operating Activities、NVDA 的 Assets 这类段落标签不带冒号，
    整个段落层因此丢失（对比见第五轮探针）。"""
    sections = [p for p in path if not _YEAR_RE.search(p)]
    rest = [p for p in path if _YEAR_RE.search(p)]
    return sections, " / ".join(rest)


def _tail(table) -> str:
    tail = "，".join(
        f"{name}：{getattr(table, attr)}"
        for name, attr in (("单位", "unit"), ("币种", "currency"))
        if getattr(table, attr)
    )
    return f"（{tail}）" if tail else ""


@dataclass
class PreparedTable:
    """一张表的预计算结构：表上下文 + 每个数值行的标签/段落/列语义/取值。"""

    sample: str
    table: object
    context: str
    tail: str
    year: str | None
    rows: list[dict] = field(default_factory=list)  # 数值行
    sections: dict[str, list[dict]] = field(default_factory=dict)  # 段落 → 行
    periods: list[str] = field(default_factory=list)  # 去重的列期间语义


def _prepare(sample: str, table) -> PreparedTable:
    from app.ingest.header import header_path_levels
    from app.ingest.normalize import parse_number

    levels = header_path_levels(table)
    prep = PreparedTable(
        sample=sample,
        table=table,
        context=_table_context(table),
        tail=_tail(table),
        year=None,
    )
    all_periods: list[str] = []
    for row_idx, row in enumerate(table.grid):
        if row_idx < table.header_rows:
            continue
        label = next((x for x in row if x), None)
        if not label:
            continue
        cells = []
        sections: list[str] = []
        # 段落标签住在**标签列**的路径里（数值列往往只有期间层），
        # 所以 section 必须从全部非空列收集，不能只看数值格
        for col, cell in enumerate(row):
            if cell is not None:
                sec, _ = _split_path(levels.get(col, []))
                for s in sec:
                    if s not in sections:
                        sections.append(s)
        for col, cell in enumerate(row):
            if cell is None or parse_number(cell) is None:
                continue
            value = parse_number(cell)
            cells.append((col, value))
            _, semantics = _split_path(levels.get(col, []))
            if semantics and semantics not in all_periods:
                all_periods.append(semantics)
        if not cells:
            continue
        entry = {
            "idx": row_idx,
            "label": label,
            "cells": cells,
            "sections": sections,
            "semantics": {col: _split_path(levels.get(col, []))[1] for col, _ in cells},
        }
        prep.rows.append(entry)
        key = " > ".join(sections) if sections else "_root"
        prep.sections.setdefault(key, []).append(entry)
    year_match = _YEAR_RE.search(" ".join(all_periods))
    prep.year = year_match.group(0) if year_match else None
    prep.periods = all_periods
    return prep


# ---------------------------------------------------------------------------
# 切片策略
# ---------------------------------------------------------------------------


def _question_suffix(label: str, period: str | None) -> str:
    period_text = f"在 {period} " if period else ""
    return f" 常见问法：{label} 是多少？{label}{period_text}是多少？"


def _row_text(prep: PreparedTable, entry: dict, *, question: bool) -> str:
    section_cache: list[str] = []
    parts: list[str] = []
    for col, value in entry["cells"]:
        for s in entry["sections"]:
            if s not in section_cache:
                section_cache.append(s)
        semantics = entry["semantics"].get(col)
        head = f"{semantics} 为 " if semantics else ""
        parts.append(f"{head}{_fmt(value)}")
    prefix = f"{' '.join(section_cache)} 下，" if section_cache else ""
    text = f"{prep.context}。{prefix}{entry['label']}：{'；'.join(parts)}{prep.tail}。"
    if question:
        first_period = next(
            (entry["semantics"][col] for col, _ in entry["cells"] if entry["semantics"][col]),
            None,
        )
        text += _question_suffix(entry["label"], first_period)
    return text


def build_chunks(prep: PreparedTable, strategy: str) -> list[dict]:
    """strategy ∈ {row, row_q, row_intro, row_is, row_qi}；key = (table_id, kind, sub)。"""
    tid = id(prep.table)
    question = strategy in ("row_q", "row_is", "row_qi")
    chunks: list[dict] = [
        {
            "key": (tid, "row", entry["idx"]),
            "text": _row_text(prep, entry, question=question),
        }
        for entry in prep.rows
    ]
    if strategy in ("row_intro", "row_is", "row_qi"):
        periods = "、".join(prep.periods[:6])
        semantics_list = sorted({s for e in prep.rows for s in e["semantics"].values() if s})
        tail = prep.tail.lstrip("（").rstrip("）")
        tail_text = f"{tail}。" if tail else ""
        chunks.append(
            {
                "key": (tid, "intro", "intro"),
                "text": (
                    f"{prep.context}（{KIND_CN[str(prep.table.statement_kind)]}）。"
                    f"涵盖期间：{periods}。{tail_text}"
                    f"列构成：{'；'.join(semantics_list[:6])}。"
                ),
            }
        )
    if strategy == "row_is":
        for section_key, entries in prep.sections.items():
            if section_key == "_root" or len(entries) < 2:
                continue
            section_text = section_key.replace(" > ", " ")
            for col in sorted({col for e in entries for col, _ in e["cells"]})[:3]:
                period = next(
                    (e["semantics"][col] for e in entries if col in e["semantics"]),
                    f"col{col}",
                )
                items = [
                    f"{e['label'].rstrip('：:')}={_fmt(v)}"
                    for e in entries[:12]
                    for c2, v in e["cells"]
                    if c2 == col
                ]
                if not items:
                    continue
                more = f"（等共 {len(entries)} 项）" if len(entries) > 12 else ""
                body = f"{prep.context}。{section_text} 下（{period}）：{'；'.join(items)}{more}。"
                chunks.append({"key": (tid, "section", (section_key, col)), "text": body})
    return chunks


# ---------------------------------------------------------------------------
# BM25
# ---------------------------------------------------------------------------


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class BM25:
    def __init__(self, docs: list[list[str]], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.lengths = [len(d) for d in docs]
        self.avgdl = sum(self.lengths) / len(docs) if docs else 0.0
        self.tf: list[dict[str, int]] = [defaultdict(int) for _ in docs]
        df: dict[str, int] = defaultdict(int)
        for i, doc in enumerate(docs):
            for token in doc:
                self.tf[i][token] += 1
            for token in set(doc):
                df[token] += 1
        n = len(docs)
        self.idf = {token: math.log(1 + (n - d + 0.5) / (d + 0.5)) for token, d in df.items()}

    def search(self, query: str) -> list[int]:
        tokens = _tokens(query)
        scores: list[tuple[float, int]] = []
        for i, doc_tf in enumerate(self.tf):
            score = 0.0
            for token in tokens:
                if token not in doc_tf:
                    continue
                tf = doc_tf[token]
                idf = self.idf.get(token, 0.0)
                score += (
                    idf
                    * tf
                    * (self.k1 + 1)
                    / (tf + self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avgdl))
                )
            scores.append((score, i))
        scores.sort(reverse=True)
        return [i for _, i in scores]


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="行片增强方向对比（ADR-0017 补充实验）")
    parser.add_argument("--no-llm", action="store_true", help="保留参数兼容旧调用（本轮无 LLM）")
    parser.parse_args()

    from app.ingest import parse_document

    dirs = [SAMPLES / "html", SAMPLES / "html-new"]
    prepared: list[PreparedTable] = []
    started = time.perf_counter()
    for d in dirs:
        for path in sorted(d.glob("*.htm")):
            if path.stem not in COMPANY:
                continue
            result = parse_document(path.read_bytes(), filename=path.name)
            picked = 0
            for kind in MAJOR:
                table = next(
                    (
                        t
                        for t in result.tables
                        if str(t.statement_kind) == kind
                        and t.header_rows > 0
                        and t.quality.is_rectangular
                    ),
                    None,
                )
                if table is None or picked >= 2:
                    continue
                prep = _prepare(path.stem, table)
                if prep.rows:
                    prepared.append(prep)
                    picked += 1
    print(f"评测表：{len(prepared)} 张（解析耗时 {time.perf_counter() - started:.1f}s）")

    strategies = ("row", "row_q", "row_intro", "row_is", "row_qi")
    corpora = {s: [] for s in strategies}
    for prep in prepared:
        for s in strategies:
            corpora[s].extend(build_chunks(prep, s))

    # ---- 查询：row 级 / section 级 / intro 级 ----
    # 每条查询：(query, table, kind, target)；kind ∈ row/section/intro
    queries: list[tuple[str, PreparedTable, str, object]] = []
    for prep in prepared:
        company = COMPANY[prep.sample]
        rows = [e for e in prep.rows if len(e["label"]) >= 4]
        if not rows:
            continue
        for entry in (rows[0], rows[-1]):
            queries.append((f"{company} {entry['label']}", prep, "row", entry["idx"]))
            if prep.year:
                year_query = f"{company} {prep.year} {entry['label']}"
                queries.append((year_query, prep, "row", entry["idx"]))
        section_items = [k for k in prep.sections if k != "_root"]
        for section_key in section_items[:2]:
            section_text = section_key.replace(" > ", " ").rstrip("：:")
            section_query = f"{company} {section_text} 构成"
            queries.append((section_query, prep, "section", section_key))
        kind_cn = KIND_CN[str(prep.table.statement_kind)]
        queries.append((f"{company} {kind_cn} 概况", prep, "intro", "intro"))

    print(
        f"查询：{len(queries)} 条（{sum(1 for q in queries if q[2] == 'row')} row / "
        f"{sum(1 for q in queries if q[2] == 'section')} section / "
        f"{sum(1 for q in queries if q[2] == 'intro')} intro）"
    )

    def relevant_of(strategy: str, prep: PreparedTable, kind: str, target) -> set[tuple]:
        tid = id(prep.table)
        if kind == "row":
            return {(tid, "row", target)}
        if kind == "section":
            if strategy == "row_is":
                return {
                    k["key"]
                    for k in corpora[strategy]
                    if k["key"][0] == tid and k["key"][1] == "section" and k["key"][2][0] == target
                }
            return {
                c["key"]
                for c in corpora[strategy]
                if c["key"][0] == tid
                and c["key"][1] == "row"
                and any(
                    target == " > ".join(e["sections"]) or target in e["sections"]
                    for e in prep.rows
                    if (tid, "row", e["idx"]) == c["key"]
                )
            }
        # intro 查询：只有带表头片的策略能回答
        if strategy in ("row_intro", "row_is", "row_qi"):
            return {(tid, "intro", "intro")}
        return set()  # row / row_q 无可答片

    per_type: dict[str, dict[str, dict[str, float]]] = {}
    for strategy in strategies:
        chunks = corpora[strategy]
        docs = [_tokens(c["text"]) for c in chunks]
        bm25 = BM25(docs)
        for query, prep, kind, target in queries:
            relevant = relevant_of(strategy, prep, kind, target)
            ranked = bm25.search(query)
            rank = next(
                (r + 1 for r, i in enumerate(ranked) if chunks[i]["key"] in relevant),
                None,
            )
            bucket = per_type.setdefault(kind, {}).setdefault(
                strategy, {"r1": [], "r5": [], "rr": []}
            )
            bucket["r1"].append(1.0 if rank == 1 else 0.0)
            bucket["r5"].append(1.0 if rank is not None and rank <= 5 else 0.0)
            bucket["rr"].append(1.0 / rank if rank else 0.0)

    def avg(values: list[float]) -> float:
        return round(statistics.mean(values), 3) if values else 0.0

    print("\n=== 行片增强方向对比（BM25 代理评测，无 LLM）===")
    header = (
        f"{'策略':<12}{'切片数':>7}{'平均字符':>9}"
        f"   [row 级 R@1/@5/MRR]   [section 级]   [intro 级]   [整体 MRR]"
    )
    print(header)
    for strategy in strategies:
        chunks = corpora[strategy]
        cells = []
        overall_rr = []
        for kind in ("row", "section", "intro"):
            b = per_type.get(kind, {}).get(strategy, {"r1": [], "r5": [], "rr": []})
            if b["rr"]:
                cells.append(f"{avg(b['r1']):.2f}/{avg(b['r5']):.2f}/{avg(b['rr']):.2f}")
                overall_rr.extend(b["rr"])
            else:
                cells.append("  —  （无可答片）")
        lengths = [len(c["text"]) for c in chunks]
        print(
            f"{strategy:<12}{len(chunks):>7}{round(statistics.mean(lengths), 1):>9}   "
            f"{cells[0]:^18}   {cells[1]:^14}   {cells[2]:^12}   {avg(overall_rr):.3f}"
        )

    out = SAMPLES / "chunk-eval-extended.json"
    out.write_text(
        json.dumps(
            {
                strategy: {
                    kind: {m: avg(per_type[kind][strategy][m]) for m in ("r1", "r5", "rr")}
                    if per_type.get(kind, {}).get(strategy)
                    else {}
                    for kind in ("row", "section", "intro")
                }
                for strategy in strategies
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n明细：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

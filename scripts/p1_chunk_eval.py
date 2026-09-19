#!/usr/bin/env python
"""P1 chunker 选型实测：三种切片策略在真实年报上的检索对比（ADR-0017）。

三种策略（对同一批真实三大表）：
- row    ：ADR-0017 模板——一行一片，段落层前缀 + 列语义 + value_num（纯确定性代码）
- cell   ：一格一片（粒度更细的备选）
- summary：LLM 生成的表级摘要（每表一片，DeepSeek，temperature=0）

评测方法：每张表选 2 个真实数值行，构造 2 条查询（"{公司} {科目}" 与
"{公司} {年份} {科目}"），在全量切片语料上跑 BM25，看目标行的切片排名
（Recall@1 / Recall@5 / MRR）。BM25 是检索的词汇代理——BGE-M3 向量化未接入，
但三种策略过的是同一条混合检索管线，相对排序可比较。

用法：
    python scripts/p1_chunk_eval.py                 # 全部样本
    python scripts/p1_chunk_eval.py --no-llm        # 跳过 summary 策略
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
    "aapl-10k": "Apple", "msft-10k": "Microsoft", "tsla-10k": "Tesla",
    "jpm-10k": "JPMorgan", "baba-20f": "Alibaba",
    "nvda-10k": "NVIDIA", "amzn-10k": "Amazon", "ko-10k": "Coca-Cola",
    "gs-10k": "Goldman Sachs", "jd-20f": "JD.com",
}

_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


# ---------------------------------------------------------------------------
# ADR-0017 模板（row 策略）
# ---------------------------------------------------------------------------

def _fmt(value) -> str:
    return format(value.normalize(), "f")


def _table_context(table) -> str:
    if table.title:
        return table.title
    return KIND_CN[str(table.statement_kind)]


def _split_path(path: list[str]) -> tuple[list[str], str]:
    sections = [p for p in path if p.endswith(":")]
    rest = [p for p in path if not p.endswith(":")]
    return sections, " / ".join(rest)


def _row_chunks(table) -> list[dict]:
    from app.ingest.header import header_path_levels
    from app.ingest.normalize import parse_number

    levels = header_path_levels(table)
    context = _table_context(table)
    tail = "，".join(
        f"{name}：{table.__getattribute__(attr)}"
        for name, attr in (("单位", "unit"), ("币种", "currency"))
        if table.__getattribute__(attr)
    )
    chunks: list[dict] = []
    for row_idx, row in enumerate(table.grid):
        if row_idx < table.header_rows:
            continue
        label = next((x for x in row if x), None)
        if not label:
            continue
        cells = [
            (c, x)
            for c, x in enumerate(row)
            if x is not None and parse_number(x) is not None
        ]
        if not cells:
            continue
        section_cache: list[str] = []
        parts: list[str] = []
        for col, cell in cells:
            sections, semantics = _split_path(levels.get(col, []))
            for s in sections:
                if s not in section_cache:
                    section_cache.append(s)
            head = f"{semantics} 为 " if semantics else ""
            parts.append(f"{head}{_fmt(parse_number(cell))}")
        prefix = f"{' '.join(section_cache)} 下，" if section_cache else ""
        tail_text = f"（{tail}）" if tail else ""
        text = f"{context}。{prefix}{label}：{'；'.join(parts)}{tail_text}。"
        chunks.append({"key": (id(table), row_idx), "text": text})
    return chunks


def _cell_chunks(table) -> list[dict]:
    from app.ingest.header import header_path_levels
    from app.ingest.normalize import parse_number

    levels = header_path_levels(table)
    context = _table_context(table)
    chunks: list[dict] = []
    for row_idx, row in enumerate(table.grid):
        if row_idx < table.header_rows:
            continue
        label = next((x for x in row if x), None)
        if not label:
            continue
        for col, cell in enumerate(row):
            if cell is None or parse_number(cell) is None:
                continue
            sections, semantics = _split_path(levels.get(col, []))
            prefix = f"{' '.join(sections)} 下，" if sections else ""
            semantics_text = f"{semantics} 为 " if semantics else ""
            chunks.append({
                "key": (id(table), row_idx),
                "text": f"{context}。{prefix}{label}：{semantics_text}{_fmt(parse_number(cell))}。",
            })
    return chunks


def _grid_text(table, *, max_rows: int = 40) -> str:
    from app.ingest.header import build_header_paths

    paths = build_header_paths(table)
    first_col = min(paths, default=None)
    header_note = " / ".join(paths.get(first_col, [])) if first_col is not None else ""
    lines = [f"表名：{_table_context(table)}（表头：{header_note}）"]
    for row in table.grid[:max_rows]:
        cells = [str(x)[:24] for x in row if x]
        if cells:
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def _summary_chunk(table, *, base_url: str, model: str, api_key: str) -> dict | None:
    import httpx

    prompt = (
        "你是财务报表分析助手。下面是一张财务报表的表格内容。\n"
        "请用两到三句话总结这张表的关键信息：表的主题、覆盖的期间、"
        "以及两到四个最重要科目及其数值。直接输出总结，不要前言。\n\n"
        f"{_grid_text(table)}"
    )
    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                # 推理模型（deepseek-flash）会先产出思维链，250 会被它吃光导致正文为空
                "max_tokens": 900,
                "temperature": 0,
            },
            timeout=90,
        )
        response.raise_for_status()
        message = response.json()["choices"][0]["message"]
        text = (message.get("content") or "").strip()
        if not text:
            print("    ! summary 正文为空（思维链占满 token 预算），跳过该表")
            return None
    except Exception as exc:  # 探针不能因单次 API 异常中断，错误已打印
        print(f"    ! summary 调用失败：{type(exc).__name__}: {str(exc)[:80]}")
        return None
    return {"key": (id(table), "summary"), "text": text}


# ---------------------------------------------------------------------------
# BM25 检索
# ---------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class BM25:
    def __init__(self, docs: list[list[str]], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.docs = docs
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
        self.idf = {
            token: math.log(1 + (n - d + 0.5) / (d + 0.5)) for token, d in df.items()
        }

    def search(self, query: str, top: int = 10) -> list[int]:
        tokens = _tokens(query)
        scores: list[tuple[float, int]] = []
        for i, doc_tf in enumerate(self.tf):
            score = 0.0
            for token in tokens:
                if token not in doc_tf:
                    continue
                tf = doc_tf[token]
                idf = self.idf.get(token, 0.0)
                score += idf * tf * (self.k1 + 1) / (
                    tf + self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avgdl)
                )
            scores.append((score, i))
        scores.sort(reverse=True)
        return [i for _, i in scores[:top]]


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

@dataclass
class EvalTable:
    sample: str
    table: object
    rows: list[int] = field(default_factory=list)
    year: str | None = None


def main() -> int:
    parser = argparse.ArgumentParser(description="P1 三种切片策略检索对比（ADR-0017）")
    parser.add_argument("--no-llm", action="store_true", help="跳过 summary 策略")
    args = parser.parse_args()

    from app.ingest import parse_document
    from app.ingest.header import build_header_paths
    from app.ingest.normalize import parse_number

    dirs = [SAMPLES / "html", SAMPLES / "html-new"]
    eval_tables: list[EvalTable] = []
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
                numeric_rows = [
                    r
                    for r, row in enumerate(table.grid)
                    if r >= table.header_rows
                    and any(parse_number(x) is not None for x in row)
                    and len(next((x for x in row if x), "")) >= 4
                ]
                if not numeric_rows:
                    continue
                picked_rows = [numeric_rows[0], numeric_rows[-1]][: 2 if picked == 0 else 1]
                paths_text = " ".join(
                    " ".join(p) for p in build_header_paths(table).values()
                )
                year_match = _YEAR_RE.search(paths_text)
                eval_tables.append(
                    EvalTable(
                        sample=path.stem,
                        table=table,
                        rows=picked_rows,
                        year=year_match.group(0) if year_match else None,
                    )
                )
                picked += 1
    print(f"评测表：{len(eval_tables)} 张（解析耗时 {time.perf_counter() - started:.1f}s）")

    # ---- 三种策略的语料 ----
    corpora: dict[str, list[dict]] = {"row": [], "cell": []}
    for et in eval_tables:
        corpora["row"].extend(_row_chunks(et.table))
        corpora["cell"].extend(_cell_chunks(et.table))

    if not args.no_llm:
        from app.config.settings import EnvSettings

        settings = EnvSettings()
        api_key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
        if api_key and settings.llm_base_url:
            base_url = settings.llm_base_url.rstrip("/")
            print(f"summary 策略：调用 {settings.llm_model} 生成 {len(eval_tables)} 张表摘要 …")
            ok = 0
            for et in eval_tables:
                chunk = _summary_chunk(
                    et.table, base_url=base_url, model=settings.llm_model, api_key=api_key
                )
                if chunk:
                    corpora.setdefault("summary", []).append(chunk)
                    ok += 1
                time.sleep(0.2)
            print(f"summary：成功 {ok}/{len(eval_tables)}")
        else:
            print("summary 策略：LLM 未配置，跳过")

    # ---- 查询与评测 ----
    results: dict[str, dict[str, float]] = {}
    for name, chunks in corpora.items():
        docs = [_tokens(c["text"]) for c in chunks]
        bm25 = BM25(docs)
        recalls1, recalls5, rrs = [], [], []
        for et in eval_tables:
            key = id(et.table)
            for row_idx in et.rows:
                relevant = {
                    i
                    for i, c in enumerate(chunks)
                    if c["key"][0] == key and (c["key"][1] == row_idx or c["key"][1] == "summary")
                }
                if not relevant:
                    continue
                label = next(x for x in et.table.grid[row_idx] if x)
                company = COMPANY[et.sample]
                for query in (
                    f"{company} {label}",
                    f"{company} {et.year or ''} {label}",
                ):
                    ranked = bm25.search(query, top=len(chunks))
                    rank = next(
                        (r + 1 for r, i in enumerate(ranked) if i in relevant), None
                    )
                    if rank is None:
                        continue
                    recalls1.append(1.0 if rank == 1 else 0.0)
                    recalls5.append(1.0 if rank <= 5 else 0.0)
                    rrs.append(1.0 / rank)
        results[name] = {
            "chunks": len(chunks),
            "avg_chars": round(statistics.mean(len(c["text"]) for c in chunks), 1),
            "recall@1": round(statistics.mean(recalls1), 3),
            "recall@5": round(statistics.mean(recalls5), 3),
            "mrr": round(statistics.mean(rrs), 3),
            "queries": len(recalls1),
        }

    print("\n=== 三种切片策略检索对比（BM25 代理评测）===")
    print(f"{'策略':<10}{'切片数':>8}{'平均字符':>10}{'Recall@1':>10}{'Recall@5':>10}{'MRR':>8}{'查询数':>8}")
    for name in ("row", "cell", "summary"):
        if name not in results:
            print(f"{name:<10}（跳过）")
            continue
        r = results[name]
        print(
            f"{name:<10}{r['chunks']:>8}{r['avg_chars']:>10}{r['recall@1']:>10}"
            f"{r['recall@5']:>10}{r['mrr']:>8}{r['queries']:>8}"
        )

    out = SAMPLES / "chunk-eval.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

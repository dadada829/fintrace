"""表格切片：ADR-0017 已采纳的 row_qi 配方（行片 + 问法后缀 + 表头片）。

两种切片，全部确定性代码、无 LLM（LLM summary 已被实测否决——
Recall@1 0.042 + 推理模型 token 开销，见
docs/reviews/2026-09-19-p1-chunk-strategy-eval.md §1）：

1. **row 片**：每个含数值的数据行一片——
   `{表上下文}。{段落层} 下，{科目}：{期间} 为 {值}；…{口径尾巴}。{问法后缀}`
2. **intro 片**：每表一张——
   `{表上下文}。涵盖期间：…。{口径尾巴}段落：…`
   回答"表概况"类查询（第二轮实测把 intro 级召回从 0.00 提到 0.15/0.45）。

**层级划分用年份启发式**（层级含 4 位年份 = 期间层，否则 = 段落层）——
冒号规则被第二轮实测证伪（KO 的 `Operating Activities` / NVDA 的 `Assets`
不带冒号，整个段落层丢失），见实测记录 §2 发现 4。

格式与选型评测的 row_qi 策略逐字一致（`scripts/p1_chunk_eval.py`），
实测明细：`var/samples/chunk-eval-extended.json`；每轮结果记录在
docs/reviews/2026-09-19-p1-chunk-strategy-eval.md。**模板即契约**：
改一个字 = chunks 全量重建 + 重跑 P3 评测基线，golden 测试会拦住无意的改动。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.ingest.header import header_path_levels
from app.ingest.inline_evidence import inline_fixed_zero
from app.ingest.models import TableData
from app.ingest.normalize import parse_number

# 期间层的判据：含 4 位年份。段落标签（Operating Activities / Assets /
# 流动资产）不含年份，期间/年度列头（September 27, 2025 / 2025）必含。
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")

KIND_CN = {
    "balance_sheet": "资产负债表",
    "income_statement": "利润表",
    "cash_flow": "现金流量表",
    "other": "报表附注表",
}


class ChunkType(StrEnum):
    """切片类型（落库 `chunks.chunk_type`）。summary 被实测否决（不实现）。"""

    ROW = "row"
    INTRO = "intro"
    TEXT = "text"


@dataclass(frozen=True)
class TableChunk:
    """一个表格切片。`row_idx` 指向 `table_cells.row_idx`；intro 片为 None。

    `has_header_path=False` 表示表头探测失败（退化模板：无段落/期间装饰），
    检索侧可据此降权（ADR-0017 逐项规则）。
    """

    chunk_type: ChunkType  # "row" | "intro"
    text: str
    row_idx: int | None
    has_header_path: bool


def _fmt(value: Decimal) -> str:
    """Decimal → 可读数字串（去尾零、保留负号；format f 会展开 1E+2 这类计数法）。"""
    # normalize 会按当前上下文舍入。格式化仅去小数尾零，不对源值做运算。
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _split_path(path: list[str]) -> tuple[list[str], list[str]]:
    """把一列的 header_path 层级拆成 (段落层, 期间层)——年份启发式（ADR-0017）。"""
    sections = [p for p in path if not _YEAR_RE.search(p)]
    periods = [p for p in path if _YEAR_RE.search(p)]
    return sections, periods


def _kind_cn(kind: object) -> str:
    """报表分类的中文名。未知分类退回 `报表附注表`，不抛。

    `statement_kind` 是落库字符串（`tables.statement_kind`），不保证还在本字典
    的四个键里——新增报表分类忘了同步这里、或旧版本写入的值，都会落在表外。
    下标访问会让**整个摄取任务** KeyError 崩掉，而它本该只是"上下文描述取不到"
    的小事。早先版本有两处 `KIND_CN[str(...)]`，只修一处另一处照样崩。
    """
    return KIND_CN.get(str(kind), KIND_CN["other"])


def _table_context(table: TableData) -> str:
    if table.title:
        return table.title
    return _kind_cn(table.statement_kind)


def _tail(table: TableData) -> str:
    items = [
        f"{name}：{getattr(table, attr)}"
        for name, attr in (("单位", "unit"), ("币种", "currency"))
        if getattr(table, attr)
    ]
    return f"（{'，'.join(items)}）" if items else ""


def _question_suffix(label: str, period: str | None) -> str:
    """问法后缀（第二轮实测行级 +11pp R@1 / +18pp R@5；与评测逐字一致，
    仅在期间子句前补了一个空格——分词结果不变）。"""
    period_text = f" 在 {period} " if period else " "
    return f" 常见问法：{label} 是多少？{label}{period_text}是多少？"


def chunk_table(table: TableData) -> list[TableChunk]:
    """把一张表切成 ADR-0017 row_qi 配方的切片（行片 + intro 片）。

    不产片的行：表头行（is_header 语义即 `row_idx < header_rows`）、
    无任何数值格的行（纯文字行是段落标签，已经通过 header_path 进其他行）。
    intro 片在至少产出一个行片时才生成——空表的"概况"没有可概括的内容。
    """
    levels = header_path_levels(table)
    context = _table_context(table)
    tail = _tail(table)

    row_chunks: list[TableChunk] = []
    seen_periods: list[str] = []
    seen_sections: list[str] = []
    for row_idx, row in enumerate(table.grid):
        if row_idx < table.header_rows:
            continue
        label = next((x for x in row if x), None)
        if not label:
            continue
        # PDF/HTML 排版表也承载完整说明段落；无数值行不能只因位于表内而丢失。
        # 保持真实表/行寻址，检索文本使用完整文字格而非财务问法模板。
        joined_row = " | ".join(cell for cell in row if cell)
        narrative = (
            str(table.statement_kind) == "other"
            and len(joined_row) >= 40
            and re.search(r"[。.!?！？]", joined_row)
            and any(cell and re.search(r"[A-Za-z\u3400-\u9fff]", cell) for cell in row)
        )
        if narrative:
            text = f"{context}。原文：" + joined_row
            row_chunks.append(
                TableChunk(ChunkType.ROW, text, row_idx, has_header_path=bool(levels))
            )
            continue
        cells: list[tuple[int, Decimal]] = []
        row_sections: list[str] = []
        col_semantics: dict[int, str] = {}
        for col, cell in enumerate(row):
            if cell is None:
                continue
            sections, periods = _split_path(levels.get(col, []))
            for s in sections:
                if s not in row_sections:
                    row_sections.append(s)
            value = parse_number(cell)
            if value is None:
                continue
            cells.append((col, value))
            if periods:
                col_semantics[col] = " / ".join(periods)
                for p in periods:
                    if p not in seen_periods:
                        seen_periods.append(p)
        for s in row_sections:
            if s not in seen_sections:
                seen_sections.append(s)
        if not cells:
            evidence = table.inline_source_evidence
            if evidence and any(
                r == row_idx
                and len(bindings) == 1
                and not bindings[0].get("hidden", False)
                and inline_fixed_zero(bindings[0], row[col])
                for (r, col), bindings in evidence.cells.items()
            ):
                # Keep the literal source anchor; eligibility and zero interpretation
                # remain the facts pipeline's responsibility.
                row_chunks.append(
                    TableChunk(
                        ChunkType.ROW,
                        f"{context}。原文：" + joined_row,
                        row_idx,
                        has_header_path=bool(levels),
                    )
                )
            continue

        has_header_path = bool(levels)
        parts = [
            f"{col_semantics.get(col)} 为 {_fmt(value)}" if col in col_semantics else _fmt(value)
            for col, value in cells
        ]
        prefix = f"{' '.join(row_sections)} 下，" if row_sections else ""
        text = f"{context}。{prefix}{label}：{'；'.join(parts)}{tail}。"
        # 问法后缀对**所有**行片追加（含退化片）——与选型评测的 row_qi 逐字一致
        first_period = next((col_semantics[col] for col, _ in cells if col in col_semantics), None)
        text += _question_suffix(label, first_period)
        row_chunks.append(TableChunk(ChunkType.ROW, text, row_idx, has_header_path=has_header_path))

    if not row_chunks:
        return []
    chunks = list(row_chunks)

    kind_cn = _kind_cn(table.statement_kind)
    kind_text = "" if context == kind_cn else f"（{kind_cn}）"
    intro_parts = [f"{context}{kind_text}。"]
    if seen_periods:
        intro_parts.append(f"涵盖期间：{'、'.join(seen_periods[:6])}。")
    if tail:
        intro_parts.append(f"{tail[1:-1]}。")
    if seen_sections:
        intro_parts.append(f"段落：{'、'.join(seen_sections[:6])}。")
    chunks.append(
        TableChunk(ChunkType.INTRO, "".join(intro_parts), None, has_header_path=bool(levels))
    )
    return chunks


__all__ = ["ChunkType", "TableChunk", "chunk_table"]

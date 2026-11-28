"""写侧与读侧共用的事实权威度定义。"""

from __future__ import annotations

import re

from app.facts.models import FactCandidate
from app.facts.source_semantics import source_row_label
from app.ingest.models import Extractor, StatementKind, TableData
from app.ingest.normalize import parse_number
from app.ingest.statements import STATEMENT_TITLE as _STATEMENT
from app.ingest.statements import is_statement_title_line

AUTHORITY_RANK = {"official": 4, "statement": 3, "note": 2, "mda": 1, "unknown": 0}
FORMAT_RANK = {
    "xbrl": 3,
    "html_table": 2,
    "html_text": 1,
    "pdf_lines": 1,
    "pdf_text": 1,
    "unknown": 0,
}
EXTRACTOR_RANK = {"xbrl": 3, "rule": 2, "llm": 1}
AUTHORITY_REPLACEMENT_REASON = "更高权威来源替换旧事实；旧行保留在版本链"

_MANAGEMENT = re.compile(
    r"(?:selected|segment|management|financial performance|managed basis|"
    r"fully taxable|overhead ratio|分部|摘要|管理层)",
    re.I,
)
_VIE_BREAKDOWN = re.compile(
    r"(?:major vies?|eliminations|other subsidiaries and consolidated entities|"
    r"primary beneficiaries of major vies)",
    re.I,
)


def table_authority(table: TableData) -> str:
    if any(
        source_row_label(table, r).casefold() == "total stock-based compensation expense"
        for r in range(table.n_rows)
    ):
        return "note"
    if table.source_authority != "unknown":
        return table.source_authority
    header_cells = [
        table.title or "",
        *[c for row in table.grid[: table.header_rows] for c in row if c],
    ]
    header = " ".join(header_cells)
    if _MANAGEMENT.search(header):
        return "mda"
    if _VIE_BREAKDOWN.search(header):
        return "note"
    if _STATEMENT.search(header) and (
        table.extractor is not Extractor.HTML_TABLE
        or any(
            (match := _STATEMENT.search(text)) and is_statement_title_line(text, match.group(0))
            for text in header_cells
        )
    ):
        # HTML 附注的“Balance Sheet classification”也含报表名；必须是独立标题。
        # 已核对发行人前缀的标题由解析器设置 source_authority，上方已直接返回。
        return "statement"
    if _has_audited_statement_structure(table):
        return "statement"
    return "unknown"


def _has_audited_statement_structure(table: TableData) -> bool:
    """Use section rows to recover untitled primary statements without trusting kind alone.

    Statement classification can also match segment summaries. Require the explicit
    top-level sections of the relevant statement, so a VIE/entity breakdown cannot
    outrank the audited consolidated balance sheet just because it has Total assets.
    """
    if table.statement_kind is StatementKind.OTHER:
        return False
    label_cells = [
        row[table.label_column]
        for row in table.grid
        if table.label_column < len(row) and row[table.label_column]
    ]
    if table.statement_kind is StatementKind.BALANCE_SHEET:
        # Chevron 的主表在标签前保留空排版列；跳过空格，不跳过真实文字。
        # 仍要求 Assets、Total assets 和 Liabilities 三个完整主表结构标记。
        label_cells = [
            next((cell for cell in row[table.label_column :] if cell and cell.strip()), "")
            for row in table.grid
        ]
    labels = {re.sub(r"\s+", " ", (cell or "").strip().lower()).rstrip(":") for cell in label_cells}
    if table.statement_kind is StatementKind.BALANCE_SHEET:
        has_assets_section = "assets" in labels or "asset" in labels
        has_balance_total = "total assets" in labels and any(
            label.startswith("liabilities") for label in labels
        )
        return has_assets_section and has_balance_total
    if table.statement_kind is StatementKind.INCOME_STATEMENT:
        has_revenue_section = any(
            label in {"revenue", "revenues", "net sales", "sales"} or label.startswith("revenue ")
            for label in labels
        )
        has_profit_total = any(label in {"net income", "net loss"} for label in labels)
        sections = {
            label
            for row in table.grid
            if table.label_column < len(row)
            and (label := (row[table.label_column] or "").strip().lower().rstrip(":"))
            and not any(parse_number(c) is not None for c in row[table.label_column + 1 :])
        }
        detailed_section = bool(
            sections & {"revenue", "revenues", "net sales", "sales", "costs and expenses"}
        )
        return has_revenue_section and has_profit_total and detailed_section
    if table.statement_kind is StatementKind.CASH_FLOW:
        sections = {
            (row[table.label_column] or "").strip().lower().rstrip(":")
            for row in table.grid
            if table.label_column < len(row)
            and not any(parse_number(c) is not None for c in row[table.label_column + 1 :])
        }
        return all(
            sections & labels
            for labels in (
                {"operating activities", "cash flows from operating activities", "operations"},
                {"investing activities", "cash flows from investing activities", "investing"},
                {"financing activities", "cash flows from financing activities", "financing"},
            )
        )
    return False


def candidate_rank(candidate: FactCandidate) -> tuple[int, int, int]:
    return (
        max(
            AUTHORITY_RANK.get(candidate.source_authority, 0),
            4 if candidate.extractor.value == "xbrl" else 0,
        ),
        FORMAT_RANK.get(candidate.source_format, 0),
        EXTRACTOR_RANK[candidate.extractor.value],
    )


def candidate_order_key(candidate: FactCandidate) -> tuple[int, int, int, int, int, int]:
    """写入与验收共用同一排序：权威度降序，再按源表和格坐标稳定排序。

    坐标只负责同权威候选的确定性顺序，不会让较早出现的低权威表抢先落库。
    """
    authority, source_format, extractor = candidate_rank(candidate)
    row, col = candidate.source_cell or (-1, -1)
    return (
        -authority,
        -source_format,
        -extractor,
        candidate.source_table_ordinal,
        row,
        col,
    )

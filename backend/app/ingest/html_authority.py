"""SEC 明确章节标题的权威度状态；正文引用不能切换章节。"""

import re
from collections.abc import Iterable

from app.ingest.models import BlockData, TableData
from app.ingest.statements import consolidated_statement_heading

_MDA = re.compile(
    r"(?:item\s+7\.?\s+)?management['’]s discussion and analysis"
    r"(?: of financial condition and results of operations)?",
    re.I,
)
_OTHER_ITEM = re.compile(r"item\s+\d+[a-z]?\.?(?:\s+\S.{0,200})?", re.I)
_AUDIT = re.compile(r"report of independent registered public accounting firm", re.I)
_FINANCIAL_STATEMENTS = re.compile(
    r"(?:notes to (?:the )?)?(?:consolidated )?financial statements(?: and supplementary data)?",
    re.I,
)
_LAYOUT_DECORATION = re.compile(
    r"(?:financial )?table of contents|"
    r"\(?(?:(?:thousands|millions|billions) of (?:u\.?s\.? )?dollars|"
    r"(?:(?:amounts|dollars|usd|eur|\$|€) )?in (?:thousands|millions|billions))"
    r"(?:, except (?:for )?per[ -]share (?:amounts|data))?\)?",
    re.I,
)


def _registrant_heading_key(text: str) -> str:
    name = " ".join(text.casefold().split()).removesuffix(" and subsidiaries").rstrip(".")
    return re.sub(r"\b(?:corporation|corp\.?(?:/[a-z]{2}/)?)$", "corp", name)


def layout_heading(table: TableData, *, registrant_name: str | None = None) -> str | None:
    """Read a standalone layout heading, allowing a verified issuer on its own row."""
    if table.inline_source_evidence and table.inline_source_evidence.cells:
        return None
    verified_issuer = _registrant_heading_key(registrant_name) if registrant_name else None
    return layout_heading_text(
        cell
        for row in table.grid
        for cell in row
        if cell and (verified_issuer is None or _registrant_heading_key(cell) != verified_issuer)
    )


def layout_heading_text(cells: Iterable[str]) -> str | None:
    text = {" ".join(cell.split()) for cell in cells}
    headings = {line for line in text if line and not _LAYOUT_DECORATION.fullmatch(line)}
    return next(iter(headings)) if len(headings) == 1 else None


def section_authority(text: str) -> str | None:
    normalized = " ".join(text.strip().split()).rstrip(".")
    if _MDA.fullmatch(normalized):
        return "mda"
    if (
        _OTHER_ITEM.fullmatch(normalized)
        or _AUDIT.fullmatch(normalized)
        or _FINANCIAL_STATEMENTS.fullmatch(normalized)
    ):
        return "unknown"
    return None


def financial_statement_starts(
    blocks: list[BlockData],
    *,
    layout_tables: list[TableData] | None = None,
    registrant_name: str | None = None,
) -> set[int]:
    """完整利润/余额/现金流及附注标题序列证明新的财务报表章，单个标题不能。"""
    starts = set()
    first: int | None = None
    seen: set[str] = set()
    layout = {t.ordinal: t for t in layout_tables or []}
    for index, block in enumerate(blocks):
        text = block.text or ""
        # 纯排版的独立附注标题与段落标题具有相同章节作用，目录或多行内容不充当标题。
        if block.block_type.value == "table" and block.source_table_ordinal in layout:
            table = layout[block.source_table_ordinal]
            text = layout_heading(table, registrant_name=registrant_name) or text
        heading = consolidated_statement_heading(text)
        if heading == "income":
            first, seen = index, {heading}
        elif heading in {"balance", "cash_flow"} and first is not None:
            seen.add(heading)
        elif heading == "notes":
            if first is not None and seen == {"income", "balance", "cash_flow"}:
                starts.add(first)
            first, seen = None, set()
        elif len(text) > 300 or section_authority(text) == "mda":
            first, seen = None, set()
        if first is not None and index - first > 80:
            first, seen = None, set()
    return starts

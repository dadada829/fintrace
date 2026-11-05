"""SEC 明确章节标题的权威度状态；正文引用不能切换章节。"""

import re

from app.ingest.models import BlockData
from app.ingest.statements import consolidated_statement_heading

_MDA = re.compile(
    r"(?:item\s+7\.?\s+)?management['’]s discussion and analysis"
    r"(?: of financial condition and results of operations)?",
    re.I,
)
_OTHER_ITEM = re.compile(r"item\s+\d+[a-z]?\.?(?:\s+\S.{0,200})?", re.I)
_AUDIT = re.compile(r"report of independent registered public accounting firm", re.I)
_FINANCIAL_STATEMENTS = re.compile(
    r"(?:notes to )?(?:consolidated )?financial statements(?: and supplementary data)?", re.I
)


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


def financial_statement_starts(blocks: list[BlockData]) -> set[int]:
    """完整利润/余额/现金流及附注标题序列证明新的财务报表章，单个标题不能。"""
    starts = set()
    first: int | None = None
    seen: set[str] = set()
    for index, block in enumerate(blocks):
        text = block.text or ""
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

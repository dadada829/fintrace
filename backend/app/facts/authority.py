"""写侧与读侧共用的事实权威度定义。"""

from __future__ import annotations

import re

from app.facts.models import FactCandidate
from app.ingest.models import TableData

AUTHORITY_RANK = {"official": 4, "statement": 3, "note": 2, "mda": 1, "unknown": 0}
FORMAT_RANK = {"xbrl": 3, "html_table": 2, "pdf_lines": 1, "pdf_text": 1, "unknown": 0}
EXTRACTOR_RANK = {"xbrl": 3, "rule": 2, "llm": 1}

_STATEMENT = re.compile(
    r"(?:consolidated\s+(?:balance\s+sheets?|statements?\s+of\s+"
    r"(?:income|operations|earnings|cash\s+flows?|financial\s+position)))"
    r"|(?:(?:合并|母公司|银行|公司)(?:资产负债表|利润表|损益表|现金流量表))",
    re.I,
)


def table_authority(table: TableData) -> str:
    if table.source_authority != "unknown":
        return table.source_authority
    title = " ".join(
        [table.title or "", *[c for row in table.grid[: table.header_rows] for c in row if c]]
    )
    if re.search(r"selected|segment|分部|摘要|management|管理层", title, re.I):
        return "mda" if re.search(r"selected|management|管理层|摘要", title, re.I) else "note"
    return "statement" if _STATEMENT.search(title) else "unknown"


def candidate_rank(candidate: FactCandidate) -> tuple[int, int, int]:
    return (
        max(
            AUTHORITY_RANK.get(candidate.source_authority, 0),
            4 if candidate.extractor.value == "xbrl" else 0,
        ),
        FORMAT_RANK.get(candidate.source_format, 0),
        EXTRACTOR_RANK[candidate.extractor.value],
    )

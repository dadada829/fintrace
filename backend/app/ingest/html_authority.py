"""SEC 明确章节标题的权威度状态；正文引用不能切换章节。"""

import re

_MDA = re.compile(
    r"(?:item\s+7\.?\s+)?management['’]s discussion and analysis"
    r"(?: of financial condition and results of operations)?",
    re.I,
)
_OTHER_ITEM = re.compile(r"item\s+\d+[a-z]?\.?\s+\S.{0,200}", re.I)
_AUDIT = re.compile(r"report of independent registered public accounting firm", re.I)


def section_authority(text: str) -> str | None:
    normalized = " ".join(text.strip().split())
    if _MDA.fullmatch(normalized):
        return "mda"
    if _OTHER_ITEM.fullmatch(normalized) or _AUDIT.fullmatch(normalized):
        return "unknown"
    return None

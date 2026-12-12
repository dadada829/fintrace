"""Recognize explicitly scoped, numbered conditions in an original PDF window."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from unicodedata import normalize

from app.rag.original_pdf import OriginalPdfRegion

_EXHAUSTIVE_REQUEST = re.compile(
    r"(?:^|[，,])(?:请(?:说明|列出|引用))?(?P<subject>[\u3400-\u9fff]{3,20}?)"
    r"(?:必须|需要|应当|需|须)?同时满足(?:哪些|什么|何种)(?:适用)?条件"
)
_OUTCOME_SUFFIX = re.compile(r"(?:终止确认|资本化|初始确认|分类|计量|认定|确认)$")
_LIST_LEAD = re.compile(
    r"(?:满足|符合|具备)(?:下列|以下|如下)(?:条件|标准|要求)[^。！？；:：]{0,100}[:：]"
    r"|(?:条件|标准|要求)(?:如下|包括)[:：]"
)
_ORDINAL = re.compile(
    r"^(?:[（(](?P<paren>\d{1,2})[）)]|(?P<comma>\d{1,2})、|(?P<circle>[①-⑳])"
    r"|(?P<dotted>\d{1,2})[.．](?!\d)"
    r"|[（(](?P<letter_paren>[A-Za-zＡ-Ｚａ-ｚ])[）)]"
    r"|(?P<letter>[A-Za-zＡ-Ｚａ-ｚ])\s*[.．、)）](?=\s|[\u3400-\u9fff]))"
)
_CLAUSE_END = re.compile(r"[；;。]$")
_CONTEXT_LINES = 6
_CONTEXT_CHARS = 180
_RESEARCH_COST_NAMES = re.compile(
    r"(?:研发|研究与?开发|研究及开发|开发阶段(?:的)?)(?:支出|成本)|开发支出"
)


@dataclass(frozen=True, slots=True)
class ConditionListScope:
    subject: str
    classification: bool

    @classmethod
    def from_question(cls, question: str, category: str | None) -> ConditionListScope | None:
        if category is not None:
            return cls(category, classification=True)
        if request := _EXHAUSTIVE_REQUEST.search("".join(question.split())):
            subject = _OUTCOME_SUFFIX.sub("", request["subject"])
            if len(subject) >= 3:
                return cls(subject, classification=False)
        return None

    def has_introduction(self, quote: str, *, at_end: bool = False) -> bool:
        compact = "".join(quote.split())
        for lead in _LIST_LEAD.finditer(compact):
            if at_end and lead.end() != len(compact):
                continue
            before = compact[max(0, lead.start() - _CONTEXT_CHARS) : lead.start()]
            context = before + lead[0]
            if self.classification:
                outcome = re.escape(self.subject)
                if re.search(
                    rf"(?:认定为|确认为|视为|划分为|构成|属于|列为|分类为|为){outcome}"
                    r"(?=类别|分类|[，,、：:。；]|须|应|需|时|$)",
                    context,
                ):
                    return True
            elif self.mentions_subject(context):
                return True
        return False

    def mentions_subject(self, text: str) -> bool:
        return self.subject in text or (
            not self.classification
            and _RESEARCH_COST_NAMES.fullmatch(self.subject) is not None
            and _RESEARCH_COST_NAMES.search(text) is not None
        )


def _ordinal(line: OriginalPdfRegion) -> tuple[str, int] | None:
    match = _ORDINAL.match(line.quote)
    if match is None or (style := match.lastgroup) is None:
        return None
    marker = match[style]
    if style == "circle":
        return style, ord(marker) - ord("①") + 1
    if style in {"letter", "letter_paren"}:
        return style, ord(normalize("NFKC", marker).upper()) - ord("A") + 1
    return style, int(marker)


def _follows(
    previous: OriginalPdfRegion, current: OriginalPdfRegion, page_bottom: dict[int, float]
) -> bool:
    height = previous.bbox[3] - previous.bbox[1]
    if previous.page_no == current.page_no:
        return (
            -0.25 * height <= current.bbox[1] - previous.bbox[3] <= 1.75 * height
            and abs(current.bbox[0] - previous.bbox[0]) <= 3 * height
        )
    return (
        current.page_no == previous.page_no + 1
        and previous.bbox[3] >= 0.85 * page_bottom[previous.page_no]
        and current.bbox[1] <= 0.18 * page_bottom[current.page_no]
    )


def condition_lists(
    regions: Sequence[OriginalPdfRegion], scope: ConditionListScope
) -> list[list[list[OriginalPdfRegion]]]:
    """Return clauses that follow a named introduction and use consecutive ordinals."""
    bounds = {region.page_no: region.bbox for region in regions if region.kind == "page"}
    page_bottom = {page: box[3] for page, box in bounds.items()}
    lines = sorted(
        (
            region
            for region in regions
            if region.kind == "line"
            and region.page_no in bounds
            and 0.075 * page_bottom[region.page_no] <= region.bbox[1]
            and region.bbox[3] <= 0.96 * page_bottom[region.page_no]
            and not re.fullmatch(r"\d+\s*/\s*\d+", region.quote)
        ),
        key=lambda line: (line.page_no, line.bbox[1], line.bbox[0]),
    )
    lists = []
    for start, first in enumerate(lines):
        marker = _ordinal(first)
        if marker is None or marker[1] != 1 or start == 0:
            continue
        # The introduction must immediately precede the first clause, either
        # on the same page or at the end of the preceding page.
        previous = lines[start - 1]
        if not _follows(previous, first, page_bottom):
            continue
        context = []
        for line in reversed(lines[max(0, start - _CONTEXT_LINES) : start]):
            if line.page_no != previous.page_no:
                break
            context.append(line.quote)
        if not scope.has_introduction("".join(reversed(context)), at_end=True):
            continue

        clauses: list[list[OriginalPdfRegion]] = []
        cursor = start
        while cursor < len(lines) and _ordinal(lines[cursor]) == (marker[0], len(clauses) + 1):
            clause = [lines[cursor]]
            cursor += 1
            while not _CLAUSE_END.search(clause[-1].quote):
                if (
                    cursor == len(lines)
                    or len(clause) == _CONTEXT_LINES
                    or _ordinal(lines[cursor]) is not None
                    or not _follows(clause[-1], lines[cursor], page_bottom)
                ):
                    break
                clause.append(lines[cursor])
                cursor += 1
            if not _CLAUSE_END.search(clause[-1].quote):
                break
            clauses.append(clause)
            if (
                not clause[-1].quote.endswith(("；", ";"))
                or cursor == len(lines)
                or not _follows(clause[-1], lines[cursor], page_bottom)
            ):
                break
        if clauses:
            lists.append(clauses)
    return lists

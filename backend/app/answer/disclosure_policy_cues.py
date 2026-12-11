"""Topic-specific evidence cues for bounded same-report policy recovery."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.answer.planner import DisclosureAspect
from app.rag.original_pdf import OriginalPdfRegion

_APPLICABILITY = DisclosureAspect.APPLICABILITY
_MEASUREMENT = DisclosureAspect.MEASUREMENT_METHOD
SECTION_HEADING_ANCHOR = 4
_LONG_TERM_ASSETS = re.compile(
    r"长期资产|固定资产|在建工程|使用权资产|无形资产|资产组|商誉|长期股权投资|非流动非金融资产"
)
_ASSET_IMPAIRMENT = re.compile(r"减值(?:测试|准备|损失)?|可收回金额")
_IMPAIRMENT_TRIGGER_REQUEST = re.compile(
    r"(?:计提|确认|发生|存在)(?:长期资产|资产)?减值(?:准备|损失)?|可收回金额[^。；]{0,25}账面价值"
)
_IMPAIRMENT_NAME = r"(?:长期资产|长期非金融资产|非流动资产|非流动非金融资产)(?:的)?减值"
_TOP_LEVEL_NUMBER = r"(?:^|(?<=[。；：]))\d{1,2}[、.．](?!\d)"
_SECTION_PREFIX = re.compile(_TOP_LEVEL_NUMBER)
_IMPAIRMENT_HEADING = re.compile(rf"(?:{_TOP_LEVEL_NUMBER}|^){_IMPAIRMENT_NAME}(?!损失|准备)")
_IMPAIRMENT_REFERENCE = re.compile(_IMPAIRMENT_NAME)
_IMPAIRMENT_STANDARD = re.compile(r"企业会计准则第(?:8|八)号[—―–﹣－-]{0,2}资产减值")
_IMPAIRMENT_LINE = re.compile(rf"(?:\d{{1,2}}[、.．])?{_IMPAIRMENT_NAME}[:：]?")
_IMPAIRMENT_TRIGGER = re.compile(
    r"(?:可收回金额|可回收金额)[^。；]{0,26}(?:低于|小于|不足)[^。；]{0,16}账面(?:价值|金额)"
    r"[^。；]{0,82}(?:减记|减值(?:准备|损失))[^。；]{0,52}[。；]"
)
_RECOVERABLE_AMOUNT = re.compile(
    r"公允价值(?:减去|扣除)处置费用(?:后|后的)(?:净额|金额)[^。；]{0,95}"
    r"(?:未来现金流量(?:的)?现值|折现后的未来现金流量)[^。；]{0,35}(?:较高者|孰高)"
    r"|未来现金流量(?:的)?现值[^。；]{0,95}公允价值(?:减去|扣除)处置费用(?:后|后的)"
    r"(?:净额|金额)[^。；]{0,35}(?:较高者|孰高)"
)
_ASSET_LOSS_REVERSAL = re.compile(
    r"(?:资产(?:的)?减值损失|减值损失)[^。；]{0,42}"
    r"(?:一经确认|一旦确认|已(?:经)?确认|确认后)[^。；]{0,65}"
    r"(?:不(?:得|能|予|可|再)?|禁止|可以|允许|应当)(?:予以|再)?转回"
)
_REVERSAL_REQUEST = re.compile(
    r"转回|已(?:经)?确认[^。！？；]{0,15}减值|减值[^。！？；]{0,10}后续计量"
)
_INFLUENCE_HEADING = re.compile(r"重大影响(?:的判断标准|的认定|[：:])|长期股权投资(?:的会计处理)?")
_INFLUENCE_CONDITION = re.compile(
    r"重大影响[^。；]{0,100}参与[^。；]{0,28}(?:决策|制定|决定)[^。；]{0,40}"
    r"(?:不能|无法|并不|不构成)[^。；]{0,18}控制[^。；]{0,28}共同控制[^。；]{0,26}[。；]"
)
_EQUITY_METHOD_ELIMINATION = re.compile(
    r"内部交易[^。；]{0,28}未实现[^。；]{0,75}(?:按|比例)[^。；]{0,45}(?:抵销|抵消)"
)
_NAMED_FACETS = {
    _APPLICABILITY: re.compile(
        r"^(?:请(?:说明|引用|列出))?(?P<name>[\u3400-\u9fff]{3,16})的适用(?:条件|范围)"
        r"(?:是什么|有哪些)?$"
    ),
    _MEASUREMENT: re.compile(
        r"^(?:请(?:说明|引用|列出))?(?P<name>[\u3400-\u9fff]{3,16})的"
        r"(?:初始|后续)?计量(?:方法|方式|口径)(?:是什么|有哪些)?$"
    ),
}
_GENERIC_NAMES = frozenset({"相关资产", "会计政策", "相关业务", "相关处理", "上述事项"})
_CLAUSE_BREAKS = re.compile(r"[。！？?!；;]")
_SUBSTANTIVE_APPLICABILITY = re.compile(
    r"(?:仅当|当且仅当)[^。！？；]{4,}|(?:满足|符合|具备)[^。！？；]*条件"
    r"|适用(?:于|范围为)[^。！？；]{4,}|(?:如果|若|当)[^。！？；]{4,}(?:则|时)"
)


def named_disclosure_facets(question: str) -> dict[DisclosureAspect, str]:
    """Extract subjects only for explicit named applicability and measurement requests."""
    names: dict[DisclosureAspect, str] = {}
    for clause in re.split(r"[，,。！？?!；;]", "".join(question.split())):
        for aspect, pattern in _NAMED_FACETS.items():
            if (match := pattern.fullmatch(clause)) and match["name"] not in _GENERIC_NAMES:
                names.setdefault(aspect, match["name"])
    return names


def scoped_facet_clauses(
    aspect: DisclosureAspect, quote: str, subject: str | None = None
) -> tuple[str, ...]:
    """Return clauses where the topic and a substantive signal can be checked together."""
    clauses = _CLAUSE_BREAKS.split("".join(quote.split()))
    return tuple(
        clause
        for clause in clauses
        if (subject is None or subject in clause)
        and (aspect is not _APPLICABILITY or _SUBSTANTIVE_APPLICABILITY.search(clause))
    )


@dataclass(frozen=True, slots=True)
class DisclosurePolicyCues:
    heading: re.Pattern[str]
    aspects: dict[DisclosureAspect, re.Pattern[str]]
    section_line: re.Pattern[str] | None = None
    reference: re.Pattern[str] | None = None
    standard: re.Pattern[str] | None = None

    def anchor_strength(self, compact_quote: str) -> int:
        if self.heading.search(compact_quote):
            return SECTION_HEADING_ANCHOR
        if self.standard is not None and self.standard.search(compact_quote):
            return 3
        if self.reference is not None:
            return 2 if self.reference.search(compact_quote) else 0
        return int(any(cue.search(compact_quote) for cue in self.aspects.values()))

    def matches(
        self, aspect: DisclosureAspect, compact_quote: str, *, within_section: bool = False
    ) -> bool:
        cue = self.aspects[aspect]
        if self.section_line is None or within_section:
            return cue.search(compact_quote) is not None
        # A clipped statement can repeat verbatim in another asset policy.
        # Keep it linked to a recognizable section in the same first-pool quote.
        for heading in self.heading.finditer(compact_quote):
            tail = compact_quote[heading.end() :]
            end = _SECTION_PREFIX.search(tail)
            if cue.search(tail if end is None else tail[: end.start()]):
                return True
        return False

    def section_lines(self, regions: Sequence[OriginalPdfRegion]) -> frozenset[OriginalPdfRegion]:
        if self.section_line is None:
            return frozenset()
        active = False
        result = set()
        for line in sorted(
            (region for region in regions if region.kind == "line"),
            key=lambda region: (region.page_no, region.bbox[1], region.bbox[0]),
        ):
            compact = "".join(line.quote.split())
            if self.section_line.fullmatch(compact):
                active = True
            elif _SECTION_PREFIX.match(compact):
                active = False
            if active:
                result.add(line)
        return frozenset(result)


def disclosure_policy_cues(question: str) -> DisclosurePolicyCues | None:
    """Bind broad facet cues to the accounting policy expressly asked about."""
    compact = "".join(question.split())
    if _LONG_TERM_ASSETS.search(compact) and _ASSET_IMPAIRMENT.search(compact):
        aspects = {}
        if _IMPAIRMENT_TRIGGER_REQUEST.search(compact):
            aspects[_APPLICABILITY] = _IMPAIRMENT_TRIGGER
        if _REVERSAL_REQUEST.search(compact):
            aspects[_MEASUREMENT] = _ASSET_LOSS_REVERSAL
        elif "可收回金额" in compact or "可回收金额" in compact:
            aspects[_MEASUREMENT] = _RECOVERABLE_AMOUNT
        return (
            DisclosurePolicyCues(
                _IMPAIRMENT_HEADING,
                aspects,
                section_line=_IMPAIRMENT_LINE,
                reference=_IMPAIRMENT_REFERENCE,
                standard=_IMPAIRMENT_STANDARD,
            )
            if aspects
            else None
        )
    if "重大影响" in compact:
        aspects = {_APPLICABILITY: _INFLUENCE_CONDITION}
        if "内部交易" in compact:
            aspects[_MEASUREMENT] = _EQUITY_METHOD_ELIMINATION
        return DisclosurePolicyCues(_INFLUENCE_HEADING, aspects)
    return None

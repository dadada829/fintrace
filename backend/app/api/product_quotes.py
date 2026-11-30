"""上传问答的原文选择：每段独立寻址，模型输入与展示复用同一原文。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.api.schemas.retrieve import EvidenceBundleModel, SourceFragmentModel
from app.rag.disclosure_recall import selector_cues

CoverageStatus = Literal["complete", "incomplete", "unavailable"]
QUOTE_ITEM_LIMIT = 10
AspectGap = Literal[
    "missing_witness",
    "topic_mismatch",
    "scope_mismatch",
    "granularity_mismatch",
    "evidence_conflict",
    "semantic_unknown",
    "candidate_context_limited",
]
_ASPECT_MISSING_REASONS = {
    "missing_witness",
    "topic_mismatch",
    "scope_mismatch",
    "granularity_mismatch",
    "evidence_conflict",
}
_HAN = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"
_HAN_LINE_WRAP = re.compile(rf"(?<={_HAN})[ \t]*\r?\n[ \t]*(?={_HAN})")
_EXPLICIT_OMISSION = re.compile(r" *…{1,2} *| \.{3} ")
_TRAILING_OMISSION = re.compile(r"(?<!…)…{1,2}$| \.{3}$")
_PDF_GLYPH = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff，。：；！？、（）%％]"
_PDF_INLINE_SPACE = r"[^\S\r\n]*"
_PDF_LAYOUT_SPACE = _PDF_INLINE_SPACE + rf"(?:\r?\n{_PDF_INLINE_SPACE})?"
_PDF_SPACE = re.compile(
    rf"(?:(?<={_PDF_GLYPH}){_PDF_LAYOUT_SPACE}(?=\S)|"
    rf"(?<=\S){_PDF_LAYOUT_SPACE}(?={_PDF_GLYPH}))"
)


@dataclass(frozen=True)
class AspectCoverage:
    ref: str
    status: Literal["covered", "missing", "unknown"]
    reason: AspectGap | None
    witnesses: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class QuoteDecision:
    ids: list[str]
    coverage: CoverageStatus
    sent_options: tuple[QuoteOption, ...] = ()
    witnesses: tuple[tuple[str, str], ...] = ()
    aspects: tuple[AspectCoverage, ...] = ()


def _aspect_coverage(
    payload: dict,
    required: tuple[str, ...],
    citations: dict[str, list[tuple[str, str]]],
) -> tuple[AspectCoverage, ...]:
    verdicts = payload["aspects"]
    if not isinstance(verdicts, list):
        raise ValueError("覆盖结果缺少必要方面")
    results = {}
    for verdict in verdicts:
        ref, status, reason = (verdict[key] for key in ("ref", "status", "reason"))
        if not isinstance(ref, str) or ref not in required or ref in results:
            raise ValueError("覆盖结果包含未知或重复方面")
        witnesses = tuple(citations.get(ref, ()))
        if (
            (status == "covered" and (not witnesses or reason is not None))
            or (
                status == "missing"
                and (
                    witnesses
                    or not isinstance(reason, str)
                    or reason not in _ASPECT_MISSING_REASONS
                )
            )
            or (status == "unknown" and (witnesses or reason != "semantic_unknown"))
            or status not in ("covered", "missing", "unknown")
        ):
            raise ValueError("方面结论与原文见证不一致")
        results[ref] = AspectCoverage(ref, status, reason, witnesses)
    if results.keys() != set(required):
        raise ValueError("覆盖结果缺少必要方面")
    return tuple(results[ref] for ref in required)


def _ordered_excerpt_match(span: str, remaining: str) -> bool:
    if span in remaining:
        return True
    # An explicit omission may separate ordered excerpts of the same fragment.
    for excerpt in _EXPLICIT_OMISSION.split(span):
        if not excerpt:
            return False
        _, match, remaining = remaining.partition(excerpt)
        if not match:
            return False
    return True


def _matches_witness(span: str, quote: str) -> bool:
    if _ordered_excerpt_match(" ".join(span.split()), " ".join(quote.split())):
        return True
    # PDF visual wraps can split a Chinese term. Preserve literal spaces,
    # non-Han boundaries and paragraph breaks.
    return _ordered_excerpt_match(
        " ".join(_HAN_LINE_WRAP.sub("", span).split()),
        " ".join(_HAN_LINE_WRAP.sub("", quote).split()),
    )


def _recover_table_witness(span: str, quote: str) -> str | None:
    """Resolve model-added pipes to one contiguous span of original PDF text."""
    cells = [cell.split() for cell in span.split("|")]
    if len(cells) < 2 or any(not cell for cell in cells):
        return None

    horizontal = r"[^\S\r\n]*"
    line_break = horizontal + r"\r?\n" + horizontal
    body = line_break.join(r"\s+".join(map(re.escape, cell)) for cell in cells)
    # Full outer lines prevent an amount or label at either end from being truncated.
    pattern = re.compile(rf"^{horizontal}({body})(?={horizontal}\r?$)", re.MULTILINE)
    match = pattern.search(quote)
    if match is None or pattern.search(quote, match.start() + 1) is not None:
        return None
    return match[1]


def _recover_disclosure_witness(span: str, quote: str) -> str | None:
    """Resolve PDF layout spaces to a unique, contiguous original excerpt."""
    trimmed = _TRAILING_OMISSION.sub("", span.strip()).rstrip()
    if not trimmed or _EXPLICIT_OMISSION.search(trimmed):
        return None
    compact = _PDF_SPACE.sub("", trimmed)
    pattern = re.compile(
        _PDF_LAYOUT_SPACE.join(re.escape(part) for part in _PDF_SPACE.split(compact))
    )
    match = pattern.search(quote)
    if match is None or pattern.search(quote, match.start() + 1) is not None:
        return None
    return match[0]


def parse_quote_decision(
    payload: dict,
    quotes: dict[str, str],
    *,
    sent_options: tuple[QuoteOption, ...] = (),
    allow_table_separators: bool = False,
    required_aspects: tuple[str, ...] = (),
) -> QuoteDecision:
    """Verify each witness against the original text of its selected fragment."""
    ids, complete, missing, support = (
        payload[key] for key in ("ids", "complete", "missing", "support")
    )
    if (
        not isinstance(ids, list)
        or any(not isinstance(key, str) or key not in quotes for key in ids)
        or len(set(ids)) != len(ids)
        or not isinstance(complete, bool)
        or not isinstance(missing, list)
        or any(not isinstance(gap, str) or not gap.strip() for gap in missing)
        or not isinstance(support, list)
    ):
        raise ValueError("原文覆盖结果不符合协议")
    witnesses = []
    aspect_witnesses: dict[str, list[tuple[str, str]]] = {}
    for witness in support:
        key, span = witness["id"], witness["quote"]
        if key not in ids or not isinstance(span, str) or not span.strip():
            raise ValueError("支撑片段无法回查到所选原文")
        if not _matches_witness(span, quotes[key]):
            recovered = (
                _recover_table_witness(span, quotes[key])
                or _recover_disclosure_witness(span, quotes[key])
                if allow_table_separators
                else None
            )
            if recovered is None:
                raise ValueError("支撑片段无法回查到所选原文")
            span = recovered
        witnesses.append((key, span))
        if required_aspects:
            ref = witness["aspect"]
            if not isinstance(ref, str) or ref not in required_aspects:
                raise ValueError("见证包含未知方面")
            aspect_witnesses.setdefault(ref, []).append((key, span))
    aspects = (
        _aspect_coverage(payload, required_aspects, aspect_witnesses) if required_aspects else ()
    )
    if aspects and complete != all(aspect.status == "covered" for aspect in aspects):
        raise ValueError("整体覆盖与必要方面结论不一致")
    if complete:
        if missing or not ids or {key for key, _ in witnesses} != set(ids):
            raise ValueError("完整覆盖缺少逐条原文支撑或仍有缺口")
        return QuoteDecision(
            ids,
            "complete",
            tuple(
                QuoteOption(o.option_id, o.evidence_id, o.fragment.model_copy(deep=True))
                for o in sent_options
            ),
            tuple(dict.fromkeys(witnesses)) if required_aspects else tuple(witnesses),
            aspects,
        )
    if not missing:
        raise ValueError("证据不足时需要明确缺失内容")
    # An explicit gap remains valid when the provider over-selects context.
    # Validate every ID and witness first; only limit the displayed references.
    status: CoverageStatus = (
        "unavailable"
        if aspects and not any(a.status == "missing" for a in aspects)
        else "incomplete"
    )
    return QuoteDecision(ids[:3], status, sent_options, tuple(witnesses), aspects)


def apply_text_coverage(bundle: EvidenceBundleModel, status: CoverageStatus) -> None:
    """Coverage can veto calibrated relevance. It never promotes an insufficient answer."""
    bundle.text_coverage = status
    if status == "complete":
        return
    reason = f"text_support_{status}"
    gap = (
        "所选原文未完整覆盖问题要求的内容或细节"
        if status == "incomplete"
        else "所选原文的覆盖情况未能核验"
    )
    bundle.sufficiency = "insufficient"
    bundle.reason_codes.append(reason)
    bundle.gaps.append(gap)
    for requirement in bundle.requirements:
        if requirement.kind == "text_support":
            requirement.satisfied = False
            requirement.gap = requirement.gap or gap


@dataclass(frozen=True)
class QuoteOption:
    option_id: str
    evidence_id: str
    fragment: SourceFragmentModel


def quote_options(bundle: EvidenceBundleModel) -> list[QuoteOption]:
    return [
        QuoteOption(f"quote-{item_index}-{fragment_index}", item.evidence_id, fragment)
        for item_index, item in enumerate(bundle.items[:QUOTE_ITEM_LIMIT])
        for fragment_index, fragment in enumerate(item.source_fragments)
        if fragment.quote.strip() and fragment.locators
    ]


def coverage_quote_options(
    bundle: EvidenceBundleModel, *, disclosure_only: bool = False
) -> list[QuoteOption]:
    """Keep matched sources first; attribution can also inspect their original PDF pages.

    Evidence construction puts the matched fragment first, then page/cell
    context. Full source identity preserves equal text at distinct locations.
    """
    matches = []
    narrative_context = []
    table_page_context = []
    for item_index, item in enumerate(bundle.items[:QUOTE_ITEM_LIMIT]):
        if not item.source_fragments:
            continue
        primary, *additional = item.source_fragments
        if not primary.quote.strip() or not primary.locators:
            continue
        matches.append(QuoteOption(f"quote-{item_index}-0", item.evidence_id, primary))
        if not disclosure_only or item.source_type not in {"narrative", "table"}:
            continue
        pages = {loc.page_no for loc in primary.locators if loc.page_no is not None}
        for index, fragment in enumerate(additional, start=1):
            if (
                fragment.doc_id == primary.doc_id
                and fragment.document_hash == primary.document_hash
                and fragment.source_version == primary.source_version
                and fragment.quote.strip()
                and fragment.locators
                and all(loc.page_no in pages and loc.bbox for loc in fragment.locators)
            ):
                option = QuoteOption(f"quote-{item_index}-{index}", item.evidence_id, fragment)
                if item.source_type == "narrative":
                    narrative_context.append(option)
                elif all(loc.table_ordinal is None for loc in fragment.locators):
                    table_page_context.append(option)
    options = []
    seen = set()
    for option in (*matches, *narrative_context, *table_page_context):
        fragment = option.fragment
        identity = fragment.model_dump_json()
        if identity not in seen:
            seen.add(identity)
            options.append(option)
    return options


def focus_disclosure_options(options: list[QuoteOption], metric_code: str) -> list[QuoteOption]:
    """Prefer intact causal context and remove contained text on the same source page."""
    groups: dict[tuple, list[tuple[int, str]]] = {}
    for index, option in enumerate(options):
        fragment = option.fragment
        pages = {loc.page_no for loc in fragment.locators}
        if (
            len(pages) != 1
            or None in pages
            or any(loc.table_ordinal is not None for loc in fragment.locators)
        ):
            continue
        key = (
            fragment.doc_id,
            fragment.document_hash,
            fragment.source_version,
            fragment.parser_version,
            fragment.locator_version,
            next(iter(pages)),
        )
        normalized = " ".join(_HAN_LINE_WRAP.sub("", fragment.quote).split())
        groups.setdefault(key, []).append((index, normalized))

    redundant = set()
    for group in groups.values():
        longer_first = sorted(group, key=lambda value: (-len(value[1]), value[0]))
        originals: list[str] = []
        for index, text in longer_first:
            if any(text in original for original in originals):
                redundant.add(index)
            else:
                originals.append(text)

    causal, related, fallback = [], [], []
    for index, option in enumerate(options):
        if index in redundant:
            continue
        matches, complete_clause = selector_cues(option.fragment.quote, metric_code)
        if complete_clause:
            causal.append(option)
        elif matches:
            related.append(option)
        else:
            fallback.append(option)
    return causal + related if causal or related else fallback


def local_quote_selection(bundle: EvidenceBundleModel) -> list[str]:
    """供应商关闭时按问题词项选择原文；仅排序，不改变充分性资格。"""
    terms = set(re.findall(r"[a-z0-9]{2,}|[\u4e00-\u9fff]", bundle.query.casefold()))
    options = quote_options(bundle)
    ranked = sorted(
        options,
        key=lambda option: -sum(term in option.fragment.quote.casefold() for term in terms),
    )
    return [option.option_id for option in ranked[:3]]

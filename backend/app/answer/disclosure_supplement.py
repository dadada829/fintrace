"""One bounded native PDF read for identifiable same-report disclosure gaps."""

from __future__ import annotations

import asyncio
import re
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from itertools import pairwise
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.planner import (
    DisclosureAspect,
    DisclosureRequirement,
    disclosure_classification_target,
    has_disclosure_aspect_cue,
)
from app.api.product_budget import RequestModelBudget
from app.api.product_quotes import QUOTE_ITEM_LIMIT, coverage_quote_options
from app.api.schemas.retrieve import EvidenceBundleModel, EvidenceItemModel, SourceLocatorModel
from app.embed.jobs import Factory
from app.rag.hydration import OriginalSourceLoader, normalize_quote, quote_hash
from app.rag.original_pdf import OriginalPdfRegion, read_pdf_regions
from app.rag.original_source import OriginalSourceDigestError

_MAX_SUPPLEMENTAL_ITEMS = 2
_MAX_BLOCK_BYTES = 4000
_SUPPORTED_GAPS = frozenset(
    {
        DisclosureAspect.RECOGNITION_TIMING,
        DisclosureAspect.MEASUREMENT_METHOD,
        DisclosureAspect.APPLICABILITY,
        DisclosureAspect.ITEMIZED_DETAIL,
    }
)


def _classification_condition(question: str) -> tuple[str, re.Pattern[str]] | None:
    """Identify a direct condition for a category explicitly named in the question."""
    category = disclosure_classification_target(question)
    if category is None:
        return None
    target = re.escape(category)
    outcome = (
        r"(?:认定为|确认为|视为|划分为|构成|属于|列为|包含|为)"
        rf"{target}(?=[。！？；，、）:：]|或者|$)"
    )
    condition = re.compile(
        rf"(?:如果|若|如|当)[^。！？；]{{2,180}}?(?:则|时[，,]|的[，,])[^。！？；]{{0,16}}?{outcome}"
        rf"|[^。！？；]{{2,180}}?的[，,]{outcome}"
        rf"|(?<![不未])(?:确认|列示){target}[，,]以[^。！？；]{{2,120}}?为限"
    )
    return category, condition


def _initial_measurement(question: str, category: str) -> re.Pattern[str] | None:
    """Match initial measurement of the same named category when explicitly requested."""
    target = re.escape(category)
    direct = re.search(
        rf"(?:如何|怎么)初始计量({target}[\u3400-\u9fff]{{0,8}})(?=[，,。！？?!；;]|$)",
        question,
    )
    if direct:
        target = re.escape(direct[1])
    elif not re.search(rf"{target}(?:的)?初始计量(?:方法|方式|口径)", question):
        return None
    return re.compile(rf"{target}(?:按|应按|以)[^。！？；]{{2,120}}?初始计量")


def _adjacent_lines(first: OriginalPdfRegion, second: OriginalPdfRegion) -> bool:
    height = first.bbox[3] - first.bbox[1]
    return (
        first.page_no == second.page_no
        and first.text_block != second.text_block
        and 0 <= second.bbox[1] - first.bbox[3] <= 1.5 * height
        and abs(second.bbox[0] - first.bbox[0]) <= 2 * height
    )


@dataclass(frozen=True, slots=True)
class DisclosureSupplement:
    reason: str
    aspect_refs: tuple[str, ...] = ()
    anchor_page: int | None = None
    items: tuple[EvidenceItemModel, ...] = ()


async def retrieve_disclosure_supplement(
    bundle: EvidenceBundleModel,
    requirement: DisclosureRequirement,
    *,
    question: str,
    factory: Factory,
    authorize_read: Callable[[AsyncSession], Awaitable[None]] | None,
    original_source: OriginalSourceLoader | None,
    budget: RequestModelBudget | None,
    deadline: float,
) -> DisclosureSupplement:
    options = coverage_quote_options(bundle, disclosure_only=True)
    classification = _classification_condition(question)
    focused_cues = {}
    if classification:
        category, condition = classification
        focused_cues[DisclosureAspect.APPLICABILITY] = condition
        if measurement := _initial_measurement(question, category):
            focused_cues[DisclosureAspect.MEASUREMENT_METHOD] = measurement

    def supports_candidate(aspect: DisclosureAspect, quote: str) -> bool:
        if cue := focused_cues.get(aspect):
            return cue.search("".join(quote.split())) is not None
        return has_disclosure_aspect_cue(aspect, quote)

    gaps = {
        ref: aspect
        for ref, aspect in zip(requirement.aspect_refs, requirement.aspects, strict=True)
        if aspect in _SUPPORTED_GAPS
        and not any(supports_candidate(aspect, option.fragment.quote) for option in options)
    }
    if not gaps:
        return DisclosureSupplement("no_actionable_gap")
    refs = tuple(gaps)
    capacity = min(_MAX_SUPPLEMENTAL_ITEMS, QUOTE_ITEM_LIMIT - len(bundle.items))
    if capacity <= 0 or budget is None or authorize_read is None or original_source is None:
        return DisclosureSupplement("supplement_unavailable", refs)
    focused_gaps = focused_cues.keys() & set(gaps.values())
    anchor_options = options
    if classification and focused_gaps:
        category = classification[0]
        narrative_ids = {
            item.evidence_id for item in bundle.items if item.source_type == "narrative"
        }
        anchor_options = [
            option
            for option in options
            if option.evidence_id in narrative_ids
            and category in "".join(option.fragment.quote.split())
        ]
    anchor = next(
        (
            (option.fragment, loc.page_no)
            for option in anchor_options
            for loc in option.fragment.locators
            if loc.page_no is not None and loc.bbox
        ),
        None,
    )
    if anchor is None:
        return DisclosureSupplement("no_native_anchor", refs)
    fragment, page = anchor
    if denial := budget.reserve_disclosure_supplement():
        return DisclosureSupplement(denial, refs, page)

    doc_id = UUID(requirement.doc_id)
    try:
        async with asyncio.timeout_at(min(deadline, budget.deadline)):
            async with factory() as session:
                await authorize_read(session)
            raw = await original_source(doc_id, requirement.source_sha256)
            try:
                if raw is None or not raw.startswith(b"%PDF-"):
                    return DisclosureSupplement("source_unavailable", refs, page)
                regions = read_pdf_regions(
                    raw,
                    source_sha256=requirement.source_sha256,
                    pages=frozenset({page}),
                    include_neighbors=True,
                )
                if not any(region.page_no == page and region.kind == "page" for region in regions):
                    return DisclosureSupplement("source_unavailable", refs, page)
            except OriginalSourceDigestError:
                return DisclosureSupplement("source_identity_conflict", refs, page)
            except (ValueError, RuntimeError):
                return DisclosureSupplement("source_unavailable", refs, page)
            async with factory() as session:
                await authorize_read(session)
    except TimeoutError:
        return DisclosureSupplement("request_deadline", refs, page)

    blocks: dict[tuple[int, int], list[OriginalPdfRegion]] = defaultdict(list)
    lines = []
    for region in regions:
        if region.kind == "line" and region.text_block is not None:
            lines.append(region)
            blocks[region.page_no, region.text_block].append(region)

    seen = ["".join(option.fragment.quote_normalized.split()) for option in options]
    candidates = []
    groups = list(blocks.items())
    if focused_gaps:
        # A single sentence may be split across separate PDF text blocks.
        for first, second in pairwise(lines):
            if first.text_block is None or not _adjacent_lines(first, second):
                continue
            quote = first.quote + " " + second.quote
            if any(supports_candidate(aspect, quote) for aspect in focused_gaps):
                groups.append(((first.page_no, first.text_block), [first, second]))
    for (number, block_index), group in groups:
        quote = "\n".join(line.quote for line in group)
        if len(quote.encode()) > _MAX_BLOCK_BYTES:
            continue
        count = sum(supports_candidate(aspect, quote) for aspect in gaps.values())
        normalized = normalize_quote(quote)
        compact = "".join(normalized.split())
        if count and not any(compact in prior for prior in seen):
            candidates.append(
                (-count, abs(number - page), number, block_index, quote, normalized, group)
            )

    items = []
    for _, _, number, block_index, quote, normalized, group in sorted(
        candidates, key=lambda candidate: candidate[:6]
    ):
        compact = "".join(normalized.split())
        if any(compact in prior for prior in seen):
            continue
        seen.append(compact)
        bbox = [
            min(line.bbox[0] for line in group),
            min(line.bbox[1] for line in group),
            max(line.bbox[2] for line in group),
            max(line.bbox[3] for line in group),
        ]
        digest = quote_hash(normalized)
        original = fragment.model_copy(
            update={
                "quote": quote,
                "quote_normalized": normalized,
                "quote_hash": digest,
                "locators": [SourceLocatorModel(page_no=number, bbox=bbox)],
            }
        )
        evidence_id = uuid5(
            NAMESPACE_URL, f"{doc_id}:{requirement.source_sha256}:{number}:{block_index}:{digest}"
        )
        items.append(
            EvidenceItemModel(
                evidence_id=str(evidence_id),
                source_type="narrative",
                source_fragments=[original],
            )
        )
        if len(items) == capacity:
            break
    return DisclosureSupplement(
        "candidates_found" if items else "no_new_candidate", refs, page, tuple(items)
    )

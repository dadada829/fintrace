"""One bounded native PDF read for identifiable same-report disclosure gaps."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.planner import DisclosureAspect, DisclosureRequirement, has_disclosure_aspect_cue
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
    factory: Factory,
    authorize_read: Callable[[AsyncSession], Awaitable[None]] | None,
    original_source: OriginalSourceLoader | None,
    budget: RequestModelBudget | None,
    deadline: float,
) -> DisclosureSupplement:
    options = coverage_quote_options(bundle, disclosure_only=True)
    gaps = {
        ref: aspect
        for ref, aspect in zip(requirement.aspect_refs, requirement.aspects, strict=True)
        if aspect in _SUPPORTED_GAPS
        and not any(has_disclosure_aspect_cue(aspect, option.fragment.quote) for option in options)
    }
    if not gaps:
        return DisclosureSupplement("no_actionable_gap")
    refs = tuple(gaps)
    capacity = min(_MAX_SUPPLEMENTAL_ITEMS, QUOTE_ITEM_LIMIT - len(bundle.items))
    if capacity <= 0 or budget is None or authorize_read is None or original_source is None:
        return DisclosureSupplement("supplement_unavailable", refs)
    anchor = next(
        (
            (option.fragment, loc.page_no)
            for option in options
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
    for region in regions:
        if region.kind == "line" and region.text_block is not None:
            blocks[region.page_no, region.text_block].append(region)

    seen = ["".join(option.fragment.quote_normalized.split()) for option in options]
    candidates = []
    for (number, block_index), lines in blocks.items():
        quote = "\n".join(line.quote for line in lines)
        if len(quote.encode()) > _MAX_BLOCK_BYTES:
            continue
        count = sum(has_disclosure_aspect_cue(aspect, quote) for aspect in gaps.values())
        normalized = normalize_quote(quote)
        compact = "".join(normalized.split())
        if count and not any(compact in prior for prior in seen):
            candidates.append(
                (-count, abs(number - page), number, block_index, quote, normalized, lines)
            )

    items = []
    for _, _, number, block_index, quote, normalized, lines in sorted(candidates):
        compact = "".join(normalized.split())
        if any(compact in prior for prior in seen):
            continue
        seen.append(compact)
        bbox = [
            min(line.bbox[0] for line in lines),
            min(line.bbox[1] for line in lines),
            max(line.bbox[2] for line in lines),
            max(line.bbox[3] for line in lines),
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

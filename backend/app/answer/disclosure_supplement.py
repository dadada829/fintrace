"""One bounded native PDF read for identifiable same-report disclosure gaps."""

from __future__ import annotations

import asyncio
import re
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from itertools import groupby, pairwise
from uuid import NAMESPACE_URL, UUID, uuid5

from anyio import BrokenWorkerProcess, CapacityLimiter, to_process
from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.disclosure_conditions import ConditionListScope, condition_lists
from app.answer.disclosure_policy_cues import (
    SECTION_HEADING_ANCHOR,
    disclosure_policy_cues,
    named_disclosure_facets,
    scoped_facet_clauses,
)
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
from app.rag.original_pdf import OriginalPdfRegion, read_pdf_neighbors
from app.rag.original_source import OriginalSourceDigestError, require_source_digest

_MAX_SUPPLEMENTAL_ITEMS = 2
_MAX_BLOCK_BYTES = 4000
_PDF_READ_LIMITER = CapacityLimiter(1)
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
    line_height = max(height, second.bbox[3] - second.bbox[1])
    return (
        first.page_no == second.page_no
        and first.text_block != second.text_block
        and 0 <= second.bbox[1] - first.bbox[3] <= 1.5 * height
        and abs(second.bbox[0] - first.bbox[0]) <= 2.5 * line_height
    )


@dataclass(frozen=True, slots=True)
class DisclosureSupplement:
    reason: str
    aspect_refs: tuple[str, ...] = ()
    anchor_page: int | None = None
    items: tuple[EvidenceItemModel, ...] = ()


@dataclass(frozen=True, slots=True)
class _SupplementCandidate:
    page: int
    block_index: int
    quote: str
    normalized: str
    compact: str
    lines: list[OriginalPdfRegion]
    aspects: frozenset[DisclosureAspect]
    condition_list: bool = False

    def priority(
        self, anchor: int, remaining: set[DisclosureAspect]
    ) -> tuple[int, int, int, int, int, int, str]:
        return (
            -len(self.aspects & remaining),
            -len(self.aspects),
            -self.condition_list,
            abs(self.page - anchor),
            self.page,
            self.block_index,
            self.quote,
        )


async def _read_neighbor_window(
    raw: bytes, source_sha256: str, page: int
) -> tuple[OriginalPdfRegion, ...] | None:
    try:
        return await to_process.run_sync(
            read_pdf_neighbors, raw, source_sha256, page, cancellable=True
        )
    except BrokenWorkerProcess:
        # The worker can exit before checking the bytes.
        await asyncio.to_thread(require_source_digest, raw, source_sha256)
        return None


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
    policy = disclosure_policy_cues(question)
    focused_cues = dict(policy.aspects) if policy else {}
    named_facets = named_disclosure_facets(question)
    if classification:
        category, condition = classification
        focused_cues[DisclosureAspect.APPLICABILITY] = condition
        if measurement := _initial_measurement(question, category):
            focused_cues[DisclosureAspect.MEASUREMENT_METHOD] = measurement

    scope = ConditionListScope.from_question(
        question, classification[0] if classification else None
    )
    narrative_ids = {item.evidence_id for item in bundle.items if item.source_type == "narrative"}
    policy_options = [
        option
        for option in options
        if option.evidence_id in narrative_ids
        and scope is not None
        and scope.has_introduction(option.fragment.quote)
        and len({loc.page_no for loc in option.fragment.locators}) == 1
        and any(loc.page_no is not None and loc.bbox for loc in option.fragment.locators)
    ]
    if scope is not None and not scope.classification and not policy_options:
        scope = None

    def supports_candidate(
        aspect: DisclosureAspect, quote: str, *, within_section: bool = False
    ) -> bool:
        if cue := focused_cues.get(aspect):
            compact = "".join(quote.split())
            if policy is not None and policy.aspects.get(aspect) is cue:
                return policy.matches(aspect, compact, within_section=within_section)
            return cue.search(compact) is not None
        subject = named_facets.get(aspect)
        if subject or aspect is DisclosureAspect.APPLICABILITY:
            return any(
                has_disclosure_aspect_cue(aspect, clause)
                for clause in scoped_facet_clauses(aspect, quote, subject)
            )
        return has_disclosure_aspect_cue(aspect, quote)

    gaps = {
        ref: aspect
        for ref, aspect in zip(requirement.aspect_refs, requirement.aspects, strict=True)
        if aspect in _SUPPORTED_GAPS
        and (
            (aspect is DisclosureAspect.APPLICABILITY and policy_options)
            or not any(supports_candidate(aspect, option.fragment.quote) for option in options)
        )
    }
    if not gaps:
        return DisclosureSupplement("no_actionable_gap")
    refs = tuple(gaps)
    capacity = min(_MAX_SUPPLEMENTAL_ITEMS, QUOTE_ITEM_LIMIT - len(bundle.items))
    if capacity <= 0 or budget is None or authorize_read is None or original_source is None:
        return DisclosureSupplement("supplement_unavailable", refs)
    focused_gaps = (focused_cues.keys() | named_facets.keys()) & set(gaps.values())
    anchor_options = options
    if not classification and policy_options and DisclosureAspect.APPLICABILITY in gaps.values():
        anchor_options = policy_options
    elif classification and focused_gaps:
        category = classification[0]
        anchor_options = [
            option
            for option in options
            if option.evidence_id in narrative_ids
            and category in "".join(option.fragment.quote.split())
        ]
    use_policy_anchor = (
        not classification
        and not policy_options
        and policy is not None
        and bool(policy.aspects.keys() & focused_gaps)
    )
    if use_policy_anchor and policy is not None:
        # Prefer a grounded policy passage over a high-ranked value or a
        # narrative from another accounting policy that uses the same words.
        ranked = []
        for option in options:
            if option.evidence_id not in narrative_ids:
                continue
            quote = "".join(option.fragment.quote.split())
            if strength := policy.anchor_strength(quote):
                pages = {
                    loc.page_no
                    for loc in option.fragment.locators
                    if loc.page_no is not None and loc.bbox
                }
                if pages:
                    # A reference can precede the actual section across a page break.
                    # A direct heading remains stronger and keeps the existing rank.
                    reference_page = max(pages) if strength < SECTION_HEADING_ANCHOR else 0
                    ranked.append((strength, reference_page, len(pages) == 1, option))
        ranked.sort(key=lambda row: row[:3], reverse=True)
        anchor_options = [option for _, _, _, option in ranked]
    elif not classification and not policy_options and named_facets.keys() & focused_gaps:
        subjects = {named_facets[aspect] for aspect in named_facets.keys() & focused_gaps}
        topical = [
            option
            for option in options
            if option.evidence_id in narrative_ids
            and any(subject in "".join(option.fragment.quote.split()) for subject in subjects)
        ]
        if topical:
            anchor_options = topical
    anchor = next(
        (
            (option.fragment, loc.page_no)
            for option in anchor_options
            for loc in (
                sorted(option.fragment.locators, key=lambda value: value.page_no or 0, reverse=True)
                if use_policy_anchor
                else option.fragment.locators
            )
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
    expires_at = min(deadline, budget.deadline)
    try:
        async with asyncio.timeout_at(expires_at), _PDF_READ_LIMITER:
            async with factory() as session:
                await authorize_read(session)
            raw = await original_source(doc_id, requirement.source_sha256)
            try:
                if raw is None or not raw.startswith(b"%PDF-"):
                    return DisclosureSupplement("source_unavailable", refs, page)
                regions = await _read_neighbor_window(raw, requirement.source_sha256, page)
                if regions is not None and not any(
                    region.page_no == page and region.kind == "page" for region in regions
                ):
                    return DisclosureSupplement("source_unavailable", refs, page)
            except OriginalSourceDigestError:
                return DisclosureSupplement("source_identity_conflict", refs, page)
            except (OSError, ValueError, RuntimeError):
                return DisclosureSupplement("source_unavailable", refs, page)
            async with factory() as session:
                await authorize_read(session)
            if regions is None:
                return DisclosureSupplement("reader_unavailable", refs, page)
    except TimeoutError:
        return DisclosureSupplement("request_deadline", refs, page)

    blocks: dict[tuple[int, int], list[OriginalPdfRegion]] = defaultdict(list)
    lines = []
    for region in regions:
        if region.kind == "line" and region.text_block is not None:
            lines.append(region)
            blocks[region.page_no, region.text_block].append(region)

    seen = ["".join(option.fragment.quote_normalized.split()) for option in options]
    candidates: list[_SupplementCandidate] = []
    remaining = set(gaps.values())
    scoped_lines = policy.section_lines(lines) if policy else frozenset()
    groups = [(key, group, False) for key, group in blocks.items()]
    if focused_gaps:
        # A single sentence may be split across separate PDF text blocks.
        for first, second in pairwise(lines):
            if first.text_block is None or not _adjacent_lines(first, second):
                continue
            quote = first.quote + " " + second.quote
            within_section = first in scoped_lines and second in scoped_lines
            if any(
                supports_candidate(aspect, quote, within_section=within_section)
                for aspect in focused_gaps
            ):
                groups.append(((first.page_no, first.text_block), [first, second], False))
    if scope is not None and DisclosureAspect.APPLICABILITY in remaining:
        for clauses in condition_lists(regions, scope):
            # Combine intact clauses on each page, and keep a clause that wraps
            # across the page break together with its two distinct locators.
            for (first_page, _), adjacent in groupby(
                clauses, key=lambda clause: (clause[0].page_no, clause[-1].page_no)
            ):
                page_clauses = list(adjacent)
                clause_quotes = (
                    "".join(normalize_quote("\n".join(line.quote for line in clause)).split())
                    for clause in page_clauses
                )
                if all(any(quote in prior for prior in seen) for quote in clause_quotes):
                    continue
                group = [line for clause in page_clauses for line in clause]
                block_index = group[0].text_block
                if block_index is not None:
                    groups.append(((first_page, block_index), group, True))

    for (number, block_index), group, condition_list in groups:
        quote = "\n".join(line.quote for line in group)
        if len(quote.encode()) > _MAX_BLOCK_BYTES:
            continue
        if (
            scope is not None
            and not scope.classification
            and not condition_list
            and not scope.mentions_subject("".join(quote.split()))
        ):
            continue
        within_section = all(line in scoped_lines for line in group)
        matches = frozenset(
            aspect
            for aspect in remaining
            if supports_candidate(aspect, quote, within_section=within_section)
        )
        if condition_list:
            matches |= {DisclosureAspect.APPLICABILITY}
        normalized = normalize_quote(quote)
        compact = "".join(normalized.split())
        if matches and not any(compact in prior for prior in seen):
            candidates.append(
                _SupplementCandidate(
                    number, block_index, quote, normalized, compact, group, matches, condition_list
                )
            )

    items: list[EvidenceItemModel] = []
    while len(items) < capacity:
        candidate = min(
            (item for item in candidates if not any(item.compact in prior for prior in seen)),
            key=lambda item: item.priority(page, remaining),
            default=None,
        )
        if candidate is None:
            break
        seen.append(candidate.compact)
        # Use cues to spend the two slots on different missing aspects when possible.
        remaining.difference_update(candidate.aspects)
        number = candidate.page
        locators = []
        for page_no, page_lines in groupby(candidate.lines, key=lambda line: line.page_no):
            group = list(page_lines)
            bbox = [
                min(line.bbox[0] for line in group),
                min(line.bbox[1] for line in group),
                max(line.bbox[2] for line in group),
                max(line.bbox[3] for line in group),
            ]
            locators.append(SourceLocatorModel(page_no=page_no, bbox=bbox))
        digest = quote_hash(candidate.normalized)
        original = fragment.model_copy(
            update={
                "quote": candidate.quote,
                "quote_normalized": candidate.normalized,
                "quote_hash": digest,
                "locators": locators,
            }
        )
        evidence_id = uuid5(
            NAMESPACE_URL,
            f"{doc_id}:{requirement.source_sha256}:{number}:{candidate.block_index}:{digest}",
        )
        items.append(
            EvidenceItemModel(
                evidence_id=str(evidence_id),
                source_type="narrative",
                source_fragments=[original],
            )
        )
    if asyncio.get_running_loop().time() >= expires_at:
        return DisclosureSupplement("request_deadline", refs, page)
    return DisclosureSupplement(
        "candidates_found" if items else "no_new_candidate", refs, page, tuple(items)
    )

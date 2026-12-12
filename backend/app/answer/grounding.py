"""只冻结实际参与覆盖核验的选段；不新增检索或扩展来源集合。"""

import json
import re
from asyncio import to_thread
from collections import defaultdict
from typing import Any
from uuid import UUID

from app.answer.contracts import GroundingContext, GroundingQuote
from app.api.product_quotes import QuoteDecision, _matches_witness, coverage_quote_options
from app.api.schemas.retrieve import EvidenceBundleModel
from app.ingest.normalize import parse_number
from app.rag.hydration import OriginalSourceLoader, normalize_quote, quote_hash
from app.rag.original_pdf import read_ocr_pdf_boxes, read_pdf_boxes


class GroundingUnavailableError(ValueError):
    """生成所需的请求内见证或来源身份不完整。"""


_CJK_LAYOUT_GLYPH = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff，。：；！？、（）．√□]"
_CJK_LAYOUT_SPACE = re.compile(
    rf'(?<={_CJK_LAYOUT_GLYPH}) +| +(?={_CJK_LAYOUT_GLYPH})|(?<={_CJK_LAYOUT_GLYPH}") +(?=\))'
)
_CJK_OUTLINE_SPACE = re.compile(
    rf"([零〇一二三四五六七八九十]+、[0-9]+) +(?=\.{_CJK_LAYOUT_GLYPH})"
)
_NATIVE_LIST_BULLET = re.compile(r"(?m)^[ \t]*\uf06c(?=[ \t]|\r?$)")


def _same_pdf_text(expected: str, actual: str) -> bool:
    if _matches_witness(expected, actual) and _matches_witness(actual, expected):
        return True
    # Ingest and native re-read can place Chinese line-wrap spaces differently.
    # Preserve punctuation, digits and the boundaries of Latin words and numbers.
    return _CJK_OUTLINE_SPACE.sub(r"\1", _CJK_LAYOUT_SPACE.sub("", expected)) == (
        _CJK_OUTLINE_SPACE.sub(r"\1", _CJK_LAYOUT_SPACE.sub("", actual))
    )


def check_pdf_citations(
    raw: bytes, source_sha256: str, citations: list[dict[str, Any]], *, allow_ocr: bool = False
) -> bool:
    """Read the exact physical locations, retaining the complete surrounding wording."""
    locations = []
    for citation in citations:
        if not citation["locators"]:
            return False
        for locator in citation["locators"]:
            page, bbox = locator.get("page_no"), locator.get("bbox")
            if type(page) is not int or not bbox or len(bbox) != 4:
                return False
            locations.append((page, (bbox[0], bbox[1], bbox[2], bbox[3])))
    try:
        pieces = iter(read_pdf_boxes(raw, source_sha256=source_sha256, locations=tuple(locations)))
    except (ValueError, RuntimeError):
        return False
    offset = 0
    centered_checks: list[tuple[tuple[int, tuple[float, float, float, float]], str]] = []
    for citation in citations:
        blocks = [next(pieces) for _ in citation["locators"]]
        origin = offset
        offset += len(blocks)
        expected = normalize_quote(citation["quote"])
        native = "\n".join(blocks)
        actual = normalize_quote(native)
        if (
            expected != citation["quote_normalized"]
            or quote_hash(expected) != citation["quote_hash"]
        ):
            return False
        locators = citation["locators"]
        if not all(blocks):
            if (
                not allow_ocr
                or parse_number(expected) is not None
                or any(
                    loc.get(key) is not None
                    for loc in locators
                    for key in ("table_ordinal", "row_idx", "col_idx")
                )
            ):
                return False
            missing = [index for index, block in enumerate(blocks) if not block]
            try:
                reread = read_ocr_pdf_boxes(
                    raw,
                    source_sha256=source_sha256,
                    locations=tuple(locations[origin + index] for index in missing),
                )
            except (ValueError, RuntimeError):
                return False
            for index, text in zip(missing, reread, strict=True):
                blocks[index] = text
            if not all(blocks):
                return False
            native = "\n".join(blocks)
            actual = normalize_quote(native)
        if _same_pdf_text(expected, actual):
            continue
        without_bullets = _NATIVE_LIST_BULLET.sub("", native)
        if without_bullets != native and _same_pdf_text(expected, normalize_quote(without_bullets)):
            continue
        if len(locators) != 1:
            return False
        # A numeric fact also carries labels and date or currency witnesses from
        # the same table. Adjacent rows can touch any of these boxes.
        financial_context = bool(citation.get("metric_code") and citation.get("period_end"))
        numeric_cell = locators[0].get("col_idx") is not None and parse_number(expected) is not None
        if not (financial_context or numeric_cell):
            return False
        centered_checks.append((locations[origin], expected))
    if centered_checks:
        try:
            centered = read_pdf_boxes(
                raw,
                source_sha256=source_sha256,
                locations=tuple(location for location, _ in centered_checks),
                use_word_centers=True,
            )
        except (ValueError, RuntimeError):
            return False
        if any(
            not _same_pdf_text(expected, normalize_quote(actual))
            for (_, expected), actual in zip(centered_checks, centered, strict=True)
        ):
            return False
    return bool(citations)


async def verify_native_citations(
    citations: list[dict[str, Any]], loader: OriginalSourceLoader
) -> bool:
    by_document: dict[tuple[UUID, str], list[dict[str, Any]]] = defaultdict(list)
    for citation in citations:
        by_document[UUID(citation["doc_id"]), citation["document_hash"]].append(citation)
    for (doc_id, sha256), entries in by_document.items():
        raw = await loader(doc_id, sha256)
        if raw is None or not await to_thread(
            check_pdf_citations,
            raw,
            sha256,
            entries,
            allow_ocr=True,
        ):
            return False
    return bool(by_document)


def build_grounding(
    bundle: EvidenceBundleModel,
    decision: QuoteDecision,
    citations: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    *,
    disclosure_only: bool = False,
) -> GroundingContext:
    if (
        decision.coverage != "complete"
        or not decision.ids
        or len(set(decision.ids)) != len(decision.ids)
        or not bundle.requirements
        or len(bundle.requirements) > 32
        or any(not r.satisfied for r in bundle.requirements)
        or len(citations) != len(sources)
    ):
        raise GroundingUnavailableError("生成缺少完整需求或覆盖见证")
    legal = {
        option.option_id: option
        for option in coverage_quote_options(bundle, disclosure_only=disclosure_only)
    }
    sent = {option.option_id: option for option in decision.sent_options}
    if len(sent) != len(decision.sent_options) or any(
        legal.get(key) != option for key, option in sent.items()
    ):
        raise GroundingUnavailableError("覆盖输入与当前证据包不一致")
    quotes = []
    used_sources = set()
    for key in decision.ids:
        option = sent.get(key)
        witnesses = tuple(span for ref, span in decision.witnesses if ref == key)
        if (
            option is None
            or not witnesses
            or any(
                not span.strip() or not _matches_witness(span, option.fragment.quote)
                for span in witnesses
            )
        ):
            raise GroundingUnavailableError("选段未参与覆盖核验或缺少逐字见证")
        fragment = option.fragment.model_dump(mode="json")
        matches = [
            source
            for citation, source in zip(citations, sources, strict=True)
            if citation["evidence_id"] == option.evidence_id
            and all(citation.get(field) == value for field, value in fragment.items())
        ]
        if len(matches) != 1:
            raise GroundingUnavailableError("选段没有唯一的已核验来源")
        source_ref = matches[0]["source_ref"]
        used_sources.add(source_ref)
        quotes.append(
            GroundingQuote(
                key,
                option.evidence_id,
                option.fragment.quote,
                witnesses,
                source_ref,
                option.fragment.model_dump_json(),
            )
        )
    if used_sources != {source["source_ref"] for source in sources}:
        raise GroundingUnavailableError("生成来源集合与覆盖选段不一致")
    aspect_witnesses = tuple((aspect.ref, aspect.witnesses) for aspect in decision.aspects)
    if aspect_witnesses and (
        not disclosure_only
        or any(
            aspect.status != "covered"
            or not aspect.witnesses
            or not set(aspect.witnesses) <= set(decision.witnesses)
            for aspect in decision.aspects
        )
    ):
        raise GroundingUnavailableError("必需方面与逐字见证不一致")
    limitations = list(dict.fromkeys(bundle.warnings))
    if bundle.retrieval_health == "degraded":
        limitations.append("本次检索存在降级，回答仅依据当前已核验原文。")
    return GroundingContext(
        bundle.bundle_id,
        bundle.query,
        json.dumps(bundle.constraints, ensure_ascii=False, sort_keys=True),
        tuple((ref, ref.split(".", 1)[1]) for ref, _ in aspect_witnesses)
        or tuple(
            (f"R{index:02}", bundle.query if disclosure_only else r.detail)
            for index, r in enumerate(bundle.requirements, 1)
        ),
        tuple(quotes),
        tuple((f"L{index:02}", text) for index, text in enumerate(limitations, 1)),
        aspect_witnesses,
    )

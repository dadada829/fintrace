"""在检索与覆盖判定之后，为产品问答生成可追溯的展示内容。"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import asdict, replace
from decimal import Decimal, DecimalException
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, tuple_

from app.answer.formatting import annual_trend_sentence, exact_value, numeric_sentence
from app.answer.generation import (
    GENERATION_VERSION,
    VERIFICATION_VERSION,
    SynthesisRunner,
    SynthesisUnavailableError,
    registered_synthesis_model,
    synthesis_identity,
)
from app.answer.grounding import GroundingUnavailableError, build_grounding, verify_native_citations
from app.answer.validation import (
    DisclosureCoverageGapError,
    DraftRejectedError,
    render_claims,
    validate_draft,
    validate_verification,
)
from app.api.product_budget import DispatchGuard, RequestModelBudget
from app.api.product_quotes import QuoteDecision
from app.api.schemas.retrieve import AnswerSlotModel, EvidenceBundleModel, EvidenceItemModel
from app.config.manager import ConfigManager
from app.db.models.ingest import Document, Page
from app.embed.jobs import Factory, digest
from app.ingest.models import SourceKind
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY
from app.rag.cell_locator import table_cell_key
from app.rag.evaluation import LEGAL_VALUE_PAIRS
from app.rag.hydration import normalize_quote, quote_hash

if TYPE_CHECKING:
    from app.answer.requirement_diagnostics import DisclosureDiagnostics
    from app.rag.hydration import OriginalSourceLoader

_NUMERIC_ROUTES = {"facts": "fact", "calculation": "calc", "table_fallback": "table"}
logger = logging.getLogger(__name__)


class PresentationUnavailableError(ValueError):
    """证据未满足展示契约，可安全降级。"""


def _bind_slot(slot: AnswerSlotModel, item: EvidenceItemModel, expected_type: str) -> Decimal:
    if (
        slot.source_type != expected_type
        or (slot.source_type, slot.value_source_tier) not in LEGAL_VALUE_PAIRS
        or slot.source_type != item.source_type
        or slot.value_source_tier != item.value_source_tier
        or slot.value != item.value
        or slot.unit != item.unit
        or not slot.unit.strip()
        or slot.scale != item.scale
        or slot.scale <= 0
        or slot.currency != item.currency
        or not item.source_fragments
    ):
        raise PresentationUnavailableError("数值槽与证据身份不一致")
    if slot.source_type == "fact" and (not item.fact_id or item.xbrl_agreement == "mismatch"):
        raise PresentationUnavailableError("缺少可交付的已提交事实")
    if slot.source_type == "calc" and (
        not item.calc_formula or bool(item.input_fact_ids) == bool(item.input_evidence_ids)
    ):
        raise PresentationUnavailableError("计算缺少公式或可核对的输入证据")
    if slot.source_type == "table":
        cells = {
            key
            for fragment in item.source_fragments
            for loc in fragment.locators
            if (
                key := table_cell_key(
                    loc.table_ordinal, loc.row_idx, loc.col_idx, loc.page_no, loc.bbox
                )
            )
            is not None
        }
        if item.numeric_cell_locator not in cells:
            raise PresentationUnavailableError("表格数值缺少原格定位")
    try:
        if not Decimal(slot.value).is_finite():
            raise PresentationUnavailableError("数值必须有限")
        value = exact_value(slot)
    except DecimalException as exc:
        raise PresentationUnavailableError("数值无法精确还原") from exc
    return value


async def _resolve_sources(
    factory: Factory, citations: list[dict[str, Any]], allowed: set[uuid.UUID]
) -> list[dict[str, Any]]:
    ids = {uuid.UUID(citation["doc_id"]) for citation in citations}
    if not ids or not ids <= allowed:
        raise PresentationUnavailableError("引用不属于本次请求的文档范围")
    async with factory() as session:
        rows = await session.execute(
            select(
                Document.doc_id,
                Document.file_hash,
                Document.version,
                Document.filename,
                Document.source_kind,
            ).where(Document.doc_id.in_(ids))
        )
        documents = {
            str(doc_id): (sha, version, name, kind) for doc_id, sha, version, name, kind in rows
        }
        scanned_locations = {
            (uuid.UUID(citation["doc_id"]), location["page_no"])
            for citation in citations
            if citation["doc_id"] in documents
            and documents[citation["doc_id"]][3] == SourceKind.SCANNED_PDF
            for location in citation["locators"]
            if location.get("page_no") is not None
        }
        ocr_pages: set[tuple[str, int]] = set()
        if scanned_locations:
            pages = await session.execute(
                select(Page.doc_id, Page.page_no).where(
                    tuple_(Page.doc_id, Page.page_no).in_(scanned_locations),
                    Page.text_layer_ok.is_(False),
                )
            )
            ocr_pages.update((str(doc_id), page) for doc_id, page in pages)
    sources = []
    for index, citation in enumerate(citations, start=1):
        metadata = documents.get(citation["doc_id"])
        normalized = normalize_quote(citation["quote"])
        if (
            metadata is None
            or metadata[:2] != (citation["document_hash"], citation["source_version"])
            or not citation["parser_version"]
            or not citation["locator_version"]
            or not citation["quote_normalization_version"]
            or not citation["locators"]
            or not normalized
            or normalized != citation["quote_normalized"]
            or quote_hash(normalized) != citation["quote_hash"]
        ):
            raise PresentationUnavailableError("来源原文、定位或文档版本无法验证")
        label = metadata[2] or "原文文档"
        scan_pages = sorted(
            {
                loc["page_no"]
                for loc in citation["locators"]
                if (citation["doc_id"], loc.get("page_no")) in ocr_pages
            }
        )
        if scan_pages:
            label = f"{label}（OCR 识别）"
        sources.append(
            {
                "source_ref": f"S{index}",
                "evidence_id": citation["evidence_id"],
                "label": label,
                "doc_id": citation["doc_id"],
                "document_hash": citation["document_hash"],
                "source_version": citation["source_version"],
                "parser_version": citation["parser_version"],
                "locator_version": citation["locator_version"],
                "quote_normalization_version": citation["quote_normalization_version"],
                "quote_hash": citation["quote_hash"],
                "locators": citation["locators"],
                **({"ocr_pages": scan_pages} if scan_pages else {}),
            }
        )
    return sources


async def present_answer(
    bundle: EvidenceBundleModel,
    baseline: dict[str, Any],
    factory: Factory,
    allowed: set[uuid.UUID],
) -> dict[str, Any]:
    """保留已有 API 字段，依据最终证据状态补充确定性展示。"""
    result = {
        **baseline,
        "presentation_version": "answer-presentation-v1",
        "answer_mode": "fallback",
        "synthesis_status": "not_required",
        "segments": [],
        "sources": [],
    }
    if bundle.retrieval_health == "failed":
        result["answer"] = "本次检索的必要环节未完成，暂时无法给出确定回答。"
        result["citations"] = []
    elif bundle.sufficiency == "conflicting":
        result["answer"] = "现有证据存在冲突，请核对来源和口径。"
    elif bundle.route == "clarify" or bundle.sufficiency == "ambiguous":
        result["answer_mode"] = "clarification"
        result["answer"] = "\n".join(["需要补充或确认以下条件。", *bundle.gaps])
    elif bundle.sufficiency != "sufficient" or any(
        not req.satisfied for req in bundle.requirements
    ):
        if bundle.sufficiency == "sufficient":
            result["answer"] = "现有证据未满足全部必要条件，请核对证据明细。"
            result["citations"] = []
        elif (
            bundle.intent == "text_evidence"
            and bundle.sufficiency == "insufficient"
            and result["citations"]
        ):
            result["answer_mode"] = "evidence_excerpt"
    elif bundle.route in _NUMERIC_ROUTES:
        try:
            return await _present_numeric(bundle, result, factory, allowed)
        except PresentationUnavailableError as exc:
            result["answer"] = "暂无法安全展示数值，请核对证据明细。"
            result["citations"] = []
            result["warnings"] = [*bundle.warnings, str(exc)]
    elif result["citations"] and not bundle.answer_slots:
        result["answer_mode"] = "evidence_excerpt"
        result["synthesis_status"] = "disabled"
    elif bundle.answer_slots:
        result["answer"] = "现有数值证据无法单独回答这个问题，请核对证据明细。"
        result["citations"] = []
    if result["answer_mode"] == "evidence_excerpt":
        try:
            result["sources"] = await _resolve_sources(factory, result["citations"], allowed)
        except PresentationUnavailableError as exc:
            result["answer_mode"] = "fallback"
            result["answer"] = "本次原文无法安全展示，请核对证据明细。"
            result["citations"] = []
            result["warnings"] = [*bundle.warnings, str(exc)]
    result["segments"] = [
        {"text": result["answer"], "source_refs": [s["source_ref"] for s in result["sources"]]}
    ]
    return result


async def _present_numeric(
    bundle: EvidenceBundleModel,
    result: dict[str, Any],
    factory: Factory,
    allowed: set[uuid.UUID],
) -> dict[str, Any]:
    items = {item.evidence_id: item for item in bundle.items}
    slot_ids = {slot.evidence_id for slot in bundle.answer_slots}
    if (
        len(items) != len(bundle.items)
        or not slot_ids
        or len(slot_ids) != len(bundle.answer_slots)
        or not slot_ids <= items.keys()
    ):
        raise PresentationUnavailableError("数值槽缺少唯一的证据条目")
    segments: list[dict[str, Any]] = []
    for slot in bundle.answer_slots:
        item = items[slot.evidence_id]
        exact = _bind_slot(slot, item, _NUMERIC_ROUTES[bundle.route])
        segments.append(
            {
                "text": f"{numeric_sentence(slot, item, exact)} [{item.evidence_id}]",
                "evidence_id": item.evidence_id,
                "numeric": {
                    **slot.model_dump(mode="json"),
                    "exact_value": format(exact, "f"),
                    "entity_id": item.entity_id,
                    "metric_code": item.metric_code,
                    "period_type": item.period_type,
                    "period_start": item.period_start,
                    "period_end": item.period_end,
                    "scope": item.scope,
                    "calc_formula": item.calc_formula,
                    "input_fact_ids": item.input_fact_ids,
                    "input_evidence_ids": item.input_evidence_ids,
                    "numeric_cell_locator": item.numeric_cell_locator,
                    "xbrl_agreement": item.xbrl_agreement,
                },
            }
        )
    sources = await _resolve_sources(factory, result["citations"], allowed)
    by_evidence: dict[str, list[str]] = {}
    for source in sources:
        by_evidence.setdefault(source["evidence_id"], []).append(source["source_ref"])
    if by_evidence.keys() != slot_ids:
        raise PresentationUnavailableError("数值与可回查来源无法一一关联")
    for segment in segments:
        segment["source_refs"] = by_evidence[segment["evidence_id"]]
    if trend := bundle.manifest_ref.get("annual_trend"):
        segments.append(
            {
                "text": annual_trend_sentence(trend["direction"]),
                "source_refs": [refs[0] for refs in by_evidence.values()],
            }
        )
    return {
        **result,
        "answer_mode": "deterministic",
        "answer": "\n".join(segment["text"] for segment in segments),
        "segments": segments,
        "sources": sources,
    }


async def synthesize_answer(
    bundle: EvidenceBundleModel,
    baseline: dict[str, Any],
    decision: QuoteDecision,
    factory: Factory,
    allowed: set[uuid.UUID],
    *,
    manager: ConfigManager,
    principal: str,
    deadline: float,
    deterministic_claim: dict[str, Any] | None = None,
    numeric_warnings: tuple[str, ...] = (),
    dispatch_guard: DispatchGuard | None = None,
    request_budget: RequestModelBudget | None = None,
    diagnostics: DisclosureDiagnostics | None = None,
    original_source: OriginalSourceLoader | None = None,
    numeric_citations: tuple[dict[str, Any], ...] = (),
) -> dict[str, Any]:
    """冻结最终裁决；任一步拒绝都原子回退，不改变证据状态或检索健康。"""
    config = manager.file.answer_synthesis
    if not config.enabled:
        return baseline
    mode = baseline.get("answer_mode", "fallback")
    if "answer_mode" not in baseline:
        if bundle.retrieval_health == "failed" or bundle.sufficiency == "conflicting":
            mode = "fallback"
        elif bundle.route == "clarify" or bundle.sufficiency == "ambiguous":
            mode = "clarification"
        elif bundle.route in _NUMERIC_ROUTES and bundle.sufficiency == "sufficient":
            mode = "deterministic"
        elif bundle.intent == "text_evidence" and baseline["citations"]:
            mode = "evidence_excerpt"
    result = {
        **baseline,
        "presentation_version": "answer-presentation-v1",
        "answer_mode": mode,
        "synthesis_status": "skipped_evidence",
        "segments": baseline.get("segments", [{"text": baseline["answer"], "source_refs": []}]),
        "sources": baseline.get("sources", []),
    }
    audit: dict[str, Any] = {
        "generation_version": GENERATION_VERSION,
        "verification_version": VERIFICATION_VERSION,
        "bundle_id": bundle.bundle_id,
        "candidate_sha256": synthesis_identity(manager),
        "model": manager.llm_model,
        "provider": manager.llm_base_url.rstrip("/"),
        "validated": False,
        "calls": [],
        "reason_code": "text_evidence_ineligible",
    }
    result["synthesis"] = audit
    if mode == "deterministic":
        result["synthesis_status"] = "not_required"
        audit["reason_code"] = "deterministic_answer"
        return result
    composite = deterministic_claim is not None
    profile = config.a_share_profile
    stage_context = bool(composite and profile and profile.stage_context_enabled)
    verify_pdf = bool(composite and profile and profile.requirement_coverage_enabled)
    generation_enabled = config.composite_enabled if composite else config.text_evidence_enabled
    if not generation_enabled or not manager.file.ingest.product_models_enabled:
        result["synthesis_status"] = "disabled"
        audit["reason_code"] = (
            "composite_generation_disabled" if composite else "text_generation_disabled"
        )
        return result
    if (
        bundle.route != "text_retrieval"
        or bundle.intent != "text_evidence"
        or bundle.sufficiency != "sufficient"
        or bundle.retrieval_health not in {"normal", "degraded"}
        or bundle.text_coverage != "complete"
        or bundle.answer_slots
        or not bundle.ranking
        or not bundle.ranking.calibration_ref
        or bundle.ranking.scoring_path != "rerank"
        or (
            composite
            and bundle.ranking.config_ref.get("coverage_policy") != COMPOSITE_COVERAGE_POLICY
        )
        or any(not r.satisfied for r in bundle.requirements)
    ):
        return result
    if config.request_budget_cny is None:
        result["synthesis_status"] = "skipped_budget"
        audit["reason_code"] = "request_budget_unconfigured"
        return result
    if not registered_synthesis_model(manager):
        audit["reason_code"] = "model_billing_registration_mismatch"
        return result
    runner = SynthesisRunner(
        manager,
        factory,
        principal,
        deadline,
        dispatch_guard=dispatch_guard,
        request_budget=request_budget,
        stage_context=stage_context,
    )
    try:
        if time.monotonic() >= deadline:
            raise SynthesisUnavailableError("skipped_deadline", "request_deadline")
        async with asyncio.timeout_at(deadline):
            if diagnostics is not None:
                diagnostics.advance("disclosure_source")
            sources = await _resolve_sources(factory, baseline["citations"], allowed)
            verify_original = verify_pdf or any(source.get("ocr_pages") for source in sources)
            if stage_context:
                audit["context_policy"] = "a-share-stage-context-v1"
            if verify_original:
                if dispatch_guard is not None:
                    async with factory() as session:
                        await dispatch_guard(session, "profile_read")
                if (
                    (verify_pdf and not decision.aspects)
                    or original_source is None
                    or not await verify_native_citations(
                        [*numeric_citations, *baseline["citations"]], original_source
                    )
                ):
                    raise PresentationUnavailableError("所选数值和披露无法在同版 PDF 原件复核")
            if diagnostics is not None:
                diagnostics.advance("grounding")
            context = build_grounding(
                bundle, decision, baseline["citations"], sources, disclosure_only=composite
            )
            if diagnostics is not None:
                diagnostics.grounding_refs = tuple(quote.quote_ref for quote in context.quotes)
                diagnostics.advance("generation")
            if composite:
                limitations = dict.fromkeys(
                    (*dict(context.limitations).values(), *numeric_warnings)
                )
                context = replace(
                    context,
                    limitations=tuple(
                        (f"L{index:02}", text) for index, text in enumerate(limitations, 1)
                    ),
                )
                audit["context_sha256"] = digest(
                    {"disclosure": asdict(context), "deterministic_claim": deterministic_claim}
                )
                draft = await runner.generate(context, disclosure_only=True)
                if any(claim.id == "C00" for claim in draft.claims):
                    raise DraftRejectedError("claim_identity")
            else:
                audit["context_sha256"] = digest(asdict(context))
                draft = await runner.generate(context)
            if diagnostics is not None:
                diagnostics.advance("draft_validation")
            validate_draft(
                draft,
                context,
                max_claims=config.max_claims,
                max_claim_chars=config.max_claim_chars,
                disclosure_only=composite,
            )
            if composite:
                # Limits are validated above and rendered from context by the server.
                # Do not ask the verifier to judge them as report claims.
                draft = draft.model_copy(
                    update={
                        "claims": [
                            claim for claim in draft.claims if claim.type == "disclosed_fact"
                        ]
                    }
                )
            segments = render_claims(draft, context)
            if deterministic_claim is not None:
                for segment in segments:
                    if segment["quote_refs"]:
                        segment["text"] = f"公司披露：{segment['text']}"
                segments.insert(0, deterministic_claim)
            answer = "\n".join(segment["text"] for segment in segments)
            if diagnostics is not None:
                diagnostics.advance("semantic_verification")
            verification = (
                await runner.verify(context, draft, answer, deterministic_claim=deterministic_claim)
                if composite
                else await runner.verify(context, draft, answer)
            )
            audit["verification_sha256"] = digest(verification.model_dump(mode="json"))
            if diagnostics is not None and context.aspect_witnesses:
                diagnostics.observe_verification(verification, draft)
            validate_verification(draft, context, verification, disclosure_only=composite)
            citations = baseline["citations"]
            if verify_original:
                used = {ref for segment in segments for ref in segment.get("source_refs", ())}
                published = [
                    (citation, source)
                    for citation, source in zip(citations, sources, strict=True)
                    if source["source_ref"] in used
                ]
                citations = [citation for citation, _ in published]
                sources = [source for _, source in published]
                if dispatch_guard is not None:
                    async with factory() as session:
                        await dispatch_guard(session, "profile_read")
                if original_source is None or not await verify_native_citations(
                    [*numeric_citations, *citations], original_source
                ):
                    raise PresentationUnavailableError("发布引用无法回查同版 PDF 原件")
            if time.monotonic() >= deadline:
                raise SynthesisUnavailableError("failed", "request_deadline")
            audit.update(validated=True, reason_code="verified")
            if context.aspect_witnesses:
                for segment in segments:
                    if segment.get("quote_refs"):
                        segment["requirement_refs"] = ["R01"]
            quote_refs = {quote.source_ref: quote.quote_ref for quote in context.quotes}
            result.update(
                answer=answer,
                answer_mode="grounded_generation",
                synthesis_status="succeeded",
                segments=segments,
                citations=citations,
                sources=[
                    {**source, "quote_ref": quote_refs[source["source_ref"]]} for source in sources
                ],
            )
            if composite:
                result["verified_disclosure_requirements"] = (
                    {
                        "R01": list(
                            dict.fromkeys(
                                claim_id
                                for verdict in verification.requirements
                                for claim_id in verdict.claim_ids
                            )
                        )
                    }
                    if context.aspect_witnesses
                    else {
                        verdict.requirement_ref: verdict.claim_ids
                        for verdict in verification.requirements
                    }
                )
    except PresentationUnavailableError:
        # 版本或原文身份失效时，不能再次交付同一非法来源的原文回退。
        result.update(
            answer="本次原文无法安全展示，请核对证据明细。",
            citations=[],
            sources=[],
            segments=[{"text": "本次原文无法安全展示，请核对证据明细。", "source_refs": []}],
            answer_mode="fallback",
        )
        audit["reason_code"] = "source_identity_unavailable"
    except GroundingUnavailableError:
        audit["reason_code"] = "grounding_unavailable"
    except DisclosureCoverageGapError as exc:
        result["synthesis_status"] = "skipped_evidence"
        audit["reason_code"] = str(exc)
    except DraftRejectedError as exc:
        result["synthesis_status"] = "failed"
        audit["reason_code"] = str(exc)
    except SynthesisUnavailableError as exc:
        result["synthesis_status"] = exc.status
        audit["reason_code"] = exc.reason
    except TimeoutError:
        result["synthesis_status"] = "failed" if runner.calls else "skipped_deadline"
        audit["reason_code"] = "request_deadline"
    finally:
        audit["calls"] = runner.calls
        audit["request_reserved_cny"] = str(
            runner.request_budget.reserved_for("answer_generation", "answer_verification")
        )
        if config.m3a_plan_receipt_enabled:
            audit["request_budget"] = runner.request_budget.receipt()
        logger.info("answer_synthesis", extra={"synthesis_audit": audit})
    return result

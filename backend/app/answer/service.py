"""在检索与覆盖判定之后，为产品问答生成可追溯的展示内容。"""

import uuid
from decimal import Decimal, DecimalException
from typing import Any

from sqlalchemy import select

from app.answer.formatting import exact_value, numeric_sentence
from app.api.schemas.retrieve import AnswerSlotModel, EvidenceBundleModel, EvidenceItemModel
from app.db.models.ingest import Document
from app.embed.jobs import Factory
from app.rag.evaluation import LEGAL_VALUE_PAIRS
from app.rag.hydration import normalize_quote, quote_hash

_NUMERIC_ROUTES = {"facts": "fact", "calculation": "calc", "table_fallback": "table"}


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
    if slot.source_type == "calc" and (not item.calc_formula or not item.input_fact_ids):
        raise PresentationUnavailableError("计算缺少公式或输入事实")
    if slot.source_type == "table":
        cells = {
            f"table#{loc.table_ordinal}@r{loc.row_idx}c{loc.col_idx}"
            for fragment in item.source_fragments
            for loc in fragment.locators
            if loc.table_ordinal is not None and loc.row_idx is not None and loc.col_idx is not None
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
            select(Document.doc_id, Document.file_hash, Document.version, Document.filename).where(
                Document.doc_id.in_(ids)
            )
        )
        documents = {str(doc_id): (sha, version, name) for doc_id, sha, version, name in rows}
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
    return {
        **result,
        "answer_mode": "deterministic",
        "answer": "\n".join(segment["text"] for segment in segments),
        "segments": segments,
        "sources": sources,
    }

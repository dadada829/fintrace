"""已发布报告、引用与计算依赖读取。

授权顺序：先验证“该主体对该 run 的已发布报告有 read 授权”，再解析不可变
发布版本；引用/数字只能从这份已授权报告里查，不接受任意 doc_id、路径或 URL。

计算依赖展开复用冻结的 `DiligenceInputs.facts()`：每个输入都回到它自己的
`CellSource` / `NarrativeSource`（保留 raw_text、bbox、页、锚点、表/格身份），
不会用报告里的派生值反推原始来源。
"""

from __future__ import annotations

import contextlib
import json
import uuid
from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    MAX_SOURCE_RESPONSE_BYTES,
    CitationView,
    ClaimDocument,
    ClaimInputView,
    ClaimMetricView,
    ClaimView,
    DocumentNameView,
    ReportDocument,
    decimal_text,
)
from app.db.models.ingest import Document
from app.db.models.runs import Run
from app.diligence import store
from app.errors import NotFoundError, PayloadTooLargeError, RunStateConflictError
from app.facts.metric_dict import by_code
from app.gating.identity import Principal
from app.gating.run_access import authorize_published_report

_T = TypeVar("_T", bound=BaseModel)


def _metric_name(metric_code: str) -> str | None:
    definition = by_code(metric_code)
    return definition.name_cn if definition is not None else None


async def report_document(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID
) -> ReportDocument:
    head, data, artifact_id, bytes_sha256 = await authorize_published_report(
        session, principal, run_id
    )
    payload = json.loads(data)
    if not isinstance(payload, dict) or not isinstance(payload.get("report"), dict):
        raise RunStateConflictError("已发布报告缺少 report 对象")
    report = payload["report"]

    # 指标名称只从该报告冻结输入的事实解析；输入不可用时留空，不从当前事实表补。
    try:
        facts = await _load_facts(session, run_id)
    except (NotFoundError, RunStateConflictError):
        facts = {}
    claim_metrics: list[ClaimMetricView] = []
    for claim in report.get("claims", []):
        source_kind = str(claim.get("source_kind"))
        if source_kind == "calculation":
            continue
        direct = _direct_fact(claim, source_kind, facts)
        if direct is None:
            continue
        metric_code = str(direct[0].metric_code)
        claim_metrics.append(
            ClaimMetricView(
                claim_id=uuid.UUID(str(claim["claim_id"])),
                metric_code=metric_code,
                metric_name=_metric_name(metric_code),
            )
        )

    # 文件名只在 doc_id 与原件摘要都与报告登记一致时返回；否则明确缺名。
    document_names: list[DocumentNameView] = []
    for item in (report.get("analysis_scope") or {}).get("documents", []):
        doc_id = uuid.UUID(str(item["doc_id"]))
        row = await session.get(Document, doc_id)
        filename = (
            row.filename
            if row is not None and row.file_hash == str(item.get("file_sha256"))
            else None
        )
        document_names.append(DocumentNameView(doc_id=doc_id, filename=filename))

    return ReportDocument(
        source_run_id=run_id,
        report_key=head.report_key,
        artifact_id=artifact_id,
        published_sha256=head.published_sha256,
        bytes_sha256=bytes_sha256,
        byte_size=len(data),
        version=head.version,
        decision_id=head.decision_id,
        payload=payload,
        claim_metrics=claim_metrics,
        document_names=document_names,
    )


def _bounded(view: _T) -> _T:
    """来源响应必须有界；超限时要求按数字/引用逐项读取，不截断原文。"""
    if len(view.model_dump_json().encode("utf-8")) > MAX_SOURCE_RESPONSE_BYTES:
        raise PayloadTooLargeError("引用/数字来源响应超过单次上限，请按数字逐项读取")
    return view


async def citation_detail(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    citation_id: uuid.UUID,
) -> CitationView:
    document = await report_document(session, principal, run_id)
    report = document.payload["report"]
    citation = next(
        (
            item
            for item in report.get("citations", [])
            if str(item.get("citation_id")) == str(citation_id)
        ),
        None,
    )
    if citation is None:
        raise NotFoundError(
            "引用不属于该 run 的已发布报告",
            details={"run_id": str(run_id), "citation_id": str(citation_id)},
        )
    facts = await _load_facts(session, run_id)
    citation = _citation_projection(citation, facts)
    claim_by_id = {str(item.get("claim_id")): item for item in report.get("claims", [])}
    citation_ids_by_claim = _citation_ids_by_claim(report)
    citation_ids_by_source = _citation_ids_by_source(report, facts)
    claims: list[ClaimView] = []
    incomplete = False
    for claim_id in citation.get("claim_ids", []):
        claim = claim_by_id.get(str(claim_id))
        if claim is None:
            incomplete = True
            continue
        view = _claim_view(claim, facts, citation_ids_by_claim, citation_ids_by_source)
        incomplete = incomplete or view.incomplete
        claims.append(view)
    finding_ids = [
        uuid.UUID(str(item["finding_id"]))
        for item in report.get("findings", [])
        if str(citation_id) in {str(value) for value in item.get("citation_ids", [])}
    ]
    return _bounded(
        CitationView(
            run_id=run_id,
            report_sha256=document.published_sha256,
            citation_id=citation_id,
            citation=citation,
            claims=claims,
            finding_ids=finding_ids,
            incomplete=incomplete,
        )
    )


async def claim_detail(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    claim_id: uuid.UUID,
) -> ClaimDocument:
    document = await report_document(session, principal, run_id)
    report = document.payload["report"]
    claim = next(
        (item for item in report.get("claims", []) if str(item.get("claim_id")) == str(claim_id)),
        None,
    )
    if claim is None:
        raise NotFoundError(
            "数字不属于该 run 的已发布报告",
            details={"run_id": str(run_id), "claim_id": str(claim_id)},
        )
    facts = await _load_facts(session, run_id)
    return _bounded(
        ClaimDocument(
            run_id=run_id,
            report_sha256=document.published_sha256,
            claim=_claim_view(
                claim,
                facts,
                _citation_ids_by_claim(report),
                _citation_ids_by_source(report, facts),
            ),
        )
    )


async def _load_facts(session: AsyncSession, run_id: uuid.UUID) -> dict[uuid.UUID, Any]:
    run = await session.get(Run, run_id)
    if run is None:
        raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    input_sha256 = (run.execution_config or {}).get("diligence_input_sha256")
    if not isinstance(input_sha256, str):
        raise RunStateConflictError("该 run 没有冻结的尽调输入身份")
    inputs = await store.load_inputs(session, input_sha256)
    return inputs.facts()


def _citation_ids_by_claim(report: dict[str, Any]) -> dict[str, list[uuid.UUID]]:
    result: dict[str, list[uuid.UUID]] = {}
    for citation in report.get("citations", []):
        try:
            citation_id = uuid.UUID(str(citation["citation_id"]))
        except (KeyError, ValueError, TypeError):
            continue
        for claim_id in citation.get("claim_ids", []):
            result.setdefault(str(claim_id), []).append(citation_id)
    return result


def _citation_ids_by_source(
    report: dict[str, Any], facts: dict[uuid.UUID, Any]
) -> dict[tuple[str, str], list[uuid.UUID]]:
    """按 claim + 来源身份建立引用索引；输入行只链接完全一致的来源。"""
    result: dict[tuple[str, str], list[uuid.UUID]] = {}
    for citation in report.get("citations", []):
        source = _citation_projection(citation, facts).get("source")
        if not isinstance(source, dict):
            continue
        try:
            citation_id = uuid.UUID(str(citation["citation_id"]))
        except (KeyError, ValueError, TypeError):
            continue
        key = json.dumps(source, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        for claim_id in citation.get("claim_ids", []):
            result.setdefault((str(claim_id), key), []).append(citation_id)
    return result


def _claim_view(
    claim: dict[str, Any],
    facts: dict[uuid.UUID, Any],
    citation_ids_by_claim: dict[str, list[uuid.UUID]],
    citation_ids_by_source: dict[tuple[str, str], list[uuid.UUID]] | None = None,
) -> ClaimView:
    claim_id = uuid.UUID(str(claim["claim_id"]))
    source_kind = str(claim.get("source_kind"))
    inputs: list[ClaimInputView] = []
    missing: list[uuid.UUID] = []
    direct_source: dict[str, Any] | None = None
    direct_source_kind: str | None = None
    metric_code: str | None = None
    metric_name: str | None = None

    for raw in claim.get("inputs", []):
        try:
            fact_id = uuid.UUID(str(raw["fact_id"]))
        except (KeyError, ValueError, TypeError):
            continue
        input_view, found = _fact_view(str(raw.get("role")), fact_id, facts)
        inputs.append(input_view)
        if not found:
            missing.append(fact_id)

    if source_kind == "calculation":
        # 派生值只通过 inputs 的完整角色链回到来源，不冒充任何单格原文。
        pass
    else:
        direct = _direct_fact(claim, source_kind, facts)
        if direct is None:
            source_id = claim.get("source_id")
            if isinstance(source_id, str):
                with contextlib.suppress(ValueError):
                    missing.append(uuid.UUID(source_id))
        else:
            source_fact = direct[0]
            direct_source = _source_view(source_fact)
            direct_source_kind = source_fact.source.kind
            metric_code = str(source_fact.metric_code)
            metric_name = _metric_name(metric_code)

    scale = claim.get("scale")
    if type(scale) is not int:
        raise RunStateConflictError("数字声明缺少整数 scale")

    if citation_ids_by_source:
        for input_view in inputs:
            if input_view.source is None:
                continue
            key = json.dumps(
                input_view.source,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            input_view.citation_ids = citation_ids_by_source.get((str(claim_id), key), [])

    view = ClaimView(
        claim_id=claim_id,
        value=decimal_text(claim.get("value")),
        unit=str(claim.get("unit")),
        scale=scale,
        currency=str(claim.get("currency")),
        period=dict(claim.get("period") or {}),
        source_kind=source_kind,
        source_id=_optional_uuid(claim.get("source_id")),
        metric_code=metric_code,
        metric_name=metric_name,
        formula_id=claim.get("formula_id"),
        formula_version=claim.get("formula_version"),
        inputs=inputs,
        source=direct_source,
        source_kind_detail=direct_source_kind,
        citation_ids=citation_ids_by_claim.get(str(claim_id), []),
        incomplete=bool(missing),
        missing_fact_ids=list(dict.fromkeys(missing)),
    )
    return view


def _optional_uuid(value: Any) -> uuid.UUID | None:
    if value is None:
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def _direct_fact(
    claim: dict[str, Any], source_kind: str, facts: dict[uuid.UUID, Any]
) -> tuple[Any, str] | None:
    source_id = _optional_uuid(claim.get("source_id"))
    if source_id is None:
        return None
    if source_kind == "fact":
        fact = facts.get(source_id)
        if fact is None:
            return None
        return fact, "fact"
    if source_kind == "table_cell":
        matches = [
            fact
            for fact in facts.values()
            if fact.source.kind == "table_cell" and fact.source.cell_id == source_id
        ]
        if len(matches) != 1:
            return None
        return matches[0], "table_cell"
    return None


def _source_view(fact: Any) -> dict[str, Any]:
    """引用保留原值和归一摘要；完整原表证明留在已冻结快照。"""
    result: dict[str, Any] = fact.source.model_dump(mode="json")
    proof = getattr(fact.source, "normalization_proof", None)
    if proof is not None:
        result["normalization_proof"] = {
            "version": proof.version,
            "payload_sha256": proof.payload_sha256,
            "transformation": (
                "fixed_zero"
                if proof.version == "p5-b4-note-zero-v1"
                else "text_amount"
                if proof.version == "p5-b52-esef-text-fee-v1"
                else "expense_deduction"
            ),
            "source_value": decimal_text(fact.source.cell_value),
            "qualified_value": decimal_text(fact.value),
        }
    return result


def _citation_projection(citation: dict[str, Any], facts: dict[uuid.UUID, Any]) -> dict[str, Any]:
    """冻结报告不变；归一引用须唯一绑定原事实，再返回简明证明。"""
    source = citation.get("source")
    if not isinstance(source, dict) or source.get("normalization_proof") is None:
        return citation
    matches = [
        fact
        for fact in facts.values()
        if fact.source.kind in {"table_cell", "html_text"}
        and str(fact.source.cell_id) == str(source.get("cell_id"))
    ]
    if len(matches) != 1 or matches[0].source.model_dump(mode="json") != source:
        raise RunStateConflictError("引用归一来源未唯一绑定到同一冻结事实")
    return citation | {"source": _source_view(matches[0])}


def _fact_view(
    role: str, fact_id: uuid.UUID, facts: dict[uuid.UUID, Any]
) -> tuple[ClaimInputView, bool]:
    fact = facts.get(fact_id)
    if fact is None:
        return (
            ClaimInputView(
                role=role,
                fact_id=fact_id,
                metric_code="",
                value="",
                unit="",
                scale=1,
            ),
            False,
        )
    return (
        ClaimInputView(
            role=role,
            fact_id=fact_id,
            metric_code=str(fact.metric_code),
            metric_name=_metric_name(str(fact.metric_code)),
            value=decimal_text(fact.value),
            unit=str(fact.unit),
            scale=int(fact.scale),
            currency=getattr(fact, "currency", None),
            period=fact.period.model_dump(mode="json"),
            fact_kind=type(fact).__name__,
            source_kind=fact.source.kind,
            source=_source_view(fact),
        ),
        True,
    )


__all__ = ["citation_detail", "claim_detail", "report_document"]

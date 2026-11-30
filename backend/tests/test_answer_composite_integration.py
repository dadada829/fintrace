"""M3 独立测试库的文档版本回查与合成账本；供应商通过本地替身。"""

import json
from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pymupdf
import pytest
from sqlalchemy import select

from app.api.routers import retrieve, upload_product
from app.api.schemas.retrieve import SourceLocatorModel
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus
from app.ingest.models import SourceKind
from app.rag.hydration import normalize_quote, quote_hash
from app.rag.original_pdf import read_pdf_regions
from tests import test_upload_index_integration as support
from tests.test_answer_a_share import _scope
from tests.test_answer_composite import _case_request
from tests.test_answer_disclosure_supplement import _METHOD, _TIMING, _TOPIC, _pdf
from tests.test_answer_synthesis import draft_payload, verification_payload

factory = support.factory
pytestmark = pytest.mark.integration


@pytest.mark.parametrize("variant", ["baseline", "coverage", "gap_retrieval", "stage_context"])
async def test_composite_uses_same_persisted_sources_and_metered_provider_steps(
    factory, monkeypatch, variant
):
    select_quotes = upload_product.select_quotes
    actual_deps = retrieve._deps
    aspect_coverage = variant != "baseline"
    staged = variant == "stage_context"
    supplement = variant == "gap_retrieval" or staged
    question = "安装合同的收入确认时点是什么？" if aspect_coverage else "公司如何确认收入？"
    if supplement:
        question = _TOPIC
    case = _case_request(
        monkeypatch,
        formula=None if aspect_coverage else "current / base - 1",
        disclosure=question,
    )
    if aspect_coverage:
        case.text.query = question
        fragment = case.text.items[0].source_fragments[0]
        fragment.quote = "安装合同在客户验收时确认收入。"
        fragment.quote_normalized = normalize_quote(fragment.quote)
        fragment.quote_hash = quote_hash(fragment.quote_normalized)
        profile, _ = _scope()
        case.manager.file.answer_synthesis.a_share_profile = profile.model_copy(
            update={
                "requirement_coverage_enabled": True,
                "gap_retrieval_enabled": supplement,
                "stage_context_enabled": staged,
                "metric_codes": profile.metric_codes | {"total_revenue"},
            }
        )
        parsed = retrieve._parse(case.body)
        guard = None
        if supplement:
            raw = _pdf(_METHOD)
            if staged:
                with pymupdf.open(stream=raw, filetype="pdf") as pdf:
                    pdf[0].insert_text((50, 110), "12.5")
                    raw = pdf.tobytes()
            digest = sha256(raw).hexdigest()
            anchor = case.numeric.items[0].source_fragments[0]
            anchor.document_hash = fragment.document_hash = digest
            fragment.locators = [SourceLocatorModel(page_no=1, bbox=[45, 60, 400, 95])]
            if staged:
                bounds = {
                    region.quote: region.bbox
                    for region in read_pdf_regions(raw, source_sha256=digest, pages=frozenset({1}))
                    if region.kind == "line"
                }
                fragment.locators = [SourceLocatorModel(page_no=1, bbox=list(bounds[_TIMING]))]
                anchor.quote = anchor.quote_normalized = "12.5"
                anchor.quote_hash = quote_hash("12.5")
                anchor.locators = [SourceLocatorModel(page_no=1, bbox=list(bounds["12.5"]))]
            doc_id = UUID(anchor.doc_id)

            async def guard(session, _step):
                assert (
                    await session.scalar(
                        select(Document.file_hash).where(Document.doc_id == doc_id)
                    )
                    == digest
                )

            fixture_deps = retrieve._deps
            case.request.app.state.resources = SimpleNamespace(engine=factory.kw["bind"])
            monkeypatch.setattr(
                retrieve,
                "_deps",
                lambda request: replace(
                    fixture_deps(request),
                    original_source=actual_deps(request).original_source,
                ),
            )
        monkeypatch.setattr(
            upload_product, "_profile_query", AsyncMock(return_value=(parsed, guard))
        )
    case.request.app.state.ingest.factory = factory
    monkeypatch.setattr(upload_product, "select_quotes", select_quotes)
    by_doc = {
        fragment.doc_id: fragment
        for item in case.numeric.items
        for fragment in item.source_fragments
    }
    async with factory() as session:
        session.add_all(
            [
                Document(
                    doc_id=UUID(doc_id),
                    file_hash=fragment.document_hash,
                    filename="报告.pdf" if aspect_coverage else "报告.html",
                    source_kind=SourceKind.NATIVE_PDF
                    if aspect_coverage
                    else SourceKind.HTML_FILING,
                )
                for doc_id, fragment in by_doc.items()
            ]
        )
        if supplement:
            await session.flush()
            session.add(
                IngestJob(
                    doc_id=doc_id,
                    file_hash=digest,
                    status=JobStatus.SUCCEEDED,
                    source_data=raw,
                )
            )
        await session.commit()
    sends = []
    refs = ("R01.topic", "R01.recognition_timing")
    if supplement:
        refs = (*refs, "R01.measurement_method")

    async def handler(request):
        payload = json.loads(json.loads(request.content)["messages"][1]["content"])
        sends.append(payload)
        if len(sends) == 1:
            option = payload["evidence"][0]
            reply = {"ids": [option["id"]], "complete": True, "missing": [], "support": [option]}
            if aspect_coverage:
                assert tuple(payload["required_aspects"]) == refs
                reply["aspects"] = [
                    {"ref": ref, "status": "covered", "reason": None} for ref in refs
                ]
                reply["support"] = [{**option, "aspect": ref} for ref in refs]
                if supplement:
                    neighbor = next(o for o in payload["evidence"] if o["quote"] == _METHOD)
                    reply["ids"].append(neighbor["id"])
                    reply["support"][-1] = {**neighbor, "aspect": refs[-1]}
        elif len(sends) == 2:
            reply = draft_payload()
            if aspect_coverage:
                reply["claims"][0]["requirement_refs"] = list(refs)
                reply["claims"][0]["text_template"] = "安装合同在客户验收时确认收入。"
                if supplement:
                    reply["claims"][0]["quote_refs"].append("quote-1-0")
                    reply["claims"][0]["text_template"] = _TIMING + _METHOD
        else:
            reply = verification_payload()
            if aspect_coverage:
                reply["requirements"] = [
                    {"requirement_ref": ref, "claim_ids": ["C01"], "status": "complete"}
                    for ref in refs
                ]
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(reply)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 30},
            },
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs),
    )
    result = await upload_product.product_answer(case.request, case.body)

    assert result["analysis"]["complete"] is True
    assert len(sends) == 3 and sends[-1]["rendered_answer"] == result["answer"]
    assert {source["doc_id"] for source in result["sources"]} == by_doc.keys()
    if supplement:
        assert any(citation["quote"] == _METHOD for citation in result["citations"])
    if staged:
        assert "claim_witness_refs" not in sends[1]["context"]
        assert sends[2]["context"]["claim_witness_refs"]["C01"] == ["quote-0-0:1", "quote-1-0:1"]
        assert result["synthesis"]["context_policy"] == "a-share-stage-context-v1"
    async with factory() as session:
        calls = (
            await session.scalars(select(ProductModelCall).order_by(ProductModelCall.created_at))
        ).all()
    assert [call.role for call in calls] == ["llm", "answer_generation", "answer_verification"]
    assert all(call.state == "provider_succeeded" and call.actual is not None for call in calls)

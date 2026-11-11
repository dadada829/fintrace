"""M3 独立测试库的文档版本回查与合成账本；供应商通过本地替身。"""

import json
from uuid import UUID

import httpx
import pytest
from sqlalchemy import select

from app.api.routers import upload_product
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.ingest.models import SourceKind
from tests import test_upload_index_integration as support
from tests.test_answer_composite import _case_request
from tests.test_answer_synthesis import draft_payload, verification_payload

factory = support.factory
pytestmark = pytest.mark.integration


async def test_composite_uses_same_persisted_sources_and_metered_provider_steps(
    factory, monkeypatch
):
    select_quotes = upload_product.select_quotes
    case = _case_request(monkeypatch, formula="current / base - 1")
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
                    filename="报告.html",
                    source_kind=SourceKind.HTML_FILING,
                )
                for doc_id, fragment in by_doc.items()
            ]
        )
        await session.commit()
    sends = []

    async def handler(request):
        payload = json.loads(json.loads(request.content)["messages"][1]["content"])
        sends.append(payload)
        if len(sends) == 1:
            (option,) = payload["evidence"]
            reply = {"ids": [option["id"]], "complete": True, "missing": [], "support": [option]}
        elif len(sends) == 2:
            reply = draft_payload()
        else:
            reply = verification_payload()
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
    async with factory() as session:
        calls = (
            await session.scalars(select(ProductModelCall).order_by(ProductModelCall.created_at))
        ).all()
    assert [call.role for call in calls] == ["llm", "answer_generation", "answer_verification"]
    assert all(call.state == "provider_succeeded" and call.actual is not None for call in calls)

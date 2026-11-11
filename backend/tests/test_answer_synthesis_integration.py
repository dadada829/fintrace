"""M2 真库费用事务与未知预留；模型使用隔离 MockTransport，不外联。"""

import asyncio
import json
from decimal import Decimal
from uuid import UUID

import httpx
import pytest
from sqlalchemy import select

from app.answer import generation, service
from app.api.product_budget import spent
from app.api.routers.upload_product import render_answer
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.ingest.models import SourceKind
from tests import test_upload_index_integration as support
from tests.test_answer_synthesis import (
    draft_payload,
    manager_for,
    text_case,
    verification_payload,
)

factory = support.factory

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("scenario", ["success", "cancelled", "shared_budget"])
async def test_synthesis_steps_keep_separate_real_ledger_entries(factory, monkeypatch, scenario):
    model, decision = text_case()
    doc_id = UUID(model.items[0].source_fragments[0].doc_id)
    async with factory() as session:
        session.add(
            Document(
                doc_id=doc_id,
                file_hash="a" * 64,
                filename="fixture.html",
                source_kind=SourceKind.HTML_FILING,
            )
        )
        await session.commit()
    manager = manager_for()
    if scenario == "shared_budget":
        manager.file.ingest.indexing_total_budget = Decimal(".15")
    sends = []

    async def handler(request):
        sends.append(json.loads(request.content))
        if scenario == "cancelled" and len(sends) == 2:
            raise asyncio.CancelledError
        payload = draft_payload() if len(sends) == 1 else verification_payload()
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(payload)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 30},
            },
        )

    original_client = httpx.AsyncClient
    monkeypatch.setattr(
        generation.httpx,
        "AsyncClient",
        lambda **kwargs: original_client(
            transport=httpx.MockTransport(handler),
            **kwargs,
        ),
    )
    baseline = render_answer(model, decision.ids)
    call = service.synthesize_answer(
        model,
        baseline,
        decision,
        factory,
        {doc_id},
        manager=manager,
        principal="isolated-fixture",
        deadline=asyncio.get_running_loop().time() + 10,
    )
    if scenario == "cancelled":
        with pytest.raises(asyncio.CancelledError):
            await call
    else:
        result = await call
        if scenario == "success":
            assert result["synthesis_status"] == "succeeded"
        else:
            assert result["synthesis_status"] == "skipped_budget"
            assert result["answer"] == baseline["answer"]
    async with factory() as session:
        rows = (
            await session.scalars(select(ProductModelCall).order_by(ProductModelCall.created_at))
        ).all()
        assert [row.role for row in rows] == (
            ["answer_generation"]
            if scenario == "shared_budget"
            else ["answer_generation", "answer_verification"]
        )
        assert len(sends) == len(rows)
        assert await spent(session) == sum(
            max(row.reserved, row.actual or row.reserved) for row in rows
        )
        assert rows[0].state == "provider_succeeded" and rows[0].actual is not None
        if scenario == "cancelled":
            assert rows[1].state == "reserved_unknown" and rows[1].actual is None

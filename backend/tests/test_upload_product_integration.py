"""独立库的权限反例、同源登录、事实问答和逐次预算预留。"""

import asyncio
import hashlib
import uuid
from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessRegistry, ProductAccessMiddleware
from app.api.product_budget import BudgetSender, spent
from app.api.routers import documents, fact_production, retrieve, upload_product
from app.config.manager import ConfigManager
from app.config.models import ConfigFile
from app.db.models.index_jobs import IndexJob, ProductModelCall
from app.db.models.jobs import IngestJob
from app.errors import RunStateConflictError
from tests import test_upload_index_integration as support
from tests.conftest import make_env
from tests.test_upload_facts_integration import annual
from tests.test_upload_index_integration import (
    drain,
    finish,
    setup,
)

factory = support.factory
pytestmark = pytest.mark.integration


def app_for(ingest):
    app = FastAPI()
    for router in (
        documents.router,
        fact_production.router,
        retrieve.router,
        upload_product.router,
    ):
        app.include_router(router, prefix="/api/v1")
    app.state.ingest, app.state.facts = ingest, ingest.facts
    app.state.config = ConfigManager(make_env(), file_config=ConfigFile(ingest=ingest.config))
    app.state.resources = SimpleNamespace(
        engine=ingest.factory.kw["bind"], embedding=None, rerank=None
    )
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                {
                    "principal": "alice",
                    "token_sha256": hashlib.sha256(b"alice-fixture").hexdigest(),
                    "upload": True,
                },
                {
                    "principal": "bob",
                    "token_sha256": hashlib.sha256(b"bob-fixture").hexdigest(),
                    "upload": False,
                },
            ]
        ),
    )
    register_exception_handlers(app)
    return app


async def test_authorization_upload_processing_and_numeric_answer(factory):
    ingest, indexing, facts, calls = setup(factory, indexing_total_budget="0")
    app = app_for(ingest)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client:
            app.state.config.file.answer_presentation.enabled = False
            app.state.config.file.answer_synthesis.enabled = False
            assert (await client.get("/api/v1/product-documents")).status_code == 401
            login = await client.post(
                "/api/v1/product-session",
                json={"token": "alice-fixture"},
                headers={"X-Fintrace-Request": "1"},
            )
            assert login.status_code == 200 and "HttpOnly" in login.headers["set-cookie"]
            assert (
                await client.post("/api/v1/documents", files={"file": ("annual.html", annual())})
            ).status_code == 403
            client.headers["Authorization"] = "Bearer alice-fixture"
            raw = await client.post("/api/v1/documents", files={"file": ("annual.html", annual())})
            assert raw.status_code == 202
            await asyncio.gather(*list(ingest._tasks.values()))
            await drain(indexing, facts)
            listed = (await client.get("/api/v1/product-documents")).json()["data"]["documents"]
            assert len(listed) == 1
            doc_id = listed[0]["doc_id"]
            state = (await client.get("/api/v1/documents/" + doc_id + "/processing")).json()["data"]
            assert (
                state["facts"]["status"] == "succeeded"
                and state["indexing"]["status"] == "paused_budget"
            )
            assert {
                "start": "2025-01-01",
                "end": "2025-12-31",
                "type": "duration",
                "scope": "consolidated",
                "currency": "USD",
            } in state["periods"]
            question = {
                "query": "2025 revenue",
                "allowed_doc_ids": [doc_id],
                "entity_id": state["facts"]["entity_id"],
                "metric_code": "total_revenue",
                "scope": "consolidated",
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "period_type": "duration",
                "currency": "USD",
            }
            answer = await client.post("/api/v1/answers", json=question)
            assert answer.status_code == 200, answer.text
            body = answer.json()["data"]
            assert body["citations"] and "100" in body["answer"] and "2025-12-31" in body["answer"]
            assert "no_data" in body["answer"] and not calls
            assert "presentation_version" not in body
            app.state.config.file.answer_presentation.enabled = True
            app.state.config.file.answer_presentation.v2_enabled = True
            enhanced = await client.post("/api/v1/answers", json=question)
            assert enhanced.status_code == 200, enhanced.text
            displayed = enhanced.json()["data"]
            assert displayed["version"] == body["version"]
            assert displayed["answer_mode"] == "deterministic"
            assert displayed["synthesis_status"] == "not_required"
            assert displayed["sufficiency"] == "sufficient"
            segment = displayed["segments"][0]
            assert "营业收入" in segment["text"]
            assert (
                Decimal(segment["numeric"]["exact_value"])
                == Decimal(100) * body["citations"][0]["scale"]
            )
            assert segment["numeric"]["scope"] == "consolidated"
            assert segment["numeric"]["xbrl_agreement"] == "no_data"
            assert displayed["sources"][0]["label"] == "annual.html"
            assert segment["source_refs"][0] == displayed["sources"][0]["source_ref"]
            assert "answer_view" not in displayed
            projected = await client.post(
                "/api/v1/answers", json=question, headers={"X-FinTrace-Answer-View": "1"}
            )
            assert projected.status_code == 200, projected.text
            v2 = projected.json()["data"]
            assert v2["answer_view"]["bundle_id"] == v2["evidence"]["bundle_id"]
            assert v2["answer_view"]["numeric_segment_indexes"] == [0]
            assert v2["answer_view"]["source_refs"] == v2["segments"][0]["source_refs"]
            assert v2["answer_view"]["pdf_source_refs"] == []
            assert not calls
            client.cookies.clear()
            client.headers["Authorization"] = "Bearer bob-fixture"
            assert (await client.get("/api/v1/product-documents")).json()["data"]["documents"] == []
            for path in (
                "/documents/" + doc_id + "/processing",
                "/documents/" + doc_id + "/tables",
                "/fact-production-jobs/" + state["facts"]["job_id"],
                "/indexing-jobs/" + state["indexing"]["job_id"] + "/events",
            ):
                assert (await client.get("/api/v1" + path)).status_code == 403
            for path in ("/answers", "/retrieve"):
                response = await client.post(
                    "/api/v1" + path,
                    json={"query": "revenue", "allowed_doc_ids": [doc_id], "actor": "alice"},
                )
                assert response.status_code == 403
            assert (
                await client.post("/api/v1/documents", files={"file": ("annual.html", annual())})
            ).status_code == 403
            assert (await client.get("/api/v1/runs")).status_code == 403
            client.headers["Authorization"] = "Bearer alice-fixture"
            submitted = await client.post(
                "/api/v1/documents", files={"file": ("unbound.html", annual(with_identity=False))}
            )
            assert submitted.status_code == 202
            await asyncio.gather(*list(ingest._tasks.values()))
            await drain(indexing, facts)
            async with factory() as session:
                job = await session.get(IngestJob, uuid.UUID(submitted.json()["data"]["job_id"]))
            pending = (await client.get(f"/api/v1/documents/{job.doc_id}/processing")).json()[
                "data"
            ]
            assert pending["facts"]["status"] == "awaiting_entity"
            confirmation = await client.post(
                "/api/v1/fact-production-jobs/" + pending["facts"]["job_id"] + "/confirm-entity",
                json={
                    "namespace": "sec-cik",
                    "value": "7654321",
                    "name": "Confirmed Fixture Inc.",
                    "actor": "forged-bob",
                    "reason": "核对本地测试发行主体",
                },
            )
            assert confirmation.status_code == 202, confirmation.text
            await drain(indexing, facts)
            confirmed = (await client.get(f"/api/v1/documents/{job.doc_id}/processing")).json()[
                "data"
            ]
            assert confirmed["facts"]["status"] == "succeeded"
            assert confirmed["facts"]["confirmation"]["actor_declaration"] == "alice"
    finally:
        await finish(ingest, indexing, facts)


async def test_shared_budget_records_usage_and_blocks_before_network(factory):
    ingest, indexing, facts, embedding_calls = setup(
        factory,
        indexing_total_budget="0.02",
        product_models_enabled=True,
        product_billing_reference="fixture",
        product_rerank_price_per_million=".28",
    )
    sender = BudgetSender(factory, ingest.config, "alice", "rerank")
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"usage": {"prompt_tokens": 10}})

    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            body = {"model": "fixture", "query": "a", "documents": ["b", "c"]}
            await sender.bind("https://fixture.invalid/rerank", body)(client, headers={})
            with pytest.raises(RunStateConflictError, match="上限"):
                await sender.bind("https://fixture.invalid/rerank", body)(client, headers={})
        assert len(calls) == 1
        async with factory() as session:
            call = await session.scalar(select(ProductModelCall))
            assert call.state == "provider_succeeded"
            assert call.actual == Decimal(".0000028") and call.reserved == Decimal(".01835008")
            assert await spent(session) == call.reserved
        _, job = await support.upload(ingest)
        await drain(indexing, facts)
        async with factory() as session:
            state = await session.get(IndexJob, job.job_id)
            assert state.status == "paused_budget" and "整体" in state.reason
            assert len(embedding_calls) == 1
            assert await spent(session) == Decimal(".01935008")
    finally:
        await finish(ingest, indexing, facts)


async def test_deepseek_bound_exceeded_preserves_actual_usage_and_stops_call(factory):
    ingest, indexing, facts, _ = setup(
        factory,
        indexing_total_budget="1",
        product_models_enabled=True,
        product_billing_reference="fixture",
        product_llm_input_price_per_million="1.5",
        product_llm_output_price_per_million="6",
    )
    sender = BudgetSender(factory, ingest.config, "alice", "llm")
    body = {"model": "deepseek-flash", "messages": ["source"], "max_tokens": 1024}
    prompt_tokens = len(str(body["messages"]).encode()) + 1537
    reserved = sender.bound(body)[0]

    def handler(request):
        return httpx.Response(
            200, json={"usage": {"prompt_tokens": prompt_tokens, "completion_tokens": 1024}}
        )

    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(RunStateConflictError, match="超过登记上界"):
                await sender.bind("https://fixture.invalid/chat/completions", body)(
                    client, headers={}
                )
        async with factory() as session:
            call = await session.scalar(select(ProductModelCall))
            assert call.state == "billing_bound_exceeded"
            assert call.reserved == reserved
            assert call.actual == reserved + Decimal("0.0000015")
            assert await spent(session) == call.actual
    finally:
        await finish(ingest, indexing, facts)

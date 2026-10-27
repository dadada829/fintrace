"""仅在显式登记的新上传产品库验证持久事务与恢复；MockTransport 不外联。"""

import asyncio
import json
import os
import re
import uuid
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.middleware.errors import register_exception_handlers
from app.api.routers import documents
from app.config.models import IngestSection
from app.db.models import Base
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.index_jobs import IndexBatch, IndexEvent, IndexJob
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus
from app.embed.client import EmbeddingClient
from app.embed.jobs import IndexRuntime
from app.facts.production import FactProductionRuntime
from app.ingest.jobs import IngestRuntime, submit_job
from tests.test_upload_facts_integration import annual

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def factory():
    path = os.environ.get("FINTRACE_UPLOAD_INDEX_RESOURCES")
    if not path:
        pytest.skip("需要新登记的独立上传索引库，禁止回落旧库")
    resources = json.loads(await asyncio.to_thread(Path(path).read_bytes))
    assert re.fullmatch(r"fintrace_upload_index_[0-9a-f]{12}", resources["database"])
    assert make_url(resources["app_url"]).database == resources["database"]
    schema = "idx_test_" + uuid.uuid4().hex
    admin = create_engine(resources["admin_url"], hide_parameters=True)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        conn.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
        Base.metadata.create_all(conn, checkfirst=False)
        role = resources["app_role"]
        assert re.fullmatch(r"ft_index_app_[0-9a-f]{12}", role)
        conn.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{role}"'))
        conn.execute(
            text(
                f'GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA "{schema}" TO "{role}"'
            )
        )
    engine = create_async_engine(
        resources["app_url"], connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    try:
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()
        # 本批专用随机 schema，无业务/冻结资源；测试后保留供 reader 复核。
        admin.dispose()


def setup(factory, *, fail_after=None, hold=None, **changes):
    calls = []

    async def handler(request):
        calls.append(json.loads(request.content)["input"])
        if hold is not None:
            await hold.wait()
        if fail_after is not None and len(calls) > fail_after:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": i, "embedding": [1.0] + [0.0] * 1023} for i in range(len(calls[-1]))
                ],
                "usage": {"prompt_tokens": 10},
            },
        )

    config = {
        "auto_embed_enabled": True,
        "auto_facts_enabled": True,
        "ocr_enabled": False,
        "indexing_request_cap": ".001",
        "indexing_price_per_million": ".1",
        "indexing_billing_reference": "fixture/8192",
        "indexing_max_input_bytes": 100000,
        "indexing_document_budget": "10",
        "indexing_total_budget": "10",
        "indexing_max_attempts": 3,
    }
    config.update(changes)
    config = IngestSection(**config)
    embedding = EmbeddingClient(
        base_url="https://fixture.invalid",
        api_key="fixture",
        model="fixture",
        batch_size=1,
        max_retries=0,
        transport=httpx.MockTransport(handler),
    )
    indexing = IndexRuntime(factory, config, embedding)
    facts = FactProductionRuntime(factory)
    ingest = IngestRuntime(factory, config, embedding, facts=facts, indexing=indexing)
    return ingest, indexing, facts, calls


async def upload(ingest, raw=None, embed=True):
    job = await submit_job(
        ingest.factory, data=raw or annual(), filename="annual.html", embed=embed, trace_id=None
    )
    await ingest.run(job.job_id)
    async with ingest.factory() as session:
        current = await session.get(IngestJob, job.job_id)
        assert current.status == JobStatus.SUCCEEDED, current.error
        index = await session.scalar(select(IndexJob).where(IndexJob.doc_id == current.doc_id))
    return current, index


async def drain(indexing, facts):
    await asyncio.gather(*list(indexing._tasks.values()), *list(facts._tasks.values()))


async def finish(ingest, indexing, facts):
    await ingest.close()
    await indexing.close()
    await facts.close()


async def test_atomic_independent_jobs_and_duplicate_concurrency(factory):
    ingest, indexing, facts, calls = setup(factory)
    try:
        _first, index = await upload(ingest)
        await asyncio.gather(indexing.run(index.job_id), indexing.run(index.job_id))
        await drain(indexing, facts)
        await upload(ingest)
        await drain(indexing, facts)
        async with factory() as session:
            assert await session.scalar(select(func.count()).select_from(Document)) == 1
            assert await session.scalar(select(func.count()).select_from(IndexJob)) == 1
            assert await session.scalar(select(func.count()).select_from(FactProductionJob)) == 1
            chunks = await session.scalar(select(func.count()).select_from(Chunk))
            assert await session.scalar(select(func.count()).select_from(ChunkEmbedding)) == chunks
            assert len(calls) == chunks
            state = await session.get(IndexJob, index.job_id)
            assert state.status == "succeeded" and state.processed == state.total
            events = list(
                (
                    await session.scalars(
                        select(IndexEvent.event_id)
                        .where(IndexEvent.job_id == index.job_id)
                        .order_by(IndexEvent.event_id)
                    )
                ).all()
            )
            assert events == list(range(1, state.event_seq + 1))
    finally:
        await finish(ingest, indexing, facts)


async def test_partial_failure_resume_only_missing_and_cost(factory):
    ingest, indexing, facts, _calls = setup(factory, fail_after=1)
    try:
        _, job = await upload(ingest)
        await drain(indexing, facts)
        async with factory() as session:
            assert (await session.get(IndexJob, job.job_id)).status == "failed"
            assert await session.scalar(select(func.count()).select_from(ChunkEmbedding)) == 1
            assert (await session.scalar(select(FactProductionJob))).status == "succeeded"
        # 同身份、健康新进程；先前已保存批次不能再次计算。
        healthy, recovery, newfacts, recovered_calls = setup(factory)
        try:
            await recovery.resume(job.job_id)
            await drain(recovery, newfacts)
            async with factory() as session:
                state = await session.get(IndexJob, job.job_id)
                assert state.status == "succeeded"
                assert len(recovered_calls) == state.total - 1
                batches = list((await session.scalars(select(IndexBatch))).all())
                assert sum(b.state == "reserved_unknown" for b in batches) == 1
                assert len(batches) == state.total + 1
        finally:
            await finish(healthy, recovery, newfacts)
    finally:
        await finish(ingest, indexing, facts)


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"indexing_total_budget": "0"}, "整体"),
        ({"indexing_document_budget": "0"}, "文档"),
        ({"indexing_billing_reference": None}, "单价"),
    ],
)
async def test_budget_pauses_without_call_but_facts_continue(factory, changes, reason):
    ingest, indexing, facts, calls = setup(factory, **changes)
    try:
        _, job = await upload(ingest)
        await drain(indexing, facts)
        async with factory() as session:
            state = await session.get(IndexJob, job.job_id)
            assert state.status == "paused_budget" and reason in state.reason
            assert not calls
            assert (await session.scalar(select(FactProductionJob))).status == "succeeded"
    finally:
        await finish(ingest, indexing, facts)


async def test_entity_confirmation_does_not_block_index_and_explicit_backfill(factory):
    ingest, indexing, facts, calls = setup(factory)
    try:
        doc, job = await upload(ingest, annual(with_identity=False), embed=False)
        assert job is None and not calls
        async with factory() as session:
            document = await session.get(Document, doc.doc_id)
            job = await indexing.enqueue(session, document)
            await session.commit()
        await indexing.run(job.job_id)
        await drain(indexing, facts)
        async with factory() as session:
            assert (await session.scalar(select(FactProductionJob))).status == "awaiting_entity"
            assert (await session.get(IndexJob, job.job_id)).status == "succeeded"
    finally:
        await finish(ingest, indexing, facts)


async def test_restart_during_provider_call_keeps_unknown_reservation(factory):
    hold = asyncio.Event()
    ingest, indexing, facts, calls = setup(factory, hold=hold)
    try:
        _, job = await upload(ingest)
        for _ in range(200):
            if calls:
                break
            await asyncio.sleep(0.01)
        assert calls
        await indexing.close()
        healthy, recovery, newfacts, recovered_calls = setup(factory)
        try:
            await recovery.run(job.job_id)
            async with factory() as session:
                state = await session.get(IndexJob, job.job_id)
                assert state.status == "succeeded" and state.attempt == 2
                assert len(recovered_calls) == state.total
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(IndexBatch)
                        .where(IndexBatch.state == "reserved_unknown")
                    )
                    == 1
                )
        finally:
            await finish(healthy, recovery, newfacts)
    finally:
        await finish(ingest, indexing, facts)


async def test_processing_http_default_and_events(factory):
    ingest, indexing, facts, calls = setup(factory, indexing_total_budget="0")
    app = FastAPI()
    app.include_router(documents.router, prefix="/api/v1")
    app.state.ingest = ingest
    register_exception_handlers(app)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client:
            response = await client.post(
                "/api/v1/documents", files={"file": ("annual.html", annual())}
            )
            body = response.json()["data"]
            assert response.status_code == 202 and body["embed_requested"] is True
            await asyncio.gather(*list(ingest._tasks.values()))
            await drain(indexing, facts)
            async with factory() as session:
                job = await session.get(IngestJob, uuid.UUID(body["job_id"]))
            state = (await client.get(f"/api/v1/documents/{job.doc_id}/processing")).json()["data"]
            assert state["parse"]["status"] == "succeeded"
            assert state["indexing"]["status"] == "paused_budget"
            assert state["facts"]["status"] == "succeeded" and not calls
            events = await client.get(f"/api/v1/indexing-jobs/{state['indexing']['job_id']}/events")
            assert events.json()["data"]["events"][-1]["event_type"] == "paused_budget"
    finally:
        await finish(ingest, indexing, facts)


async def test_registered_tasks_are_claimed_by_recovery_scanners(factory):
    ingest, indexing, facts, calls = setup(factory, indexing_poll_s=0.02)
    try:
        job = await submit_job(
            factory, data=annual(), filename="annual.html", embed=True, trace_id=None
        )
        ingest.start_recovery()
        indexing.start_recovery()
        async with asyncio.timeout(15):
            while True:
                async with factory() as session:
                    current = await session.get(IngestJob, job.job_id)
                    index = await session.scalar(select(IndexJob))
                    if (
                        current.status == JobStatus.SUCCEEDED
                        and index is not None
                        and index.status == "succeeded"
                    ):
                        break
                await asyncio.sleep(0.02)
        assert calls
    finally:
        await finish(ingest, indexing, facts)


async def test_paused_job_can_resume_with_more_budget_but_not_changed_chunks(factory):
    ingest, indexing, facts, calls = setup(factory, indexing_total_budget="0")
    try:
        _, job = await upload(ingest)
        await drain(indexing, facts)
        healthy, recovery, newfacts, recovered_calls = setup(factory)
        try:
            async with factory() as session:
                chunk = await session.scalar(select(Chunk))
                chunk.text += " changed"
                await session.commit()
            await recovery.resume(job.job_id)
            await drain(recovery, newfacts)
            async with factory() as session:
                assert (await session.get(IndexJob, job.job_id)).status == "failed"
            assert not calls and not recovered_calls
        finally:
            await finish(healthy, recovery, newfacts)
    finally:
        await finish(ingest, indexing, facts)


async def test_provider_success_before_write_failure_is_observable(factory, monkeypatch):
    from app.embed import jobs as index_module

    ingest, indexing, facts, calls = setup(factory)
    original = index_module.upsert_embeddings

    async def broken(*args, **kwargs):
        raise RuntimeError("fixture_db_write_failure")

    try:
        monkeypatch.setattr(index_module, "upsert_embeddings", broken)
        _, job = await upload(ingest)
        await drain(indexing, facts)
        async with factory() as session:
            batch = await session.scalar(select(IndexBatch))
            assert batch.state == "provider_succeeded" and batch.actual is not None
            assert (await session.get(IndexJob, job.job_id)).status == "failed"
            assert await session.scalar(select(func.count()).select_from(ChunkEmbedding)) == 0
        monkeypatch.setattr(index_module, "upsert_embeddings", original)
        await indexing.resume(job.job_id)
        await drain(indexing, facts)
        async with factory() as session:
            state = await session.get(IndexJob, job.job_id)
            assert state.status == "succeeded" and len(calls) == state.total + 1
    finally:
        await finish(ingest, indexing, facts)

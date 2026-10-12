"""P1 摄取任务的真实事务、HTTP/SSE、重放、失败续跑和旧 owner 写入防线。"""

import asyncio
import json
import uuid
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from anyio import CancelScope
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.routers.documents import _event_batch
from app.config.models import IngestSection
from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.ingest import Document, Table
from app.db.models.jobs import IngestEvent, IngestJob, JobStatus
from app.embed.client import EmbeddingClient
from app.errors import RunStateConflictError
from app.ingest.jobs import (
    IngestRuntime,
    OwnershipLostError,
    get_job,
    owned_job,
    retry_job,
    submit_job,
)
from app.ingest.models import BlockData, BlockKind, Extractor, ParseResult, SourceKind
from app.main import create_app
from tests.conftest import make_env

pytestmark = pytest.mark.integration
ROOT = Path(__file__).parents[2]
REAL_HTML = json.loads(
    (Path(__file__).parent / "fixtures/p1/jpm-rowspan-tail.json").read_text(encoding="utf-8")
)["html"].encode()


@pytest_asyncio.fixture
async def factory():
    """独立已提交 schema，支持后台线程/连接独立 commit；结束只删该随机 schema。"""
    url = EnvSettings().database_url
    schema = "p1_jobs_" + uuid.uuid4().hex
    admin = create_engine(url.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def embedding_client(*, fail_after=None, batch_size=32):
    calls = []

    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload["input"])
        if fail_after is not None and len(calls) > fail_after:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": index, "embedding": [1.0] + [0.0] * 1023}
                    for index in range(len(payload["input"]))
                ]
            },
        )

    client = EmbeddingClient(
        base_url="https://fixture.invalid",
        api_key="fixture_key",
        model="fixture/model",
        batch_size=batch_size,
        max_retries=0,
        transport=httpx.MockTransport(handler),
    )
    return client, calls


async def counts(factory):
    async with factory() as session:
        return [
            await session.scalar(select(func.count()).select_from(model))
            for model in (Document, Table, Chunk, ChunkEmbedding)
        ]


async def wait_job(client, job_id):
    async with asyncio.timeout(30):
        while True:
            result = (await client.get(f"/api/v1/ingest-jobs/{job_id}")).json()["data"]
            if result["status"] in {"succeeded", "failed"}:
                return result
            await asyncio.sleep(0.01)


async def test_http_real_source_store_preview_sse_and_replay(factory):
    app = create_app(
        make_env(), configure_logging=False, load_db_overrides=False, ingest_session_factory=factory
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
        ) as client,
    ):
        response = await client.post("/api/v1/documents", files={"file": ("jpm.htm", REAL_HTML)})
        assert response.status_code == 202
        job_id = response.json()["data"]["job_id"]
        job = await wait_job(client, job_id)
        assert job["status"] == "succeeded"
        assert job["progress"]["embed"]["state"] == "skipped"
        before = await counts(factory)
        response = await client.get(f"/api/v1/documents/{job['doc_id']}/tables")
        table = response.json()["data"]["tables"][0]
        assert table["grid"][2][6] == "Regulatory Minimum ratios(a)"
        assert "<table>" in table["html_preview"]
        stream = await client.get(f"/api/v1/ingest-events/{job_id}")
        ids = [int(line[4:]) for line in stream.text.splitlines() if line.startswith("id: ")]
        assert ids == list(range(1, job["last_event_id"] + 1))
        replay = await client.get(f"/api/v1/ingest-events/{job_id}", headers={"Last-Event-ID": "2"})
        replay_ids = [int(line[4:]) for line in replay.text.splitlines() if line.startswith("id: ")]
        assert replay_ids == ids[2:]
        response = await client.post("/api/v1/documents", files={"file": ("jpm.htm", REAL_HTML)})
        repeated = await wait_job(client, response.json()["data"]["job_id"])
        assert repeated["doc_id"] == job["doc_id"]
        assert await counts(factory) == before
        for cursor in ("wrong", "-1", str(job["last_event_id"] + 1)):
            invalid = await client.get(
                f"/api/v1/ingest-events/{job_id}", headers={"Last-Event-ID": cursor}
            )
            assert invalid.status_code == 422


async def test_active_file_identity_and_option_conflict(factory):
    kwargs = {"data": REAL_HTML, "filename": "jpm.htm", "embed": False, "trace_id": "fixture-trace"}
    first, second = await asyncio.gather(
        submit_job(factory, **kwargs), submit_job(factory, **kwargs)
    )
    assert first.job_id == second.job_id
    # RUN_4002（任务状态冲突）而不是 SYS_1001：冲突主体是**已有任务的状态**，
    # 不是这次请求的参数——换个请求体也修不好，要么等那个任务结束，要么用同样的
    # 向量化选项复用它。HTTP 状态仍是 409（2026-10-10 代码审查定的语义）。
    with pytest.raises(RunStateConflictError, match="向量化选项"):
        await submit_job(factory, **{**kwargs, "embed": True})
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(IngestJob)) == 1
        assert await session.scalar(select(func.count()).select_from(IngestEvent)) == 1


@pytest.mark.parametrize("batch_size", [7, 32])
async def test_embedding_partial_commit_retry_uses_real_persisted_watermark(factory, batch_size):
    data = "".join(
        json.loads(
            (Path(__file__).parent / f"fixtures/p1/msft-10k-{ordinal}.json").read_text(
                encoding="utf-8"
            )
        )["html"]
        for ordinal in (23, 25, 26)
    ).encode()
    job = await submit_job(
        factory, data=data, filename="aapl.htm", embed=True, trace_id="fixture-trace"
    )
    faulty, first_calls = embedding_client(fail_after=1, batch_size=batch_size)
    runtime = IngestRuntime(factory, IngestSection(), faulty)
    try:
        await runtime.run(job.job_id)
        failed = await get_job(factory, job.job_id)
        assert failed.status == JobStatus.FAILED
        before = await counts(factory)
        assert before[3] == batch_size and before[2] > batch_size
        resumed = await retry_job(factory, job.job_id)
        assert resumed.job_id != job.job_id and resumed.attempt == 2
        healthy, resumed_calls = embedding_client()
        try:
            await IngestRuntime(factory, IngestSection(), healthy).run(resumed.job_id)
        finally:
            await healthy.close()
        complete = await get_job(factory, resumed.job_id)
        after = await counts(factory)
        assert complete.status == JobStatus.SUCCEEDED
        assert complete.doc_id == failed.doc_id
        assert after[:3] == before[:3] and after[3] == after[2]
        assert sum(len(batch) for batch in resumed_calls) == before[2] - batch_size
        assert len(first_calls) == 2
        assert complete.progress["embed"]["processed"] == complete.progress["embed"]["total"]
    finally:
        await faulty.close()


async def test_running_job_recovers_and_stale_owner_cannot_write(factory):
    job = await submit_job(factory, data=REAL_HTML, filename="jpm.htm", embed=False, trace_id=None)
    async with factory() as session:
        stored = await session.get(IngestJob, job.job_id)
        stored.status = JobStatus.RUNNING
        stored.owner_token = "dead-process"
        await session.commit()
    client, _ = embedding_client()
    try:
        await IngestRuntime(factory, IngestSection(), client).run(job.job_id)
        complete = await get_job(factory, job.job_id)
        assert complete.status == JobStatus.SUCCEEDED and complete.attempt == 2
        async with factory() as session:
            with pytest.raises(OwnershipLostError):
                await owned_job(session, job.job_id, "dead-process")
        runner = IngestRuntime(factory, IngestSection(), client)
        with pytest.raises(OwnershipLostError, match="已结束"):
            await runner._report_page(job.job_id, complete.owner_token, 100, 100)
        await runner.close()
        with pytest.raises(OwnershipLostError, match="已关闭"):
            await runner._report_page(job.job_id, complete.owner_token, 100, 100)
    finally:
        await client.close()


async def test_missing_or_tampered_persisted_input_fails_explicitly(factory):
    job = await submit_job(factory, data=REAL_HTML, filename="jpm.htm", embed=False, trace_id=None)
    async with factory() as session:
        stored = await session.get(IngestJob, job.job_id)
        stored.source_data = b"tampered"
        await session.commit()
    client, _ = embedding_client()
    try:
        await IngestRuntime(factory, IngestSection(), client).run(job.job_id)
        failed = await get_job(factory, job.job_id)
        assert failed.status == JobStatus.FAILED and failed.doc_id is None
        assert (await counts(factory))[0] == 0
    finally:
        await client.close()


async def test_sse_disconnect_during_read_keeps_database_cleanup(factory, caplog):
    job = await submit_job(factory, data=REAL_HTML, filename="jpm.htm", embed=False, trace_id=None)
    client, _ = embedding_client()
    completed = False
    with CancelScope() as disconnect:

        class DisconnectSession(AsyncSession):
            async def get(self, *args, **kwargs):
                result = await super().get(*args, **kwargs)
                disconnect.cancel()
                return result

        canceling = async_sessionmaker(
            factory.kw["bind"], class_=DisconnectSession, expire_on_commit=False, autoflush=False
        )
        runtime = IngestRuntime(canceling, IngestSection(), client)
        events, state = await _event_batch(runtime, job.job_id, 0)
        completed = state.job_id == job.job_id and [event.event_id for event in events] == [1]
    try:
        assert completed, "disconnect must allow the read transaction to close before cancellation"
        assert "Exception terminating connection" not in caplog.text
        assert await get_job(factory, job.job_id) is not None
    finally:
        await client.close()


async def test_figure_only_result_fails_without_persisting_unsearchable_document(factory):
    job = await submit_job(
        factory, data=REAL_HTML, filename="image.pdf", embed=False, trace_id=None
    )

    def decorative_parser(*args, **kwargs):
        return ParseResult(
            source_kind=SourceKind.NATIVE_PDF,
            extractor=Extractor.PDF_LINES,
            blocks=[BlockData(BlockKind.FIGURE, 0, page_no=1)],
        )

    client, _ = embedding_client()
    try:
        await IngestRuntime(factory, IngestSection(), client, parser=decorative_parser).run(
            job.job_id
        )
        failed = await get_job(factory, job.job_id)
        assert failed.status == JobStatus.FAILED and failed.doc_id is None
        assert (await counts(factory))[0] == 0
    finally:
        await client.close()

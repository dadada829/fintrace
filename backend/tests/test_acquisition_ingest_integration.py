"""ADR-0072 per-job policy, atomic handoff and document-version integration."""

import importlib.util
from pathlib import Path
from typing import cast

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, inspect, select, text

from app.config.models import IngestSection
from app.db.models.ingest import Document
from app.db.models.jobs import IngestEvent, IngestJob, JobStatus, ProcessingPolicy
from app.embed.jobs import IndexRuntime
from app.errors import RunStateConflictError, ValidationError
from app.facts.production import FactProductionRuntime
from app.ingest.jobs import IngestRuntime, get_job, register_job, retry_job, submit_job
from tests.test_ingest_jobs_integration import REAL_HTML, embedding_client
from tests.test_ingest_jobs_integration import factory as factory

pytestmark = pytest.mark.integration


class MustNotProcess:
    def __getattr__(self, name):
        raise AssertionError(f"parse_only task reached automatic processing: {name}")


async def run_shared(factory, job):
    client, calls = embedding_client()
    runtime = IngestRuntime(
        factory,
        IngestSection(auto_facts_enabled=True, auto_embed_enabled=True),
        client,
        facts=cast(FactProductionRuntime, MustNotProcess()),
        indexing=cast(IndexRuntime, MustNotProcess()),
    )
    try:
        await runtime.run(job.job_id)
    finally:
        await runtime.close()
        await client.close()
    assert calls == []
    return await get_job(factory, job.job_id)


async def parse_job(factory, data=REAL_HTML, **extra):
    return await submit_job(
        factory,
        data=data,
        filename="annual.htm",
        embed=False,
        trace_id="acquisition-test",
        processing_policy=ProcessingPolicy.PARSE_ONLY,
        **extra,
    )


async def test_shared_runtime_recovery_respects_persisted_policy(factory):
    job = await parse_job(factory)
    async with factory() as session:
        stored = await session.get(IngestJob, job.job_id)
        stored.status = JobStatus.RUNNING
        stored.owner_token = "prior-worker"
        await session.commit()
    complete = await run_shared(factory, job)
    assert complete.status == JobStatus.SUCCEEDED and complete.attempt == 2
    assert complete.doc_id and complete.processing_policy == ProcessingPolicy.PARSE_ONLY
    assert "facts" not in complete.progress and "indexing" not in complete.progress
    # 再次提交已存在文档也不能因共享 runtime 自动补产事实。
    repeated = await run_shared(factory, await parse_job(factory))
    assert repeated.status == JobStatus.SUCCEEDED and repeated.doc_id == complete.doc_id


async def test_transaction_rollback_removes_job_and_queued_event(factory):
    async with factory() as session:
        await register_job(
            session,
            data=REAL_HTML,
            filename="annual.htm",
            embed=False,
            trace_id=None,
            processing_policy=ProcessingPolicy.PARSE_ONLY,
        )
        await session.rollback()
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(IngestJob)) == 0
        assert await session.scalar(select(func.count()).select_from(IngestEvent)) == 0


async def test_policy_conflicts_do_not_reuse_active_upload_job(factory):
    upload = await submit_job(factory, data=REAL_HTML, filename="a.htm", embed=False, trace_id=None)
    with pytest.raises(RunStateConflictError, match="处理策略"):
        await parse_job(factory)
    with pytest.raises(ValidationError, match="仅解析"):
        await submit_job(
            factory,
            data=REAL_HTML,
            filename="a.htm",
            embed=True,
            trace_id=None,
            processing_policy=ProcessingPolicy.PARSE_ONLY,
        )
    assert (await get_job(factory, upload.job_id)).processing_policy == ProcessingPolicy.UPLOAD


async def test_revision_context_survives_retry_and_reaches_store(factory):
    first = await run_shared(factory, await parse_job(factory))
    revised_data = REAL_HTML + b"<!-- isolated synthetic revised document -->"
    second = await parse_job(factory, revised_data, supersedes_id=first.doc_id)
    async with factory() as session:
        stored = await session.get(IngestJob, second.job_id)
        stored.status = JobStatus.FAILED
        await session.commit()
    retried = await retry_job(factory, second.job_id)
    assert retried.supersedes_id == first.doc_id
    assert retried.processing_policy == ProcessingPolicy.PARSE_ONLY
    done = await run_shared(factory, retried)
    assert done.status == JobStatus.SUCCEEDED
    async with factory() as session:
        revised = await session.get(Document, done.doc_id)
        assert revised.supersedes_id == first.doc_id and revised.version == 2


async def test_nested_duplicate_registration_preserves_outer_transaction(factory):
    first = await parse_job(factory)
    async with factory() as session:
        active = await session.get(IngestJob, first.job_id)
        active.error = "outer transaction marker"
        same = await register_job(
            session,
            data=REAL_HTML,
            filename="annual.htm",
            embed=False,
            trace_id=None,
            processing_policy=ProcessingPolicy.PARSE_ONLY,
        )
        assert same.job_id == first.job_id
        await session.commit()
    assert (await get_job(factory, first.job_id)).error == "outer transaction marker"


async def test_processing_migration_roundtrip_preserves_existing_upload(factory):
    path = (
        Path(__file__).parents[1] / "migrations/versions/20261108_2000_acquisition_ingest_policy.py"
    )
    spec = importlib.util.spec_from_file_location("acquisition_ingest_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    old = await submit_job(factory, data=REAL_HTML, filename="old.htm", embed=False, trace_id=None)
    async with factory() as session:
        connection = await session.connection()

        def migrate(conn):
            schema = conn.scalar(text("SELECT current_schema()"))
            assert schema.startswith("p1_jobs_") and schema != "public"
            context = MigrationContext.configure(conn, opts={"target_metadata": IngestJob.metadata})
            with Operations.context(context):
                migration.downgrade()
                assert "processing_policy" not in {
                    c["name"] for c in inspect(conn).get_columns("ingest_jobs", schema=schema)
                }
                migration.upgrade()
            columns = {c["name"] for c in inspect(conn).get_columns("ingest_jobs", schema=schema)}
            assert {"processing_policy", "supersedes_id"} <= columns

        await connection.run_sync(migrate)
        await session.commit()
    preserved = await get_job(factory, old.job_id)
    assert preserved.processing_policy == ProcessingPolicy.UPLOAD
    assert preserved.supersedes_id is None
    await parse_job(factory, REAL_HTML + b"<!-- isolated policy rollback check -->")
    async with factory() as session:
        connection = await session.connection()

        def reject_loss(conn):
            with (
                Operations.context(MigrationContext.configure(conn)),
                pytest.raises(RuntimeError, match="持久契约"),
            ):
                migration.downgrade()

        await connection.run_sync(reject_loss)

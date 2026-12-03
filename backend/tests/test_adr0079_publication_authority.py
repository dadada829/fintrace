"""Serialize the M1 publication candidate against real PostgreSQL authority rows."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, text, update

from app.api.product_access import AccessEntry, allowed_documents, lock_allowed_documents
from app.conversations.schemas import SubmitTurn
from app.conversations.turns import ConversationTurns
from app.db.base import Base
from app.db.models.acquisition import AcquisitionJob, ReportDisclosure, ReportDocumentBinding
from app.db.models.governance import GovernancePrincipal
from app.db.models.index_jobs import ProductUpload
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.db.models.runs import Run
from app.errors import ForbiddenError
from tests.test_acquisition_source import make_store  # noqa: F401
from tests.test_adr0079_publication import _noop, _prepare, _stored, memory_flow  # noqa: F401
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration


async def _install_authority(factory, doc_id, authority, source):
    tables = [
        GovernancePrincipal.__table__,
        Run.__table__,
        ReportDisclosure.__table__,
        ReportDocumentBinding.__table__,
        AcquisitionJob.__table__,
        ProductUpload.__table__,
    ]
    async with factory.begin() as db:
        connection = await db.connection()
        await connection.run_sync(lambda sync_db: Base.metadata.create_all(sync_db, tables=tables))
        entry = AccessEntry(principal="alice", token_sha256="0" * 64)
        if authority == "document":
            entry.doc_ids = [doc_id]
            mutation = (
                update(Document)
                .where(Document.doc_id == doc_id)
                .values(version=Document.version + 1)
            )
        elif authority == "upload":
            job = await db.scalar(select(IngestJob.job_id).where(IngestJob.doc_id == doc_id))
            assert job is not None
            db.add(ProductUpload(principal=entry.principal, job_id=job))
            mutation = delete(ProductUpload).where(
                ProductUpload.principal == entry.principal,
                ProductUpload.job_id == job,
            )
        else:
            run_id, disclosure_id, binding_id, acquisition_id = (uuid4() for _ in range(4))
            document = await db.get(Document, doc_id)
            assert document is not None
            db.add_all(
                [
                    Run(
                        run_id=run_id,
                        kind="report_acquisition",
                        execution_config={
                            "action_registry_version": "fixture",
                            "source_manifest_file": str(source.path),
                            "source_manifest_sha256": source.expected_sha256,
                            "source_deployment_id": source.manifest.deployment_id,
                        },
                        budget_limits={"tokens": 0, "tool_calls": 0, "replans": 0},
                    ),
                    ReportDisclosure(
                        disclosure_id=disclosure_id,
                        source_id="fixture",
                        candidate_id="candidate",
                        attachment_id="report",
                        source_record_sha256="a" * 64,
                        candidate={},
                        observed_at=datetime.now(UTC),
                    ),
                ]
            )
            await db.flush()
            db.add(
                ReportDocumentBinding(
                    binding_id=binding_id,
                    disclosure_id=disclosure_id,
                    file_sha256=document.file_hash,
                    byte_count=document.byte_size,
                    doc_id=doc_id,
                    download_receipt={},
                    status="content_verified",
                    verification={"fixture": True},
                )
            )
            await db.flush()
            db.add(
                AcquisitionJob(
                    acquisition_id=acquisition_id,
                    creator=entry.principal,
                    request_id=uuid4(),
                    request_sha256="b" * 64,
                    run_id=run_id,
                    intent={},
                    source_policy={},
                    issuer_record={},
                    stage="completed",
                    binding_id=binding_id,
                    access_granted=True,
                )
            )
            mutation = (
                update(AcquisitionJob)
                .where(
                    AcquisitionJob.acquisition_id == acquisition_id,
                )
                .values(access_granted=False)
            )
    return entry, mutation


async def _wait_for_blocker(factory, waiting, blocking):
    async with asyncio.timeout(5), factory() as db:
        while blocking not in await db.scalar(  # noqa: ASYNC110 - query actual PostgreSQL locks
            text("SELECT pg_blocking_pids(:pid)"), {"pid": waiting}
        ):
            await asyncio.sleep(0.01)


@pytest.mark.parametrize("authority", ["document", "upload", "acquisition"])
@pytest.mark.parametrize("publisher_first", [False, True])
async def test_authority_write_and_publication_have_a_database_order(
    memory_flow,  # noqa: F811
    make_store,  # noqa: F811
    monkeypatch,
    authority,
    publisher_first,
):
    original, writes, execute, first, doc_id, _ = memory_flow
    factory = original.factory
    entry, mutation = await _install_authority(factory, doc_id, authority, make_store())

    async def authorize(db):
        return await allowed_documents(factory, entry, db=db)

    async def lock_authorize(db, doc_ids):
        return await lock_allowed_documents(db, entry, doc_ids)

    flow = ConversationTurns(
        factory,
        entry.principal,
        original.config,
        authorize,
        memory_writes=writes,
        publication_authorize=lock_authorize,
    )
    loop = asyncio.get_running_loop()
    publisher_pid, writer_pid = loop.create_future(), loop.create_future()
    locked, changed = asyncio.Event(), asyncio.Event()
    release_publisher, release_writer = asyncio.Event(), asyncio.Event()
    check_sources = flow._check_sources

    async def inspect_publication(db, admitted, *, publishing=False):
        if publishing:
            publisher_pid.set_result(await db.scalar(text("SELECT pg_backend_pid()")))
        await check_sources(db, admitted, publishing=publishing)
        if publishing:
            locked.set()
            if publisher_first:
                await release_publisher.wait()

    monkeypatch.setattr(flow, "_check_sources", inspect_publication)

    async def mutate():
        async with factory.begin() as db:
            writer_pid.set_result(await db.scalar(text("SELECT pg_backend_pid()")))
            result = await db.execute(mutation)
            assert result.rowcount == 1
            changed.set()
            if not publisher_first:
                await release_writer.wait()

    body = SubmitTurn.model_validate(intent("第一家公司 2025年营收是多少", version=1))
    prepare = _prepare(flow, writes, _noop)

    async def submit():
        return await flow.submit(
            writes.session_id, body, execute=execute, budget_seconds=20, prepare=prepare
        )

    pending = admin = None
    try:
        async with asyncio.timeout(12):
            if publisher_first:
                pending = asyncio.create_task(submit())
                await locked.wait()
                admin = asyncio.create_task(mutate())
                await _wait_for_blocker(factory, await writer_pid, await publisher_pid)
            else:
                admin = asyncio.create_task(mutate())
                await changed.wait()
                pending = asyncio.create_task(submit())
                await _wait_for_blocker(factory, await publisher_pid, await writer_pid)
    finally:
        release_publisher.set()
        release_writer.set()
        outcomes = await asyncio.gather(
            *(task for task in (pending, admin) if task), return_exceptions=True
        )

    published, mutation_outcome = outcomes
    assert mutation_outcome is None
    row, turn, focuses, questions, calls = await _stored(flow, writes)
    assert row.context_version == 2 and questions == 2 and calls == 0
    assert len(focuses) == 1 and focuses[0].focus_id == first.turn_id
    if publisher_first:
        assert published.execution_status == "completed"
        assert turn.answer_snapshot is not None and turn.memory_focus is not None
        assert focuses[0].last_seq == 2
        replay = await submit()
        assert replay.content_hidden and replay.answer is None
    else:
        assert isinstance(published, ForbiddenError)
        assert turn.execution_status == "failed" and turn.error_code == "scope_revoked"
        assert turn.answer_snapshot is None and turn.memory_focus is None
        assert focuses[0].last_seq == 1

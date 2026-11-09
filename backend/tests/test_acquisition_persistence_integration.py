"""ADR-0072 WP02: real transactions; explicitly synthetic, offline actions.

These tests exercise persistence and execution routing, not official acquisition
or G1/G2 acceptance. Official source observations have separate evidence.
"""

import asyncio
import importlib.util
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import cast

import pytest
import pytest_asyncio
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import func, inspect, select, text

from app.acquisition.contracts import (
    AcquisitionRequest,
    Candidate,
    DiscoveryResult,
    IssuerKey,
    IssuerRecord,
    SourcePolicy,
)
from app.acquisition.repository import (
    OPERATIONS,
    bind_download,
    create_acquisition,
    get_acquisition,
    handoff_locked,
    handoff_to_ingest,
    locked_acquisition,
    save_discovery,
)
from app.acquisition.runtime import AcquisitionRuntime
from app.acquisition.tools import SearchReportsInput
from app.config.models import RunsSection
from app.db.models.acquisition import AcquisitionJob, ReportDisclosure, ReportDocumentBinding
from app.db.models.governance import ToolCall, ToolCallStatus
from app.db.models.jobs import IngestJob, JobStatus, ProcessingPolicy
from app.db.models.runs import BudgetDimension, Run, RunStatus, StepStatus
from app.errors import NotFoundError, RunStateConflictError
from app.ingest.store import content_hash
from app.mcp.client import McpCallResult, McpClientPool
from app.runs import repository as core
from app.runs.actions import ActionRegistry, NoopAction, registry_version
from app.runs.worker import RunWorker
from tests.p6_support import seed_principal
from tests.test_acquisition_ingest_integration import parse_job, run_shared
from tests.test_ingest_jobs_integration import REAL_HTML

pytestmark = pytest.mark.integration
ISSUER = IssuerKey(namespace="cn-sse", value="600519")
POLICY = SourcePolicy(qualification_reference="isolated-synthetic-wp02-test")


@pytest_asyncio.fixture
async def factory(p6_factory):
    return p6_factory


class SyntheticAction(NoopAction):
    """Explicit offline provider action, never used by product assembly."""

    def __init__(self, operation, profile):
        self.operation = operation
        self.execution_fingerprint = "isolated-synthetic:" + profile

    def estimate_worst_case(self, canonical_args):
        return {BudgetDimension.TOKENS: Decimal(0), BudgetDimension.TOOL_CALLS: Decimal(1)}


def offline_registry(profile="acquisition"):
    return ActionRegistry([SyntheticAction(op, profile) for _stage, op in OPERATIONS])


async def accept(factory, *, request=None, registry=None, creator="product-user", hook=None):
    principal = await seed_principal(factory)
    request = request or AcquisitionRequest(
        request_id=uuid.uuid4(), issuer=ISSUER, fiscal_year=2024
    )
    issuer = IssuerRecord(
        issuer=ISSUER,
        name="synthetic issuer",
        org_id="gssh-synthetic",
        observed_at=datetime.now(UTC),
        source_record_sha256="0" * 64,
    )

    async def synthetic_binding(session, run, step):
        # Only persistence tests omit P6; product assembly must bind a real
        # Gateway call. This callback represents no external activity.
        if hook is not None:
            await hook(session, run, step)

    return await create_acquisition(
        factory,
        creator=creator,
        principal=principal,
        request=request,
        policy=POLICY,
        issuer=issuer,
        registry=registry or offline_registry(),
        execution_config={"lease_ttl_s": 60},
        on_create=synthetic_binding,
    )


async def claim(factory, job, instance="wp02-worker"):
    claimed = await core.claim_run(
        factory,
        job.run_id,
        worker_instance=instance,
        lease_ttl_s=60,
        include_acquisitions=True,
    )
    assert claimed is not None
    return {"worker_instance": instance, "fencing_token": claimed[0]}


async def prepared(factory):
    job = await accept(factory)
    owner = await claim(factory, job)
    candidate = Candidate(
        candidate_id="synthetic-announcement",
        attachment_id="finalpage/synthetic/report.htm",
        issuer=ISSUER,
        org_id="gssh-synthetic",
        title="2024年年度报告",
        fiscal_year=2024,
        report_type="annual_full",
        language="zh",
        disclosed_at=datetime(2025, 4, 1, tzinfo=UTC),
        observed_at=datetime.now(UTC),
        revision_kind="original",
        source_record_sha256="1" * 64,
        evidence_ref="isolated-synthetic-metadata.json",
    )
    result = DiscoveryResult(
        candidates=(candidate,),
        coverage_complete=True,
        pages=1,
        http_requests=0,
        observed_at=datetime.now(UTC),
        evidence_refs=(candidate.evidence_ref,),
    )
    await save_discovery(factory, job.acquisition_id, result, owner=owner)
    binding = await bind_download(
        factory,
        job.acquisition_id,
        candidate,
        file_sha256=content_hash(REAL_HTML),
        byte_count=len(REAL_HTML),
        receipt={"kind": "isolated-synthetic-offline-input"},
        owner=owner,
    )
    return job, owner, binding


async def test_request_replay_freezes_cutoff_and_rejects_changes(factory):
    request = AcquisitionRequest(request_id=uuid.uuid4(), issuer=ISSUER, fiscal_year=2024)
    one = await accept(factory, request=request)
    replay = await accept(factory, request=request)
    assert (one.acquisition_id, one.run_id, one.intent) == (
        replay.acquisition_id,
        replay.run_id,
        replay.intent,
    )
    with pytest.raises(RunStateConflictError, match="参数"):
        await accept(factory, request=request.model_copy(update={"fiscal_year": 2023}))
    with pytest.raises(NotFoundError):
        await get_acquisition(factory, one.acquisition_id, creator="another-user")
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(Run)) == 1


async def test_source_task_identity_is_acquisition_scoped_across_creators(factory):
    request = AcquisitionRequest(request_id=uuid.uuid4(), issuer=ISSUER, fiscal_year=2024)
    one = await accept(factory, request=request, creator="creator-one")
    two = await accept(factory, request=request, creator="creator-two")
    assert one.acquisition_id != two.acquisition_id
    async with factory() as session:
        for job in (one, two):
            step = await session.scalar(
                select(core.RunStep).where(
                    core.RunStep.run_id == job.run_id, core.RunStep.step_seq == 0
                )
            )
            wire = SearchReportsInput.model_validate(step.canonical_args["input"])
            assert wire.acquisition_id == str(job.acquisition_id)
            assert wire.intent.request_id == request.request_id


async def test_concurrent_same_request_creates_one_run(factory):
    # Seed before concurrent acceptance, so account setup is not the race under test.
    principal = await seed_principal(factory)
    request = AcquisitionRequest(request_id=uuid.uuid4(), issuer=ISSUER, fiscal_year=2024)
    issuer = IssuerRecord(
        issuer=ISSUER,
        name="synthetic",
        org_id="gssh-synthetic",
        observed_at=datetime.now(UTC),
        source_record_sha256="0" * 64,
    )

    async def no_network_binding(session, run, step):
        pass

    async def create():
        return await create_acquisition(
            factory,
            creator="user",
            principal=principal,
            request=request,
            policy=POLICY,
            issuer=issuer,
            registry=offline_registry(),
            execution_config={},
            on_create=no_network_binding,
        )

    jobs = await asyncio.gather(create(), create(), create(), return_exceptions=True)
    assert not any(isinstance(job, BaseException) for job in jobs), jobs
    assert len({j.acquisition_id for j in jobs}) == len({j.run_id for j in jobs}) == 1


async def test_registration_failure_rolls_back_run_and_acquisition(factory):
    async def fail(session, run, step):
        raise RuntimeError("synthetic registration failure")

    with pytest.raises(RuntimeError, match="registration"):
        await accept(factory, hook=fail)
    async with factory() as session:
        for model in (Run, AcquisitionJob, core.RunStep, core.RunEvent):
            assert await session.scalar(select(func.count()).select_from(model)) == 0


async def test_atomic_handoff_replays_exact_job_and_retains_retry_history(factory):
    job, owner, _binding = await prepared(factory)
    first = await handoff_to_ingest(factory, job.acquisition_id, data=REAL_HTML, owner=owner)
    # A recovered handoff reads the durable association before needing staging.
    repeated = await handoff_to_ingest(factory, job.acquisition_id, owner=owner)
    assert first.job_id == repeated.job_id
    assert first.processing_policy == ProcessingPolicy.PARSE_ONLY and not first.embed_requested
    async with factory() as session:
        stored = await session.get(IngestJob, first.job_id)
        stored.status = JobStatus.FAILED
        await session.commit()
    unchanged = await handoff_to_ingest(factory, job.acquisition_id, data=REAL_HTML, owner=owner)
    assert unchanged.job_id == first.job_id
    successor = await handoff_to_ingest(
        factory,
        job.acquisition_id,
        data=REAL_HTML,
        owner=owner,
        retry_failed=True,
    )
    saved = await get_acquisition(factory, job.acquisition_id, creator=job.creator)
    assert saved.ingest_job_id == successor.job_id != first.job_id
    assert successor.attempt == 2
    assert [a["ingest_job_id"] for a in saved.handoff_history] == [
        str(first.job_id),
        str(successor.job_id),
    ]
    assert not saved.access_granted


async def test_outer_rollback_removes_handoff_association_job_and_event(factory):
    job, owner, _binding = await prepared(factory)
    before = await core.list_events(factory, job.run_id, after=0)
    async with factory() as session:
        run, locked = await locked_acquisition(session, job.acquisition_id, owner=owner)
        await handoff_locked(session, run, locked, data=REAL_HTML)
        await session.rollback()
    saved = await get_acquisition(factory, job.acquisition_id, creator=job.creator)
    assert saved.ingest_job_id is None and saved.handoff_history == []
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(IngestJob)) == 0
    assert len(await core.list_events(factory, job.run_id, after=0)) == len(before)


async def test_existing_document_handoff_has_no_manufactured_ingest_job(factory):
    existing = await run_shared(factory, await parse_job(factory))
    job, owner, binding = await prepared(factory)
    assert await handoff_to_ingest(factory, job.acquisition_id, data=REAL_HTML, owner=owner) is None
    assert await handoff_to_ingest(factory, job.acquisition_id, data=REAL_HTML, owner=owner) is None
    saved = await get_acquisition(factory, job.acquisition_id, creator=job.creator)
    async with factory() as session:
        bound = await session.get(ReportDocumentBinding, binding.binding_id)
        assert bound.doc_id == existing.doc_id and bound.status == "bytes_verified"
        assert await session.scalar(select(func.count()).select_from(IngestJob)) == 1
    assert saved.ingest_job_id is None and saved.stage == "content_verification"
    assert len(saved.handoff_history) == 1 and not saved.access_granted


async def test_later_observation_of_same_metadata_keeps_binding_replayable(factory):
    _first, _owner, _binding = await prepared(factory)
    second, owner, binding = await prepared(factory)
    saved = await get_acquisition(factory, second.acquisition_id, creator=second.creator)
    candidate = DiscoveryResult.model_validate(saved.discovery).candidates[0]
    repeated = await bind_download(
        factory,
        second.acquisition_id,
        candidate,
        file_sha256=content_hash(REAL_HTML),
        byte_count=len(REAL_HTML),
        receipt={"kind": "isolated-synthetic-offline-input"},
        owner=owner,
    )
    assert repeated.binding_id == binding.binding_id
    async with factory() as session:
        assert await session.scalar(select(func.count()).select_from(ReportDisclosure)) == 1
        assert await session.scalar(select(func.count()).select_from(ReportDocumentBinding)) == 2


async def test_failed_handoff_can_explicitly_reuse_later_existing_document(factory):
    job, owner, _binding = await prepared(factory)
    first = await handoff_to_ingest(factory, job.acquisition_id, data=REAL_HTML, owner=owner)
    async with factory() as session:
        stored = await session.get(IngestJob, first.job_id)
        stored.status = JobStatus.FAILED
        await session.commit()
    existing = await run_shared(factory, await parse_job(factory))
    assert (
        await handoff_to_ingest(factory, job.acquisition_id, owner=owner, retry_failed=True) is None
    )
    assert await handoff_to_ingest(factory, job.acquisition_id, owner=owner) is None
    saved = await get_acquisition(factory, job.acquisition_id, creator=job.creator)
    assert saved.ingest_job_id is None
    assert saved.handoff_history[0]["ingest_job_id"] == str(first.job_id)
    assert saved.handoff_history[1]["doc_id"] == str(existing.doc_id)


async def test_worker_keeps_same_operation_in_separate_concurrent_profiles(factory, tmp_path):
    acquisition_registry = offline_registry()
    legacy_registry = ActionRegistry([SyntheticAction("p6.tool@1", "legacy")])
    job = await accept(factory, registry=acquisition_registry)
    legacy = await core.create_run(
        factory,
        kind="linear_audit",
        plan=[core.PlanStep(logical_step_id="legacy", operation="p6.tool@1", canonical_args={})],
        budget_limits={"tokens": "1000", "tool_calls": "1", "replans": "0"},
        execution_config={"action_registry_version": registry_version(legacy_registry)},
    )
    assert job.run_id not in await core.list_claimable_run_ids(factory)
    assert (
        await core.claim_run(factory, job.run_id, worker_instance="legacy", lease_ttl_s=60) is None
    )
    worker = RunWorker(
        factory,
        registry=legacy_registry,
        acquisition_registry=acquisition_registry,
        provider_root=str(tmp_path / "synthetic-provider"),
        instance_id="dual-worker",
    )
    acquisition_owner = await claim(factory, job, worker.instance_id)
    legacy_owner = await core.claim_run(
        factory, legacy.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    await asyncio.gather(
        worker.execute_run(job.run_id, acquisition_owner["fencing_token"]),
        worker.execute_run(legacy.run_id, legacy_owner[0]),
    )
    for run_id in (job.run_id, legacy.run_id):
        assert (await core.get_run(factory, run_id)).status == RunStatus.SUCCEEDED
        assert all(s.status == StepStatus.SUCCEEDED for s in await core.list_steps(factory, run_id))
    assert worker._registry is legacy_registry


class OfflineDiscoveryClient:
    """WP02 transport substitute; produces no official observation or network usage."""

    def __init__(self):
        self.calls = []

    async def ensure(self):
        return self

    async def close(self):
        pass

    async def call_tool(self, tool, arguments, *, request_fingerprint, call_id):
        self.calls.append((tool, arguments))
        return McpCallResult(
            structured={
                "ok": True,
                "tool": tool,
                "request_fingerprint": request_fingerprint,
                "result": {"kind": "isolated-synthetic-discovery", "http_requests": 0},
                "usage": {"tokens": 0, "tool_calls": 1},
                "receipt": {"call_id": call_id, "request_fingerprint": request_fingerprint},
            },
            content_text="isolated synthetic result",
            is_error=False,
            raw={},
        )


async def test_runtime_binds_p6_call_atomically_and_worker_uses_its_gateway(factory, tmp_path):
    principal = await seed_principal(factory)
    client = OfflineDiscoveryClient()
    runtime = AcquisitionRuntime(
        factory,
        policy=POLICY,
        client=cast(McpClientPool, client),
        actions=[SyntheticAction(op, "local") for stage, op in OPERATIONS if stage != "discover"],
        runs_config=RunsSection(),
    )
    await runtime.start()
    try:
        request = AcquisitionRequest(request_id=uuid.uuid4(), issuer=ISSUER, fiscal_year=2024)
        issuer = IssuerRecord(
            issuer=ISSUER,
            name="synthetic",
            org_id="gssh-synthetic",
            observed_at=datetime.now(UTC),
            source_record_sha256="0" * 64,
        )
        job = await runtime.create_request(
            creator="product-user", principal=principal, request=request, issuer=issuer
        )
        replay = await runtime.create_request(
            creator="product-user", principal=principal, request=request, issuer=issuer
        )
        assert job.acquisition_id == replay.acquisition_id and client.calls == []
        async with factory() as session:
            calls = (
                await session.scalars(select(ToolCall).where(ToolCall.run_id == job.run_id))
            ).all()
            assert len(calls) == 1 and calls[0].tool == "search_reports"
            assert calls[0].principal_id == principal.principal_id != job.creator
        worker = RunWorker(
            factory,
            acquisition_registry=runtime.registry,
            instance_id="acquisition-runtime-worker",
            provider_root=str(tmp_path / "synthetic-provider"),
        )
        owner = await claim(factory, job, worker.instance_id)
        await worker.execute_run(job.run_id, owner["fencing_token"])
        assert len(client.calls) == 1 and client.calls[0][0] == "search_reports"
        async with factory() as session:
            call = (
                await session.scalars(select(ToolCall).where(ToolCall.run_id == job.run_id))
            ).one()
            assert call.status == ToolCallStatus.SUCCEEDED
        saved = await get_acquisition(factory, job.acquisition_id, creator=job.creator)
        # Offline scaffolding success cannot publish content or access.
        assert not saved.access_granted and saved.stage == "accepted"
    finally:
        await runtime.close()


async def test_acquisition_schema_migration_roundtrip(factory):
    path = Path(__file__).parents[1] / "migrations/versions/20261108_2100_report_acquisition.py"
    spec = importlib.util.spec_from_file_location("acquisition_domain_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    confirmation_spec = importlib.util.spec_from_file_location(
        "acquisition_confirmation_migration",
        path.with_name("20261109_1200_acquisition_confirmation.py"),
    )
    confirmation_migration = importlib.util.module_from_spec(confirmation_spec)
    confirmation_spec.loader.exec_module(confirmation_migration)
    async with factory() as session:
        connection = await session.connection()

        def migrate(conn):
            schema = conn.scalar(text("SELECT current_schema()"))
            assert schema.startswith("p6_test_")
            with Operations.context(
                MigrationContext.configure(conn, opts={"target_metadata": Run.metadata})
            ):
                confirmation_migration.downgrade()
                migration.downgrade()
                migration.upgrade()
                confirmation_migration.upgrade()
            tables = set(inspect(conn).get_table_names(schema=schema))
            assert {"acquisition_jobs", "report_disclosures", "report_document_bindings"} <= tables

        await connection.run_sync(migrate)
        await session.commit()
    job = await accept(factory)
    assert (
        await get_acquisition(factory, job.acquisition_id, creator=job.creator)
    ).intent == job.intent
    async with factory() as session:
        connection = await session.connection()

        def reject_loss(conn):
            with (
                Operations.context(MigrationContext.configure(conn)),
                pytest.raises(RuntimeError, match="持久契约"),
            ):
                migration.downgrade()

        await connection.run_sync(reject_loss)

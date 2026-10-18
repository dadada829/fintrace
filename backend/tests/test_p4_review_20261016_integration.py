"""2026-10-16 P4 复审的真实 PostgreSQL 回归；所有写入限定在随机 schema。"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import RunsSection
from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.runs import RunStatus, StepStatus
from app.main import create_app
from app.runs import repository
from app.runs.actions import (
    ActionOutcome,
    ActionRegistry,
    NoopAction,
    OutcomeKind,
    registry_version,
)
from app.runs.worker import RunWorker
from tests.conftest import make_config_file

pytestmark = pytest.mark.integration
LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}


@pytest_asyncio.fixture
async def factory():
    url = EnvSettings().database_url
    schema = "p4_review_20261016_" + uuid.uuid4().hex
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


async def _create(factory, *, registry=None, config=None):
    return await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id="s",
                operation="fake.noop@1",
                canonical_args={"max_tokens": 5, "actual_tokens": 5},
            )
        ],
        budget_limits=LIMITS,
        execution_config=config
        or {"action_registry_version": registry_version(registry or ActionRegistry())},
    )


async def test_api_rejects_invalid_inputs_without_residue_and_freezes_suspect(factory, tmp_path):
    settings = EnvSettings()
    config = make_config_file(
        tmp_path,
        runs=RunsSection(suspect_after_missed_heartbeats=1).model_dump(),
    )
    app = create_app(
        settings,
        config=ConfigManager(settings, file_config=config),
        configure_logging=False,
        load_db_overrides=False,
        runs_session_factory=factory,
    )
    plan = [{"logical_step_id": "s", "operation": "fake.noop@1", "canonical_args": {}}]
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        for bad in ("１２", "١٢", "²"):
            response = await client.post(
                "/api/v1/runs", json={"plan": plan, "budget_limits": {**LIMITS, "tokens": bad}}
            )
            assert response.status_code == 422
        for args in ({"x": "\x00"}, {"é": 1, "e\u0301": 2}):
            response = await client.post(
                "/api/v1/runs",
                json={"plan": [{**plan[0], "canonical_args": args}], "budget_limits": LIMITS},
            )
            assert response.status_code == 422
        async with factory() as session:
            assert await session.scalar(text("SELECT count(*) FROM runs")) == 0
        response = await client.post("/api/v1/runs", json={"plan": plan, "budget_limits": LIMITS})
        assert response.status_code == 202
        run = await repository.get_run(factory, uuid.UUID(response.json()["data"]["run_id"]))
        assert run.execution_config["suspect_after_missed_heartbeats"] == 1


async def test_scanner_does_not_starve_pending_run_after_sixteen_active_runs(factory, monkeypatch):
    worker = RunWorker(factory)
    blocker = asyncio.Event()

    async def hold(*args):
        await blocker.wait()

    monkeypatch.setattr(worker, "_run_guarded", hold)
    for _ in range(16):
        run = await _create(factory)
        task = asyncio.create_task(hold())
        worker._active[run.run_id] = task
        worker._inflight.add(task)
    pending = await _create(factory)
    try:
        assert await worker._scan_and_claim() == 1
        assert pending.run_id in worker._active
    finally:
        blocker.set()
        await asyncio.gather(*worker._inflight)


async def test_scanner_claims_with_frozen_ttl(factory, monkeypatch):
    run = await _create(factory, config={"action_registry_version": "fixture", "lease_ttl_s": 60})
    worker = RunWorker(factory, lease_ttl_s=5)
    blocker = asyncio.Event()

    async def hold(*args):
        await blocker.wait()

    monkeypatch.setattr(worker, "_run_guarded", hold)
    try:
        assert await worker._scan_and_claim() == 1
        async with factory() as session:
            ttl = await session.scalar(
                text(
                    "SELECT extract(epoch FROM lease_expires_at - clock_timestamp()) "
                    "FROM runs WHERE run_id=:r"
                ),
                {"r": run.run_id},
            )
        assert Decimal(55) < ttl <= Decimal(60)
    finally:
        blocker.set()
        await asyncio.gather(*worker._inflight)


class _RetryUnconfirmed(NoopAction):
    async def execute(self, **kwargs):
        return ActionOutcome(kind=OutcomeKind.RETRYABLE, error="连接建立前失败")


async def test_retry_without_send_confirmation_keeps_reservation_unknown(factory, tmp_path):
    registry = ActionRegistry([_RetryUnconfirmed()])
    run = await _create(factory, registry=registry)
    worker = RunWorker(factory, registry=registry, provider_root=str(tmp_path))
    claimed = await repository.claim_run(
        factory, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])
    final = await repository.get_run(factory, run.run_id)
    step = (await repository.list_steps(factory, run.run_id))[0]
    assert step.status is StepStatus.UNKNOWN
    assert final.status is RunStatus.RUNNING
    assert final.budget_snapshot["tokens"]["reserved"] == "5"
    assert step.attempt == 1


class _ConfirmedRetry(NoopAction):
    def __init__(self, *, always_fail=False):
        self.calls = 0
        self.always_fail = always_fail

    async def execute(self, **kwargs):
        self.calls += 1
        if self.calls == 1 or self.always_fail:
            return ActionOutcome(
                kind=OutcomeKind.RETRYABLE,
                error="连接建立前失败，确认未发送",
                confirmed_not_sent=True,
            )
        return await super().execute(**kwargs)


@pytest.mark.parametrize("always_fail", [False, True])
async def test_confirmed_unsent_attempt_closes_budget_and_retries_atomically(
    factory, tmp_path, always_fail
):
    action = _ConfirmedRetry(always_fail=always_fail)
    registry = ActionRegistry([action])
    run = await _create(factory, registry=registry)
    worker = RunWorker(factory, registry=registry, provider_root=str(tmp_path), max_attempts=2)
    claimed = await repository.claim_run(
        factory, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])
    final = await repository.get_run(factory, run.run_id)
    step = (await repository.list_steps(factory, run.run_id))[0]
    assert action.calls == 2
    assert step.attempt == 2
    assert final.status is (RunStatus.FAILED if always_fail else RunStatus.SUCCEEDED)
    assert final.budget_snapshot["tokens"]["reserved"] == "0"
    assert final.budget_snapshot["tokens"]["spent"] == ("0" if always_fail else "5")
    events = await repository.list_events(factory, run.run_id, after=0)
    assert sum(event.type == "dispatch_not_sent" for event in events) == (2 if always_fail else 1)
    assert [event.event_id for event in events] == list(range(1, final.event_seq + 1))


class _RetryWithReceipt(NoopAction):
    async def execute(self, **kwargs):
        await super().execute(**kwargs)
        return ActionOutcome(kind=OutcomeKind.RETRYABLE, error="响应后重试提示")


async def test_existing_receipt_is_settled_even_at_retry_limit(factory, tmp_path):
    registry = ActionRegistry([_RetryWithReceipt()])
    run = await _create(factory, registry=registry)
    worker = RunWorker(factory, registry=registry, provider_root=str(tmp_path), max_attempts=1)
    claimed = await repository.claim_run(
        factory, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.SUCCEEDED
    assert final.budget_snapshot["tokens"]["spent"] == "5"
    assert final.budget_snapshot["tokens"]["reserved"] == "0"


async def test_missed_heartbeats_stop_new_step_before_lease_expires(factory, tmp_path, monkeypatch):
    missed = asyncio.Event()
    started = asyncio.Event()

    async def fail_heartbeat(*args, **kwargs):
        await started.wait()
        missed.set()
        return False

    class SlowFirst(NoopAction):
        async def execute(self, **kwargs):
            started.set()
            await asyncio.wait_for(missed.wait(), timeout=5)
            return await super().execute(**kwargs)

    registry = ActionRegistry([SlowFirst()])
    run = await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id=f"s{i}", operation="fake.noop@1", canonical_args={"max_tokens": 5}
            )
            for i in range(2)
        ],
        budget_limits=LIMITS,
        execution_config={
            "action_registry_version": registry_version(registry),
            "heartbeat_interval_s": 0.01,
            "suspect_after_missed_heartbeats": 1,
        },
    )
    worker = RunWorker(factory, registry=registry, provider_root=str(tmp_path))
    monkeypatch.setattr(repository, "heartbeat", fail_heartbeat)
    claimed = await repository.claim_run(
        factory, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])
    steps = await repository.list_steps(factory, run.run_id)
    assert [step.status for step in steps] == [StepStatus.SUCCEEDED, StepStatus.PENDING]
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.RUNNING
    assert final.budget_snapshot["tool_calls"]["spent"] == "1"

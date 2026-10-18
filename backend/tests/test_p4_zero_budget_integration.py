"""零额预留的持久账本回归；真实 PostgreSQL，仅写入随机 schema。"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.runs import BudgetDimension, RunStatus, StepStatus
from app.runs import repository
from app.runs.actions import ActionRegistry, NoopAction, registry_version
from app.runs.fake_provider import FakeProvider
from app.runs.worker import RunWorker

pytestmark = pytest.mark.integration
ZERO = Decimal(0)
ONE = Decimal(1)
TOKENS = BudgetDimension.TOKENS
TOOLS = BudgetDimension.TOOL_CALLS
WORKER = "zero-budget-review"


@pytest_asyncio.fixture
async def factory():
    url = EnvSettings().database_url
    schema = "p4_zero_budget_" + uuid.uuid4().hex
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

        def drop():
            with admin.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout='5s'"))
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))

        try:
            await asyncio.to_thread(drop)
        finally:
            admin.dispose()


async def _create(factory):
    return await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            repository.PlanStep(
                logical_step_id="zero",
                operation="fake.noop@1",
                canonical_args={"max_tokens": 0, "actual_tokens": 0},
            )
        ],
        budget_limits={"tokens": "0", "tool_calls": "1", "replans": "0"},
        execution_config={"action_registry_version": registry_version(ActionRegistry())},
    )


async def _claimed(factory):
    run = await _create(factory)
    claimed = await repository.claim_run(
        factory, run.run_id, worker_instance=WORKER, lease_ttl_s=60
    )
    assert claimed is not None
    return run, {"worker_instance": WORKER, "fencing_token": claimed[0], "ref": "zero-ref"}


async def _ledger(factory, run_id):
    async with factory() as session:
        return (
            await session.execute(
                text(
                    "SELECT ref, dimension, op, amount FROM budget_ledger "
                    "WHERE run_id=:r ORDER BY ref, dimension, op"
                ),
                {"r": run_id},
            )
        ).all()


@pytest.mark.parametrize(
    "usage",
    [
        *({dimension: ZERO} for dimension in BudgetDimension),
        {TOKENS: ZERO, TOOLS: ONE},
        dict.fromkeys(BudgetDimension, ZERO),
    ],
    ids=["tokens", "tool_calls", "replans", "mixed", "all_zero"],
)
async def test_zero_reservation_settles_and_replays_without_duplicate_ledger(factory, usage):
    run, owner = await _claimed(factory)
    await repository.reserve_budget(factory, run.run_id, **owner, reservations=usage)
    snapshot = await repository.settle_budget(factory, run.run_id, **owner, usage=usage)
    ledger = await _ledger(factory, run.run_id)
    assert len(ledger) == 2 * len(usage)
    for dimension in BudgetDimension:
        assert snapshot[dimension.value]["reserved"] == "0"
        assert snapshot[dimension.value]["spent"] == str(usage.get(dimension, ZERO))
    assert await repository.settle_budget(factory, run.run_id, **owner, usage=usage) == snapshot
    assert await _ledger(factory, run.run_id) == ledger
    assert await repository.release_budget(factory, run.run_id, **owner) == snapshot
    assert await _ledger(factory, run.run_id) == ledger
    dimension = next(iter(usage))
    with pytest.raises(repository.RunStateConflictError):
        await repository.settle_budget(
            factory, run.run_id, **owner, usage={dimension: usage[dimension] + ONE}
        )
    assert await _ledger(factory, run.run_id) == ledger


@pytest.mark.parametrize("reservations", [{}, {TOOLS: ONE}], ids=["no_ref", "missing_dimension"])
async def test_zero_usage_still_requires_reservation_for_that_dimension(factory, reservations):
    run, owner = await _claimed(factory)
    if reservations:
        await repository.reserve_budget(factory, run.run_id, **owner, reservations=reservations)
    ledger = await _ledger(factory, run.run_id)
    with pytest.raises(repository.RunStateConflictError, match="找不到对应 reserve"):
        await repository.settle_budget(factory, run.run_id, **owner, usage={TOKENS: ZERO})
    assert await _ledger(factory, run.run_id) == ledger


async def test_positive_usage_over_zero_reservation_rolls_back_all_dimensions(factory):
    run, owner = await _claimed(factory)
    snapshot = await repository.reserve_budget(
        factory, run.run_id, **owner, reservations={TOKENS: ZERO, TOOLS: ONE}
    )
    ledger = await _ledger(factory, run.run_id)
    with pytest.raises(repository.RunStateConflictError, match="超过预留 0"):
        await repository.settle_budget(
            factory, run.run_id, **owner, usage={TOOLS: ONE, TOKENS: ONE}
        )
    assert await _ledger(factory, run.run_id) == ledger
    assert (await repository.get_run(factory, run.run_id)).budget_snapshot == snapshot


async def test_fully_released_reservation_cannot_be_reopened_by_zero_settlement(factory):
    run, owner = await _claimed(factory)
    await repository.reserve_budget(factory, run.run_id, **owner, reservations={TOOLS: ONE})
    await repository.release_budget(factory, run.run_id, **owner)
    ledger = await _ledger(factory, run.run_id)
    with pytest.raises(repository.RunStateConflictError, match="找不到对应 reserve"):
        await repository.settle_budget(factory, run.run_id, **owner, usage={TOOLS: ZERO})
    assert await _ledger(factory, run.run_id) == ledger


@pytest.mark.parametrize("unknown", [False, True], ids=["running", "unknown"])
async def test_all_zero_settlement_commits_step_run_and_events_atomically(factory, unknown):
    run, owner = await _claimed(factory)
    step = (await repository.list_steps(factory, run.run_id))[0]
    lease = {key: value for key, value in owner.items() if key != "ref"}
    await repository.start_step(factory, run.run_id, step.step_id, **lease)
    ref = repository.ref_prefix(step.step_id, step.attempt) + "control"
    usage = dict.fromkeys(BudgetDimension, ZERO)
    await repository.reserve_budget(factory, run.run_id, **lease, ref=ref, reservations=usage)
    if unknown:
        await repository.mark_step_unknown(
            factory, run.run_id, step.step_id, **lease, reason="零用量回执待对账"
        )
    await repository.settle_and_succeed(
        factory, run.run_id, step.step_id, **lease, ref=ref, usage=usage, result={"ok": True}
    )
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.SUCCEEDED
    assert (await repository.list_steps(factory, run.run_id))[0].status is StepStatus.SUCCEEDED
    assert all(
        value["reserved"] == value["spent"] == "0" for value in final.budget_snapshot.values()
    )
    assert len(await _ledger(factory, run.run_id)) == 6
    events = await repository.list_events(factory, run.run_id, after=0)
    assert [event.event_id for event in events] == list(range(1, final.event_seq + 1))
    assert [event.type for event in events][-3:] == [
        "budget_settled",
        "step_succeeded",
        "run_succeeded",
    ]


class _ZeroAction(NoopAction):
    def __init__(self, drop_response):
        self.drop_response = drop_response
        self.calls = 0

    async def execute(self, **kwargs):
        self.calls += 1
        kwargs["inject"] = {"drop_response": self.drop_response}
        return await super().execute(**kwargs)


@pytest.mark.parametrize("drop_response", [False, True], ids=["direct", "receipt_recovery"])
async def test_worker_finishes_zero_token_call_once_with_or_without_response(
    factory, tmp_path, drop_response
):
    run = await _create(factory)
    action = _ZeroAction(drop_response)
    worker = RunWorker(factory, registry=ActionRegistry([action]), provider_root=str(tmp_path))
    claimed = await repository.claim_run(
        factory, run.run_id, worker_instance=worker.instance_id, lease_ttl_s=60
    )
    assert claimed is not None
    await worker.execute_run(run.run_id, claimed[0])
    if drop_response:
        assert (await repository.list_steps(factory, run.run_id))[0].status is StepStatus.UNKNOWN
        await worker.execute_run(run.run_id, claimed[0])
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.SUCCEEDED
    assert final.budget_snapshot["tokens"]["spent"] == "0"
    assert final.budget_snapshot["tool_calls"]["spent"] == "1"
    assert all(value["reserved"] == "0" for value in final.budget_snapshot.values())
    assert action.calls == 1
    receipts = (
        FakeProvider(tmp_path, run_id=run.run_id).path.read_text(encoding="utf-8").splitlines()
    )
    assert len(receipts) == 1

"""真实隔离 PG 下的五路径与原子/只读目标协议。"""

import asyncio
import uuid

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.models.runs import RunStatus
from app.db.models.workflow import PromptTemplate
from app.db.workflow_guards import GUARD_DDL
from app.errors import RunStateConflictError
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.fake_provider import FakeProvider
from app.runs.worker import RunWorker
from app.workflow import repository
from app.workflow.domain import WorkflowRequest
from tests.test_p4_runs_api_integration import factory as factory
from tests.test_p4b_domain import goal, template

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def workflow_factory(factory):
    async with factory() as session:
        for ddl in GUARD_DDL:
            await session.execute(text(ddl))
        frozen = template()
        session.add(
            PromptTemplate(
                template_id=frozen.template_id,
                version=1,
                content=frozen.content,
                content_sha256=frozen.content_sha256,
                variables=list(frozen.variables),
                active=True,
            )
        )
        await session.commit()
    return factory


async def create(factory, tmp_path, *, scenario="pass", tools=10, replans=2):
    registry = ActionRegistry()
    run = await repository.create_workflow(
        factory,
        WorkflowRequest(goal=goal(), scenario=scenario),
        budget_limits={"tokens": "1000", "tool_calls": str(tools), "replans": str(replans)},
        execution_config={"action_registry_version": registry_version(registry)},
    )
    worker = RunWorker(
        factory, registry=registry, provider_root=str(tmp_path), workflow_enabled=True
    )
    claim = await core.claim_run(
        factory,
        run.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claim
    return run, worker, claim[0]


@pytest.mark.parametrize(
    "scenario,tokens,tools,replans", [("pass", "4", "2", "0"), ("repair", "8", "4", "1")]
)
async def test_pass_and_replan_converge_only_after_final_verify(
    workflow_factory, tmp_path, scenario, tokens, tools, replans
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path, scenario=scenario)
    await worker.execute_run(run.run_id, token)
    final = await core.get_run(factory, run.run_id)
    assert final.status is RunStatus.SUCCEEDED
    assert final.goal_sha256 == goal().fingerprint
    assert final.budget_snapshot["tokens"]["spent"] == tokens
    assert final.budget_snapshot["tool_calls"]["spent"] == tools
    assert final.budget_snapshot["replans"]["spent"] == replans
    progress = await repository.load_progress(factory, run.run_id)
    assert progress["phase"] == "done" and progress["summary"]["financial_conclusion"] is None
    events = await core.list_events(factory, run.run_id, after=0)
    assert [e.event_id for e in events] == list(range(1, final.event_seq + 1))
    assert FakeProvider(str(tmp_path), run_id=run.run_id).count() == int(tools)


@pytest.mark.parametrize("scenario,tools,replans", [("pass", 0, 2), ("repair", 10, 0)])
async def test_budget_exhausted_stops_consumption_and_reports_failure(
    workflow_factory, tmp_path, scenario, tools, replans
):
    factory = workflow_factory
    run, worker, token = await create(
        factory, tmp_path, scenario=scenario, tools=tools, replans=replans
    )
    for _ in range(3):
        await worker.execute_run(run.run_id, token)
        if (await core.get_run(factory, run.run_id)).status in core.TERMINAL_RUN:
            break
    final = await core.get_run(factory, run.run_id)
    assert final.status is RunStatus.FAILED
    assert final.consumption_stopped
    assert all(value["reserved"] == "0" for value in final.budget_snapshot.values())
    progress = await repository.load_progress(factory, run.run_id)
    assert progress["summary"]["completed"] is False


async def test_checkpoint_resume_preserves_completed_member_without_duplicate_send(
    workflow_factory, tmp_path, monkeypatch
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    tripped = False

    original = repository.advance

    async def interrupt(*args, **kwargs):
        nonlocal tripped
        value = await original(*args, **kwargs)
        completed = [
            step
            for step in await core.list_steps(factory, run.run_id)
            if step.operation == "fake.noop@1" and step.status.value == "succeeded"
        ]
        if len(completed) == 2 and not tripped:
            tripped = True
            raise asyncio.CancelledError
        return value

    monkeypatch.setattr(repository, "advance", interrupt)
    with pytest.raises(asyncio.CancelledError):
        await worker.execute_run(run.run_id, token)
    await worker.execute_run(run.run_id, token)
    assert (await core.get_run(factory, run.run_id)).status is RunStatus.SUCCEEDED
    assert FakeProvider(str(tmp_path), run_id=run.run_id).count() == 2


async def test_locked_goal_rejects_direct_sql_and_template_content_is_immutable(
    workflow_factory, tmp_path
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    await worker.execute_run(run.run_id, token)
    for sql in (
        "UPDATE runs SET goal='{}'::jsonb WHERE run_id=:run",
        "UPDATE runs SET goal_locked_at=NULL,goal_sha256=NULL WHERE run_id=:run",
    ):
        async with factory() as session:
            with pytest.raises(DBAPIError):
                await session.execute(text(sql), {"run": run.run_id})
    async with factory() as session:
        with pytest.raises(DBAPIError):
            await session.execute(text("UPDATE prompt_templates SET content='changed'"))


async def test_approval_suspend_blocks_scanner_and_public_resume_until_trusted_grant(
    workflow_factory, tmp_path
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path, scenario="approval")
    await worker.execute_run(run.run_id, token)
    progress = await repository.load_progress(factory, run.run_id)
    assert progress["phase"] == "suspended" and progress["block_reason"] == "approval_required"
    assert (await core.get_run(factory, run.run_id)).lease_owner is None
    assert run.run_id not in await core.list_claimable_run_ids(factory, include_workflows=True)
    with pytest.raises(RunStateConflictError):
        await repository.resume(
            factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
        )
    await repository.grant_fixture_approval(
        factory, run.run_id, expected_version=progress["version"], decision_id=uuid.uuid4()
    )
    claim = await core.claim_run(
        factory,
        run.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claim
    await worker.execute_run(run.run_id, claim[0])
    assert (await core.get_run(factory, run.run_id)).status is RunStatus.SUCCEEDED
    assert FakeProvider(str(tmp_path), run_id=run.run_id).count() == 2


@pytest.mark.parametrize("suspension", [None, "approval", "engine", "registry"])
async def test_http_cancel_can_drain_suspended_workflow_without_new_business(
    workflow_factory, tmp_path, suspension
):
    from tests.test_p4_runs_api_integration import _app

    factory = workflow_factory
    scenario = "approval" if suspension else "pass"
    run, worker, token = await create(factory, tmp_path, scenario=scenario)
    if suspension:
        await worker.execute_run(run.run_id, token)
        assert (await repository.load_progress(factory, run.run_id))["phase"] == "suspended"
        if suspension in ("engine", "registry"):
            async with factory() as session:
                current = await session.get(core.Run, run.run_id)
                assert current is not None
                config = dict(current.execution_config)
                key = (
                    "workflow_engine_version"
                    if suspension == "engine"
                    else "action_registry_version"
                )
                config[key] = "fixture-unavailable-version"
                current.execution_config = config
                await session.commit()
    count_before = FakeProvider(str(tmp_path), run_id=run.run_id).count()
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        accepted = await client.post(f"/api/v1/runs/{run.run_id}/cancel")
        assert accepted.status_code == 202
        if suspension:
            assert run.run_id in await core.list_claimable_run_ids(factory, include_workflows=True)
            claim = await core.claim_run(
                factory,
                run.run_id,
                worker_instance=worker.instance_id,
                lease_ttl_s=60,
                include_workflows=True,
            )
            assert claim is not None
            token = claim[0]
        await worker.execute_run(run.run_id, token)
        view = (await client.get(f"/api/v1/runs/{run.run_id}")).json()["data"]
        assert view["status"] == "canceled"
        assert view["workflow"]["phase"] == "done"
        assert view["workflow"]["summary"]["reason"] == "canceled"
        assert FakeProvider(str(tmp_path), run_id=run.run_id).count() == count_before


async def test_cancel_suspended_workflow_preserves_unconfirmed_spend(
    workflow_factory, tmp_path, monkeypatch
):
    from app.runs.recovery import reconcile_orphaned_steps
    from tests.test_p4_runs_api_integration import _app

    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    real_send = FakeProvider.send

    def missing_usage(self, **kwargs):
        kwargs["usage_missing"] = True
        return real_send(self, **kwargs)

    monkeypatch.setattr(FakeProvider, "send", missing_usage)
    await worker.execute_run(run.run_id, token)
    # 并行成员可能在发送前被同组 unknown 取消；先对账其 W1/W2，
    # 让基线只保留实际未知调用，避免把合法的未发送退款误报成未知费用释放。
    await reconcile_orphaned_steps(
        factory, run.run_id, worker_instance=worker.instance_id, fencing_token=token
    )
    assert all(
        step.status.value != "running" for step in await core.list_steps(factory, run.run_id)
    )
    before = await core.get_run(factory, run.run_id)
    assert int(before.budget_snapshot["tokens"]["reserved"]) > 0
    await repository.suspend_unavailable_registry(
        factory, run.run_id, owner={"worker_instance": worker.instance_id, "fencing_token": token}
    )
    await repository.yield_suspended_lease(
        factory, run.run_id, owner={"worker_instance": worker.instance_id, "fencing_token": token}
    )
    count_before = FakeProvider(str(tmp_path), run_id=run.run_id).count()
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        assert (await client.post(f"/api/v1/runs/{run.run_id}/cancel")).status_code == 202
        assert run.run_id in await core.list_claimable_run_ids(factory, include_workflows=True)
        claim = await core.claim_run(
            factory,
            run.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        assert claim is not None
        await worker.execute_run(run.run_id, claim[0])
        final = await core.get_run(factory, run.run_id)
        assert final.status is RunStatus.RUNNING
        assert final.budget_snapshot == before.budget_snapshot
        assert run.run_id not in await core.list_claimable_run_ids(factory, include_workflows=True)
        assert any(
            step.status.value == "unknown" for step in await core.list_steps(factory, run.run_id)
        )
        assert FakeProvider(str(tmp_path), run_id=run.run_id).count() == count_before


async def test_resume_http_dedup_version_active_lease_and_forged_approval(
    workflow_factory, tmp_path
):
    from tests.test_p4_runs_api_integration import _app

    factory = workflow_factory
    app = _app(factory, tmp_path, inline_worker=False)
    async with app.router.lifespan_context(app):
        runtime = app.state.runs
        runtime.config = runtime.config.model_copy(update={"workflow_enabled": True})
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            created = await client.post(
                "/api/v1/runs",
                json={
                    "kind": "due_diligence",
                    "workflow": {"goal": goal().model_dump(mode="json")},
                    "budget_limits": {"tokens": "1000", "tool_calls": "10", "replans": "2"},
                },
            )
            assert created.status_code == 202, created.text
            run_id = uuid.UUID(created.json()["data"]["run_id"])
            endpoint = f"/api/v1/runs/{run_id}/resume"
            body = {"request_id": str(uuid.uuid4()), "expected_version": 0}
            assert (await client.post(endpoint, json={**body, "approved": True})).status_code == 422
            accepted = await client.post(endpoint, json=body)
            assert accepted.status_code == 202, accepted.text
            assert (await client.post(endpoint, json=body)).json()["data"] == accepted.json()[
                "data"
            ]
            assert (
                await client.post(endpoint, json={**body, "expected_version": 1})
            ).status_code == 409
            claim = await core.claim_run(
                factory,
                run_id,
                worker_instance="other-owner",
                lease_ttl_s=60,
                include_workflows=True,
            )
            assert claim
            assert (
                await client.post(
                    endpoint, json={"request_id": str(uuid.uuid4()), "expected_version": 1}
                )
            ).status_code == 409


async def test_control_transaction_rolls_back_goal_lock_progress_and_events(
    workflow_factory, tmp_path, monkeypatch
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    original = repository.crash

    def interrupt(point, **facts):
        if point == "P4B_progress_flushed_before_commit" and facts["phase"] == "plan_generation":
            raise asyncio.CancelledError
        return original(point, **facts)

    monkeypatch.setattr(repository, "crash", interrupt)
    with pytest.raises(asyncio.CancelledError):
        await worker.execute_run(run.run_id, token)
    snapshot = await core.get_run(factory, run.run_id)
    assert snapshot.goal_locked_at is None and snapshot.goal_sha256 is None
    assert (await repository.load_progress(factory, run.run_id))["phase"] == "goal_lock"
    monkeypatch.setattr(repository, "crash", original)
    await worker.execute_run(run.run_id, token)
    assert (await core.get_run(factory, run.run_id)).status is RunStatus.SUCCEEDED


async def test_valid_lease_owner_fencing_rejects_old_worker_progress(workflow_factory, tmp_path):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    with pytest.raises(core.LeaseLostError):
        await repository.advance(
            factory,
            run.run_id,
            owner={"worker_instance": worker.instance_id, "fencing_token": token - 1},
            expected_version=0,
        )
    assert (await repository.load_progress(factory, run.run_id))["version"] == 0


async def test_parallel_group_members_really_overlap_and_join_is_persisted_once(
    workflow_factory, tmp_path, monkeypatch
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    action = worker._registry.get("fake.noop@1")
    original = action.execute
    barrier = asyncio.Barrier(2)
    arrivals = []

    async def concurrent(**kwargs):
        arrivals.append(kwargs["fingerprint"])
        await asyncio.wait_for(barrier.wait(), timeout=5)
        return await original(**kwargs)

    monkeypatch.setattr(action, "execute", concurrent)
    await worker.execute_run(run.run_id, token)
    assert len(set(arrivals)) == 2
    assert (await core.get_run(factory, run.run_id)).status is RunStatus.SUCCEEDED
    events = await core.list_events(factory, run.run_id, after=0)
    assert sum(event.type == "parallel_group_registered" for event in events) == 1
    assert sum(event.type == "parallel_group_joined" for event in events) == 1


async def test_partial_group_budget_refusal_keeps_reserved_calls_recoverable(
    workflow_factory, tmp_path
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path, tools=1)
    for _ in range(4):
        await worker.execute_run(run.run_id, token)
        final = await core.get_run(factory, run.run_id)
        if final.status in core.TERMINAL_RUN:
            break
    assert final.status is RunStatus.FAILED
    assert final.budget_snapshot["tool_calls"]["spent"] in ("0", "1")
    assert all(value["reserved"] == "0" for value in final.budget_snapshot.values())
    assert FakeProvider(str(tmp_path), run_id=run.run_id).count() <= 1


async def test_plan_revisions_are_immutable_and_goal_cannot_be_null_for_due_kind(
    workflow_factory, tmp_path
):
    factory = workflow_factory
    run, worker, token = await create(factory, tmp_path)
    await worker.execute_run(run.run_id, token)
    async with factory() as session:
        with pytest.raises(DBAPIError):
            await session.execute(
                text("UPDATE run_plan_revisions SET plan='{}'::jsonb WHERE run_id=:run"),
                {"run": run.run_id},
            )
    # 初始未锁目标也必须非空：直接 SQL 不得绕过 kind 的约束。
    pending, _, _ = await create(factory, tmp_path / "other")
    async with factory() as session:
        with pytest.raises(DBAPIError):
            await session.execute(
                text("UPDATE runs SET goal=NULL WHERE run_id=:run"), {"run": pending.run_id}
            )

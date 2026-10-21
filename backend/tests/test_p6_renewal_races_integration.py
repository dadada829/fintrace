"""真实应用登录验证续批去重、生命周期和执行竞争。"""

import asyncio
import uuid

import pytest
from sqlalchemy import text

from app.db.models.governance import Approval
from app.runs import repository as core
from tests.test_p6_audit_permissions_integration import isolated as isolated
from tests.test_p6_decision_races_integration import (
    blocked_race,
    create,
    decide,
    decision_body,
    evidence,
)
from tests.test_p6_decision_races_integration import context as context
from tests.test_p6_dispatch_boundaries_integration import execute
from tests.test_p6_workflow_integration import (
    context as source_context,
)
from tests.test_p6_workflow_integration import (
    create as create_workflow,
)
from tests.test_p6_workflow_integration import (
    decide as decide_workflow,
)
from tests.test_p6_workflow_integration import (
    run_worker,
    wait_approval,
)

pytestmark = pytest.mark.integration
workflow_context = source_context


async def approved(ctx):
    approval, _ = await create(ctx)
    response, _ = await decide(ctx, approval, decision_body(approval))
    assert response.status_code == 200
    return approval


async def renew(ctx, approval, request_id, version=2):
    return await ctx.client.post(
        f"/api/v1/tool-calls/{approval['call_id']}/approval-requests",
        json={"renewal_request_id": str(request_id), "expected_call_version": version},
    )


@pytest.mark.parametrize("same_id", [True, False])
async def test_concurrent_renewal_has_one_generation_and_idempotent_replay(context, same_id):
    ctx = context
    approval = await approved(ctx)
    ids = [uuid.uuid4(), uuid.uuid4()]
    if same_id:
        ids[1] = ids[0]
    results, waits = await blocked_race(
        ctx,
        approval["run_id"],
        [lambda: renew(ctx, approval, ids[0]), lambda: renew(ctx, approval, ids[1])],
    )
    statuses = [r.status_code for r in results]
    evidence(f"renewal-dupe-{same_id}", {"statuses": statuses, "waits": waits})
    assert sorted(statuses) == ([202, 202] if same_id else [202, 409])
    if same_id:
        assert results[0].json()["data"] == results[1].json()["data"]
    async with ctx.factory() as session:
        generations = (
            await session.execute(
                text(
                    "SELECT generation,status FROM approvals WHERE call_id=:id ORDER BY generation"
                ),
                {"id": uuid.UUID(approval["call_id"])},
            )
        ).all()
    assert generations == [(1, "approved"), (2, "pending")]


@pytest.mark.parametrize("after_intent", [False, True])
async def test_renewal_cannot_replace_a_started_attempt(context, monkeypatch, after_intent):
    ctx = context
    approval = await approved(ctx)
    reached, release = asyncio.Event(), asyncio.Event()
    original = core.record_dispatch_intent

    async def boundary(*args, **kwargs):
        if after_intent:
            await original(*args, **kwargs)
        reached.set()
        await release.wait()
        if not after_intent:
            await original(*args, **kwargs)

    monkeypatch.setattr(core, "record_dispatch_intent", boundary)
    task = asyncio.create_task(execute(ctx, approval["run_id"]))
    try:
        async with asyncio.timeout(15):
            await reached.wait()
        response = await renew(ctx, approval, uuid.uuid4())
        release.set()
        async with asyncio.timeout(20):
            await task
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    async with ctx.factory() as session:
        status = await session.scalar(
            text("SELECT status FROM tool_calls WHERE call_id=:id"),
            {"id": uuid.UUID(approval["call_id"])},
        )
    records = ctx.journal.read_text(encoding="utf-8").splitlines() if ctx.journal.exists() else []
    evidence(
        f"renewal-dispatch-{after_intent}",
        {"renewal_status": response.status_code, "call_status": status, "sends": len(records)},
    )
    assert response.status_code == 409
    assert status == "succeeded" and len(records) == 1


@pytest.mark.parametrize("state", ["cancel", "terminal", "stopped"])
async def test_renewal_rejects_stopped_run_without_new_approval(context, state):
    ctx = context
    approval = await approved(ctx)
    run_id = uuid.UUID(approval["run_id"])
    if state == "cancel":
        await core.request_cancel(ctx.factory, run_id)
    else:
        async with ctx.factory() as session:
            statement = (
                "UPDATE runs SET status='canceled' WHERE run_id=:id"
                if state == "terminal"
                else "UPDATE runs SET consumption_stopped=true WHERE run_id=:id"
            )
            await session.execute(text(statement), {"id": run_id})
            await session.commit()
    response = await renew(ctx, approval, uuid.uuid4())
    evidence(f"renewal-{state}", {"status": response.status_code})
    assert response.status_code == 409
    async with ctx.factory() as session:
        count = await session.scalar(
            text("SELECT count(*) FROM approvals WHERE call_id=:id"),
            {"id": uuid.UUID(approval["call_id"])},
        )
    assert count == 1 and not ctx.journal.exists()


async def test_renewal_between_prepare_and_start_preserves_new_pending_approval(
    context, monkeypatch
):
    ctx = context
    approval = await approved(ctx)
    reached, release = asyncio.Event(), asyncio.Event()
    original = core.start_step

    async def boundary(*args, **kwargs):
        reached.set()
        await release.wait()
        return await original(*args, **kwargs)

    monkeypatch.setattr(core, "start_step", boundary)
    task = asyncio.create_task(execute(ctx, approval["run_id"]))
    try:
        async with asyncio.timeout(15):
            await reached.wait()
        response = await renew(ctx, approval, uuid.uuid4())
        assert response.status_code == 202
        release.set()
        async with asyncio.timeout(20):
            await task
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    async with ctx.factory() as session:
        row = (
            await session.execute(
                text(
                    "SELECT c.status,s.status,a.status,w.phase FROM tool_calls c "
                    "JOIN run_steps s USING(step_id) JOIN approvals a USING(call_id) "
                    "JOIN run_workflows w ON w.run_id=c.run_id WHERE a.approval_id=:id"
                ),
                {"id": uuid.UUID(response.json()["data"]["approval_id"])},
            )
        ).one()
        refs = await core._open_refs(session, uuid.UUID(approval["run_id"]))
        starts = await session.scalar(
            text("SELECT count(*) FROM run_events WHERE run_id=:id AND type='step_started'"),
            {"id": uuid.UUID(approval["run_id"])},
        )
    evidence(
        "renewal-before-start",
        {
            "call_status": row[0],
            "step_status": row[1],
            "approval_status": row[2],
            "phase": row[3],
            "open_refs": sorted(refs),
        },
    )
    assert row == ("pending", "pending", "pending", "suspended")
    assert not refs and starts == 0 and not ctx.journal.exists()
    new_approval = response.json()["data"]
    response, _ = await decide(ctx, new_approval, decision_body(new_approval))
    assert response.status_code == 200
    await execute(ctx, approval["run_id"])
    assert len(ctx.journal.read_text(encoding="utf-8").splitlines()) == 1


async def test_three_renewals_preserve_deadline_attempt_and_budget_limit(context):
    ctx = context
    approval = await approved(ctx)
    call_id = uuid.UUID(approval["call_id"])

    async def frozen():
        async with ctx.factory() as session:
            return (
                await session.execute(
                    text(
                        "SELECT c.deadline_at,c.attempt,s.attempt,r.budget_limits "
                        "FROM tool_calls c JOIN run_steps s USING(step_id) "
                        "JOIN runs r ON r.run_id=c.run_id WHERE c.call_id=:id"
                    ),
                    {"id": call_id},
                )
            ).one()

    before = await frozen()
    for index in range(3):
        response = await renew(ctx, approval, uuid.uuid4(), version=2 + index * 2)
        assert response.status_code == 202, response.text
        new = response.json()["data"]
        assert new["generation"] == index + 2 and new["renewal_count"] == index + 1
        assert await frozen() == before
        response, _ = await decide(ctx, new, decision_body(new))
        assert response.status_code == 200
    response = await renew(ctx, approval, uuid.uuid4(), version=8)
    assert response.status_code == 409
    async with ctx.factory() as session:
        grants = (
            await session.execute(
                text(
                    "SELECT status,attempts FROM approval_grants "
                    "WHERE call_id=:id ORDER BY generation"
                ),
                {"id": call_id},
            )
        ).all()
    assert grants == [("invalidated", 0)] * 3 + [("available", 0)]
    evidence(
        "renewal-bounds",
        {
            "renewals": 3,
            "fourth_status": response.status_code,
            "frozen_equal": await frozen() == before,
            "grants": [list(r) for r in grants],
        },
    )
    await execute(ctx, approval["run_id"])
    assert len(ctx.journal.read_text(encoding="utf-8").splitlines()) == 1


@pytest.mark.parametrize("expired", ["grant", "deadline"])
async def test_expired_authority_cannot_be_renewed(context, expired):
    ctx = context
    approval = await approved(ctx)
    async with ctx.factory() as session:
        statement = (
            "UPDATE approval_grants SET expires_at=clock_timestamp()-interval '1 second' "
            "WHERE call_id=:id"
            if expired == "grant"
            else "UPDATE approvals SET call_deadline_at=clock_timestamp()-interval '1 second' "
            "WHERE call_id=:id"
        )
        await session.execute(text(statement), {"id": uuid.UUID(approval["call_id"])})
        await session.commit()
    response = await renew(ctx, approval, uuid.uuid4())
    evidence(f"renewal-expired-{expired}", {"status": response.status_code})
    assert response.status_code == 409 and not ctx.journal.exists()


async def test_replay_can_read_after_cancel_but_cannot_change_version_or_call(context):
    ctx = context
    approval = await approved(ctx)
    request_id = uuid.uuid4()
    first = await renew(ctx, approval, request_id)
    assert first.status_code == 202
    await core.request_cancel(ctx.factory, uuid.UUID(approval["run_id"]))
    replay = await renew(ctx, approval, request_id)
    assert replay.status_code == 202 and replay.json()["data"] == first.json()["data"]
    changed = await renew(ctx, approval, request_id, version=99)
    another = await approved(ctx)
    cross = await renew(ctx, another, request_id)
    evidence(
        "renewal-replay-binding",
        {
            "replay": replay.status_code,
            "changed_version": changed.status_code,
            "changed_call": cross.status_code,
        },
    )
    assert changed.status_code == cross.status_code == 404
    assert not ctx.journal.exists()


@pytest.mark.parametrize("cancel_first", [False, True])
async def test_cancel_and_renewal_race_never_sends(context, cancel_first):
    ctx = context
    approval = await approved(ctx)

    async def cancel():
        await core.request_cancel(ctx.factory, uuid.UUID(approval["run_id"]))

    operations = [lambda: renew(ctx, approval, uuid.uuid4()), cancel]
    if cancel_first:
        operations.reverse()
    results, waits = await blocked_race(ctx, approval["run_id"], operations)
    response = results[int(cancel_first)]
    await execute(ctx, approval["run_id"])
    async with ctx.factory() as session:
        row = (
            await session.execute(
                text(
                    "SELECT r.status,c.status FROM runs r JOIN tool_calls c USING(run_id) "
                    "WHERE r.run_id=:id"
                ),
                {"id": uuid.UUID(approval["run_id"])},
            )
        ).one()
        pins = await session.scalar(
            text(
                "SELECT count(*) FROM governance_resource_pins "
                "WHERE call_id=:id AND status='active'"
            ),
            {"id": uuid.UUID(approval["call_id"])},
        )
    evidence(
        f"renewal-cancel-race-{cancel_first}",
        {
            "renewal_status": response.status_code,
            "waits": waits,
            "run_status": row[0],
            "call_status": row[1],
            "pins": pins,
        },
    )
    assert response.status_code in (202, 409)
    assert row == ("canceled", "denied") and pins == 0 and not ctx.journal.exists()


@pytest.mark.parametrize("pause_before_start", [False, True])
async def test_source_workflow_renewal_can_be_approved_and_resume_same_run(
    workflow_context, monkeypatch, pause_before_start
):
    ctx = workflow_context
    run = await create_workflow(ctx)
    old = await wait_approval(ctx, run)
    await decide_workflow(ctx, old)
    reached, release = asyncio.Event(), asyncio.Event()
    original = core.start_step

    async def boundary(*args, **kwargs):
        reached.set()
        await release.wait()
        return await original(*args, **kwargs)

    task = None
    try:
        if pause_before_start:
            monkeypatch.setattr(core, "start_step", boundary)
            task = asyncio.create_task(run_worker(ctx, run))
            async with asyncio.timeout(15):
                await reached.wait()
        renewed = await ctx.runtime.renew(
            ctx.principal,
            call_id=old.call_id,
            renewal_request_id=uuid.uuid4(),
            expected_call_version=2,
        )
        if task is not None:
            release.set()
            async with asyncio.timeout(20):
                await task
        assert not ctx.journal.exists()
        async with ctx.factory() as session:
            new = await session.get(Approval, uuid.UUID(renewed["approval_id"]))
        await decide_workflow(ctx, new)
        await run_worker(ctx, run)
        final = await core.get_run(ctx.factory, run.run_id)
        evidence(
            f"renewal-workflow-{pause_before_start}",
            {"status": final.status.value, "same_run": str(new.run_id) == str(run.run_id)},
        )
        assert final.status.value == "succeeded"
        assert (
            new.run_id == run.run_id
            and len(ctx.journal.read_text(encoding="utf-8").splitlines()) == 1
        )
    finally:
        release.set()
        if task is not None:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

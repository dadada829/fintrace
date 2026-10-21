"""真实受限登录的取消/过期竞争与持久发送边界。"""

import asyncio
import json
import uuid

import pytest
from sqlalchemy import text

from app.gating.approvals import expire_due
from app.runs import repository as core
from app.runs.worker import RunWorker
from tests.p6_support import seed_principal
from tests.test_p6_audit_permissions_integration import isolated as isolated
from tests.test_p6_decision_races_integration import (
    blocked_race,
    create,
    decide,
    decision_body,
    evidence,
)
from tests.test_p6_decision_races_integration import (
    context as context,
)

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("mutation", ["cancel", "expire"])
async def test_decision_races_with_cancel_or_expiry_without_send(context, mutation):
    ctx = context
    approval, _ = await create(ctx)
    if mutation == "expire":
        async with ctx.factory() as session:
            await session.execute(
                text(
                    "UPDATE approvals SET expires_at=clock_timestamp()-interval '1 second' "
                    "WHERE approval_id=:id"
                ),
                {"id": approval["approval_id"]},
            )
            await session.commit()

    async def change():
        if mutation == "cancel":
            await core.request_cancel(ctx.factory, uuid.UUID(approval["run_id"]))
        else:
            return await expire_due(ctx.factory)

    results, waits = await blocked_race(
        ctx, approval["run_id"], [lambda: decide(ctx, approval, decision_body(approval)), change]
    )
    if mutation == "cancel":
        await execute(ctx, approval["run_id"])
    async with ctx.factory() as session:
        status = await session.scalar(
            text("SELECT status FROM tool_calls WHERE call_id=:id"),
            {"id": uuid.UUID(approval["call_id"])},
        )
        active = await session.scalar(
            text(
                "SELECT count(*) FROM governance_resource_pins "
                "WHERE call_id=:id AND status='active'"
            ),
            {"id": uuid.UUID(approval["call_id"])},
        )
    evidence(
        f"decision-{mutation}",
        {
            "decision_status": results[0][0].status_code,
            "waits": waits,
            "call_status": status,
            "active_pins": active,
            "sends": 0,
        },
    )
    assert results[0][0].status_code in ((200, 409) if mutation == "cancel" else (409,))
    assert status == "denied" and active == 0 and not ctx.journal.exists()


async def execute(ctx, run_id):
    worker = RunWorker(ctx.factory, registry=ctx.registry, workflow_enabled=True)
    run_id = uuid.UUID(str(run_id))
    owner = await core.claim_run(
        ctx.factory,
        run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert owner is not None
    await worker.execute_run(run_id, owner[0])


@pytest.mark.parametrize("approved", [False, True])
@pytest.mark.parametrize("legacy", [False, True])
async def test_cancelled_standalone_call_releases_unsent_pin(context, approved, legacy):
    ctx = context
    approval, _ = await create(ctx)
    if approved:
        response, _ = await decide(ctx, approval, decision_body(approval))
        assert response.status_code == 200
    if legacy:
        async with ctx.factory() as session:
            await session.execute(
                text(
                    "UPDATE runs SET execution_config=execution_config-'governance_chain_id' "
                    "WHERE run_id=:id"
                ),
                {"id": uuid.UUID(approval["run_id"])},
            )
            await session.commit()
    await core.request_cancel(ctx.factory, uuid.UUID(approval["run_id"]))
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
        active = await session.scalar(
            text(
                "SELECT count(*) FROM governance_resource_pins "
                "WHERE call_id=:id AND status='active'"
            ),
            {"id": uuid.UUID(approval["call_id"])},
        )
    evidence(
        f"cancel-unsent-{approved}-{legacy}",
        {"run_status": row[0], "call_status": row[1], "active_pins": active, "legacy": legacy},
    )
    assert row == ("canceled", "denied") and active == 0
    assert not ctx.journal.exists()


@pytest.mark.parametrize("mutation", ["cancel", "revoke", "expire"])
@pytest.mark.parametrize("after_intent", [False, True])
async def test_dispatch_commit_is_the_send_authority_boundary(
    context, monkeypatch, mutation, after_intent
):
    ctx = context
    approval, _ = await create(ctx)
    response, _ = await decide(ctx, approval, decision_body(approval))
    assert response.status_code == 200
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
        assert not ctx.journal.exists()
        if mutation == "cancel":
            await core.request_cancel(ctx.factory, uuid.UUID(approval["run_id"]))
        elif mutation == "revoke":
            await seed_principal(ctx.factory, permissions=[])
        else:
            async with ctx.factory() as session:
                await session.execute(
                    text(
                        "UPDATE approval_grants SET "
                        "expires_at=clock_timestamp()-interval '1 second' "
                        "WHERE call_id=:id"
                    ),
                    {"id": uuid.UUID(approval["call_id"])},
                )
                await session.commit()
        release.set()
        async with asyncio.timeout(20):
            await task
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    records = (
        [json.loads(line) for line in ctx.journal.read_text(encoding="utf-8").splitlines()]
        if ctx.journal.exists()
        else []
    )
    async with ctx.factory() as session:
        status = await session.scalar(
            text("SELECT status FROM tool_calls WHERE call_id=:id"),
            {"id": uuid.UUID(approval["call_id"])},
        )
        active = await session.scalar(
            text(
                "SELECT count(*) FROM governance_resource_pins "
                "WHERE call_id=:id AND status='active'"
            ),
            {"id": uuid.UUID(approval["call_id"])},
        )
        run = await core.get_run(ctx.factory, uuid.UUID(approval["run_id"]))
        refs = await core._open_refs(session, run.run_id)
    evidence(
        f"dispatch-{mutation}-{after_intent}",
        {
            "after_intent": after_intent,
            "mutation": mutation,
            "sends": len(records),
            "call_status": status,
            "active_pins": active,
            "open_refs": sorted(refs),
        },
    )
    assert len(records) == int(after_intent)
    assert status == ("succeeded" if after_intent else "denied")
    assert active == 0 and not refs


async def test_cancel_preserves_unknown_call_pins_and_budget(context, monkeypatch):
    ctx = context
    # 子进程已经在 fixture 中启动，修改环境不会传入；显式断开结果读取来制造未知。
    from app.mcp.client import McpError

    original = ctx.runtime.client.call_tool

    async def lost_response(*args, **kwargs):
        await original(*args, **kwargs)
        raise McpError("P6 test: response lost after actual send")

    monkeypatch.setattr(ctx.runtime.client, "call_tool", lost_response)
    approval, _ = await create(ctx)
    response, _ = await decide(ctx, approval, decision_body(approval))
    assert response.status_code == 200
    await execute(ctx, approval["run_id"])
    await core.request_cancel(ctx.factory, uuid.UUID(approval["run_id"]))
    # 直接执行推进器，排除供应商对账恢复；本用例检验取消清理本身不释放未知占位。
    from app.gating.engine import GovernedRunEngine

    async with ctx.factory() as session:
        run = await core.get_run(ctx.factory, uuid.UUID(approval["run_id"]))
        await session.execute(
            text("UPDATE runs SET lease_owner=NULL,lease_expires_at=NULL WHERE run_id=:id"),
            {"id": run.run_id},
        )
        await session.commit()
    owner = await core.claim_run(
        ctx.factory,
        run.run_id,
        worker_instance="cancel-unknown",
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert owner is not None
    await GovernedRunEngine(ctx.factory, None).run(
        run.run_id,
        owner={"worker_instance": "cancel-unknown", "fencing_token": owner[0]},
        max_attempts=1,
        lease_uncertain=asyncio.Event(),
        stopping=asyncio.Event(),
    )
    async with ctx.factory() as session:
        row = (
            await session.execute(
                text(
                    "SELECT r.status,c.status FROM runs r JOIN tool_calls c USING(run_id) "
                    "WHERE r.run_id=:id"
                ),
                {"id": run.run_id},
            )
        ).one()
        active = await session.scalar(
            text(
                "SELECT count(*) FROM governance_resource_pins "
                "WHERE call_id=:id AND status='active'"
            ),
            {"id": uuid.UUID(approval["call_id"])},
        )
        refs = await core._open_refs(session, run.run_id)
    evidence(
        "cancel-unknown",
        {
            "run_status": row[0],
            "call_status": row[1],
            "active_pins": active,
            "open_refs": sorted(refs),
        },
    )
    assert row == ("running", "unknown") and active > 0 and refs
    assert len(ctx.journal.read_text(encoding="utf-8").splitlines()) == 1

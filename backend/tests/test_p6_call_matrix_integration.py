"""八工具×五条真实调用路径；只读回放和重新执行明确分开。"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select, text

from app.db.models.governance import Approval, ToolCall
from app.db.models.runs import Run
from app.diligence.action import DiligenceAction
from app.errors import ForbiddenError, RunStateConflictError
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker
from app.workflow import repository as workflow
from tests.p6_acceptance_support import (
    BUDGET,
    TOOLS,
    approval_for,
    call_for,
    create_workflow,
    decide,
    evidence,
    execute,
    journal,
    tool_input,
)
from tests.p6_acceptance_support import (
    acceptance as acceptance,
)
from tests.p6_support import seed_principal

pytestmark = pytest.mark.integration
PATHS = ("api", "workflow", "replan", "resume", "replay")


async def create(ctx, tool, route):
    if route == "api":
        request_id = str(uuid.uuid4())
        body = {
            "create_request_id": request_id,
            "tool": tool,
            "input": tool_input(tool, uuid.uuid4().hex),
            "budget_limits": {**BUDGET, "replans": "0"},
        }
        response = await ctx.client.post("/api/v1/governance/requests", json=body)
        assert response.status_code == 202, response.text
        replay = await ctx.client.post("/api/v1/governance/requests", json=body)
        assert replay.status_code == 202 and replay.json()["data"] == response.json()["data"]
        return await core.get_run(ctx.factory, uuid.UUID(response.json()["data"]["run_id"]))
    run = await create_workflow(ctx, tool, repaired=route == "replan")
    if route == "resume":
        missing = RunWorker(
            ctx.factory,
            registry=ActionRegistry([DiligenceAction()]),
            provider_root="unused-provider",
            workflow_enabled=True,
        )
        await execute(ctx, run, missing)
        progress = await workflow.load_progress(ctx.factory, run.run_id)
        assert progress["phase"] == "suspended"
        assert progress["block_reason"] == "registry_version_unavailable"
        before = len(journal(ctx))
        await workflow.resume(
            ctx.factory,
            run.run_id,
            request_id=uuid.uuid4(),
            expected_version=progress["version"],
        )
        assert len(journal(ctx)) == before
    return run


async def finish(ctx, run, tool):
    if run.kind != "governed_tools":
        await execute(ctx, run)
    approval = await approval_for(ctx, run)
    if approval is not None:
        progress = await workflow.load_progress(ctx.factory, run.run_id)
        assert progress["phase"] == "suspended" and progress["block_reason"] == "approval_required"
        with pytest.raises(RunStateConflictError):
            await workflow.resume(
                ctx.factory,
                run.run_id,
                request_id=uuid.uuid4(),
                expected_version=progress["version"],
            )
        if str(approval.risk) == "L3":
            rejected = await ctx.client.post(
                f"/api/v1/approvals/{approval.approval_id}/decisions",
                json={
                    "decision_request_id": str(uuid.uuid4()),
                    "expected_version": approval.expected_version,
                    "intent_sha256": approval.intent_sha256,
                    "decision": "approve",
                    "reason": "缺少显式破坏目标",
                },
            )
            assert rejected.status_code in (403, 422), rejected.text
            assert (await call_for(ctx, run)).status.value == "pending"
        await decide(ctx, approval)
    if (await core.get_run(ctx.factory, run.run_id)).status.value != "succeeded":
        await execute(ctx, run)
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.status.value == "succeeded"
    assert final.budget_snapshot["tool_calls"]["spent"] == "1"
    call = await call_for(ctx, run)
    assert call.tool == tool and call.status.value == "succeeded"
    assert call.principal_id == ctx.principal.principal_id
    assert call.run_id == run.run_id
    return final, call, approval


@pytest.mark.parametrize("route", PATHS)
@pytest.mark.parametrize("tool", TOOLS)
async def test_named_tool_path_matrix(acceptance, tool, route):
    ctx = acceptance
    run = await create(ctx, tool, route)
    final, call, approval = await finish(ctx, run, tool)
    assert len(journal(ctx)) == 1 and journal(ctx)[0]["call_id"] == str(call.call_id)
    expected_risk = str(ctx.runtime.registry.get(tool).risk)
    assert str(call.risk) == expected_risk
    assert (approval is not None) == (expected_risk in ("L2", "L3"))
    if route == "replan":
        assert final.budget_snapshot["replans"]["spent"] == "1"
        assert len((await workflow.load_progress(ctx.factory, run.run_id))["states"]) == 9
    if route == "replay":
        events_before = await core.list_events(ctx.factory, run.run_id, after=0)
        for _ in range(2):
            response = await ctx.client.get(f"/api/v1/runs/{run.run_id}/tool-calls")
            assert response.status_code == 200, response.text
            assert response.json()["data"]["items"][0]["call_id"] == str(call.call_id)
        events_after = await core.list_events(ctx.factory, run.run_id, after=0)
        assert [e.event_id for e in events_before] == [e.event_id for e in events_after]
        assert (
            await core.get_run(ctx.factory, run.run_id)
        ).budget_snapshot == final.budget_snapshot
        assert len(journal(ctx)) == 1
        await seed_principal(ctx.factory, permissions=[])
        assert (await ctx.client.get(f"/api/v1/runs/{run.run_id}/tool-calls")).status_code == 403
        denial = "read_permission_denied"
    elif approval is not None:
        denied = await create(ctx, tool, route)
        if denied.kind != "governed_tools":
            await execute(ctx, denied)
        await decide(ctx, await approval_for(ctx, denied), "deny")
        assert (await core.get_run(ctx.factory, denied.run_id)).status.value == "failed"
        assert (await call_for(ctx, denied)).status.value == "denied"
        assert (await core.get_run(ctx.factory, denied.run_id)).budget_snapshot["tool_calls"][
            "spent"
        ] == "0"
        denial = "tool_denied"
    else:
        await seed_principal(ctx.factory, permissions=["view"])
        if route == "api":
            denied_response = await ctx.client.post(
                "/api/v1/governance/requests",
                json={
                    "create_request_id": str(uuid.uuid4()),
                    "tool": tool,
                    "input": tool_input(tool, uuid.uuid4().hex),
                },
            )
            assert denied_response.status_code == 403
        else:
            with pytest.raises(ForbiddenError):
                await create(ctx, tool, route)
        denial = "submit_permission_denied"
    assert len(journal(ctx)) == 1  # 拒绝/只读回放均不新增工具发送。
    async with ctx.factory() as session:
        assert (
            await session.scalar(
                text("SELECT count(*) FROM governance_resource_pins WHERE status='active'")
            )
            == 0
        )
        assert (
            await session.scalar(
                select(func.count()).select_from(Approval).where(Approval.status == "pending")
            )
            == 0
        )
        audit_count = await session.scalar(
            text("SELECT count(*) FROM audit_logs WHERE call_id=:call"), {"call": call.call_id}
        )
        assert audit_count > 0
        assert await session.scalar(select(func.count()).select_from(Run)) == (
            2 if approval is not None and route != "replay" else 1
        )
        assert (
            await session.scalar(
                select(func.count()).select_from(ToolCall).where(ToolCall.run_id == run.run_id)
            )
            == 1
        )
    evidence(
        f"matrix-{tool}-{route}",
        {
            "tool": tool,
            "path": route,
            "risk": expected_risk,
            "status": "passed",
            "run_id": str(run.run_id),
            "call_id": str(call.call_id),
            "step_id": str(call.step_id),
            "fingerprint": call.action_fingerprint,
            "policy_version": call.policy_version,
            "business_sends": 1,
            "replay_new_sends": 0 if route == "replay" else None,
            "denial": denial,
            "budget": final.budget_snapshot,
            "audit_rows": audit_count,
            "financial_gold": False,
        },
    )

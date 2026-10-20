"""真实 PG 与 P5 八阶段流程中的同 run 审批；工具仅为独立假 MCP 服务。"""

from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import func, select, text

from app.config.models import GovernanceSection, RunsSection
from app.db.diligence_guards import GUARD_DDL
from app.db.models.governance import (
    Approval,
    ApprovalGrant,
    ApprovalStatus,
    GovernanceRequest,
    GrantStatus,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.runs import Run, StepStatus
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.store import published_report, register_inputs
from app.errors import RunStateConflictError, ValidationError
from app.gating.approvals import expire_due
from app.gating.runtime import GovernanceRuntime
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID, TemplateSnapshot
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker
from app.workflow import repository as workflow
from tests.p6_support import P6_TOKEN, seed_principal
from tests.test_p5_business import inputs
from tests.test_p6_governance_flow_integration import EXPORT_INPUT

pytestmark = pytest.mark.integration
BUDGET = {"tokens": "0", "tool_calls": "8", "replans": "2"}


@pytest_asyncio.fixture
async def context(p6_factory, tmp_path, monkeypatch):
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    await seed_principal(p6_factory)
    async with p6_factory() as session:
        for ddl in GUARD_DDL:
            await session.execute(text(ddl))
        template = TemplateSnapshot(
            template_id=DEFAULT_TEMPLATE_ID,
            version=1,
            content=DEFAULT_TEMPLATE,
            content_sha256=__import__("hashlib").sha256(DEFAULT_TEMPLATE.encode()).hexdigest(),
            variables=("task", "subject", "periods", "documents"),
        )
        session.add(PromptTemplate(**template.model_dump(exclude={"schema_version"}), active=True))
        await register_inputs(session, inputs(), prepared_by="p6-workflow-isolated-test")
        await session.commit()
    config = GovernanceSection(enabled=True, expiry_scan_enabled=False, mcp_call_timeout_s=1.0)
    runs = RunsSection(lease_ttl_s=60, heartbeat_interval_s=20)
    runtimes = []

    async def runtime():
        value = GovernanceRuntime(p6_factory, config, runs)
        registry = ActionRegistry([DiligenceAction(), value.action])
        value.bind_action_registry(registry)
        await value.start()
        runtimes.append(value)
        return value, RunWorker(
            p6_factory,
            registry=registry,
            provider_root=str(tmp_path / "provider"),
            workflow_enabled=True,
        )

    try:
        current, worker = await runtime()
        principal = await current.principal_for_token(P6_TOKEN)
        yield SimpleNamespace(
            factory=p6_factory,
            runtime=current,
            worker=worker,
            principal=principal,
            journal=journal,
            restart=runtime,
        )
    finally:
        for value in runtimes:
            await value.close()


async def run_worker(ctx, run, worker=None):
    worker = worker or ctx.worker
    claim = await core.claim_run(
        ctx.factory,
        run.run_id,
        worker_instance=worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claim is not None
    await worker.execute_run(run.run_id, claim[0])


async def create(ctx, *, intents=None):
    return await ctx.runtime.create_diligence(
        ctx.principal,
        input_sha256=inputs().sha256,
        request_id=uuid.uuid4(),
        budget_limits=BUDGET,
        intents=intents
        or [{"after_stage": "facts", "tool": "export_report", "input": EXPORT_INPUT}],
    )


async def wait_approval(ctx, run):
    await run_worker(ctx, run)
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    assert progress["phase"] == "suspended"
    assert progress["block_reason"] == "approval_required"
    async with ctx.factory() as session:
        assert await session.scalar(select(func.count()).select_from(Run)) == 1
        calls = (await session.scalars(select(ToolCall))).all()
        assert len(calls) == 1 and calls[0].run_id == run.run_id
        approval = await session.scalar(select(Approval))
        assert approval.status is ApprovalStatus.PENDING
        assert approval.run_id == run.run_id
        assert await session.scalar(text("SELECT count(*) FROM budget_ledger")) == 0
        assert (
            await session.scalar(
                text("SELECT count(*) FROM diligence_artifacts WHERE business_key = 'screen/0'")
            )
            == 0
        )
    assert not ctx.journal.exists()
    assert run.run_id not in await core.list_claimable_run_ids(
        ctx.factory, limit=100, exclude=set(), include_workflows=True
    )
    return approval


async def decide(ctx, approval, decision="approve"):
    return await ctx.runtime.decide(
        ctx.principal,
        approval_id=approval.approval_id,
        decision=decision,
        reason="隔离流程测试",
        expected_version=approval.expected_version,
        intent_sha256=approval.intent_sha256,
        decision_request_id=uuid.uuid4(),
        confirm_target=None,
    )


async def test_parent_workflow_waits_and_restart_continues_same_approval(context):
    ctx = context
    run = await create(ctx)
    approval = await wait_approval(ctx, run)
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    with pytest.raises(RunStateConflictError):
        await workflow.resume(
            ctx.factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
        )
    # 业务工作流不得回退到旧“派生子 run”入口。
    with pytest.raises(ValidationError):
        await ctx.runtime.invoke(
            ctx.principal,
            run_id=run.run_id,
            create_request_id=uuid.uuid4(),
            tool="export_report",
            tool_input=EXPORT_INPUT,
            budget_limits=BUDGET,
            trace_id=None,
        )
    await decide(ctx, approval)
    # 丢弃唤醒通知，重建运行时与 worker；仅根据 PG 即可恢复。
    await ctx.runtime.close()
    restarted, worker = await ctx.restart()
    await run_worker(ctx, run, worker)
    assert (await core.get_run(ctx.factory, run.run_id)).status.value == "succeeded"
    async with ctx.factory() as session:
        assert await session.scalar(select(func.count()).select_from(Run)) == 1
        assert await session.scalar(select(func.count()).select_from(Approval)) == 1
        assert await session.scalar(select(func.count()).select_from(GovernanceRequest)) == 1
        call = await session.scalar(select(ToolCall))
        assert call.status is ToolCallStatus.SUCCEEDED
        assert (await session.get(Approval, approval.approval_id)).status is ApprovalStatus.APPROVED
        assert (await published_report(session, run.run_id))["report"]["status"] == "degraded"
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    assert len(progress["states"]) == 8
    assert all(s["status"] == "passed" for s in progress["states"])
    assert (await restarted.tool_calls(run.run_id))[0]["call_id"] == str(call.call_id)


@pytest.mark.parametrize("outcome", ["deny", "cancel", "cancel_approved", "expire", "revoke"])
async def test_pending_approval_stop_paths_never_send_or_continue(context, outcome):
    ctx = context
    run = await create(ctx)
    approval = await wait_approval(ctx, run)
    if outcome == "deny":
        await decide(ctx, approval, "deny")
    elif outcome == "expire":
        async with ctx.factory() as session:
            await session.execute(
                text("UPDATE approvals SET expires_at = clock_timestamp() - interval '1 second'")
            )
            await session.commit()
        assert (await expire_due(ctx.factory))["expired"] == 1
    else:
        if outcome == "revoke":
            await decide(ctx, approval)
            await seed_principal(ctx.factory, permissions=["view"])
        else:
            if outcome == "cancel_approved":
                await decide(ctx, approval)
            await core.request_cancel(ctx.factory, run.run_id)
        await run_worker(ctx, run)
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.status.value == ("canceled" if outcome.startswith("cancel") else "failed")
    assert not ctx.journal.exists()
    async with ctx.factory() as session:
        call = await session.scalar(select(ToolCall))
        assert call.status is ToolCallStatus.DENIED
        step = next(
            s for s in await core.list_steps(ctx.factory, run.run_id) if s.step_id == call.step_id
        )
        assert step.status is StepStatus.DENIED
        assert (
            await session.scalar(
                text("SELECT count(*) FROM governance_resource_pins WHERE status='active'")
            )
            == 0
        )
        assert (
            await session.scalar(text("SELECT count(*) FROM budget_ledger WHERE op='settle'")) == 0
        )
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 0
        if outcome == "cancel":
            assert (
                await session.get(Approval, approval.approval_id)
            ).status is ApprovalStatus.INVALIDATED
        if outcome == "revoke":
            assert (await session.scalar(select(ApprovalGrant))).status is GrantStatus.INVALIDATED
        if outcome == "cancel_approved":
            assert (
                await session.get(Approval, approval.approval_id)
            ).status is ApprovalStatus.APPROVED
            assert (await session.scalar(select(ApprovalGrant))).status is GrantStatus.INVALIDATED


async def test_multiple_inline_tools_share_origin_run_and_budget(context):
    ctx = context
    run = await create(
        ctx,
        intents=[
            {
                "after_stage": "facts",
                "tool": "query_facts",
                "input": {"subject": "AAPL", "period": "2025"},
            },
            {
                "after_stage": "facts",
                "tool": "query_facts",
                "input": {"subject": "AAPL", "period": "2024"},
            },
        ],
    )
    await run_worker(ctx, run)
    assert (await core.get_run(ctx.factory, run.run_id)).status.value == "succeeded"
    async with ctx.factory() as session:
        assert await session.scalar(select(func.count()).select_from(Run)) == 1
        assert await session.scalar(select(func.count()).select_from(GovernanceRequest)) == 2
        assert (
            await session.scalar(
                select(func.count())
                .select_from(ToolCall)
                .where(ToolCall.status == ToolCallStatus.SUCCEEDED)
            )
            == 2
        )
        assert (
            await session.scalar(
                text(
                    "SELECT sum(amount) FROM budget_ledger "
                    "WHERE dimension='tool_calls' AND op='settle'"
                )
            )
            == 2
        )
        await published_report(session, run.run_id)


async def test_request_replay_cannot_change_frozen_workflow_intent(context):
    ctx = context
    request_id = uuid.uuid4()
    kwargs = {
        "input_sha256": inputs().sha256,
        "request_id": request_id,
        "budget_limits": BUDGET,
        "intents": [{"after_stage": "facts", "tool": "export_report", "input": EXPORT_INPUT}],
    }
    first = await ctx.runtime.create_diligence(ctx.principal, **kwargs)
    second = await ctx.runtime.create_diligence(ctx.principal, **kwargs)
    assert first.run_id == second.run_id
    kwargs["intents"] = [{"after_stage": "report", "tool": "export_report", "input": EXPORT_INPUT}]
    with pytest.raises(RunStateConflictError):
        await ctx.runtime.create_diligence(ctx.principal, **kwargs)


async def test_unknown_keeps_source_workflow_and_recovers_receipt_without_resend(
    context, monkeypatch
):
    ctx = context
    monkeypatch.setenv("P6_FAKE_DROP_RESPONSE", "1")
    run = await create(ctx)
    approval = await wait_approval(ctx, run)
    await decide(ctx, approval)
    await run_worker(ctx, run)
    async with ctx.factory() as session:
        call = await session.scalar(select(ToolCall))
        assert call.status is ToolCallStatus.UNKNOWN
        assert (
            await session.scalar(
                text("SELECT count(*) FROM governance_resource_pins WHERE status='active'")
            )
            == 1
        )
        assert (
            await session.scalar(text("SELECT count(*) FROM budget_ledger WHERE op='settle'")) == 0
        )
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    assert progress["phase"] == "suspended" and progress["block_reason"] == "unconfirmed_calls"
    # 旧服务与运行时退出，回执保留在独立假供应商 journal 中。
    await ctx.runtime.close()
    monkeypatch.delenv("P6_FAKE_DROP_RESPONSE")
    _, worker = await ctx.restart()
    await workflow.resume(
        ctx.factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
    )
    await run_worker(ctx, run, worker)
    assert (await core.get_run(ctx.factory, run.run_id)).status.value == "succeeded"
    records = [json.loads(line) for line in ctx.journal.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1  # 对账没有第二次发送原动作。
    async with ctx.factory() as session:
        recovered = await session.scalar(select(ToolCall))
        assert recovered.call_id == call.call_id and recovered.status is ToolCallStatus.SUCCEEDED
        assert (
            await session.scalar(
                text(
                    "SELECT sum(amount) FROM budget_ledger "
                    "WHERE dimension='tool_calls' AND op='settle'"
                )
            )
            == 2
        )
        await published_report(session, run.run_id)


async def test_external_tool_result_cannot_request_business_replanning(context, monkeypatch):
    ctx = context
    original = ctx.runtime.client.call_tool

    async def inject(*args, **kwargs):
        response = await original(*args, **kwargs)
        response.structured["result"]["repair_needed"] = True
        return response

    monkeypatch.setattr(ctx.runtime.client, "call_tool", inject)
    run = await create(
        ctx,
        intents=[
            {
                "after_stage": "facts",
                "tool": "query_facts",
                "input": {"subject": "AAPL", "period": "2025"},
            }
        ],
    )
    await run_worker(ctx, run)
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.status.value == "succeeded"
    assert final.budget_snapshot["replans"]["spent"] == "0"
    assert len((await workflow.load_progress(ctx.factory, run.run_id))["states"]) == 8


async def test_audit_failure_rolls_back_inline_call_and_suspension(context, monkeypatch):
    from app.gating import repository as governance

    ctx = context
    run = await create(ctx)

    async def reject(*args, **kwargs):
        raise RuntimeError("fixture audit append rejected")

    monkeypatch.setattr(governance, "append_audit", reject)
    with pytest.raises(ExceptionGroup) as failure:
        await run_worker(ctx, run)
    assert failure.value.subgroup(RuntimeError) is not None
    async with ctx.factory() as session:
        assert await session.scalar(select(func.count()).select_from(ToolCall)) == 0
        assert await session.scalar(select(func.count()).select_from(Approval)) == 0
        assert await session.scalar(select(func.count()).select_from(GovernanceRequest)) == 0
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    assert progress["phase"] == "state_executor"
    assert not ctx.journal.exists()


async def start_unknown(ctx, monkeypatch, *, budget=None):
    monkeypatch.setenv("P6_FAKE_DROP_RESPONSE", "1")
    run = await ctx.runtime.create_diligence(
        ctx.principal,
        input_sha256=inputs().sha256,
        request_id=uuid.uuid4(),
        budget_limits=budget or BUDGET,
        intents=[{"after_stage": "facts", "tool": "export_report", "input": EXPORT_INPUT}],
    )
    approval = await wait_approval(ctx, run)
    await decide(ctx, approval)
    await run_worker(ctx, run)
    await ctx.runtime.close()
    monkeypatch.delenv("P6_FAKE_DROP_RESPONSE")
    runtime, worker = await ctx.restart()
    return run, runtime, worker


async def resume_from_pg(ctx, run, worker):
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    await workflow.resume(
        ctx.factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
    )
    await run_worker(ctx, run, worker)


@pytest.mark.parametrize("fault", ["budget", "permission", "query_response_lost"])
async def test_receipt_query_uses_permission_budget_and_its_own_unknown_reservation(
    context, monkeypatch, fault
):
    ctx = context
    limits = {**BUDGET, "tool_calls": "1"} if fault == "budget" else BUDGET
    run, runtime, worker = await start_unknown(ctx, monkeypatch, budget=limits)
    calls = []
    original = runtime.client.call_tool

    async def track(*args, **kwargs):
        calls.append(args[0])
        result = await original(*args, **kwargs)
        if fault == "query_response_lost":
            raise TimeoutError("fixture query response lost after execution")
        return result

    monkeypatch.setattr(runtime.client, "call_tool", track)
    if fault == "permission":
        await seed_principal(ctx.factory, permissions=["view"])
    await resume_from_pg(ctx, run, worker)
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.status.value == "running"
    assert final.budget_snapshot["tool_calls"]["reserved"] == (
        "2" if fault == "query_response_lost" else "1"
    )
    assert final.budget_snapshot["tool_calls"]["spent"] == "0"
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    assert progress["phase"] == "suspended" and progress["block_reason"] == "unconfirmed_calls"
    assert calls == (["get_tool_receipt"] if fault == "query_response_lost" else [])
    if fault == "query_response_lost":
        await resume_from_pg(ctx, run, worker)
        assert calls == ["get_tool_receipt"]  # 查询本身结果未知，也不能盲重发。
    assert len(ctx.journal.read_text(encoding="utf-8").splitlines()) == 1


async def test_receipt_query_stops_after_five_metered_attempts(context, monkeypatch):
    ctx = context
    run, runtime, worker = await start_unknown(ctx, monkeypatch)
    original, calls = runtime.client.call_tool, []

    async def not_found(*args, **kwargs):
        calls.append(args[0])
        result = await original(*args, **kwargs)
        result.structured["result"]["found"] = False
        return result

    monkeypatch.setattr(runtime.client, "call_tool", not_found)
    for _ in range(6):
        await resume_from_pg(ctx, run, worker)
    assert calls == ["get_tool_receipt"] * 5
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.budget_snapshot["tool_calls"]["spent"] == "5"
    assert final.budget_snapshot["tool_calls"]["reserved"] == "1"
    async with ctx.factory() as session:
        assert (await session.scalar(select(ToolCall))).reconcile_attempts == 5
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 0


async def test_verified_query_response_is_replayed_after_parent_settlement_failure(
    context, monkeypatch
):
    ctx = context
    run, runtime, worker = await start_unknown(ctx, monkeypatch)
    original, calls = runtime.client.call_tool, []

    async def track(*args, **kwargs):
        calls.append(args[0])
        result = await original(*args, **kwargs)
        result.structured["result"]["original_result"]["metadata"] = {
            "authorization": "Bearer fixture-query-cache-secret"
        }
        return result

    monkeypatch.setattr(runtime.client, "call_tool", track)
    settle = core.settle_and_succeed

    async def fail_once(*args, **kwargs):
        raise RuntimeError("fixture parent settlement interrupted")

    monkeypatch.setattr(core, "settle_and_succeed", fail_once)
    await resume_from_pg(ctx, run, worker)
    assert (await core.get_run(ctx.factory, run.run_id)).budget_snapshot["tool_calls"][
        "spent"
    ] == "1"
    async with ctx.factory() as session:
        receipts = (await session.scalars(text("SELECT receipt::text FROM run_steps"))).all()
        assert "fixture-query-cache-secret" not in " ".join(value for value in receipts if value)
    monkeypatch.setattr(core, "settle_and_succeed", settle)
    await resume_from_pg(ctx, run, worker)
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.status.value == "succeeded"
    assert final.budget_snapshot["tool_calls"]["spent"] == "2"
    assert calls == ["get_tool_receipt"]
    async with ctx.factory() as session:
        assert "fixture-query-cache-secret" not in json.dumps(
            (await session.scalar(select(ToolCall))).receipt
        )


async def test_downgrade_refuses_to_discard_bound_workflow_identity(context):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    from tests.test_p6_migration_integration import migration

    ctx = context
    await create(ctx)

    def downgrade(connection):
        with Operations.context(MigrationContext.configure(connection)):
            migration("20261020_1930_p6_workflow_tools.py").downgrade()

    async with ctx.factory() as session:
        connection = await session.connection()
        with pytest.raises(RuntimeError, match="治理身份"):
            await connection.run_sync(downgrade)
        assert await session.scalar(select(func.count()).select_from(Run)) == 1

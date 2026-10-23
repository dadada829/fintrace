"""报告签核撤回与真实发送的事务竞态；PG 锁等待证明两个参与者实际重叠。"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import func, select, text

from app.db.models.governance import (
    EffectStatus,
    GovernanceEffect,
    GovernancePrincipal,
    GovernanceResourcePin,
    PinStatus,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.runs import BudgetLedger, LedgerOp, RunEvent
from app.diligence.action import DiligenceAction
from app.errors import ForbiddenError
from app.gating import report_execution
from app.gating.reports import decide_signoff
from app.mcp.report_store import ReportStore
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker
from tests.p6_support import (
    P6_PERMISSIONS,
    P6_TOKEN,
    make_p6_app,
    make_p6_config,
    seed_principal,
)
from tests.test_p6_report_authority_integration import (
    grant,
)
from tests.test_p6_report_authority_integration import (
    report_context as report_context,
)
from tests.test_p6_report_export_integration import create_approved, run_worker, setup_export

pytestmark = pytest.mark.integration


def evidence(name, material):
    directory = os.environ.get("P6_REPORT_RACE_EVIDENCE_DIR")
    if directory:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{name}.json").write_text(
            json.dumps(
                {
                    **material,
                    "candidate_sha256": os.environ.get("P6_CANDIDATE_SHA256"),
                    "candidate_nonce": os.environ.get("P6_CANDIDATE_NONCE"),
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


async def wait_blocked(factory, waiter, blocker, task):
    """使用独立观察连接读取 PG 实际阻塞关系，不能把调度事件当成锁证据。"""
    async with asyncio.timeout(10):
        while True:
            async with factory() as session:
                row = (
                    (
                        await session.execute(
                            text(
                                "SELECT pid,wait_event_type,wait_event,"
                                "pg_blocking_pids(pid) AS blockers "
                                "FROM pg_stat_activity WHERE pid=:pid"
                            ),
                            {"pid": waiter},
                        )
                    )
                    .mappings()
                    .one()
                )
            if row["wait_event_type"] == "Lock" and blocker in row["blockers"]:
                return dict(row)
            assert not task.done(), "竞争者未到冻结事务边界，不能记为有效并发"
            await asyncio.sleep(0.01)


async def withdraw(session, value):
    return await decide_signoff(
        session,
        value.ctx.principal,
        source_run_id=value.ctx.run.run_id,
        request_id=uuid.uuid4(),
        expected_version=1,
        published_sha256=value.ctx.report.published_sha256,
        bytes_sha256=value.ctx.report.bytes_sha256,
        decision="withdraw",
        reason="实库竞态：撤回受控报告的内容签核",
        chain_id="governance",
    )


async def state(value, created):
    async with value.ctx.factory() as session:
        call = await session.get(ToolCall, created.call.call_id)
        effect = await session.scalar(
            select(GovernanceEffect).where(GovernanceEffect.call_id == call.call_id)
        )
        counts = {}
        for kind in (LedgerOp.RESERVE, LedgerOp.RELEASE, LedgerOp.SETTLE):
            counts[kind.value] = await session.scalar(
                select(func.count())
                .select_from(BudgetLedger)
                .where(BudgetLedger.run_id == created.run.run_id, BudgetLedger.op == kind)
            )
        return {
            "call_status": call.status.value,
            "dispatched": call.dispatched_at is not None,
            "effect_status": effect.status.value,
            "dispatch_events": await session.scalar(
                select(func.count())
                .select_from(RunEvent)
                .where(RunEvent.run_id == created.run.run_id, RunEvent.type == "dispatch_intent")
            ),
            "active_pins": await session.scalar(
                select(func.count())
                .select_from(GovernanceResourcePin)
                .where(
                    GovernanceResourcePin.call_id == call.call_id,
                    GovernanceResourcePin.status == PinStatus.ACTIVE,
                )
            ),
            "ledger": counts,
        }


async def cancel_tasks(*tasks):
    for task in tasks:
        if task is not None and not task.done():
            task.cancel()
    await asyncio.gather(*(task for task in tasks if task is not None), return_exceptions=True)


async def test_withdraw_commits_before_dispatch_prevents_actual_export(
    report_context, tmp_path, monkeypatch
):
    value = await setup_export(report_context, tmp_path)
    created = await create_approved(value)
    reached = asyncio.Event()
    proceed = asyncio.Event()
    entered = asyncio.Event()
    holder = {}
    original = core.record_dispatch_intent
    task = None

    async def scheduled(factory, run_id, step_id, **kwargs):
        if run_id == created.run.run_id:
            # 在预算已预留后调度，保持实际发送事务及全部授权检查原样。
            reached.set()
            await proceed.wait()
            before = kwargs["before_step"]

            async def before_step(session, run):
                holder["dispatch_pid"] = await session.scalar(text("SELECT pg_backend_pid()"))
                entered.set()
                await before(session, run)

            kwargs["before_step"] = before_step
        return await original(factory, run_id, step_id, **kwargs)

    monkeypatch.setattr(core, "record_dispatch_intent", scheduled)
    try:
        task = asyncio.create_task(run_worker(value, created))
        async with asyncio.timeout(15):
            await reached.wait()
        reserved = await state(value, created)
        assert reserved["ledger"]["reserve"] > 0 and reserved["active_pins"] > 0
        async with value.ctx.factory() as session:
            withdrawal_pid = await session.scalar(text("SELECT pg_backend_pid()"))
            withdrawn = await withdraw(session, value)
            assert withdrawn.version == 2
            proceed.set()
            async with asyncio.timeout(10):
                await entered.wait()
            waits = await wait_blocked(
                value.ctx.factory, holder["dispatch_pid"], withdrawal_pid, task
            )
            while_blocked = await state(value, created)
            assert while_blocked["dispatch_events"] == 0
            assert while_blocked["active_pins"] == reserved["active_pins"]
            assert while_blocked["ledger"]["reserve"] == reserved["ledger"]["reserve"]
            await session.commit()
        async with asyncio.timeout(20):
            await task
        final = await state(value, created)
        assert final["call_status"] == ToolCallStatus.DENIED.value
        assert not final["dispatched"] and final["dispatch_events"] == 0
        assert final["effect_status"] == EffectStatus.NOT_EXECUTED.value
        assert final["active_pins"] == 0 and final["ledger"]["release"] > 0
        assert final["ledger"]["settle"] == 0
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 0
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 0
        evidence("withdraw-before-dispatch", {"wait": waits, "reserved": reserved, "final": final})
    finally:
        proceed.set()
        await cancel_tasks(task)
        await value.runtime.close()


async def test_dispatch_commits_before_withdraw_keeps_inflight_and_blocks_new_attempt(
    report_context, tmp_path, monkeypatch
):
    value = await setup_export(report_context, tmp_path)
    created = await create_approved(value)
    dispatch_locked = asyncio.Event()
    commit_dispatch = asyncio.Event()
    withdrawal_started = asyncio.Event()
    network_entered = asyncio.Event()
    network_proceed = asyncio.Event()
    holder = {}
    original_dispatch = core.record_dispatch_intent
    original_call = value.runtime.client.call_tool
    task = withdrawal_task = None

    async def scheduled(factory, run_id, step_id, **kwargs):
        if run_id == created.run.run_id:
            finalizer = kwargs["finalizer"]

            async def finalize(session, run, step):
                await finalizer(session, run, step)
                holder["dispatch_pid"] = await session.scalar(text("SELECT pg_backend_pid()"))
                dispatch_locked.set()
                await commit_dispatch.wait()

            kwargs["finalizer"] = finalize
        return await original_dispatch(factory, run_id, step_id, **kwargs)

    async def outgoing(name, args, **kwargs):
        if name == "export_report":
            network_entered.set()
            await network_proceed.wait()
        return await original_call(name, args, **kwargs)

    async def withdrawal():
        async with value.ctx.factory() as session:
            holder["withdrawal_pid"] = await session.scalar(text("SELECT pg_backend_pid()"))
            withdrawal_started.set()
            result = await withdraw(session, value)
            await session.commit()
            return result

    monkeypatch.setattr(core, "record_dispatch_intent", scheduled)
    monkeypatch.setattr(value.runtime.client, "call_tool", outgoing)
    try:
        task = asyncio.create_task(run_worker(value, created))
        async with asyncio.timeout(15):
            await dispatch_locked.wait()
        withdrawal_task = asyncio.create_task(withdrawal())
        async with asyncio.timeout(10):
            await withdrawal_started.wait()
        waits = await wait_blocked(
            value.ctx.factory, holder["withdrawal_pid"], holder["dispatch_pid"], withdrawal_task
        )
        commit_dispatch.set()
        async with asyncio.timeout(15):
            await network_entered.wait()
            withdrawn = await withdrawal_task
        assert withdrawn.version == 2
        inflight = await state(value, created)
        assert inflight["call_status"] == ToolCallStatus.RUNNING.value
        assert inflight["dispatched"] and inflight["dispatch_events"] == 1
        assert inflight["effect_status"] == EffectStatus.OPEN.value
        assert inflight["active_pins"] > 0
        assert inflight["ledger"]["reserve"] > 0
        assert inflight["ledger"]["release"] == inflight["ledger"]["settle"] == 0
        with pytest.raises(ForbiddenError):
            await create_approved(value)
        network_proceed.set()
        async with asyncio.timeout(20):
            await task
        final = await state(value, created)
        assert final["call_status"] == ToolCallStatus.SUCCEEDED.value
        assert final["effect_status"] == EffectStatus.EXECUTED.value
        assert final["active_pins"] == 0 and final["ledger"]["settle"] > 0
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
        evidence("dispatch-before-withdraw", {"wait": waits, "inflight": inflight, "final": final})
    finally:
        commit_dispatch.set()
        network_proceed.set()
        await cancel_tasks(task, withdrawal_task)
        await value.runtime.close()


@pytest.mark.parametrize(
    "revoked",
    [
        "principal_disabled",
        "principal_permissions",
        "report_grant",
        "signer_disabled",
        "signer_permissions",
        "signer_report_grant",
    ],
)
async def test_approved_report_rechecks_current_authority_before_dispatch(
    report_context, tmp_path, revoked
):
    value = await setup_export(report_context, tmp_path)
    try:
        signer = value.ctx.principal
        if revoked.startswith("signer_"):
            # 请求者只有读取/导出权；签核来自另一个显式授权主体。
            value.ctx.principal = await seed_principal(
                value.ctx.factory,
                principal_id="z-report-requester",
                token="p6-distinct-requester-token-0123456789abcdef",
                permissions=[*P6_PERMISSIONS, "view_report_content"],
            )
            await grant(value.ctx, ["read", "export"])
        created = await create_approved(value)
        if revoked in {"report_grant", "signer_report_grant"}:
            requester = value.ctx.principal
            if revoked == "signer_report_grant":
                value.ctx.principal = signer
            await grant(value.ctx, [], expected_version=1)
            value.ctx.principal = requester
        else:
            await seed_principal(
                value.ctx.factory,
                principal_id=signer.principal_id,
                permissions=P6_PERMISSIONS
                if revoked.endswith("permissions")
                else [*P6_PERMISSIONS, "view_report_content", "sign_report_content"],
                enabled=not revoked.endswith("disabled"),
            )
        await run_worker(value, created)
        final = await state(value, created)
        assert final["call_status"] == ToolCallStatus.DENIED.value
        assert final["dispatch_events"] == 0 and not final["dispatched"]
        assert final["active_pins"] == 0
        assert final["effect_status"] == EffectStatus.NOT_EXECUTED.value
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 0
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 0
        evidence("revoked-" + revoked, final)
    finally:
        await value.runtime.close()


async def test_inline_registration_locks_signer_before_requester(
    report_context, tmp_path, monkeypatch
):
    value = await setup_export(report_context, tmp_path)
    signer = value.ctx.principal
    value.ctx.principal = await seed_principal(
        value.ctx.factory,
        principal_id="z-inline-requester",
        token="p6-inline-requester-token-0123456789abcdef",
        permissions=[*P6_PERMISSIONS, "view_report_content"],
    )
    await grant(value.ctx, ["read", "export"])
    registry = ActionRegistry([DiligenceAction(), value.runtime.action])
    value.runtime.bind_action_registry(registry)
    value.worker = RunWorker(
        value.ctx.factory,
        registry=registry,
        provider_root=str(tmp_path / "inline-provider"),
        workflow_enabled=True,
    )
    entered = asyncio.Event()
    holder = {}
    original = report_execution.admit_report
    task = None

    async def admission(session, requester_id, material):
        holder["registration_pid"] = await session.scalar(text("SELECT pg_backend_pid()"))
        entered.set()
        return await original(session, requester_id, material)

    monkeypatch.setattr(report_execution, "admit_report", admission)
    try:
        run = await value.runtime.create_diligence(
            value.ctx.principal,
            input_sha256=value.ctx.run.execution_config["diligence_input_sha256"],
            request_id=uuid.uuid4(),
            budget_limits={"tokens": "0", "tool_calls": "6", "replans": "2"},
            intents=[{"after_stage": "facts", "tool": "export_report", "input": value.intent}],
        )
        async with value.ctx.factory() as lock_session:
            blocker = await lock_session.scalar(text("SELECT pg_backend_pid()"))
            await lock_session.get(GovernancePrincipal, signer.principal_id, with_for_update=True)
            task = asyncio.create_task(run_worker(value, SimpleNamespace(run=run)))
            async with asyncio.timeout(20):
                await entered.wait()
            waits = await wait_blocked(value.ctx.factory, holder["registration_pid"], blocker, task)
            async with value.ctx.factory() as observer:
                # 旧先锁 requester 的实现会在这里抛 PG 55P03；正确实现正在等
                # 字典序较小的 signer，尚未锁 requester，也没有建立反向等待链。
                requester = await observer.scalar(
                    select(GovernancePrincipal)
                    .where(GovernancePrincipal.principal_id == value.ctx.principal.principal_id)
                    .with_for_update(nowait=True)
                )
                assert requester is not None
            await lock_session.commit()
        async with asyncio.timeout(20):
            await task
        async with value.ctx.factory() as session:
            calls = (
                await session.scalars(select(ToolCall).where(ToolCall.run_id == run.run_id))
            ).all()
            assert len(calls) == 1 and calls[0].status is ToolCallStatus.PENDING
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(RunEvent)
                    .where(RunEvent.run_id == run.run_id, RunEvent.type == "dispatch_intent")
                )
                == 0
            )
        evidence(
            "inline-sorted-principal-locks",
            {
                "wait": waits,
                "requester_nowait_acquired": True,
                "call_count": 1,
                "dispatch_events": 0,
            },
        )
    finally:
        await cancel_tasks(task)
        await value.runtime.close()


async def test_authenticated_missing_global_view_cannot_distinguish_known_report(
    report_context, tmp_path
):
    value = await setup_export(report_context, tmp_path)
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        stored = ReportStore(value.manifest).lookup(
            str(created.call.call_id), created.call.action_fingerprint
        )
        artifact_ref = stored["result"]["artifact_ref"]
    finally:
        await value.runtime.close()
    await seed_principal(value.ctx.factory, permissions=[*P6_PERMISSIONS, "sign_report_content"])
    config = make_p6_config(
        tmp_path,
        inline_worker=False,
        governance={"report_export": value.manifest, "expiry_scan_enabled": False},
    )
    app = make_p6_app(value.ctx.factory, config)
    results = {}
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        for label, run_id in (("known", value.ctx.run.run_id), ("unknown", uuid.uuid4())):
            results[label] = {}
            for route in (
                f"governance/reports/{run_id}",
                f"governance/reports/{run_id}/exports/{artifact_ref}",
                f"runs/{run_id}/report",
                f"runs/{run_id}/findings",
            ):
                response = await client.get("/api/v1/" + route)
                assert response.status_code == 404, response.text
                assert "报告不存在" in response.text
                assert value.ctx.report.data not in response.content
                results[label][route] = response.status_code
        missing_token = await client.get(
            f"/api/v1/governance/reports/{value.ctx.run.run_id}",
            headers={"Authorization": ""},
        )
        assert missing_token.status_code == 401
    evidence("global-view-preserves-nonexistence", {"statuses": results, "anonymous_status": 401})

"""存活旧 worker 跨自然 lease 接管后迟发；供应商幂等显式关闭。"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from scripts.p6_late_owner_probe import validate_claim_window
from sqlalchemy import text

from app.errors import ApprovalDeniedError, RunStateConflictError
from app.runs import repository as core
from app.workflow import repository as workflow
from tests.p6_acceptance_support import (
    BUDGET,
    approval_for,
    call_for,
    create_workflow,
    decide,
    evidence,
    execute,
    journal,
    tool_input,
)
from tests.p6_acceptance_support import acceptance as acceptance
from tests.p6_support import seed_principal

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]
TOOLS = ("export_report", "import_document", "delete_document", "purge_run_data")
SCENARIOS = [
    (mode, tool) for mode in ("not_found", "already_received", "no_receipt") for tool in TOOLS
]
SCENARIOS += [("revoked", tool) for tool in ("export_report", "delete_document")]


async def resume(ctx, run):
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    await workflow.resume(
        ctx.factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
    )
    await execute(ctx, run)


async def snapshot(ctx, run):
    tables = (
        "runs",
        "run_workflows",
        "run_steps",
        "run_events",
        "budget_ledger",
        "tool_calls",
        "approvals",
        "approval_grants",
        "governance_resource_pins",
        "governance_effects",
        "governance_resources",
        "audit_logs",
        "diligence_publications",
    )
    async with ctx.factory() as session:
        return {
            table: sorted(
                (
                    await session.scalars(
                        # 隔离 schema 内只有本测试的一个 run；连同无 run_id 的 pin/效果一起比对。
                        text(f'SELECT to_jsonb(t)::text FROM "{table}" t'),  # noqa: S608
                    )
                ).all()
            )
            for table in tables
        }


async def stop_probe(process):
    if process.returncode is None:
        if os.name == "nt":
            # Windows venv launcher 与实际 worker 不是同一 PID；只终止本测试创建的整棵树。
            killer = await asyncio.create_subprocess_exec(
                str(Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"),
                "/PID",
                str(process.pid),
                "/T",
                "/F",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(killer.wait(), timeout=10)
        else:
            process.kill()
    await asyncio.wait_for(process.communicate(), timeout=10)


@pytest.mark.parametrize("mode,tool", SCENARIOS, ids=[f"{mode}-{tool}" for mode, tool in SCENARIOS])
async def test_living_owner_cannot_turn_temporary_absence_into_business_retry(
    acceptance, tmp_path, monkeypatch, mode, tool
):
    ctx = acceptance
    monkeypatch.setenv("P6_FAKE_NO_IDEMPOTENCY", "1")
    if mode == "no_receipt":
        monkeypatch.setenv("P6_FAKE_RECEIPT_QUERY", "disabled")
    await ctx.runtime.client.close()
    suffix = uuid.uuid4().hex
    run = await create_workflow(ctx, tool, suffix=suffix)
    await execute(ctx, run)
    approval = await approval_for(ctx, run)
    await decide(ctx, approval)
    original = await call_for(ctx, run)
    point = "P6_after_response" if mode == "already_received" else "P6_before_send"
    control = tmp_path / "control"
    nonce = uuid.uuid4()
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        not in (
            "P4_CRASH_POINT",
            "P4_CRASH_STAGE",
            "P4_PROBE",
        )
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(ROOT / "scripts/p6_late_owner_probe.py"),
        "--schema",
        ctx.schema,
        "--run-id",
        str(run.run_id),
        "--provider-root",
        str(tmp_path / "provider"),
        "--pause-point",
        point,
        "--tool",
        tool,
        "--control-dir",
        str(control),
        "--release-token",
        str(nonce),
        env={**env, "PYTHONIOENCODING": "utf-8"},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(20):
            while True:
                assert process.returncode is None, "旧 worker 提前退出，不能算存活暂停"
                try:
                    proof = [
                        json.loads(line)
                        for line in (control / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                    ]
                except (FileNotFoundError, json.JSONDecodeError):
                    proof = []
                if proof:
                    break
                await asyncio.sleep(0.05)
        paused = proof[0]
        assert paused["event"] == "paused" and paused["pid"] != os.getpid()
        assert paused["mode"] == "blocking_main_thread" and paused["point"] == point
        assert paused["heartbeat_quiesced"] and paused["heartbeat_inflight"] == 0
        assert paused["run_id"] == str(run.run_id) and paused["call_id"] == str(original.call_id)
        assert paused["step_id"] == str(original.step_id)
        assert paused["fingerprint"] == original.action_fingerprint
        before = await core.get_run(ctx.factory, run.run_id)
        assert before.budget_snapshot["tool_calls"]["reserved"] == "1"
        assert len(journal(ctx)) == (1 if mode == "already_received" else 0)
        async with ctx.factory() as session:
            probe_started = await session.scalar(text("SELECT clock_timestamp()"))
        early = await core.claim_run(
            ctx.factory,
            run.run_id,
            worker_instance="p6-early-contender",
            lease_ttl_s=6,
            include_workflows=True,
        )
        async with ctx.factory() as session:
            probe_finished = await session.scalar(text("SELECT clock_timestamp()"))
        validate_claim_window(
            before.lease_expires_at, probe_started, probe_finished, early is not None
        )
        # 只等 PG 自然 lease 到期；不更新 owner、过期时间或 fencing。
        fencing = await execute(ctx, run, natural_wait=True)
        assert fencing > before.fencing_token and process.returncode is None
        assert (await call_for(ctx, run)).status.value == "unknown"
        # 暂停中的未决效果也不能通过新请求 ID/独立 run/新审批洗掉。
        error = (
            ApprovalDeniedError
            if tool in ("delete_document", "purge_run_data")
            else RunStateConflictError
        )
        reason = "unknown 引用" if error is ApprovalDeniedError else "未决占位"
        with pytest.raises(error, match=reason):
            await ctx.runtime.create_request(
                ctx.principal,
                create_request_id=uuid.uuid4(),
                tool=tool,
                tool_input=tool_input(tool, suffix),
                budget_limits={**BUDGET, "replans": "0"},
                trace_id=None,
            )
        queried, answers, actual = [], [], ctx.runtime.client.call_tool

        async def track(*args, **kwargs):
            queried.append(args[0])
            response = await actual(*args, **kwargs)
            answers.append(response.structured["result"].get("found"))
            return response

        monkeypatch.setattr(ctx.runtime.client, "call_tool", track)
        await resume(ctx, run)
        intermediate = await core.get_run(ctx.factory, run.run_id)
        intermediate_call = await call_for(ctx, run)
        assert process.returncode is None
        assert queried == ["get_tool_receipt"]
        assert answers == ([] if mode == "no_receipt" else [mode == "already_received"])
        assert len(journal(ctx)) == (1 if mode == "already_received" else 0)
        if mode == "already_received":
            assert intermediate_call.status.value == "succeeded"
        else:
            assert intermediate_call.status.value == "unknown"
            assert intermediate.budget_snapshot["tool_calls"]["reserved"] == (
                "2" if mode == "no_receipt" else "1"
            )
            with pytest.raises(RunStateConflictError):
                await ctx.runtime.renew(
                    ctx.principal,
                    call_id=original.call_id,
                    renewal_request_id=uuid.uuid4(),
                    expected_call_version=intermediate_call.version,
                )
        if mode == "revoked":
            await seed_principal(ctx.factory, permissions=[])
        frozen = await snapshot(ctx, run)
        # 原子写入释放文件；run 与 nonce 绑定，不能读到一半 JSON 或误用旧文件。
        release = control / "release.tmp"
        release.write_text(
            json.dumps({"run_id": str(run.run_id), "token": str(nonce)}), encoding="utf-8"
        )
        release.replace(control / "release.json")
        _stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=30)
        assert process.returncode == 0, stderr.decode(errors="replace")
        events = [
            json.loads(line)
            for line in (control / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        assert [e["event"] for e in events] == [
            "paused",
            "resumed",
            "stale_settlement_rejected",
            "lease_lost",
        ]
        assert len({e["pid"] for e in events}) == 1
        assert events[2]["fencing_token"] == before.fencing_token
        assert await snapshot(ctx, run) == frozen  # 旧结果不改步骤、账本、审批、pin、审计或事件。
        assert len(journal(ctx)) == 1
        assert journal(ctx)[0]["call_id"] == str(original.call_id)
        assert journal(ctx)[0]["request_fingerprint"] == original.action_fingerprint
        if mode != "already_received":
            await resume(ctx, run)
        final, call = await core.get_run(ctx.factory, run.run_id), await call_for(ctx, run)
        assert call.call_id == original.call_id and call.step_id == original.step_id
        succeeded = mode in ("not_found", "already_received")
        assert call.status.value == ("succeeded" if succeeded else "unknown")
        expected_spent = {
            "not_found": "3",
            "already_received": "2",
            "no_receipt": "0",
            "revoked": "1",
        }[mode]
        assert final.budget_snapshot["tool_calls"]["spent"] == expected_spent
        assert final.budget_snapshot["tool_calls"]["reserved"] == (
            "0" if succeeded else "2" if mode == "no_receipt" else "1"
        )
        assert queried == ["get_tool_receipt"] * (2 if mode == "not_found" else 1)
        async with ctx.factory() as session:
            assert await session.scalar(text("SELECT count(*) FROM runs")) == 1
            assert await session.scalar(text("SELECT count(*) FROM approvals")) == 1
            assert await session.scalar(text("SELECT attempts FROM approval_grants")) == 1
            assert await session.scalar(
                text("SELECT count(*) FROM governance_resource_pins WHERE status='active'")
            ) == (0 if succeeded else 1)
            assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == (
                1 if succeeded else 0
            )
        evidence(
            f"late-owner-{mode}-{tool}",
            {
                "early_probe": {
                    "started_at": probe_started.isoformat(),
                    "finished_at": probe_finished.isoformat(),
                    "old_expiry": before.lease_expires_at.isoformat(),
                    "acquired": early is not None,
                },
                "mode": mode,
                "tool": tool,
                "point": point,
                "status": "passed",
                "run_id": str(run.run_id),
                "call_id": str(call.call_id),
                "events": events,
                "fencing_before": before.fencing_token,
                "fencing_after": fencing,
                "lease_expiry": "natural",
                "supplier_idempotency": False,
                "old_owner_alive_during_takeover": True,
                "business_sends": len(journal(ctx)),
                "new_owner_business_sends": 0,
                "query_sends": queried,
                "query_found": answers,
                "stale_local_writes": 0,
                "final_call": call.status.value,
                "budget": final.budget_snapshot,
            },
        )
    finally:
        await stop_probe(process)

"""P6 来源流程三个发送窗口各十次真实进程终止，不重置 lease。"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from app.db.models.governance import Approval, ToolCall
from app.db.models.runs import Run
from app.runs import repository as core
from app.workflow import repository as workflow
from tests.p6_acceptance_support import (
    acceptance as acceptance,
)
from tests.p6_acceptance_support import (
    approval_for,
    call_for,
    create_workflow,
    decide,
    evidence,
    execute,
    journal,
)

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]
POINTS = ("P6_before_send", "P6_after_response", "P6_after_commit")
HIGH_RISK = ("export_report", "delete_document", "import_document", "purge_run_data")


@pytest.mark.parametrize("repeat", range(10), ids=lambda n: f"trial-{n + 1:02d}")
@pytest.mark.parametrize("point", POINTS)
async def test_real_worker_termination_three_windows(
    acceptance, tmp_path, monkeypatch, point, repeat
):
    ctx = acceptance
    tool = HIGH_RISK[repeat % len(HIGH_RISK)]
    run = await create_workflow(ctx, tool)
    await execute(ctx, run)
    approval = await approval_for(ctx, run)
    assert approval is not None and approval.status.value == "pending"
    assert journal(ctx) == []
    await decide(ctx, approval)
    original = await call_for(ctx, run)
    proof = tmp_path / "crash.jsonl"
    env = {
        **os.environ,
        "P4_CRASH_POINT": point,
        "P4_CRASH_STAGE": tool,
        "P4_PROBE": str(proof),
        "PYTHONIOENCODING": "utf-8",
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(ROOT / "scripts/p6_workflow_probe.py"),
        "--schema",
        ctx.schema,
        "--run-id",
        str(run.run_id),
        "--provider-root",
        str(tmp_path / "provider"),
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=45)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    assert process.returncode != 0 and proof.exists(), stderr.decode(errors="replace")
    proofs = [json.loads(line) for line in proof.read_text(encoding="utf-8").splitlines()]
    assert len(proofs) == 1
    record = proofs[0]
    assert record["point"] == point and record["pid"] != os.getpid()
    assert record["run_id"] == str(run.run_id)
    assert record["call_id"] == str(original.call_id)
    assert record["step_id"] == str(original.step_id)
    assert record["fingerprint"] == original.action_fingerprint
    before = await core.get_run(ctx.factory, run.run_id)
    before_call = await call_for(ctx, run)
    count_before = len(journal(ctx))
    assert count_before == (0 if point == "P6_before_send" else 1)
    assert before_call.status.value == ("succeeded" if point == "P6_after_commit" else "running")
    assert before.budget_snapshot["tool_calls"]["spent"] == (
        "1" if point == "P6_after_commit" else "0"
    )
    assert before.budget_snapshot["tool_calls"]["reserved"] == (
        "0" if point == "P6_after_commit" else "1"
    )
    sends = []
    actual_call = ctx.runtime.client.call_tool

    async def track(*args, **kwargs):
        sends.append(args[0])
        return await actual_call(*args, **kwargs)

    monkeypatch.setattr(ctx.runtime.client, "call_tool", track)
    # 不更新 lease_owner/lease_expires_at；只能等旧进程的真实 lease 自然到期。
    new_fencing = await execute(ctx, run, natural_wait=True)
    assert new_fencing > before.fencing_token
    if point != "P6_after_commit":
        progress = await workflow.load_progress(ctx.factory, run.run_id)
        assert progress["phase"] == "suspended" and progress["block_reason"] == "unconfirmed_calls"
        await workflow.resume(
            ctx.factory,
            run.run_id,
            request_id=uuid.uuid4(),
            expected_version=progress["version"],
        )
        await execute(ctx, run)
    final = await core.get_run(ctx.factory, run.run_id)
    final_call = await call_for(ctx, run)
    assert len(journal(ctx)) == count_before
    assert sends == ([] if point == "P6_after_commit" else ["get_tool_receipt"])
    assert final_call.call_id == original.call_id and final_call.step_id == original.step_id
    assert final.budget_snapshot["tool_calls"]["spent"] == (
        "2" if point == "P6_after_response" else "1"
    )
    if point == "P6_before_send":
        # 已提交发送意图；查不到回执不能证明未执行，保持 unknown 和原预留。
        assert final.status.value == "running" and final_call.status.value == "unknown"
        assert final.budget_snapshot["tool_calls"]["reserved"] == "1"
    else:
        assert final.status.value == "succeeded" and final_call.status.value == "succeeded"
        assert final.budget_snapshot["tool_calls"]["reserved"] == "0"
    async with ctx.factory() as session:
        assert await session.scalar(select(func.count()).select_from(Run)) == 1
        assert await session.scalar(select(func.count()).select_from(ToolCall)) == 1
        assert await session.scalar(select(func.count()).select_from(Approval)) == 1
        assert (await session.get(Approval, approval.approval_id)).status.value == "approved"
        assert await session.scalar(
            text("SELECT count(*) FROM governance_resource_pins WHERE status='active'")
        ) == (1 if point == "P6_before_send" else 0)
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == (
            0 if point == "P6_before_send" else 1
        )
        assert await session.scalar(
            text("SELECT count(*) FROM budget_ledger WHERE dimension='tool_calls' AND op='settle'")
        ) == (2 if point == "P6_after_response" else 1)
    evidence(
        f"crash-{point}-{repeat + 1:02d}",
        {
            "point": point,
            "trial": repeat + 1,
            "tool": tool,
            "risk": str(original.risk),
            "status": "passed",
            "process_exit": process.returncode,
            "launcher_pid": process.pid,
            "probe": record,
            "lease_expiry": "natural",
            "fencing_before": before.fencing_token,
            "fencing_after": new_fencing,
            "business_sends_before": count_before,
            "business_sends_after": len(journal(ctx)),
            "recovery_sends": sends,
            "final_run": final.status.value,
            "final_call": final_call.status.value,
            "budget": final.budget_snapshot,
        },
    )

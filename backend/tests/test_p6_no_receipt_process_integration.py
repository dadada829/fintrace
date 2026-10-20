"""真实 worker 终止后供应商不提供回执：原动作和查询均不盲重发。"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from app.errors import RunStateConflictError
from app.runs import repository as core
from app.workflow import repository as workflow
from tests.p6_acceptance_support import acceptance as acceptance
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
TOOLS = ("export_report", "import_document", "delete_document", "purge_run_data")
ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("tool", TOOLS)
async def test_dead_owner_without_receipt_keeps_both_reservations(
    acceptance, tmp_path, monkeypatch, tool
):
    ctx = acceptance
    monkeypatch.setenv("P6_FAKE_RECEIPT_QUERY", "disabled")
    await ctx.runtime.client.close()
    run = await create_workflow(ctx, tool)
    await execute(ctx, run)
    approval = await approval_for(ctx, run)
    await decide(ctx, approval)
    original = await call_for(ctx, run)
    proof = tmp_path / "no-receipt-crash.jsonl"
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(ROOT / "scripts/p6_workflow_probe.py"),
        "--schema",
        ctx.schema,
        "--run-id",
        str(run.run_id),
        "--provider-root",
        str(tmp_path / "provider"),
        env={
            **os.environ,
            "P4_CRASH_POINT": "P6_after_response",
            "P4_CRASH_STAGE": tool,
            "P4_PROBE": str(proof),
            "PYTHONIOENCODING": "utf-8",
        },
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
    records = [json.loads(line) for line in proof.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 1
    record = records[0]
    assert record["pid"] != os.getpid() and record["point"] == "P6_after_response"
    assert record["call_id"] == str(original.call_id)
    assert record["step_id"] == str(original.step_id)
    assert record["fingerprint"] == original.action_fingerprint
    before = await core.get_run(ctx.factory, run.run_id)
    fencing = await execute(ctx, run, natural_wait=True)
    assert fencing > before.fencing_token
    queries, actual = [], ctx.runtime.client.call_tool

    async def track(*args, **kwargs):
        queries.append(args[0])
        return await actual(*args, **kwargs)

    monkeypatch.setattr(ctx.runtime.client, "call_tool", track)
    for _ in range(3):
        progress = await workflow.load_progress(ctx.factory, run.run_id)
        assert progress["phase"] == "suspended" and progress["block_reason"] == "unconfirmed_calls"
        await workflow.resume(
            ctx.factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
        )
        await execute(ctx, run)
    final, call = await core.get_run(ctx.factory, run.run_id), await call_for(ctx, run)
    assert final.status.value == "running" and call.status.value == "unknown"
    assert call.call_id == original.call_id and call.step_id == original.step_id
    assert call.reconcile_attempts == 1
    assert queries == ["get_tool_receipt"] and len(journal(ctx)) == 1
    assert final.budget_snapshot["tool_calls"]["spent"] == "0"
    assert final.budget_snapshot["tool_calls"]["reserved"] == "2"
    with pytest.raises(RunStateConflictError):
        await ctx.runtime.renew(
            ctx.principal,
            call_id=call.call_id,
            renewal_request_id=uuid.uuid4(),
            expected_call_version=call.version,
        )
    async with ctx.factory() as session:
        assert (
            await session.scalar(
                text("SELECT count(*) FROM governance_resource_pins WHERE status='active'")
            )
            == 1
        )
        assert await session.scalar(text("SELECT count(*) FROM diligence_publications")) == 0
        assert await session.scalar(text("SELECT count(*) FROM approvals")) == 1
        assert (
            await session.scalar(
                text(
                    "SELECT count(*) FROM budget_ledger "
                    "WHERE dimension='tool_calls' AND op='settle'"
                )
            )
            == 0
        )
    evidence(
        f"no-receipt-{tool}",
        {
            "tool": tool,
            "status": "passed",
            "probe": record,
            "launcher_pid": process.pid,
            "process_exit": process.returncode,
            "fencing_before": before.fencing_token,
            "fencing_after": fencing,
            "lease_expiry": "natural",
            "resume_attempts": 3,
            "queries": queries,
            "business_sends": len(journal(ctx)),
            "final_call": call.status.value,
            "budget": final.budget_snapshot,
        },
    )

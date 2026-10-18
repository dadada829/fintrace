"""WP03 最小原子性、真实进程终止和自然 lease 恢复；只写随机自有 schema。"""

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.models.runs import RunStep, StepStatus
from app.diligence.local import execute_local_analysis
from app.runs import repository
from app.runs.recovery import reconcile_orphaned_steps

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.integration


def _record(case, value):
    directory = os.environ.get("P5_PROBE_EVIDENCE_DIR")
    if directory:
        path = Path(directory) / f"{case}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )


@pytest_asyncio.fixture
async def probe(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from scripts.p5_local_probe import local_probe

    async with local_probe() as context:
        yield context


async def _claimed(probe, ttl=60):
    from scripts.p5_local_probe import create_probe_run

    run_id = await create_probe_run(probe.factory)
    claimed = await repository.claim_run(
        probe.factory, run_id, worker_instance="p5-owner", lease_ttl_s=ttl
    )
    assert claimed is not None
    step = (await repository.list_steps(probe.factory, run_id))[0]
    return run_id, step.step_id, claimed[0]


async def _execute(probe, run_id, step_id, token, *, writer=None, version=0, owner="p5-owner"):
    from scripts.p5_local_probe import inputs, persist_probe

    snapshot, policy, resources = inputs()
    return await execute_local_analysis(
        probe.factory,
        run_id,
        step_id,
        worker_instance=owner,
        fencing_token=token,
        snapshot=snapshot,
        policy=policy,
        resources=resources,
        expected_workflow_version=version,
        persist=writer or persist_probe,
    )


async def _shape(probe, run_id):
    async with probe.factory() as session:
        row = (
            (
                await session.execute(
                    text("SELECT status::text,receipt,result FROM run_steps WHERE run_id=:run"),
                    {"run": run_id},
                )
            )
            .mappings()
            .one()
        )
        artifacts = await session.scalar(
            text("SELECT count(*) FROM p5_local_result_probe WHERE run_id=:run"), {"run": run_id}
        )
        saved = await session.scalar(
            text(
                "SELECT count(*) FROM run_events WHERE run_id=:run "
                "AND type='diligence_candidate_saved'"
            ),
            {"run": run_id},
        )
        succeeded = await session.scalar(
            text("SELECT count(*) FROM run_events WHERE run_id=:run AND type='step_succeeded'"),
            {"run": run_id},
        )
        sends = await session.scalar(
            text("SELECT count(*) FROM run_events WHERE run_id=:run AND type='dispatch_intent'"),
            {"run": run_id},
        )
        ledger = await session.scalar(
            text("SELECT count(*) FROM budget_ledger WHERE run_id=:run"), {"run": run_id}
        )
    return dict(row) | {
        "artifacts": artifacts,
        "saved": saved,
        "succeeded": succeeded,
        "sends": sends,
        "ledger": ledger,
    }


async def test_real_result_step_and_events_commit_once_and_replay_skips_writer(probe):
    run_id, step_id, token = await _claimed(probe)
    first = await _execute(probe, run_id, step_id, token)

    async def forbidden(session, artifact):
        raise AssertionError("committed domain result rewritten")

    restored = await _execute(probe, run_id, step_id, token, writer=forbidden)
    assert restored == first
    shape = await _shape(probe, run_id)
    assert (shape["artifacts"], shape["saved"], shape["succeeded"]) == (1, 1, 1)
    assert shape["receipt"] is None and shape["ledger"] == 0 and shape["sends"] == 0
    assert shape["result"]["analysis_sha256"] == first.sha256
    async with probe.factory() as session:
        stored = await session.scalar(
            text("SELECT payload FROM p5_local_result_probe WHERE run_id=:run"), {"run": run_id}
        )
    assert stored == first.model_dump(mode="json")
    _record("atomic-and-replay", {k: v for k, v in shape.items() if k != "result"})


async def test_domain_insert_then_database_failure_rolls_back_all_members(probe):
    from scripts.p5_local_probe import persist_probe

    run_id, step_id, token = await _claimed(probe)

    async def fail_after_insert(session, artifact):
        await persist_probe(session, artifact)
        await session.execute(text("SELECT 1/0"))

    with pytest.raises(DBAPIError):
        await _execute(probe, run_id, step_id, token, writer=fail_after_insert)
    failed = await _shape(probe, run_id)
    assert failed["status"] == "running" and failed["result"] is None
    assert (failed["artifacts"], failed["saved"], failed["succeeded"]) == (0, 0, 0)
    _record("database-failure-rollback", failed)
    await _execute(probe, run_id, step_id, token)
    assert (await _shape(probe, run_id))["artifacts"] == 1


@pytest.mark.parametrize("fault", ["workflow_version", "fencing", "unknown", "cancel", "dispatch"])
async def test_invalid_commit_cannot_write_domain_result(probe, fault):
    run_id, step_id, token = await _claimed(probe)
    await repository.start_step(
        probe.factory, run_id, step_id, worker_instance="p5-owner", fencing_token=token
    )
    version = 0
    if fault == "workflow_version":
        version = 1
    elif fault == "fencing":
        token += 1
    elif fault == "cancel":
        await repository.request_cancel(probe.factory, run_id)
    else:
        async with probe.factory() as session:
            run = await repository.lock_run(
                session, run_id, worker_instance="p5-owner", fencing_token=token
            )
            if fault == "unknown":
                step = await session.get(RunStep, step_id)
                step.status = StepStatus.UNKNOWN
            else:
                repository.append_event(
                    session, run, "dispatch_intent", {"step_id": str(step_id), "attempt": 1}
                )
            await session.commit()
    with pytest.raises((ValueError, repository.InvalidTransitionError, repository.LeaseLostError)):
        await _execute(probe, run_id, step_id, token, version=version)
    shape = await _shape(probe, run_id)
    assert (shape["artifacts"], shape["saved"], shape["succeeded"]) == (0, 0, 0)
    _record(f"reject-{fault}", shape)


@pytest.mark.parametrize(
    "point", ["P5_local_flushed_before_commit", "P5_local_after_commit_before_response"]
)
async def test_process_kill_and_natural_lease_recovery(probe, tmp_path, point):
    run_id, step_id, token = await _claimed(probe, ttl=6)
    proof = tmp_path / "crash.jsonl"
    env = dict(os.environ, P4_CRASH_POINT=point, P4_PROBE=str(proof), PYTHONIOENCODING="utf-8")
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(ROOT / "scripts/p5_local_probe.py"),
        "--schema",
        probe.schema,
        "--run-id",
        str(run_id),
        "--step-id",
        str(step_id),
        "--owner",
        "p5-owner",
        "--fencing",
        str(token),
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=30)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    assert process.returncode != 0, (stdout, stderr)
    assert proof.exists(), stderr.decode(errors="replace")
    assert json.loads(proof.read_text(encoding="utf-8"))["point"] == point
    after = await _shape(probe, run_id)
    expected = 0 if point == "P5_local_flushed_before_commit" else 1
    assert (after["artifacts"], after["saved"], after["succeeded"]) == (
        expected,
        expected,
        expected,
    )
    if not expected:
        # 自然等到 lease 过期，不修改 lease_expires_at 或 fencing。
        for _ in range(160):
            claimed = await repository.claim_run(
                probe.factory, run_id, worker_instance="p5-recovery", lease_ttl_s=60
            )
            if claimed:
                break
            await asyncio.sleep(0.05)
        assert claimed is not None
        report = await reconcile_orphaned_steps(
            probe.factory, run_id, worker_instance="p5-recovery", fencing_token=claimed[0]
        )
        assert report.decisions[0].window == "W1"
        await _execute(probe, run_id, step_id, claimed[0], owner="p5-recovery")
    else:

        async def forbidden(session, artifact):
            raise AssertionError("response loss must not rewrite committed result")

        await _execute(probe, run_id, step_id, token, writer=forbidden)
    final = await _shape(probe, run_id)
    assert (final["artifacts"], final["saved"], final["succeeded"]) == (1, 1, 1)
    assert final["receipt"] is None and final["sends"] == 0 and final["ledger"] == 0
    _record(
        point,
        {
            "probe": json.loads(proof.read_text(encoding="utf-8")),
            "child_exit_code": process.returncode,
            "after_kill": {k: v for k, v in after.items() if k != "result"},
            "after_recovery": {k: v for k, v in final.items() if k != "result"},
            "lease_expiry": "natural" if not expected else "committed result reused without write",
        },
    )

"""暂停探针的控制边界；不访问数据库或真实服务。"""

import asyncio
import json
import sys
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from scripts import p6_late_owner_probe as probe

from app.mcp.client import StdioMcpClient


@pytest.mark.parametrize(
    "acquired,start,end,valid",
    [
        (False, -2, -1, True),
        (True, -1, 1, True),
        (True, -2, -1, False),
        (False, 0, 1, False),
    ],
)
def test_claim_judgment_uses_database_time_window(acquired, start, end, valid):
    expiry = datetime(2026, 10, 21, tzinfo=UTC)
    if valid:
        probe.validate_claim_window(
            expiry, expiry + timedelta(seconds=start), expiry + timedelta(seconds=end), acquired
        )
    else:
        with pytest.raises(AssertionError):
            probe.validate_claim_window(
                expiry, expiry + timedelta(seconds=start), expiry + timedelta(seconds=end), acquired
            )


async def test_pause_barrier_drains_heartbeat_and_blocks_new_transactions():
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def heartbeat():
        calls.append("entered")
        started.set()
        await release.wait()
        calls.append("committed")
        return True

    barrier = probe.HeartbeatBarrier(heartbeat)
    task = asyncio.create_task(barrier.heartbeat())
    await started.wait()
    draining = asyncio.create_task(barrier.stop())
    await asyncio.sleep(0)
    assert not draining.done() and barrier.active == 1
    assert await barrier.heartbeat() is True and calls == ["entered"]
    release.set()
    await task
    await draining
    assert calls == ["entered", "committed"] and barrier.active == 0


def arguments(tmp_path, **changes):
    return SimpleNamespace(
        **{
            "schema": "p6_test_" + "a" * 32,
            "run_id": uuid.uuid4(),
            "control_dir": tmp_path / "control",
            "pause_point": "P6_before_send",
            "tool": "export_report",
            "release_token": uuid.uuid4(),
            "pause_timeout": 1,
            **changes,
        }
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"schema": "public"},
        {"schema": "p6_test_abc"},
        {"pause_point": "unregistered"},
        {"tool": "purge_unknown"},
        {"pause_timeout": 0},
        {"pause_timeout": 91},
        {"pause_timeout": float("nan")},
    ],
)
def test_invalid_probe_arguments_fail_before_creating_control_directory(tmp_path, changes):
    args = arguments(tmp_path, **changes)
    with pytest.raises(ValueError):
        probe.PauseGate(args)
    assert not args.control_dir.exists()


@pytest.mark.parametrize("file", ["events.jsonl", "release.json"])
def test_stale_control_directory_is_rejected(tmp_path, file):
    args = arguments(tmp_path)
    args.control_dir.mkdir()
    (args.control_dir / file).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="拒绝复用"):
        probe.PauseGate(args)


@pytest.mark.parametrize("wrong", ["point", "stage"])
def test_other_checkpoint_is_not_paused(tmp_path, wrong):
    args = arguments(tmp_path)
    gate = probe.PauseGate(args)
    assert (
        gate.wait(
            "different" if wrong == "point" else args.pause_point,
            stage="different" if wrong == "stage" else args.tool,
        )
        is False
    )
    assert not gate.proof.exists()


@pytest.mark.parametrize("fault", ["token", "run", "none"])
def test_release_is_bound_to_current_run_and_nonce(tmp_path, fault):
    args = arguments(tmp_path)
    gate = probe.PauseGate(args)
    gate.release.write_text(
        json.dumps(
            {
                "run_id": str(uuid.uuid4() if fault == "run" else args.run_id),
                "token": str(uuid.uuid4() if fault == "token" else args.release_token),
            }
        ),
        encoding="utf-8",
    )
    if fault == "none":
        assert gate.wait(args.pause_point, stage=args.tool, run_id=str(args.run_id))
        assert gate.released
        with pytest.raises(ValueError, match="重复命中"):
            gate.wait(args.pause_point, stage=args.tool, run_id=str(args.run_id))
    else:
        with pytest.raises(ValueError, match="释放凭据"):
            gate.wait(args.pause_point, stage=args.tool, run_id=str(args.run_id))
        assert not gate.released


def test_pause_timeout_stops_without_release(tmp_path, monkeypatch):
    args = arguments(tmp_path)
    gate = probe.PauseGate(args)
    times = iter([0, 2])
    monkeypatch.setattr(probe.time, "monotonic", lambda: next(times))
    with pytest.raises(TimeoutError):
        gate.wait(args.pause_point, stage=args.tool, run_id=str(args.run_id))
    assert not gate.released


def test_checkpoint_cannot_pause_another_run(tmp_path):
    args = arguments(tmp_path)
    gate = probe.PauseGate(args)
    with pytest.raises(ValueError, match="run 归属"):
        gate.wait(args.pause_point, stage=args.tool, run_id=str(uuid.uuid4()))
    assert not gate.proof.exists()


@pytest.mark.parametrize("mode", ["single", "group", "mixed", "no_pause"])
async def test_only_real_lease_loss_is_accepted_and_instrumentation_is_restored(
    tmp_path, monkeypatch, mode
):
    events = []
    gate = SimpleNamespace(
        released=mode != "no_pause",
        record=lambda event: events.append(event),
        wait=lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(probe, "PauseGate", lambda args: gate)
    old_crash = probe.gateway.crash
    old_settle = probe.repository.settle_and_succeed
    old_heartbeat = probe.repository.heartbeat
    old_intent = probe.repository.record_dispatch_intent
    old_call = probe.gateway.McpClientPool.call_tool

    async def run(args):
        error = probe.repository.LeaseLostError("fixture stale owner")
        if mode == "single":
            raise error
        if mode == "group":
            raise ExceptionGroup("fixture workflow TaskGroup", [error])
        if mode == "mixed":
            raise ExceptionGroup(
                "fixture mixed failure", [error, RuntimeError("fixture unrelated")]
            )

    monkeypatch.setattr(probe.p6_workflow_probe, "execute", run)
    if mode in ("single", "group"):
        await probe.execute(arguments(tmp_path))
        assert events == ["lease_lost"]
    elif mode == "mixed":
        with pytest.raises(ExceptionGroup) as failure:
            await probe.execute(arguments(tmp_path))
        assert len(failure.value.exceptions) == 1
        assert isinstance(failure.value.exceptions[0], RuntimeError)
    else:
        with pytest.raises(RuntimeError, match="暂停/恢复"):
            await probe.execute(arguments(tmp_path))
    assert probe.gateway.crash is old_crash
    assert probe.repository.settle_and_succeed is old_settle
    assert probe.repository.heartbeat is old_heartbeat
    assert probe.repository.record_dispatch_intent is old_intent
    assert probe.gateway.McpClientPool.call_tool is old_call


async def test_disabled_supplier_idempotency_really_executes_duplicate_requests(
    tmp_path, monkeypatch
):
    path = tmp_path / "duplicate-journal.jsonl"
    monkeypatch.setenv("P6_FAKE_NO_IDEMPOTENCY", "1")
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(path))
    client = StdioMcpClient(command=[sys.executable, "-m", "app.mcp.fake_server"])
    call_id = str(uuid.uuid4())
    try:
        await client.start()
        for _ in range(2):
            response = await client.call_tool(
                "export_report",
                {
                    "report_id": "fixture-duplicate",
                    "report_sha256": "a" * 64,
                    "target": "exports/fixture-duplicate.pdf",
                    "format": "pdf",
                },
                request_fingerprint="b" * 64,
                call_id=call_id,
            )
            assert not response.is_error
    finally:
        await client.close()
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert [row["call_id"] for row in rows] == [call_id, call_id]
    assert [row["request_fingerprint"] for row in rows] == ["b" * 64, "b" * 64]

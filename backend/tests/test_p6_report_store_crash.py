"""直接终止实际 Python 写入进程，验证 SQLite 同一事务的提交边界。"""

import json
import os
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from app.mcp.report_store import ReportStore, initialize_store
from tests.test_p6_report_store import manifest, wire_for

# 故障控制仅在测试子进程替换 SQLite Connection，不向生产服务加入测试命令。
# ready 文件包含实际 PID，避免 Windows venv launcher PID 与 Python PID 不同。
CRASH_WORKER = r"""
import json, os, sqlite3, sys, time
from pathlib import Path
from app.mcp.report_store import ReportStore
from app.mcp.report_types import ReportWire

job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
store = ReportStore(job["manifest"])
connect = sqlite3.connect

class CrashConnection(sqlite3.Connection):
    def commit(self):
        if job["boundary"] == "after":
            super().commit()
        ready = Path(job["ready"])
        temporary = ready.with_suffix(".tmp")
        temporary.write_text(json.dumps({"pid": os.getpid(), "boundary": job["boundary"]}))
        temporary.replace(ready)
        while True:
            time.sleep(1)

def crash_connect(*args, **kwargs):
    kwargs["factory"] = CrashConnection
    return connect(*args, **kwargs)

sqlite3.connect = crash_connect
store.execute(ReportWire.model_validate(job["wire"]),
              call_id=job["call_id"], fingerprint=job["fingerprint"])
"""


def terminate_actual_writer(process, ready):
    deadline = time.monotonic() + 20
    while not ready.exists() and time.monotonic() < deadline:
        if process.poll() is not None:
            _, error = process.communicate(timeout=5)
            pytest.fail("writer exited before transaction boundary: " + error.decode())
        time.sleep(0.01)
    assert ready.exists(), "writer did not reach transaction boundary"
    state = json.loads(ready.read_text())
    actual_pid = state["pid"]
    assert isinstance(actual_pid, int) and actual_pid > 0
    assert actual_pid != os.getpid()
    os.kill(actual_pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)
    process.wait(timeout=20)
    assert process.returncode != 0
    return state


@pytest.mark.parametrize("boundary", ["before", "after"])
@pytest.mark.parametrize("rejection", [False, True])
def test_process_termination_recovers_atomic_artifact_and_call(tmp_path, boundary, rejection):
    config = manifest(tmp_path, max_storage_bytes=1 if rejection else 1048576)
    initialize_store(config)
    wire = wire_for(config)
    call_id = str(uuid.uuid4())
    ready = tmp_path / "ready.json"
    job_file = tmp_path / "job.json"
    job_file.write_text(
        json.dumps(
            {
                "manifest": config,
                "wire": wire.model_dump(mode="json"),
                "call_id": call_id,
                "fingerprint": "c" * 64,
                "boundary": boundary,
                "ready": str(ready),
            }
        ),
        encoding="utf-8",
    )
    process = subprocess.Popen(  # noqa: S603 - 固定 Python 测试子进程，无 shell
        [sys.executable, "-c", CRASH_WORKER, str(job_file)],
        cwd=Path(__file__).resolve().parents[1],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        assert terminate_actual_writer(process, ready)["boundary"] == boundary
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=20)
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()

    recovered = ReportStore(config)
    original = recovered.lookup(call_id, "c" * 64)
    assert (original is not None) is (boundary == "after")
    with recovered.connection(readonly=True) as connection:
        assert connection.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2
        assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == (
            1 if boundary == "after" else 0
        )
        assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == (
            1 if boundary == "after" and not rejection else 0
        )
    if boundary == "after":
        assert original["result"]["outcome"] == (
            "rejected_not_executed" if rejection else "created"
        )
        assert recovered.execute(wire, call_id=call_id, fingerprint="c" * 64) == original
    else:
        # 缺失证据只是 not_found；重启不会虚构拒绝或半个成功效果。
        assert original is None

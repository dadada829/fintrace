"""等待实际工程账户执行后完成独立锚定、登记及自有数据库资源清理。"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
target = Path((WORK / "windows-root.txt").read_text(encoding="utf-8").strip())
sys.path.insert(0, str(ROOT))
from scripts.p6_unified_acceptance import write_json

env = {**os.environ, "PYTHONUTF8": "0"}

def run(phase, args):
    with (WORK / (phase + ".log")).open("wb") as log:
        result = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(phase)

def wait_for(path, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if path.is_file():
            return
        exit_file = target / "inbox/application-exit.txt"
        if exit_file.is_file() and exit_file.read_text().strip() not in ("", "0"):
            raise RuntimeError("application_failed")
        time.sleep(1)
    raise TimeoutError(path.name)

phase = "waiting_actual_login"
result = {"status": "incomplete", "phase": phase}
write_json(WORK / "windows-controller.json", result)
try:
    wait_for(target / "inbox/application-before.json", 900)
    phase = "finish"
    run("windows-finish", ["scripts.p6_windows_isolation_probe", "finish", "--root", str(target)])
    wait_for(target / "inbox/application-after.json", 90)
    wait_for(target / "inbox/application-exit.txt", 30)
    if (target / "inbox/application-exit.txt").read_text().strip() != "0":
        raise RuntimeError("application_exit")
    phase = "registration"
    run("windows-register", ["scripts.p6_unified_acceptance", "windows", "--candidate",
        str(WORK / "candidate"), "--isolation-root", str(target)])
    result = {"status": "passed", "application_exit": 0}
except Exception as exc:
    result = {"status": "incomplete", "phase": phase, "error_type": type(exc).__name__}
finally:
    try:
        run("windows-cleanup", ["scripts.p6_windows_isolation_probe", "cleanup", "--root", str(target)])
    except Exception as exc:
        result["cleanup_error"] = type(exc).__name__
write_json(WORK / "windows-controller.json", result)
print(json.dumps(result), flush=True)
raise SystemExit(0 if result["status"] == "passed" else 2)

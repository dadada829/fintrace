"""Run repository checks without changing protected files; retain exact stdout/stderr."""

import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMMANDS = {
    "ruff-check": [sys.executable, "-m", "ruff", "check", "app", "tests", "../scripts", "migrations"],
    "ruff-format": [sys.executable, "-m", "ruff", "format", "--check", "app", "tests", "../scripts", "migrations"],
    "mypy": [sys.executable, "-m", "mypy", "app", "tests"],
    "pytest": [sys.executable, "-m", "pytest"],
}


def run(item):
    name, command = item
    attempt = 1
    while (HERE / f"{name}-attempt-{attempt}.log").exists():
        attempt += 1
    start = time.monotonic()
    result = subprocess.run(command, cwd=ROOT / "backend", capture_output=True)
    raw = result.stdout + b"\n--- stderr ---\n" + result.stderr
    log = HERE / f"{name}-attempt-{attempt}.log"
    log.write_bytes(raw)
    record = {"command": command[1:], "cwd": "backend", "exit_code": result.returncode,
              "elapsed_s": round(time.monotonic() - start, 3), "log": log.name}
    (HERE / f"{name}-attempt-{attempt}.json").write_bytes(
        (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode()
    )
    print(json.dumps({"check": name, **record}), flush=True)
    return result.returncode


with ThreadPoolExecutor(max_workers=4) as executor:
    selected = sys.argv[1:] or list(COMMANDS)
    exits = list(executor.map(run, ((name, COMMANDS[name]) for name in selected)))
sys.exit(1 if any(exits) else 0)

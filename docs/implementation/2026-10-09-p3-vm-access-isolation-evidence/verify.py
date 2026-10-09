"""本阶段可复跑质量检查；新证据目录参数避免覆盖既有收据。"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).parent


def main() -> int:
    output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE / "quality"
    output.mkdir(parents=True, exist_ok=False)
    python = str(ROOT / "backend/.venv/Scripts/python.exe")
    prefix = [python, "-X", "utf8"]
    tasks = [
        ("live", ROOT, ["scripts/p3_vm_access.py", "verify", "--output", str(output / "live.json")]),
        ("targeted", ROOT / "backend", ["-m", "pytest", "tests/test_p3_vm_access.py", "-q", "-o", "addopts=", "-p", "no:cacheprovider", "--tb=short", "--junitxml=" + str(output / "targeted.xml")]),
        ("unit", ROOT / "backend", ["-m", "pytest", "-q", "-m", "not integration", "-p", "no:cacheprovider", "--junitxml=" + str(output / "unit.xml")]),
        ("lint", ROOT / "backend", ["-m", "ruff", "check", "app", "tests", "migrations", "../scripts"]),
        ("format", ROOT / "backend", ["-m", "ruff", "format", "--check", "app", "tests", "migrations", "../scripts"]),
        ("mypy", ROOT / "backend", ["-m", "mypy", "app", "tests"]),
        ("lock", ROOT, ["scripts/precommit_backend.py", "lock"]),
    ]
    results = {}
    for name, cwd, args in tasks:
        command = [*prefix, *args]
        run = subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace")
        log = run.stdout + run.stderr
        with (output / (name + ".log")).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(log.rstrip("\n") + "\n")
        item = {"command": command, "cwd": str(cwd.relative_to(ROOT)) or ".", "exit": run.returncode}
        xml = output / (name + ".xml")
        if xml.exists():
            suites = ET.parse(xml).getroot().findall("testsuite")
            item.update({key: sum(int(suite.attrib.get(key, 0)) for suite in suites) for key in ("tests", "failures", "errors", "skipped")})
            # 新 JUnit 归档加终止换行；后续钩子无需改写已归档证据。
            raw = xml.read_bytes()
            if not raw.endswith(b"\n"):
                xml.write_bytes(raw + b"\n")
            match = re.search(r"(\d+) deselected", log)
            if match:
                item["deselected"] = int(match.group(1))
        results[name] = item
        print(json.dumps({"check": name, **{key: value for key, value in item.items() if key not in ("command", "cwd")}}, ensure_ascii=False), flush=True)
    baseline = json.loads((BASE / "protected-baseline.json").read_text(encoding="utf-8"))
    changed = [name for name, sha in baseline.items() if not (ROOT / name).is_file() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != sha]
    results["protected"] = {"files": len(baseline), "changed": changed}
    results["code_sha256"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ("scripts/p3_vm_access.py", "scripts/p3_vm_access_remote.py", "backend/tests/test_p3_vm_access.py")}
    results["passed"] = not changed and all(results[name]["exit"] == 0 for name, _, _ in tasks)
    results["host_isolation_verified"] = False
    results["task4_formal_ready"] = False
    with (output / "verification.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(results, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

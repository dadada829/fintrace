"""复跑本阶段检查；只用工程 SSH 读取公开包摘要与账号元数据。"""

from __future__ import annotations

import hashlib
import json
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
        ("targeted", ROOT / "backend", ["-m", "pytest", "tests/test_p3_owner_package.py", "-q", "-o", "addopts=", "-p", "no:cacheprovider", "--tb=short", "--junitxml=" + str(output / "targeted.xml")]),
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
            raw = xml.read_bytes()
            if not raw.endswith(b"\n"):
                xml.write_bytes(raw + b"\n")
        results[name] = item
        print(json.dumps({"check": name, **{key: value for key, value in item.items() if key not in ("command", "cwd")}}, ensure_ascii=False), flush=True)

    build = json.loads((BASE / "build.json").read_text(encoding="utf-8"))
    expected = build["archive_sha256"]
    remote = "/home/fintrace-engineer/p3-task4-owner-" + expected[:12] + "/owner-runtime.tar.gz"
    ssh = ["ssh", "-i", str(Path.home() / ".ssh/fintrace_vm"), "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "fintrace-engineer@192.168.100.128"]
    for name, args, data in [
        ("shell_syntax", [*ssh, "bash -n"], (ROOT / "scripts/p3_install_owner_runtime.sh").read_bytes()),
        ("remote_package", [*ssh, "sha256sum " + remote], None),
        ("role_preflight", [*ssh, "id; cat /etc/centos-release; command -v python3 || true; getenforce; for role in fintrace-runner fintrace-scorer; do id \"$role\" 2>&1 || true; done; for target in /srv/fintrace-p3-runtime /srv/fintrace-p3-sealed /srv/fintrace-p3-role-pilot; do if test -e \"$target\"; then echo \"present:$target\"; else echo \"absent:$target\"; fi; done"], None),
    ]:
        run = subprocess.run(args, input=data, capture_output=True)
        log = (run.stdout + run.stderr).decode("utf-8", errors="replace")
        (output / (name + ".log")).write_text(log.rstrip("\n") + "\n", encoding="utf-8", newline="\n")
        results[name] = {"command": args, "exit": run.returncode}
        if name == "remote_package":
            results[name]["sha256_matches"] = log.split()[0] == expected if log.split() else False
        print(json.dumps({"check": name, "exit": run.returncode}), flush=True)

    baseline = json.loads((BASE / "protected-baseline.json").read_text(encoding="utf-8"))
    changed = [name for name, sha in baseline.items() if not (ROOT / name).is_file() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != sha]
    results["protected"] = {"files": len(baseline), "changed": changed}
    source = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in build["source_sha256"] if name != "runtime-requirements.txt"}
    drift = [name for name, digest in source.items() if digest != build["source_sha256"][name]]
    results["package"] = {"sha256": hashlib.sha256((BASE / "owner-runtime.tar.gz").read_bytes()).hexdigest(), "source_drift": drift, "uv_lock_matches": hashlib.sha256((ROOT / "backend/uv.lock").read_bytes()).hexdigest() == build["uv_lock_sha256"]}
    results["code_sha256"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ("scripts/p3_build_seal_owner_package.py", "scripts/p3_owner_role_probe.py", "scripts/p3_install_owner_runtime.sh", "backend/tests/test_p3_owner_package.py")}
    results["passed"] = not changed and not drift and results["package"]["uv_lock_matches"] and results["package"]["sha256"] == expected and results["remote_package"]["sha256_matches"] and all(results[name]["exit"] == 0 for name, _, _ in tasks) and all(results[name]["exit"] == 0 for name in ("shell_syntax", "remote_package", "role_preflight"))
    results["owner_deployment_executed"] = False
    results["host_isolation_verified"] = False
    results["task4_formal_ready"] = False
    with (output / "verification.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(results, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

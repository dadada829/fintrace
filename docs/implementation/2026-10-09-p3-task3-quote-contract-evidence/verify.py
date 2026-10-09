"""复跑 Task 3 的引用冻结、漂移防线、共享覆盖与项目质量门。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
PYTHON = BACKEND / ".venv/Scripts/python.exe"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(name, args, cwd=BACKEND):
    result = subprocess.run(
        [str(PYTHON), *args], cwd=cwd, capture_output=True,
        encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"},
    )
    log = (result.stdout + result.stderr).replace("\r\n", "\n")
    if name == "quote-contract" and result.returncode == 0:
        (OUT / "quote-validation.json").write_bytes((result.stdout.rstrip() + "\n").encode())
    (OUT / f"{name}.log").write_bytes((log.rstrip() + "\n").encode())
    row = {"command": [str(PYTHON.relative_to(ROOT)), *args],
           "cwd": str(cwd.relative_to(ROOT)), "exit_code": result.returncode}
    if name in ("targeted", "unit"):
        xml = OUT / f"{name}.xml"
        tree = ET.fromstring(xml.read_bytes())
        cases = list(tree.iter("testcase"))
        row.update(tests=len(cases), failures=len(list(tree.iter("failure"))),
                   errors=len(list(tree.iter("error"))), skipped=len(list(tree.iter("skipped"))))
        match = re.search(r"(\d+) deselected", log)
        row["deselected"] = int(match.group(1)) if match else None
        xml.write_bytes(xml.read_bytes().rstrip() + b"\n")
    if name == "collection":
        row["deselected"] = int(re.search(r"(\d+) deselected", log).group(1))
    print(json.dumps({name: row}, ensure_ascii=False), flush=True)
    return row


def main():
    commands = {
        "quote-contract": (["scripts/p3_quote_contract.py"], ROOT),
        "offline-match": (["scripts/p3_match_evidence.py",
            "backend/tests/fixtures/p3/public-gold-v2.json", "--access-manifest",
            "backend/tests/fixtures/p3/public-gold-v2.access.json", "--catalog",
            "backend/tests/fixtures/p3/match-source-v1.json", "--candidates",
            "backend/tests/fixtures/p3/match-candidates-v1.json", "--output",
            str((OUT / "offline-match.json").relative_to(ROOT))], ROOT),
        "targeted": (["-m", "pytest", "tests/test_p3_evidence_match.py",
            "tests/test_p3_quote_contract.py", "tests/test_p3_gold_contract.py", "tests/test_p3_protocol_contract.py",
            "-o", "addopts=", "-q", "-p", "no:cacheprovider", "--tb=short",
            f"--junitxml={OUT / 'targeted.xml'}"], BACKEND),
        "unit": (["-m", "pytest", "-q", "-m", "not integration", "-p", "no:cacheprovider",
            f"--junitxml={OUT / 'unit.xml'}"], BACKEND),
        "collection": (["-m", "pytest", "--collect-only", "-o", "addopts=", "-q",
            "-m", "not integration", "-p", "no:cacheprovider"], BACKEND),
        "lint": (["-m", "ruff", "check", "app", "tests", "migrations", "../scripts"], BACKEND),
        "format": (["-m", "ruff", "format", "--check", "app", "tests", "migrations", "../scripts"], BACKEND),
        "mypy": (["-m", "mypy", "app", "tests"], BACKEND),
        "lock": (["scripts/precommit_backend.py", "lock"], ROOT),
    }
    results = {name: run(name, args, cwd) for name, (args, cwd) in commands.items()}
    results["unit"]["deselected"] = results["collection"]["deselected"]
    baseline = json.loads((OUT / "protected-baseline.json").read_bytes())
    drift = [path for path, old in baseline.items() if digest(ROOT / path) != old]
    results["protected"] = {"files": len(baseline), "changed": drift}
    sources = ["scripts/p3_quote_contract.py", "scripts/p3_build_quote_golden.py",
               "scripts/p3_match_evidence.py", "backend/tests/test_p3_quote_contract.py"]
    results["code_sha256"] = {path: digest(ROOT / path) for path in sources}
    results["formal_acceptance"] = False
    results["corpus_binding_verified"] = False
    results["passed"] = not drift and all(row["exit_code"] == 0 for row in results.values()
                                         if isinstance(row, dict) and "exit_code" in row)
    (OUT / "verification.json").write_bytes(
        (json.dumps(results, ensure_ascii=False, indent=2) + "\n").encode())
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

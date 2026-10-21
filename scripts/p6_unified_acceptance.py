"""P6 同候选验收：冻结、分组执行、严格核对 JUnit；外部身份/页面门不会自动变绿。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
EXTERNAL_GATES = ("windows_two_identities", "isolated_latency")
SPECIAL = {
    "approval_page_browser": ("test_p6_browser_integration.py",),
    "matrix": ("test_p6_call_matrix_integration.py",),
    "crash": ("test_p6_process_crash_integration.py", "test_p6_no_receipt_process_integration.py"),
    "late_owner": ("test_p6_late_owner_integration.py",),
    "records": ("test_p6_result_records_integration.py",),
    "audit_database": ("test_p6_audit_scale_integration.py",),
    "audit_permissions": ("test_p6_audit_permissions_integration.py",),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def environment():
    return {
        "python": sys.version,
        "executable": sys.executable,
        "packages": sorted((d.metadata["Name"], d.version) for d in metadata.distributions()),
    }


def groups():
    special = {name for names in SPECIAL.values() for name in names}
    files = sorted((BACKEND / "tests").glob("test_p6_*.py"))
    return {
        "unit": [f"tests/{p.name}" for p in files if not p.name.endswith("_integration.py")],
        "governance": [
            f"tests/{p.name}"
            for p in files
            if p.name.endswith("_integration.py") and p.name not in special
        ],
        **{name: [f"tests/{p}" for p in paths] for name, paths in SPECIAL.items()},
        "compatibility": [
            "tests/test_p4_runs_repository_integration.py",
            "tests/test_p4b_workflow_integration.py",
        ],
    }


def child_environment():
    value = dict(os.environ)
    value.pop("PYTEST_ADDOPTS", None)
    value["PYTHONPATH"] = os.pathsep.join((str(ROOT), str(BACKEND)))
    value["PYTHONUTF8"] = "1"
    return value


def pytest_collection_finish(session):
    """仅 freeze 显式加载本模块为插件时，记录真实收集到的用例身份。"""
    target = os.environ.get("P6_UNIFIED_COLLECTION")
    if target:
        rows = []
        for item in session.items:
            classname = item.module.__name__
            if item.cls is not None:
                classname += "." + item.cls.__name__
            rows.append(
                {
                    "nodeid": item.nodeid,
                    "path": item.location[0].replace("\\", "/"),
                    "classname": classname,
                    "name": item.name,
                }
            )
        write_json(Path(target), rows)


def read_junit(path, expected):
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("JUnit 超过 8 MiB")
    body = path.read_text(encoding="utf-8-sig")
    if "\x00" in body or "<!DOCTYPE" in body.upper() or "<!ENTITY" in body.upper():
        raise ValueError("JUnit 不允许 DTD/实体或非 UTF-8 文本")
    rows = list(ET.fromstring(body).iter("testcase"))  # noqa: S314 - 限定 UTF-8、大小并禁止 DTD/实体
    actual = Counter((r.attrib.get("classname"), r.attrib.get("name")) for r in rows)
    wanted = Counter((r["classname"], r["name"]) for r in expected)
    counts = {
        name: sum(bool(r.findall(tag)) for r in rows)
        for name, tag in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped"))
    }
    return {
        "tests": len(rows),
        **counts,
        "identity_match": actual == wanted and bool(wanted),
        "passed": actual == wanted and bool(wanted) and not any(counts.values()),
    }


def verify_sources(candidate, root=ROOT):
    for row in candidate["sources"]:
        path = root / row["path"]
        if not path.is_file() or digest(path) != row["sha256"]:
            raise ValueError(f"冻结源码已变化：{row['path']}")


def load_candidate(directory):
    path = directory / "candidate.json"
    fingerprint = digest(path)
    if fingerprint != (directory / "candidate.sha256").read_text(encoding="utf-8").strip():
        raise ValueError("候选清单摘要不匹配")
    candidate = json.loads(path.read_text(encoding="utf-8"))
    verify_sources(candidate)
    # JSON 把环境元组转成列表，统一规范化后比较。
    if json.dumps(candidate["environment"], sort_keys=True) != json.dumps(
        environment(), sort_keys=True
    ):
        raise ValueError("解释器或依赖与冻结环境不同")
    return candidate, fingerprint


def freeze(directory):
    from scripts.p6_windows_evidence import FILES

    directory.mkdir(parents=True, exist_ok=False)
    registry = groups()
    selected = sorted({p for files in registry.values() for p in files})
    env = child_environment()
    env["P6_UNIFIED_COLLECTION"] = str(directory / "collection.json")
    with (directory / "collection.log").open("wb") as log:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-o",
                "addopts=",
                "-q",
                "--collect-only",
                "-p",
                "scripts.p6_unified_acceptance",
                *selected,
            ],
            cwd=BACKEND,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    if result.returncode:
        raise ValueError("收集失败；没有冻结候选，检查 collection.log")
    collected = json.loads((directory / "collection.json").read_text(encoding="utf-8"))
    plans = {}
    for name, files in registry.items():
        expected = [r for r in collected if r["path"] in files]
        if not expected or {r["path"] for r in expected} != set(files):
            raise ValueError(f"分组收集不完整：{name}")
        plans[name] = {"files": files, "expected": expected}
    git_executable = shutil.which("git")
    if git_executable is None:
        raise ValueError("未找到 git")
    tracked = (
        subprocess.check_output(
            [
                git_executable,
                "ls-files",
                "-z",
                "backend/app",
                "backend/tests",
                "backend/migrations",
                "scripts",
                "backend/pyproject.toml",
                "uv.lock",
                "backend/uv.lock",
            ],
            cwd=ROOT,
        )
        .decode()
        .split("\0")
    )
    sources = sorted(
        {p for p in tracked if p}
        | {str(Path(__file__).resolve().relative_to(ROOT)).replace("\\", "/")}
        | {"backend/" + p for p in selected}
        | {
            p.relative_to(ROOT).as_posix()
            for p in (ROOT / "scripts").glob("p6_*")
            if p.suffix in (".py", ".cjs", ".ps1")
        }
        | {
            "docs/review/2026-10-21-p6-windows-isolation-evidence/" + name.replace("inbox/", "")
            for name in FILES
        }
    )
    candidate = {
        "schema": "p6-unified-candidate-v1",
        "environment": environment(),
        "base_commit": subprocess.check_output([git_executable, "rev-parse", "HEAD"], cwd=ROOT)
        .decode()
        .strip(),
        "sources": [{"path": p, "sha256": digest(ROOT / p)} for p in sources],
        "groups": plans,
        "external_gates": list(EXTERNAL_GATES),
        "external_nonce": secrets.token_hex(32),
    }
    write_json(directory / "candidate.json", candidate)
    (directory / "candidate.sha256").write_text(
        digest(directory / "candidate.json") + "\n", encoding="utf-8"
    )
    return {
        "status": "frozen",
        "sources": len(sources),
        "groups": {n: len(v["expected"]) for n, v in plans.items()},
    }


def run_group(directory, name):
    candidate, fingerprint = load_candidate(directory)
    if name not in candidate["groups"]:
        raise ValueError("未知验收组")
    parent = directory / name
    parent.mkdir(exist_ok=True)
    number = 1
    while (parent / f"attempt-{number:03}").exists():
        number += 1
    attempt = parent / f"attempt-{number:03}"
    attempt.mkdir()
    env = child_environment()
    env["P6_CANDIDATE_SHA256"] = fingerprint
    env["P6_CANDIDATE_NONCE"] = candidate["external_nonce"]
    for key in (
        "P6_ACCEPTANCE_EVIDENCE_DIR",
        "P6_DECISION_EVIDENCE_DIR",
        "P6_AUDIT_PERMISSIONS_EVIDENCE_DIR",
        "P6_AUDIT_SCALE_EVIDENCE_DIR",
    ):
        env.pop(key, None)
    evidence = attempt / "evidence"
    if name in ("matrix", "crash", "late_owner", "records", "approval_page_browser"):
        env["P6_ACCEPTANCE_EVIDENCE_DIR"] = str(evidence)
    elif name == "audit_database":
        env["P6_AUDIT_SCALE_EVIDENCE_DIR"] = str(evidence)
    elif name == "audit_permissions":
        env["P6_AUDIT_PERMISSIONS_EVIDENCE_DIR"] = str(evidence)
    elif name == "governance":
        env["P6_DECISION_EVIDENCE_DIR"] = str(evidence)
    plan = candidate["groups"][name]
    with (attempt / "pytest.log").open("wb") as log:
        process = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-o",
                "addopts=",
                "-q",
                f"--junitxml={attempt / 'junit.xml'}",
                *plan["files"],
            ],
            cwd=BACKEND,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    load_candidate(directory)
    report = read_junit(attempt / "junit.xml", plan["expected"])
    report.update(
        {
            "group": name,
            "candidate_sha256": fingerprint,
            "returncode": process.returncode,
            "passed": report["passed"] and process.returncode == 0,
        }
    )
    report["junit_sha256"] = digest(attempt / "junit.xml")
    report["log_sha256"] = digest(attempt / "pytest.log")
    write_json(attempt / "receipt.json", report)
    return report


def register_windows(directory, evidence):
    from scripts.p6_windows_evidence import FILES, validate
    from scripts.p6_windows_isolation_probe import controlled_root

    candidate, fingerprint = load_candidate(directory)
    if "windows_two_identities" not in candidate["external_gates"]:
        raise ValueError("候选没有 Windows 门")
    evidence, _ = controlled_root(str(evidence))
    parent = directory / "external/windows_two_identities"
    parent.mkdir(parents=True, exist_ok=True)
    number = 1
    while (parent / f"attempt-{number:03}").exists():
        number += 1
    attempt = parent / f"attempt-{number:03}"
    attempt.mkdir()
    validate(evidence, candidate, fingerprint)
    for name in FILES:
        source = evidence / name
        if not source.resolve().is_relative_to(evidence.resolve()):
            raise ValueError("Windows 证据路径越界")
        target = attempt / "evidence" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    result = validate(attempt / "evidence", candidate, fingerprint)
    load_candidate(directory)
    result.update(
        {
            "candidate_sha256": fingerprint,
            "candidate_nonce": candidate["external_nonce"],
            "artifact_hashes": {name: digest(attempt / "evidence" / name) for name in FILES},
        }
    )
    write_json(attempt / "receipt.json", result)
    return result


def external_status(directory, candidate, fingerprint):
    from scripts.p6_windows_evidence import FILES, validate

    result = {}
    for gate in candidate["external_gates"]:
        attempts = sorted((directory / "external" / gate).glob("attempt-*"))
        result[gate] = {"passed": False, "status": "not_run"}
        if gate != "windows_two_identities" or not attempts:
            continue
        latest = attempts[-1]
        try:
            receipt = json.loads((latest / "receipt.json").read_text(encoding="utf-8"))
            valid = (
                receipt.get("candidate_sha256") == fingerprint
                and receipt.get("candidate_nonce") == candidate.get("external_nonce")
                and set(receipt["artifact_hashes"]) == set(FILES)
            )
            if not valid or any(
                receipt["artifact_hashes"][name] != digest(latest / "evidence" / name)
                for name in FILES
            ):
                raise ValueError("外部回执摘要或候选不符")
            result[gate] = {
                **validate(latest / "evidence", candidate, fingerprint),
                "attempt": latest.name,
            }
        except (OSError, ValueError, KeyError, TypeError):
            result[gate] = {"passed": False, "status": "invalid_or_incomplete"}
    return result


def status(directory):
    candidate, fingerprint = load_candidate(directory)
    reports = {}
    for name, plan in candidate["groups"].items():
        attempts = sorted((directory / name).glob("attempt-*"))
        if not attempts:
            reports[name] = {"passed": False, "status": "not_run"}
            continue
        latest = attempts[-1]
        receipt_file = latest / "receipt.json"
        if not receipt_file.is_file():
            reports[name] = {"passed": False, "status": "interrupted"}
            continue
        receipt = json.loads(receipt_file.read_text(encoding="utf-8"))
        valid = receipt.get("candidate_sha256") == fingerprint
        for key, filename in (("junit_sha256", "junit.xml"), ("log_sha256", "pytest.log")):
            valid = valid and receipt.get(key) == digest(latest / filename)
        junit = read_junit(latest / "junit.xml", plan["expected"])
        reports[name] = {
            "passed": valid and receipt.get("returncode") == 0 and junit["passed"],
            "tests": junit["tests"],
            "attempt": latest.name,
        }
    external = external_status(directory, candidate, fingerprint)
    pending = [name for name, report in external.items() if not report["passed"]]
    return {
        "status": "passed"
        if not pending and all(r["passed"] for r in reports.values())
        else "incomplete",
        "candidate_sha256": fingerprint,
        "groups": reports,
        "external_pending": pending,
        "external": external,
        "production_enabled": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("freeze", "run", "status", "windows"))
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--group", choices=tuple(groups()))
    parser.add_argument("--isolation-root", type=Path)
    args = parser.parse_args()
    directory = args.candidate.resolve()
    if not directory.is_relative_to((BACKEND / "var").resolve()):
        parser.error("候选目录必须位于当前仓库 backend/var 下")
    try:
        if args.command == "freeze":
            result = freeze(directory)
        elif args.command == "run":
            if args.group is None:
                parser.error("run 必须指定 --group")
            result = run_group(directory, args.group)
        elif args.command == "windows":
            if args.isolation_root is None:
                parser.error("windows 必须指定 --isolation-root")
            result = register_windows(directory, args.isolation_root)
        else:
            result = status(directory)
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        print(json.dumps({"status": "failed", "reason": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("status") in ("frozen", "passed") or result.get("passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())

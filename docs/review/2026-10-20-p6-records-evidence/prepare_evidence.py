"""本轮原始结果的冻结与汇总；从仓库根运行，不改业务数据。"""
from pathlib import Path
import csv
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-20-p6-records-evidence"
EVAL = ROOT / "docs/evaluation/p6/gateway-v1-result-records-v1"
SOURCES = [
    "backend/app/gating/results.py", "backend/app/gating/gateway.py",
    "backend/app/gating/receipt_query.py", "backend/app/mcp/fake_server.py",
    "backend/tests/p6_record_fixtures.py", "backend/tests/test_p6_result_records.py",
    "backend/tests/test_p6_result_records_integration.py",
    "backend/tests/test_p6_no_receipt_process_integration.py",
]

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()

def hash_file(path):
    return {"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

def freeze():
    RAW.mkdir(parents=True, exist_ok=True)
    checks = []
    for name, args in (
        ("ruff", ["ruff", "check"]), ("format", ["ruff", "format", "--check"]),
        ("mypy", ["mypy"]),
    ):
        cmd = [sys.executable, "-m", *args, *[str((ROOT / p).relative_to(ROOT / "backend")) for p in SOURCES]]
        result = subprocess.run(cmd, cwd=ROOT / "backend", capture_output=True, text=True, encoding="utf-8")
        (WORK / f"{name}-sealed.log").write_text(result.stdout + result.stderr, encoding="utf-8", newline="\n")
        checks.append({"name": name, "command": cmd, "cwd": "backend", "exit_code": result.returncode,
                       "log": f"{name}-sealed.log", "files": 8})
        if result.returncode:
            raise RuntimeError(f"{name} failed")
    write(WORK / "checks-final.json", checks)
    runtime = set()
    for package in ("gating", "mcp", "runs", "diligence", "workflow", "db/models", "config"):
        runtime.update((ROOT / "backend/app" / package).rglob("*.py"))
    runtime.update(ROOT / path for path in (
        "backend/pyproject.toml", "backend/uv.lock", ".pre-commit-config.yaml", ".gitattributes",
        "backend/tests/p6_acceptance_support.py", "backend/tests/p6_support.py",
        "scripts/p6_workflow_probe.py", "backend/app/runs/usage.py",
    ))
    write(WORK / "candidate.json", {
        "base_commit": git("rev-parse", "HEAD"), "scope": "P6 工程增量；非 WP06 全部硬门同候选总验收",
        "platform": platform.platform(), "python": platform.python_version(),
        "packages": {p: importlib.metadata.version(p) for p in ("pytest", "SQLAlchemy", "pydantic", "asyncpg", "ruff", "mypy")},
        "source_files": [hash_file(ROOT / p) for p in SOURCES],
        "runtime_and_dependencies": [hash_file(p) for p in sorted(runtime)],
        "incremental_validation": "v1 的直返两条路径不经过查询投影；v2 重测查询两条路径及无效原用量负例，另补受影响恢复回归。末次深度守卫以独立直返/查询正负边界补测：百组树深度均未达边界，其已验证路径复用；格式/类型标注修订不改变直返行为。",
    })
    for p in SOURCES:
        target = RAW / "source" / p
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / p, target)
    print("冻结 8 个源文件、运行时/依赖摘要和实际检查输出")

def cases(path):
    root = ET.parse(path).getroot()
    return list(root.iter("testcase"))

def csv_write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def seal(validate_only=False):
    candidate = json.loads((WORK / "candidate.json").read_text(encoding="utf-8"))
    for row in candidate["source_files"]:
        assert hash_file(ROOT / row["path"]) == row
    accepted = {}
    suites = {}
    for name in ("records-v1.xml", "no-receipt-v1.xml", "workflow-regression-v1.xml", "paths-v1.xml",
                 "recovery-final.xml", "records-query-v2.xml", "deep-final-v2.xml"):
        all_cases = cases(WORK / name)
        selected = [t for t in all_cases if name != "records-v1.xml" or "[direct-" in t.attrib["name"]]
        suites[name] = {"reported_tests": len(all_cases), "selected_tests": len(selected),
                        "selected_failed": sum(bool(t.findall("failure") + t.findall("error") + t.findall("skipped")) for t in selected)}
        for t in selected:
            assert not t.findall("failure") + t.findall("error") + t.findall("skipped"), (name, t.attrib)
            accepted[(t.attrib["classname"], t.attrib["name"])] = {"junit": name, **t.attrib}
    assert len(accepted) == 48, len(accepted)
    records = []
    for directory in ("records-v1", "records-query-v2"):
        for path in sorted((WORK / directory).glob("records-*.json")):
            row = json.loads(path.read_text(encoding="utf-8"))
            if (directory == "records-v1") != row["route"].startswith("direct-"):
                continue
            assert row["status"] == "passed" and row["secret_leaks"] == 0
            records.append((directory, path, row))
    assert len(records) == 100 and len({r[2]["fixture"] for r in records}) == 100
    csv_write(EVAL / "fixtures.csv", [{
        "fixture": r["fixture"], "shape": r["shape"], "route": r["route"],
        "run_id": r["run_id"], "call_id": r["call_id"], "managed_artifacts": r["managed_artifacts"],
        "large_text": r["large_text"], "secret_leaks": r["secret_leaks"],
        "tool_calls_spent": r["budget"]["tool_calls"]["spent"],
        "tool_calls_reserved": r["budget"]["tool_calls"]["reserved"],
        "evidence": f"../../../review/2026-10-20-p6-records-evidence/{d}/{p.name}",
    } for d, p, r in records])
    no_receipt = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((WORK / "no-receipt-v1").glob("*.json"))]
    assert len(no_receipt) == 4
    csv_write(EVAL / "no-receipt.csv", [{
        "tool": r["tool"], "status": r["status"], "business_sends": r["business_sends"],
        "queries": len(r["queries"]), "resumes": r["resume_attempts"], "final_call": r["final_call"],
        "spent": r["budget"]["tool_calls"]["spent"], "reserved": r["budget"]["tool_calls"]["reserved"],
        "worker_pid": r["probe"]["pid"], "lease_expiry": r["lease_expiry"],
    } for r in no_receipt])
    if validate_only:
        summary = {"fixture_groups": len(records), "integration_unique_cases": len(accepted),
                   "new_unit_cases": len(cases(WORK / "unit-new-final-v3.xml")),
                   "managed_artifact_groups": sum(r[2]["managed_artifacts"] for r in records)}
        write(WORK / "precommit-results.json", summary)
        print(json.dumps(summary, ensure_ascii=False))
        return
    units = cases(WORK / "unit-hook.xml")
    assert all(not t.findall("failure") + t.findall("error") + t.findall("skipped") for t in units)
    result = {
        "scope": "P6 工程增量；非 WP06 全部硬门同候选总验收", "code_commit": git("rev-parse", "HEAD"),
        "fixture_groups": 100, "shapes": 25, "paths": 4, "fixture_pytest_cases": 4,
        "managed_artifact_groups": sum(r[2]["managed_artifacts"] for r in records),
        "large_text_groups": sum(r[2]["large_text"] for r in records), "plaintext_leaks": 0,
        "no_receipt_process_cases": 4, "no_receipt_resumes_per_case": 3,
        "scoped_integration_unique_cases": len(accepted), "failures": 0, "errors": 0, "skipped": 0,
        "new_unit_cases": len(cases(WORK / "unit-new-final-v3.xml")),
        "mandatory_unit_cases": len(units), "suites": suites,
        "effective_test_sources": list(accepted.values()),
        "warning": "第三方 TestClient 弃用告警与 mypy 未使用配置段提示；不影响通过。",
        "unit_scope": "当前工作区包含既有未提交 P3 测试，不能称为干净发布包分母；新增单元已包含在钩子总数内。",
        "reuse": "查询投影修改后仅复用不经过该分支的通过项；覆盖重复的 JUnit 按末次有效来源去重。v1 的旧查询夹具不并入最终 100 组。",
        "cost_cny": "0", "production_enabled": False,
    }
    write(WORK / "results.json", result)
    for path in WORK.iterdir():
        if path.is_file() and path.suffix in (".log", ".xml", ".json", ".py", ".txt"):
            shutil.copyfile(path, RAW / path.name)
        elif path.is_dir() and path.name in ("records-v1", "records-query-v2", "no-receipt-v1", "extra-v1", "paths-v1", "recovery-final", "deep-final", "deep-final-v2"):
            shutil.copytree(path, RAW / path.name, dirs_exist_ok=True)
    write(EVAL / "manifest.json", {k: v for k, v in result.items() if k != "effective_test_sources"})
    print(json.dumps({k: result[k] for k in ("fixture_groups", "managed_artifact_groups", "large_text_groups", "scoped_integration_unique_cases", "new_unit_cases", "mandatory_unit_cases")}, ensure_ascii=False))

if __name__ == "__main__":
    {"freeze": freeze, "validate": lambda: seal(True), "seal": seal}[sys.argv[1]]()

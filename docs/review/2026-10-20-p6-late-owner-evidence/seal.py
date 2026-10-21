"""从本轮实际 JUnit/JSON 冻结源文件与迟发证据；不访问业务数据库。"""
import ast
import csv
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-20-p6-late-owner-evidence"
EVAL = ROOT / "docs/evaluation/p6/gateway-v1-late-owner-v1"
SOURCES = ["backend/app/runs/worker.py", "scripts/p6_late_owner_probe.py",
           "backend/tests/test_p6_late_owner_probe.py", "backend/tests/test_p6_late_owner_integration.py"]

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()

def freeze():
    before = subprocess.check_output(["git", "show", "HEAD:backend/app/runs/worker.py"], cwd=ROOT).decode("utf-8")
    assert ast.dump(ast.parse(before)) == ast.dump(ast.parse((ROOT / SOURCES[0]).read_text(encoding="utf-8")))
    files = set()
    for package in ("runs", "gating", "mcp", "diligence", "workflow", "db/models"):
        files.update((ROOT / "backend/app" / package).rglob("*.py"))
    files.update(ROOT / p for p in ("backend/pyproject.toml", "backend/uv.lock", ".pre-commit-config.yaml",
                 "scripts/p6_workflow_probe.py", "backend/tests/p6_support.py", "backend/tests/p6_acceptance_support.py"))
    write(WORK / "candidate.json", {
        "base_commit": git("rev-parse", "HEAD"), "python": platform.python_version(), "platform": platform.platform(),
        "source_files": [{"path": p, "sha256": sha(ROOT / p)} for p in SOURCES],
        "dependencies": [{"path": p.relative_to(ROOT).as_posix(), "sha256": sha(p)} for p in sorted(files)],
        "worker_ast_unchanged": True, "runtime_change": "仅纠正旧 lease 过期不证明旧进程已停止的注释",
        "scope": "P6 迟发专项，非 WP06 全硬门统一冻结；受控输入、真实 PG 自有 schema、独立假 MCP",
    })
    RAW.mkdir(parents=True, exist_ok=True)
    for p in SOURCES:
        target = RAW / "source" / p
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / p, target)
    print("冻结四个源文件；worker AST 与基线一致")

def cases(name):
    return list(ET.parse(WORK / name).getroot().iter("testcase"))

def validate():
    selected = {}
    for name in ("probe-v4.xml", "remaining-v1.xml", "remaining-v2.xml"):
        for case in cases(name):
            if name == "remaining-v1.xml" and "not_found-import_document" not in case.attrib["name"]:
                continue
            assert not case.findall("failure") + case.findall("error") + case.findall("skipped")
            selected[case.attrib["name"]] = {"junit": name, **case.attrib}
    assert len(selected) == 14
    units = cases("unit-v2.xml") + cases("negative-control.xml")
    assert len(units) == len({t.attrib["name"] for t in units}) == 21
    assert all(not t.findall("failure") + t.findall("error") + t.findall("skipped") for t in units)
    records = []
    for folder in ("probe-v4", "remaining-v1", "remaining-v2"):
        for path in sorted((WORK / folder).glob("late-owner-*.json")):
            row = json.loads(path.read_text(encoding="utf-8"))
            assert row["status"] == "passed" and row["business_sends"] == 1
            assert row["new_owner_business_sends"] == row["stale_local_writes"] == 0
            records.append({**row, "evidence": f"{folder}/{path.name}"})
    assert len(records) == len({(r["mode"], r["tool"]) for r in records}) == 14
    candidate = json.loads((WORK / "candidate.json").read_text(encoding="utf-8"))
    assert all(sha(ROOT / r["path"]) == r["sha256"] for r in candidate["source_files"])
    return selected, records

def seal():
    selected, records = validate()
    hook = cases("unit-hook.xml")
    assert all(not t.findall("failure") + t.findall("error") + t.findall("skipped") for t in hook)
    result = {
        "code_commit": git("rev-parse", "HEAD"), "integration_cases": 14, "new_unit_cases": 21,
        "mandatory_worktree_unit_cases": len(hook), "failures": 0, "errors": 0, "skipped": 0,
        "succeeded": sum(r["final_call"] == "succeeded" for r in records),
        "expected_unknown": sum(r["final_call"] == "unknown" for r in records),
        "new_owner_business_sends": 0, "stale_local_writes": 0, "supplier_idempotency": False,
        "pause_mode": "独立真实 worker 主线程同步阻塞；业务协程和 heartbeat 同时停止，进程存活",
        "lease_expiry": "natural", "selected_test_sources": list(selected.values()),
        "record_sources": [r["evidence"] for r in records], "cost_cny": "0", "production_enabled": False,
        "scope": "工程增量，非 WP06 全硬门统一冻结；仓库单元分母含既有未提交 P3 测试",
    }
    write(WORK / "results.json", result)
    EVAL.mkdir(parents=True, exist_ok=True)
    with (EVAL / "cases.csv").open("w", encoding="utf-8", newline="") as stream:
        fields = ["mode", "tool", "point", "run_id", "call_id", "old_worker_pid", "fencing_before", "fencing_after",
                  "business_sends", "new_owner_business_sends", "stale_local_writes", "final_call", "spent", "reserved", "evidence"]
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for r in records:
            writer.writerow({**{k:r[k] for k in fields if k in r}, "old_worker_pid": r["events"][0]["pid"],
                             "spent": r["budget"]["tool_calls"]["spent"], "reserved": r["budget"]["tool_calls"]["reserved"]})
    write(EVAL / "manifest.json", {k:v for k,v in result.items() if k != "selected_test_sources"})
    for p in WORK.iterdir():
        if p.is_file() and p.suffix in (".json", ".py", ".xml", ".log", ".txt"):
            shutil.copyfile(p, RAW / p.name)
        elif p.is_dir() and p.name in ("probe-v4", "remaining-v1", "remaining-v2"):
            shutil.copytree(p, RAW / p.name, dirs_exist_ok=True)
    print(json.dumps({k:result[k] for k in ("integration_cases", "new_unit_cases", "mandatory_worktree_unit_cases", "succeeded", "expected_unknown")}, ensure_ascii=False))

if __name__ == "__main__":
    {"freeze": freeze, "validate": lambda: print("14 项集成及 21 项新增单元证据有效" if validate() else ""), "seal": seal}[sys.argv[1]]()

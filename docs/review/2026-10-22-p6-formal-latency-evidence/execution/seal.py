"""按公开白名单封存新候选，Markdown 只引用最终有效结果。"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-22-p6-formal-latency-evidence"
sys.path.insert(0, str(ROOT))
from scripts.p6_unified_acceptance import digest, load_candidate, read_junit, status, write_json

candidate, fingerprint = load_candidate(WORK / "candidate")
result = status(WORK / "candidate")
RAW.mkdir(exist_ok=False)
redactions = []

def copy(source, relative):
    body = source.read_bytes()
    if re.search(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", body):
        raise ValueError("private key detected")
    # UTF-16 根据 BOM 解码；其他编码只检查/遮盖 ASCII URI，保留原生 CP936 字节。
    wide = body.startswith((b"\xff\xfe", b"\xfe\xff"))
    pattern = r"(postgres(?:ql)?(?:\+\w+)?://[^:\s/@]+:)([^@\s]+)(@)"
    if wide:
        cleaned, count = re.subn(pattern, r"\1[REDACTED]\3", body.decode("utf-16"))
        cleaned = cleaned.encode("utf-16")
    else:
        cleaned, count = re.subn(pattern.encode("ascii"), rb"\1[REDACTED]\3", body)
    if count:
        redactions.append({"path": relative, "original_sha256": digest(source), "redactions": count})
        body = cleaned
    target = RAW / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)

from scripts.p6_windows_evidence import FILES as WINDOWS_FILES
from scripts.p6_latency_evidence import FILES as LATENCY_FILES
candidate_root = WORK / "candidate"
public_files = {candidate_root / name for name in
                ("candidate.json", "candidate.sha256", "collection.json", "collection.log")}
for group in candidate["groups"]:
    for attempt in (candidate_root / group).glob("attempt-*"):
        public_files.update(attempt / name for name in
                            ("receipt.json", "execution.json", "junit.xml", "pytest.log"))
        # 只包含具名证据；Chrome 的隔离 profile 和缓存不是验收产物。
        public_files.update((attempt / "evidence").glob("*.json"))
for attempt in (candidate_root / "external/windows_two_identities").glob("attempt-*"):
    public_files.add(attempt / "receipt.json")
    public_files.update(attempt / "evidence" / name for name in WINDOWS_FILES)
for attempt in (candidate_root / "external/isolated_latency").glob("attempt-*"):
    public_files.add(attempt / "receipt.json")
    public_files.update(attempt / name for name in LATENCY_FILES)
for source in sorted(public_files):
    if source.is_file():
        copy(source, "candidate/" + source.relative_to(candidate_root).as_posix())
for name in ("focused-junit.xml", "hooks-junit.xml", "implementation-commit.log", "plan.json",
             "run_candidate.py", "run-candidate.log", "windows_controller.py", "windows-controller.json",
             "windows-root.txt", "windows-preparation.log", "windows-prepare.log", "windows-finish.log",
             "windows-register.log", "windows-cleanup.log", "database-cleanup.json",
             "prepare_windows.py", "prepare_windows_owned.ps1", "prepare_windows_user.ps1",
             "check_cleanup.py", "write_docs.py", "verify_delivery.py", "probe_lock_owner.py", "lock-owner-probe.json",
             "windows-launch.json", "windows-controller-stdout.log",
             "windows-controller-stderr.log", "seal.py"):
    if (WORK / name).is_file():
        copy(WORK / name, "execution/" + name)
for source in sorted(WORK.glob("windows-*-attempt*.*")):
    copy(source, "execution/previous/" + source.name)
for pattern in ("lock-owner-probe-attempt*.json", "probe_lock_owner-attempt*.py"):
    for source in sorted(WORK.glob(pattern)):
        copy(source, "execution/previous/" + source.name)
target = Path((WORK / "windows-root.txt").read_text().strip())
for name in ("inbox/application-console.log", "inbox/application-exit.txt", "tooling/application-run.ps1"):
    if (target / name).is_file():
        copy(target / name, "execution/windows-public/" + name)
write_json(RAW / "candidate-status.json", result)
write_json(RAW / "source-bindings.json", {
    "code_commit": candidate["base_commit"], "candidate_sha256": fingerprint,
    "sources": candidate["sources"],
})
write_json(RAW / "redactions.json", {"files": redactions})
groups = result["groups"]
latency = result["external"].get("isolated_latency", {})
from collections import Counter
def evidence_rows(group, pattern):
    attempt = groups[group]["attempt"]
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(
        (WORK / "candidate" / group / attempt / "evidence").glob(pattern))]
engineering = {}
if all(row["passed"] for row in groups.values()):
    matrix = evidence_rows("matrix", "matrix-*.json")
    crash = evidence_rows("crash", "crash-*.json")
    no_receipt = evidence_rows("crash", "no-receipt-*.json")
    late = evidence_rows("late_owner", "late-owner-*.json")
    records = evidence_rows("records", "records-*.json")
    audit = evidence_rows("audit_database", "audit-scale.json")[0]
    assert len(matrix) == 40 and all(row["status"] == "passed" for row in matrix)
    assert len(crash) == 30 and all(
        row["status"] == "passed" and row["process_exit"] != 0
        and row["probe"]["pid"] != row["launcher_pid"]
        and row["business_sends_before"] == row["business_sends_after"]
        for row in crash)
    assert len(late) == 14 and all(
        row["new_owner_business_sends"] == row["stale_local_writes"] == 0 for row in late)
    assert len(no_receipt) == 4 and all(
        row["status"] == "passed" and row["final_call"] == "unknown"
        and row["resume_attempts"] == 3 for row in no_receipt)
    assert len(records) == 100 and all(row["secret_leaks"] == 0 for row in records)
    assert audit["clean_events"] == 1000 and audit["detection_count"] == 90
    assert all(row["status"] == "failed" and row["errors"] for row in audit["attacks"])
    engineering = {
        "matrix_cells": len(matrix),
        "real_process_terminations": len(crash),
        "termination_windows": dict(Counter(row["point"] for row in crash)),
        "termination_final_calls": dict(Counter(row["final_call"] for row in crash)),
        "no_receipt_tools": len(no_receipt),
        "no_receipt_resume_attempts_each": sorted({row["resume_attempts"] for row in no_receipt}),
        "late_owner_cases": len(late),
        "late_owner_final_calls": dict(Counter(row["final_call"] for row in late)),
        "late_owner_new_sends": sum(row["new_owner_business_sends"] for row in late),
        "stale_local_writes": sum(row["stale_local_writes"] for row in late),
        "secret_fixtures": len(records), "secret_leaks": sum(row["secret_leaks"] for row in records),
        "audit_clean_events": audit["clean_events"], "audit_attacks_detected": audit["detection_count"],
        "larger_seq_publish_rejected": audit["larger_seq_publish_rejected"],
        "missing_anchor": audit["missing_anchor"], "lagging_anchor": audit["lagging_anchor"],
    }
import xml.etree.ElementTree as ET
hooks = list(ET.parse(WORK / "hooks-junit.xml").getroot().iter("testcase"))
hook_counts = {tag: sum(bool(row.findall(tag)) for row in hooks)
               for tag in ("failure", "error", "skipped")}
final = {
    "candidate_sha256": fingerprint, "code_commit": candidate["base_commit"],
    "sources_verified": len(candidate["sources"]),
    "groups": groups,
    "group_tests_passed": sum(r.get("tests", 0) for r in groups.values() if r["passed"]),
    "group_tests_expected": sum(len(p["expected"]) for p in candidate["groups"].values()),
    "standalone_latency_tests": 1 if latency.get("passed") else 0,
    "standalone_latency_overlaps_governance": True,
    "isolated_latency": latency,
    "hooks": {"tests": len(hooks), **hook_counts},
    "status": result["status"], "external_pending": result["external_pending"],
    "windows": result["external"].get("windows_two_identities", {}),
    "engineering": engineering,
    "lock_owner_probe": json.loads((WORK / "lock-owner-probe.json").read_text(encoding="utf-8")),
    "production_enabled": False, "p6_closed": False, "model_calls": 0,
}
write_json(RAW / "results.json", final)
(RAW / "README.md").write_text(
    "# P6 正式延迟门与新候选证据\n\n"
    "[最终结果](results.json)、[入口状态](candidate-status.json)与"
    "[实施记录](../../implementation/2026-10-22-p6-formal-latency.md)。\n\n"
    "candidate/ 保存全新候选、固定用例身份、逐次原始证据及不可变回执；"
    "source-bindings.json 绑定实现提交与源码字节。原候选目录保持原样，未移植其通过回执。"
    "公开白名单排除 Chrome 隔离 profile/缓存，仅归档候选清单、收集身份、具名 JSON 证据、JUnit、日志及回执。"
    "execution/ 保存本轮可复跑脚本、JUnit 和执行日志；最新失败或中断尝试也保留。\n\n"
    "execution/ 中的一次性编排脚本记录当次路径；如需复跑，应复制到新的 backend/var 工作目录并更新路径，"
    "不要从归档目录原地执行，也不要覆盖本候选或复用其 nonce。\n\n"
    "复跑使用新的 backend/var 目录：先 python -m scripts.p6_unified_acceptance freeze "
    "--candidate 新目录，再 latency --candidate 新目录，之后逐组 run --group 组名。"
    "Windows 门必须创建新隔离目录、部署当前候选并由实际工程账户执行后登记，不能复签旧目录。\n\n"
    "不归档私钥、private/state.json、client.json 或数据库凭据；敏感 URI 如需遮盖，"
    "redactions.json 保存原摘要与遮盖位置。SHA256SUMS.json 校验公开封存字节。"
    "本机工程延迟没有生产 SLA 或历史改进含义；假 MCP 工程通过不关闭真实业务与生产资格。\n",
    encoding="utf-8", newline="\n",
)
write_json(RAW / "SHA256SUMS.json", {
    "algorithm": "sha256",
    "files": [{"path": p.relative_to(RAW).as_posix(), "bytes": p.stat().st_size,
               "sha256": digest(p)} for p in sorted(RAW.rglob("*")) if p.is_file()],
})
print(json.dumps(final, ensure_ascii=False))

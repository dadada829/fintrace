"""独立重验公开封存字节、归档入口状态，以及原有 P3 未暂存增删行。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
RAW = ROOT / "docs/review/2026-10-22-p6-formal-latency-evidence"
sys.path.insert(0, str(ROOT))
from scripts.p6_unified_acceptance import digest, status, write_json

manifest = json.loads((RAW / "SHA256SUMS.json").read_text(encoding="utf-8"))
expected = {row["path"] for row in manifest["files"]}
actual = {path.relative_to(RAW).as_posix() for path in RAW.rglob("*")
          if path.is_file() and path.name != "SHA256SUMS.json"}
assert expected == actual
for row in manifest["files"]:
    path = RAW / row["path"]
    assert path.stat().st_size == row["bytes"] and digest(path) == row["sha256"], row["path"]
live = status(WORK / "candidate")
archived = status(RAW / "candidate")
assert live == archived and live["status"] == "passed"

def changes(patch):
    rows, path = [], None
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            path = line.split(" b/", 1)[1]
        elif line.startswith(("+++ ", "--- ")):
            continue
        elif line.startswith(("+", "-")):
            rows.append((path, line))
    return rows

original = (WORK / "p3-original-unstaged.patch").read_text(encoding="utf-8")
current = subprocess.check_output(["git", "diff", "--no-ext-diff"], cwd=ROOT).decode("utf-8")
assert changes(original) == changes(current), "原有 P3 未暂存改动与接手快照不一致"
report = {
    "passed": True, "archive_files_verified": len(actual),
    "live_and_archive_status": live["status"],
    "candidate_sha256": live["candidate_sha256"],
    "group_tests": sum(row["tests"] for row in live["groups"].values()),
    "external_pending": live["external_pending"], "production_enabled": live["production_enabled"],
    "original_p3_unstaged_changes_preserved": True,
    "original_p3_added_lines": sum(line.startswith("+") for _, line in changes(original)),
    "original_p3_removed_lines": sum(line.startswith("-") for _, line in changes(original)),
}
write_json(WORK / "delivery-verification.json", report)
print(json.dumps(report))

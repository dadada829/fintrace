"""新冻结候选的正式延迟先行、功能组串行验收；不移植旧回执。"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from scripts.p6_unified_acceptance import (
    freeze, load_candidate, run_group, run_latency, status, write_json,
)

candidate_dir = WORK / "candidate"
os.environ["TEMP"] = os.environ["TMP"] = str(WORK / "process-temp")

def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)

emit({"freeze": freeze(candidate_dir)})
candidate, fingerprint = load_candidate(candidate_dir)
write_json(WORK / "plan.json", {
    "candidate_sha256": fingerprint, "functional_workers": 1,
    "isolated_latency_before_groups": True, "started_ns": time.time_ns(),
    "group_order": list(candidate["groups"]),
})
result = run_latency(candidate_dir)
write_json(WORK / "latency-result.json", result)
emit({"isolated_latency": result})
if not result["passed"]:
    raise SystemExit(1)
for group in candidate["groups"]:
    emit({"running": group})
    try:
        result = run_group(candidate_dir, group)
    except Exception as exc:
        result = {"passed": False, "error_type": type(exc).__name__}
    write_json(WORK / f"group-{group}.json", result)
    emit({"group": group, "result": result})
result = status(candidate_dir)
write_json(WORK / "candidate-status.json", result)
emit(result)
raise SystemExit(0 if all(r["passed"] for r in result["groups"].values()) else 2)

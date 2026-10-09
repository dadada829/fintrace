"""复跑 F-01 真实草案/原审查探针、schema 与受保护文件检查；不读 Holdout。"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from scripts.p3_protocol_contract import ProtocolGates


def verify() -> dict:
    original = json.loads((ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json").read_bytes())
    draft = ProtocolGates.model_validate(original)
    failures = draft.readiness(require_bindings=True)
    probe = json.loads(json.dumps(original))
    probe["status"] = "adopted-frozen"
    probe["adoption"].update(
        lexical_experiment_rules="adopted",
        new_thresholds_and_policies="adopted",
        record_sha256="invalid",
    )
    for key in ("bindings", "budgets", "ceiling", "dev_winner", "acceptance"):
        probe[key] = {}
    try:
        ProtocolGates.model_validate(probe)
    except ValidationError as exc:
        rejected = True
        error_locations = [list(error["loc"]) for error in exc.errors(include_input=False)]
    else:
        rejected, error_locations = False, []

    baseline = json.loads((EVIDENCE / "baseline-protected.json").read_bytes())
    drift = [
        path
        for path, digest in baseline["protected"].items()
        if not (ROOT / path).is_file()
        or hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest
    ]
    schema = (json.dumps(ProtocolGates.model_json_schema(), ensure_ascii=False, indent=2) + "\n")
    schema_matches = schema.encode() == (
        ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.schema.json"
    ).read_bytes()
    result = {
        "review_probe_rejected": rejected,
        "review_probe_error_locations": error_locations,
        "real_draft_status": draft.status,
        "real_draft_blockers": failures,
        "real_draft_blocker_count": len(failures),
        "schema_matches": schema_matches,
        "protected_files": len(baseline["protected"]),
        "protected_file_drift": drift,
        "head_unchanged": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip() == baseline["head"],
        "formal_acceptance": False,
    }
    (EVIDENCE / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if not rejected or not schema_matches or drift or len(failures) != 12:
        raise SystemExit("F-01 验证失败，见 verification.json")
    return result


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False))

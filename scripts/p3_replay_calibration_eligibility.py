"""在完整冻结输出上诊断分值资格修复；不发模型请求、不替代新 Dev 验收。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_public_calibration_probe import calibration_score
from scripts.p3_score_calibration import fit_train, validate_dev


def replay(run: Path, gates: Path) -> dict:
    registered = json.loads((run / "files.sha256.json").read_bytes())
    for name, digest in registered.items():
        path = (run / name).resolve(strict=True)
        if not path.is_relative_to(run.resolve()) or content_sha256(path.read_bytes()) != digest:
            raise ValueError("calibration_replay_frozen_file_drift")
    summary = json.loads((run / "summary.json").read_bytes())
    paths = sorted((run / "samples").glob("*.json"))
    if summary["calls"] != 856 or len(paths) != 856:
        raise ValueError("calibration_replay_incomplete_original_population")
    rows, changes = [], []
    for path in paths:
        row = json.loads(path.read_bytes())
        if row["status"] != "executed":
            raise ValueError("calibration_replay_requires_valid_original_sample")
        score = calibration_score(row["bundle"], row["path"])
        if score != row["score"]:
            changes.append(
                {
                    "query_id": row["query_id"],
                    "path": row["path"],
                    "split": row["split"],
                    "previous_score": row["score"],
                    "eligible_score": score,
                    "reasons": row["bundle"]["reason_codes"],
                    "nominal_positive": row["nominal_positive"],
                }
            )
        row["score"] = score
        if row["calibration_applicable"]:
            rows.append(row)
    calibration = load_adopted(gates).calibration
    train = fit_train([r for r in rows if r["split"] == "train"], calibration)
    dev = validate_dev([r for r in rows if r["split"] == "dev"], train, calibration)
    return {
        "schema_version": "p3-public-calibration-requirement-eligibility-replay-v2",
        "scope": "offline_diagnostic_replay_only",
        "original_calls": len(paths),
        "original_files_manifest_sha256": content_sha256((run / "files.sha256.json").read_bytes()),
        "new_model_requests": 0,
        "score_contract": "production_requirement_eligible_scores_v2",
        "original_batch_rewritten": False,
        "train_threshold_fit_used_dev": False,
        "independent_fresh_dev_acceptance": False,
        "changed_carriers": changes,
        "train": train,
        "dev": dev,
        "production_thresholds_registered": False,
        "formal_acceptance": False,
        "private_holdout_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compare", type=Path)
    parser.add_argument(
        "--gates", type=Path, default=ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    )
    args = parser.parse_args()
    result = replay(args.run, args.gates)
    if args.compare is not None:
        expected = json.loads(args.compare.read_bytes())
        for key in ("changed_carriers", "train", "dev"):
            if canonical_sha256(result[key]) != canonical_sha256(expected[key]):
                raise ValueError("calibration_replay_previous_diagnostic_mismatch")
        result["previous_diagnostic_exact_match"] = True
    with args.output.open("xb") as file:
        file.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(
        json.dumps(
            {"original_calls": result["original_calls"], "changed": len(result["changed_carriers"])}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

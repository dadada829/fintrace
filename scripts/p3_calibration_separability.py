"""在冻结分值上穷举可分上限；Dev 仅作诊断，不用于选择可登记阈值。"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_gold_contract import content_sha256
from scripts.p3_score_calibration import PATHS, validate_rows


def diagnose(run: Path, gates: Path) -> dict:
    manifest_raw = (run / "files.sha256.json").read_bytes()
    for name, digest in json.loads(manifest_raw).items():
        path = (run / name).resolve(strict=True)
        if not path.is_relative_to(run.resolve()) or content_sha256(path.read_bytes()) != digest:
            raise ValueError("separability_original_file_drift")
    summary = json.loads((run / "summary.json").read_bytes())
    rows = [json.loads(p.read_bytes()) for p in sorted((run / "samples").glob("*.json"))]
    if len(rows) != summary["planned_calls"] or len(rows) != summary["calls"]:
        raise ValueError("separability_incomplete_batch")
    calibration = load_adopted(gates).calibration
    results, grids, collisions = [], {}, []
    for split in ("train", "dev"):
        selected = [r for r in rows if r["split"] == split and r["calibration_applicable"]]
        validate_rows(selected, split)
        for path in PATHS:
            samples = [r for r in selected if r["path"] == path]
            positive = sum(r["support_label"] == 1 for r in samples)
            negative = sum(r["support_label"] == 0 for r in samples)
            if (
                not positive
                or not negative
                or any(r["status"] != "executed" or r["support_label"] is None for r in samples)
            ):
                raise ValueError("separability_unknown_or_failed_samples")
            cutoffs = [None, *sorted({r["score"] for r in samples if r["score"] is not None})]
            grid, admissible = [], []
            limit = Fraction(str(calibration.dev_pass_thresholds.false_positive_rate_max))
            for cutoff in cutoffs:
                accepted = [
                    r
                    for r in samples
                    if cutoff is not None
                    and r["score"] is not None
                    and (r["score"] <= cutoff if path == "vector" else r["score"] >= cutoff)
                ]
                tp = sum(r["support_label"] == 1 for r in accepted)
                fp = sum(r["support_label"] == 0 for r in accepted)
                point = {"cutoff": cutoff, "tp": tp, "fp": fp}
                grid.append(point)
                if Fraction(fp, negative) <= limit:
                    admissible.append(point)
            best = max(
                admissible,
                key=lambda p: (Fraction(p["tp"], positive), -Fraction(p["fp"], negative)),
            )
            results.append(
                {
                    "split": split,
                    "path": path,
                    "maximum_tpr_at_fpr_5_percent": best["tp"] / positive,
                    "tp": best["tp"],
                    "fp": best["fp"],
                    "positive": positive,
                    "negative": negative,
                    "possible_tpr_80_percent": Fraction(best["tp"], positive)
                    >= Fraction(str(calibration.dev_pass_thresholds.true_positive_rate_min)),
                    "oracle_cutoff_not_for_acceptance": best["cutoff"],
                }
            )
            grids[f"{split}/{path}"] = grid
            for value in cutoffs:
                if value is None:
                    continue
                groups = {
                    label: [
                        r["query_id"]
                        for r in samples
                        if r["support_label"] == label and r["score"] == value
                    ]
                    for label in (0, 1)
                }
                if groups[0] and groups[1]:
                    collisions.append(
                        {
                            "split": split,
                            "path": path,
                            "score": value,
                            "negative_query_ids": groups[0],
                            "positive_query_ids": groups[1],
                        }
                    )
    return {
        "scope": "offline_score_separability_diagnostic_not_acceptance_or_threshold_selection",
        "original_calls": len(rows),
        "original_files_manifest_sha256": content_sha256(manifest_raw),
        "new_model_calls": 0,
        "dev_oracle_used_only_to_estimate_separability": True,
        "production_thresholds_registered": False,
        "rows": results,
        "all_threshold_points": grids,
        "exact_positive_negative_score_collisions": collisions,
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
    result = diagnose(args.run, args.gates)
    if args.compare is not None and result["rows"] != json.loads(args.compare.read_bytes())["rows"]:
        raise ValueError("separability_prior_diagnostic_mismatch")
    with args.output.open("xb") as file:
        file.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(json.dumps(result["rows"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

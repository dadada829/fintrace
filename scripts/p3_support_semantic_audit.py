"""冻结 Train 原文支撑的标签分歧审计；分端点报告，不拟合阈值或调用模型。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.rag.query_analysis import _SOURCE_LOOKUP_RE
from scripts.p3_corpus_guard import file_sha
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import validate_certificate

EVIDENCE = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"


def frozen_run(directory: Path, prefix: str) -> dict:
    index = json.loads((EVIDENCE / f"{prefix}-index.json").read_bytes())
    expected = next(r["sha256"] for r in index["logical_files"] if r["path"] == "files.sha256.json")
    if file_sha(directory / "files.sha256.json") != expected:
        raise ValueError("support_semantic_unregistered_source")
    manifest = json.loads((directory / "files.sha256.json").read_bytes())
    for name, digest in manifest.items():
        path = (directory / name).resolve(strict=True)
        if not path.is_relative_to(directory.resolve()) or file_sha(path) != digest:
            raise ValueError("support_semantic_frozen_source_drift")
    return manifest


def original_train_row(plan: dict, baseline: Path) -> dict:
    name = Path(plan["sample_file"])
    if name.parent.as_posix() != "samples" or not name.stem.isdecimal() or int(name.stem) >= 540:
        raise ValueError("support_semantic_non_train_file")
    path = baseline / name
    if file_sha(path) != plan["sample_sha256"]:
        raise ValueError("support_semantic_original_row_drift")
    row = json.loads(path.read_bytes())
    if row["split"] != "train" or any(
        row[k] != plan[k] for k in ("query_id", "path", "support_label")
    ):
        raise ValueError("support_semantic_original_identity_mismatch")
    return row


def classify(plan: dict, row: dict, original: dict) -> dict:
    if any(r["split"] != "train" for r in (plan, row, original)):
        raise ValueError("support_semantic_dev_or_holdout_forbidden")
    if any(
        row[k] != plan[k] or original[k] != plan[k] for k in ("query_id", "path", "support_label")
    ):
        raise ValueError("support_semantic_window_identity_mismatch")
    if row["status"] != "executed":
        return {"classification": "measurement_failure", "decision": None}
    result = validate_certificate(plan["bundle"], row["response"])
    accepted, positive = result.decision == "supported", plan["support_label"] == 1
    key = "tp" if accepted and positive else "fp" if accepted else "fn" if positive else "tn"
    relation = None
    if key == "fp":
        relation = (
            "nominal_positive_full_source_incomplete"
            if original["nominal_positive"]
            else "independently_approved_negative_control"
        )
    elif key == "fn":
        relation = "frozen_complete_source_rejected"
    return {
        "classification": key,
        "decision": result.decision,
        "disagreement_kind": relation,
        "source_lookup_question": bool(_SOURCE_LOOKUP_RE.search(plan["model_input"]["query"])),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--incremental", type=Path, required=True)
    parser.add_argument("--recovery", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sources = [
        (args.original, "support-verification-train-v3"),
        (args.incremental, "support-tokenflux-incremental"),
        (args.recovery, "support-frozen-recovery"),
    ]
    frozen = [(directory, frozen_run(directory, prefix)) for directory, prefix in sources]
    originals = json.loads((args.original / "plan.json").read_bytes())["cases"]
    increments = json.loads((args.incremental / "plan.json").read_bytes())["cases"]
    recovered = {
        r["incremental_window_index"]: r
        for r in [
            json.loads(p.read_bytes()) for p in sorted((args.recovery / "samples").glob("*.json"))
        ]
    }
    if len(originals) != 372 or len(increments) != 40 or set(recovered) != {3, 13, 39}:
        raise ValueError("support_semantic_registered_population_changed")
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    cohorts, mismatches, provenance = {}, [], []
    for cohort, directory, plans in [
        ("official_original", args.original, originals),
        ("tokenflux_original_failures_with_separate_restoration", args.incremental, increments),
    ]:
        counters = defaultdict(Counter)
        seen = set()
        for i, plan in enumerate(plans):
            identity = (plan["query_id"], plan["path"])
            if identity in seen:
                raise ValueError("support_semantic_duplicate_window")
            seen.add(identity)
            row = json.loads((directory / "samples" / f"{i:03d}.json").read_bytes())
            original = original_train_row(plan, args.baseline)
            provenance.append(
                {"path": str(args.baseline / plan["sample_file"]), "sha256": plan["sample_sha256"]}
            )
            c = counters[plan["path"]]
            c["registered"] += 1
            if not plan["model_input"]["requirements"]:
                c["numeric_bypass"] += 1
                continue
            c["text_registered"] += 1
            c[
                "original_measurement_valid"
                if row["status"] == "executed"
                else "original_measurement_failed"
            ] += 1
            restoration = None
            if directory == args.incremental and i in recovered:
                restoration = recovered[i]
                if restoration["original_sample"] != row:
                    raise ValueError("support_semantic_restoration_source_mismatch")
                row = {**row, "status": "executed", "response": restoration["response"]}
                c["offline_restored"] += 1
            verdict = classify(plan, row, original)
            c[verdict["classification"]] += 1
            if row["status"] == "executed":
                c["unknown"] += verdict["decision"] == "unknown"
                if not original["nominal_positive"]:
                    c["independently_approved_negative_controls"] += 1
                    c["negative_controls_supported"] += verdict["decision"] == "supported"
            if verdict["classification"] in {"fp", "fn"}:
                c["locator_fn"] += (
                    verdict["classification"] == "fn" and verdict["source_lookup_question"]
                )
                entry = {
                    "cohort": cohort,
                    "window_index": i,
                    "original_window_index": plan.get("original_window_index", i),
                    "query_id": plan["query_id"],
                    "path": plan["path"],
                    "support_label": plan["support_label"],
                    "verdict": verdict,
                    "full_source_score": original.get("full_source_score"),
                    "model_input": plan["model_input"],
                    "bundle": plan["bundle"],
                    "response": row["response"],
                    "offline_restoration": restoration["recovery"] if restoration else None,
                }
                write_new(args.output / "disagreements" / f"{len(mismatches):03d}.json", entry)
                mismatches.append(
                    {
                        k: v
                        for k, v in entry.items()
                        if k not in {"bundle", "model_input", "response", "full_source_score"}
                    }
                )
        cohorts[cohort] = {p: dict(c) for p, c in counters.items()}
    write_new(args.output / "baseline-row-provenance.json", provenance)
    for directory, manifest in frozen:
        if any(file_sha(directory / name) != digest for name, digest in manifest.items()):
            raise ValueError("support_semantic_source_changed")
    if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code):
        raise ValueError("support_semantic_code_changed")
    result = {
        "operation": "offline_train_semantic_disagreement_audit",
        "cohorts": cohorts,
        "disagreements": mismatches,
        "cross_endpoint_thresholds_fitted": 0,
        "gold_or_support_labels_changed": False,
        "new_model_calls": 0,
        "new_database_connections": 0,
        "dev_label_rows_parsed": 0,
        "formal_acceptance": False,
        "production_behavior_changed": False,
        "note": "fp/fn 是与冻结来源覆盖标签的分歧，不自动等同人工确认的语义误判。",
    }
    write_new(args.output / "summary.json", result)
    write_new(
        args.output / "files.sha256.json",
        {
            p.relative_to(args.output).as_posix(): file_sha(p)
            for p in sorted(args.output.rglob("*"))
            if p.is_file()
        },
    )
    print(
        json.dumps(
            {"cohorts": cohorts, "disagreements": len(mismatches), "new_model_calls": 0},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

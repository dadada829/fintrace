"""D5 离线盘点：核验已曝光 P3 评分、校准和候选证据。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from app.rag.evaluation import DEFAULT_CALIBRATIONS

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
CAL = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"
FOLLOWUP = ROOT / "docs/evaluation/p3/hybrid-lexical-followup-v1"
NEXT = ROOT / "docs/evaluation/p3/hybrid-next-step-v1"
SOURCES = {
    "calibration_measurement": CAL / "calibration-measurement-v2-summary.json",
    "calibration_separability": CAL / "calibration-v2-score-separability-complete.json",
    "failed_chain_comparison": FOLLOWUP / "chain-stratified-report.json",
    "normal_budget_decision": FOLLOWUP / "normal-budget-decision.json",
    "miss_diagnosis": NEXT / "miss-diagnosis.json",
    "reviewed_gates": ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json",
    "current_score_policy": ROOT / "backend/app/rag/evaluation.py",
    "current_fusion": ROOT / "backend/app/rag/rrf.py",
    "current_rerank_stage": ROOT / "backend/app/rag/rerank_stage.py",
    "current_hydration": ROOT / "backend/app/rag/hydration.py",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    calibration = json.loads(SOURCES["calibration_measurement"].read_bytes())
    separability = json.loads(SOURCES["calibration_separability"].read_bytes())
    chain = json.loads(SOURCES["failed_chain_comparison"].read_bytes())
    budget = json.loads(SOURCES["normal_budget_decision"].read_bytes())
    diagnosis = json.loads(SOURCES["miss_diagnosis"].read_bytes())
    gates = json.loads(SOURCES["reviewed_gates"].read_bytes())
    if (
        calibration["case_denominator"] != 220
        or calibration["planned_calls"] != calibration["calls"]
        or calibration["calls"] != 880
        or calibration["private_holdout_read"]
        or calibration["formal_acceptance"]
        or separability["original_calls"] != 880
        or separability["production_thresholds_registered"]
        or not separability["dev_oracle_used_only_to_estimate_separability"]
    ):
        raise ValueError("历史校准范围或 Train/Dev 边界变化")
    paths = calibration["dev_validation"]["paths"]
    if set(paths) != {"rerank", "rrf", "lexical", "vector"} or any(
        p["passed"] or p["threshold_changed_on_dev"] or not p["metrics"]["denominator_preserved"]
        for p in paths.values()
    ):
        raise ValueError("四路 Dev 校准结论变化")
    if len(separability["rows"]) != 8 or {
        (r["split"], r["path"]) for r in separability["rows"]
    } != {(s, p) for s in ("train", "dev") for p in paths}:
        raise ValueError("Train/Dev 诊断分母变化")
    if len(DEFAULT_CALIBRATIONS.all()) != 0:
        raise ValueError("默认进程中已有校准，不可沿用旧诊断")
    if (
        chain["normal_input_inventory"]["logical_requests"] != 84
        or chain["model_calls"]["rerank_paid"] != 0
        or budget["normal_paid_calls_sent"] != 0
        or budget["approved_total_fee_cap"] != "1"
        or budget["decision"] != "do_not_send_paid_requests_until_total_fee_bound_is_proven"
    ):
        raise ValueError("已冻结正常对照或费用门变化")
    arms = diagnosis["arms"]
    if (
        set(arms) != {"baseline", "candidate"}
        or any(
            a["replayed_ranking_cases"] != 42
            or a["ranked_sufficiency"] != {"insufficient": 42}
            or a["ranked_reason_codes"] != {"score_uncalibrated": 42}
            or len(a["misses"]) != 2
            or any(m["miss"]["reason"] != "outside_fallback_hydration_prefix" for m in a["misses"])
            for a in arms.values()
        )
        or diagnosis["distinct_miss_retrieval_source_families"] != 1
    ):
        raise ValueError("已封存失效链路结论变化")
    if (
        diagnosis["model_calls"]
        or diagnosis["private_holdout_read"]
        or diagnosis["formal_promotion"]
    ):
        raise ValueError("诊断范围变化")
    source_match = {
        name: digest((ROOT / name).read_bytes()) == expected
        for name, expected in diagnosis["policy_source_sha256"].items()
    }
    if not all(source_match.values()):
        raise ValueError("当前生产评分路径与封存诊断版本不一致，需要重新资格核对")
    return {
        "schema_version": "p3-d5-offline-readiness-v1",
        "source_sha256": {name: digest(p.read_bytes()) for name, p in SOURCES.items()},
        "protocol": gates["protocol"],
        "calibration": {
            "questions": 220,
            "archived_calls": 880,
            "dev_paths_passed": sum(p["passed"] for p in paths.values()),
            "dev_paths_total": len(paths),
            "dev": {
                name: {
                    "tp": p["metrics"]["true_positive"],
                    "fp": p["metrics"]["false_positive"],
                    "positive": p["metrics"]["positive"],
                    "negative": p["metrics"]["negative"],
                }
                for name, p in paths.items()
            },
            "default_registry_entries_in_new_process": 0,
            "dev_oracle_only_diagnostic": True,
        },
        "failed_rerank_chain": {
            "ranked_cases_per_arm": 42,
            "uncalibrated_per_arm": 42,
            "final_complete_per_arm": 40,
            "miss_cases_per_arm": 2,
            "distinct_miss_source_families": 1,
            "normal_rerank_frozen_requests": 84,
            "normal_rerank_paid_sends": 0,
        },
        "readiness": {
            "offline_diagnostic_complete": True,
            "normal_rerank_paid_run_ready": False,
            "applicable_rrf_calibration_ready": False,
            "failed_fallback_promotion_ready": False,
            "private_holdout_read": False,
            "new_model_calls": 0,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--build", action="store_true")
    actions.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = build()
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    path = OUT / "readiness.json"
    if args.build:
        with path.open("xb") as file:
            file.write(raw)
    elif path.read_bytes() != raw:
        raise ValueError("离线盘点与冻结结果不一致")
    sys.stdout.write(
        json.dumps(
            {
                "status": "passed",
                "dev_paths_passed": 0,
                "ranked_cases_per_arm": 42,
                "new_model_calls": 0,
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()

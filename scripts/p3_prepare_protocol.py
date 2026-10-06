"""材料化可审阅的 Task 0 策略；性能上限只从公开试测结果生成，保留待采纳状态。"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.p3_gold_contract import content_sha256
from scripts.p3_protocol_contract import ProtocolGates

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/implementation/2026-10-06-p3-task01-bootstrap-evidence"


def proposal(pilot: Path | None = None) -> ProtocolGates:
    baseline = json.loads((EVIDENCE / "baseline.json").read_bytes())
    original = baseline["originals"][
        "docs/implementation/2026-10-06-p3-task0-protocol-gates-draft.md"
    ]
    body = (EVIDENCE / original["snapshot"]).read_text("utf-8")
    data = json.loads(body.split("```json\n", 1)[1].split("\n```", 1)[0])
    data["draft_version"] = "0.3"
    data["coverage"].update(
        {
            "required_slice_definitions": [
                {"name": "SEC/en", "market": "SEC", "source_language": "en"},
                {"name": "A_SHARE/zh", "market": "A_SHARE", "source_language": "zh"},
            ],
            "negative_control_min_count_per_category": {"train": 3, "dev": 3, "holdout": 3},
        }
    )
    data["performance"].update(
        {
            "load_profile": {
                "concurrency": 1,
                "formal_requests_per_round_min": 100,
                "formal_query_population": "registered_dev_applicable_queries_"
                "cycled_without_exclusion",
                "warmup_requests": 10,
                "round_order_seed": 20261006,
                "cache": "same_warm_database_no_response_cache",
                "timer": "lexical_call_and_full_retrieval_including_external_wait",
                "timeouts": "record_elapsed_until_controlled_exit_keep_denominator",
            },
            "p95_algorithm": "nearest_rank_ceil_0.95n",
            "budget_selection": {
                "source": "public_train_pilot_before_dev",
                "round_aggregation": "maximum_p95_of_three_rounds",
                "multiplier": 1.5,
                "round_up_ms": {"lexical": 50, "whole_retrieval": 1000},
                "corpus_size_limit": "small_pilot_not_business_performance_acceptance",
            },
            "pilot_measurement_sha256": None,
        }
    )
    if pilot:
        raw = pilot.read_bytes()
        report = json.loads(raw)
        if report["visibility"] != "public_train_dev" or len(report["rounds"]) != 3:
            raise ValueError("性能预算仅接受三轮公开训练试测")
        for name, field, step in (
            ("lexical", "lexical_p95_abs_max_ms", 50),
            ("whole_retrieval", "whole_retrieval_p95_abs_max_ms", 1000),
        ):
            values = [r[f"{name}_p95_ms"] for r in report["rounds"]]
            if any(type(x) not in (float, int) or not math.isfinite(x) or x <= 0 for x in values):
                raise ValueError("性能试测缺少真实有限耗时")
            data["performance"][field] = math.ceil(max(values) * 1.5 / step) * step
        data["performance"]["pilot_measurement_sha256"] = content_sha256(raw)
        data["performance"]["effective_config_sha256"] = report["effective_config_sha256"]
    data["statistics"].update(
        {
            "resampling_method": "paired_cluster_percentile_bootstrap",
            "resamples": 10000,
            "seed": 20261006,
            "small_group_policy": {
                "min_for_ci": 2,
                "min_for_strong_generalization_claim": 10,
                "under_min_for_ci": "ci_unavailable_no_significance_claim",
                "below_ten": "report_small_sample_limits_no_threshold_relaxation",
            },
        }
    )
    data["calibration"].update(
        {
            "paths": ["rerank", "rrf", "lexical", "vector"],
            "fit_method": "per_path_empirical_threshold_grid",
            "sufficiency_label_contract": "positive_iff_all_registered_requirements_"
            "and_sources_complete;negative_controls_are_separate;ambiguous_conflicting_not_positive",
            "optimization_target": {
                "maximize": "train_true_positive_rate",
                "subject_to_train_fpr_max": 0.05,
            },
            "threshold_selection_and_ties": "all_distinct_train_scores_plus_reject_all;"
            "prefer_lower_fpr_then_stricter_threshold;vector_lower_is_better;no_dev_threshold_selection",
            "min_positive_negative_per_path": {
                "train": {"positive": 20, "negative": 20},
                "dev": {"positive": 10, "negative": 10},
            },
            "dev_pass_thresholds": {
                "false_positive_rate_max": 0.05,
                "true_positive_rate_min": 0.80,
                "failed_or_unlabeled_keep_denominator": True,
            },
        }
    )
    data["metrics"]["ndcg_relevance_gain_ideal_dedup_contract"] = {
        "version": "p3-ndcg-v1",
        "relevance": {"all_required_groups": 2, "some_required_groups": 1, "none": 0},
        "gain": "2**relevance-1",
        "discount": "log2(rank+1)",
        "k": 8,
        "dedup": "same_stable_source_coverage_unit_count_once_keep_first_rank",
        "ideal": "same_frozen_scope_eligible_source_universe_before_any_rank_limit;sort_gains_desc",
        "zero_idcg": "zero_score_and_explicit_annotation_or_coverage_failure_not_drop_query",
        "freeze_with": "Task2_match_evaluator_golden_before_scoring",
    }
    data["producer_compatibility"].update(
        {
            "source_identity_value_anchor_contract": "source_bytes_equal;identity_and_decimal_"
            "value_equal;locator_migration_requires_independent_replay_proof;"
            "preserve_all_p2_810_reference_cases",
            "allowed_nonsevere_difference_policy": {
                "unreviewed_differences_max": 0,
                "unscored_max": 0,
                "allowed": "source_preserving_locator_migration_only_registered_before_candidate",
                "inventory_changes": "report_all_not_gold_success_selection",
            },
        }
    )
    return ProtocolGates.model_validate(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-result", type=Path)
    args = parser.parse_args()
    gates = proposal(args.pilot_result)
    output = ROOT / "docs/evaluation/p3"
    output.mkdir(parents=True, exist_ok=True)
    (output / "lexical-ab-gates-v1.json").write_bytes(
        (gates.model_dump_json(indent=2) + "\n").encode()
    )
    (output / "lexical-ab-gates-v1.schema.json").write_bytes(
        (
            json.dumps(ProtocolGates.model_json_schema(), ensure_ascii=False, indent=2) + "\n"
        ).encode()
    )
    print(
        json.dumps(
            {"status": gates.status, "remaining": gates.readiness(), "formal_acceptance": False},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()

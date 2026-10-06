"""Task 0 策略完整性检查；草案可审阅，正式执行必须采纳且绑定实际产物。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import Field, model_validator

from scripts.p3_gold_contract import Digest, StrictModel, Text, read_json

POLICY_PATHS = (
    "performance.lexical_p95_abs_max_ms",
    "performance.whole_retrieval_p95_abs_max_ms",
    "performance.load_profile",
    "performance.p95_algorithm",
    "coverage.required_slice_definitions",
    "coverage.negative_control_min_count_per_category",
    "metrics.ndcg_relevance_gain_ideal_dedup_contract",
    "statistics.resampling_method",
    "statistics.resamples",
    "statistics.seed",
    "statistics.small_group_policy",
    "calibration.fit_method",
    "calibration.sufficiency_label_contract",
    "calibration.optimization_target",
    "calibration.threshold_selection_and_ties",
    "calibration.min_positive_negative_per_path",
    "calibration.dev_pass_thresholds",
    "producer_compatibility.source_identity_value_anchor_contract",
    "producer_compatibility.allowed_nonsevere_difference_policy",
)


class Performance(StrictModel):
    rounds: Literal[3]
    judge: Literal["each_round_all_gates_pass"]
    lexical_p95_abs_max_ms: float | None = Field(gt=0, allow_inf_nan=False)
    whole_retrieval_p95_abs_max_ms: float | None = Field(gt=0, allow_inf_nan=False)
    load_profile: dict[str, object]
    p95_algorithm: Literal["nearest_rank_ceil_0.95n"]
    effective_config_sha256: Digest | None
    include_failed_timeout_degraded: Literal[True]
    fault_injection: Literal["separate_frozen_suite_no_posthoc_exemptions"]
    budget_selection: dict[str, object]
    pilot_measurement_sha256: Digest | None


class Statistics(StrictModel):
    group_unit: Literal["document_query_family_connected_component"]
    ci_level: float = Field(ge=0.95, le=0.95)
    resampling_method: Literal["paired_cluster_percentile_bootstrap"]
    resamples: int = Field(ge=1000)
    seed: int = Field(ge=0)
    binary_test: Literal["exact_mcnemar"]
    dependent_queries: Literal["mcnemar_descriptive_only_group_ci_required"]
    small_group_policy: dict[str, object]


class Calibration(StrictModel):
    paths: list[Literal["rerank", "rrf", "lexical", "vector"]] = Field(min_length=4, max_length=4)
    fit_split: Literal["train"]
    validate_split: Literal["dev"]
    fit_method: Literal["per_path_empirical_threshold_grid"]
    sufficiency_label_contract: Text
    optimization_target: dict[str, object]
    threshold_selection_and_ties: Text
    min_positive_negative_per_path: dict[str, object]
    dev_pass_thresholds: dict[str, object]
    data_and_artifact_sha256: Digest | None
    no_valid_calibration: Literal["insufficient_score_uncalibrated"]

    @model_validator(mode="after")
    def all_runtime_paths(self) -> Calibration:
        if len(set(self.paths)) != 4:
            raise ValueError("四条评分路径须逐一注册，不得重复或使用别名")
        return self


class ProtocolGates(StrictModel):
    protocol: Literal["lexical-ab-gates-v1"]
    status: Literal["draft-pending-adoption", "adopted-frozen"]
    draft_version: Text
    date: Text
    adoption: dict[str, object]
    gold: dict[str, object]
    budgets: dict[str, object]
    ceiling: dict[str, object]
    dev_winner: dict[str, object]
    acceptance: dict[str, object]
    holdout_independent: dict[str, object]
    bm25: dict[str, object]
    consumption: dict[str, object]
    coverage: dict[str, object]
    denominators: dict[str, object]
    metrics: dict[str, object]
    performance: Performance
    statistics: Statistics
    calibration: Calibration
    producer_compatibility: dict[str, object]
    bindings: dict[str, object]
    invalidation: dict[str, object]

    def readiness(self, *, require_bindings: bool = False) -> list[str]:
        payload = self.model_dump(mode="json")
        failures = []
        if self.status != "adopted-frozen":
            failures.append("策略尚未采纳/冻结")
        for key in ("lexical_experiment_rules", "new_thresholds_and_policies"):
            if self.adoption.get(key) != "adopted":
                failures.append(f"adoption.{key} 未采纳")
        if not self.adoption.get("record_sha256"):
            failures.append("采纳记录 hash 未绑定")
        for path in POLICY_PATHS:
            current: object = payload
            for key in path.split("."):
                current = current.get(key) if isinstance(current, dict) else None
            if current is None or current == {} or current == [] or current == "":
                failures.append(f"策略缺项：{path}")
        expected = {
            "total": 200,
            "types": {
                "structured": 60,
                "table_single_hop": 50,
                "narrative_single_hop": 50,
                "diagnostic": 40,
            },
        }
        if any(self.gold.get(k) != v for k, v in expected.items()):
            failures.append("固定题量/类型分母与已采纳上游不一致")
        if require_bindings:
            for key, value in self.bindings.items():
                if not isinstance(value, str) or len(value) != 64:
                    failures.append(f"数据绑定缺项：bindings.{key}")
        return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gates", type=Path)
    parser.add_argument("--require-bindings", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    gates = ProtocolGates.model_validate(read_json(args.gates.read_bytes()))
    incomplete = gates.readiness(require_bindings=args.require_bindings)
    result = {
        "status": "protocol_incomplete" if incomplete else "protocol_ready",
        "incomplete": incomplete,
        "formal_acceptance": False,
    }
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        if args.output.resolve() == args.gates.resolve():
            raise SystemExit("输出不得覆盖 gates 输入")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(body, encoding="utf-8")
    print(body, end="")
    return 2 if incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())

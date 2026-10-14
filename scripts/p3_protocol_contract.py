"""Task 0 策略完整性检查；草案可审阅，正式执行必须采纳且绑定实际产物。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Annotated, Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import Field, ValidationError, model_validator

from scripts.p3_gold_contract import CONTROL_TYPES, Digest, StrictModel, Text, read_json

PositiveInt = Annotated[int, Field(gt=0)]
NonnegativeInt = Annotated[int, Field(ge=0)]
ZeroInt = Annotated[int, Field(ge=0, le=0)]
Rate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
PositiveFloat = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class Adoption(StrictModel):
    d2_d3: Literal["pending", "adopted"]
    lexical_experiment_rules: Literal["pending", "adopted"]
    new_thresholds_and_policies: Literal["pending", "adopted"]
    record_sha256: Digest | None


class QueryTypes(StrictModel):
    structured: Literal[60]
    table_single_hop: Literal[50]
    narrative_single_hop: Literal[50]
    diagnostic: Literal[40]


class SplitQuota(StrictModel):
    train: PositiveInt
    dev: PositiveInt
    holdout: PositiveInt


class GoldRequirements(StrictModel):
    total: Literal[200]
    types: QueryTypes
    split_quota_target: SplitQuota
    holdout_doc_ratio_min: Annotated[float, Field(ge=0.2, le=1, allow_inf_nan=False)]

    @model_validator(mode="after")
    def quota_matches_total(self) -> GoldRequirements:
        if sum(self.split_quota_target.model_dump().values()) != self.total:
            raise ValueError("split 题量配额之和必须等于固定 200 条")
        return self


class RrfBudget(StrictModel):
    k: PositiveInt
    top: PositiveInt


class Budgets(StrictModel):
    narrative_lexical: PositiveInt
    table_lexical: PositiveInt
    narrative_vector: PositiveInt
    table_vector: PositiveInt
    rrf: RrfBudget
    rerank_top: PositiveInt
    deliver_top: PositiveInt
    effective_top_max: PositiveInt
    request_deadline_s_static_default: PositiveFloat

    @model_validator(mode="after")
    def ranking_limits_are_ordered(self) -> Budgets:
        if not self.deliver_top <= self.effective_top_max <= self.rerank_top <= self.rrf.top:
            raise ValueError("排名预算须满足 deliver <= effective <= rerank <= rrf")
        return self


class Ceiling(StrictModel):
    recall_min: Rate
    complete_min: Rate
    spaces: list[Literal["narrative", "table"]] = Field(min_length=2, max_length=2)
    denominator: Text

    @model_validator(mode="after")
    def both_spaces(self) -> Ceiling:
        if len(set(self.spaces)) != 2:
            raise ValueError("ceiling 须分别声明 narrative/table 两个空间")
        return self


class DevWinner(StrictModel):
    min_net_win_lexical: NonnegativeInt
    min_net_win_primary: NonnegativeInt
    final_complete_net_win_min: NonnegativeInt
    recall8_not_worse: Literal[True]
    slice_complete_net_drop_max: NonnegativeInt
    p95_ratio_max: PositiveFloat
    performance_rounds: Literal[3]
    degraded_ratio_max: Rate
    failed_max: ZeroInt
    hydrate_severe_errors: ZeroInt


class MultiHopGates(StrictModel):
    recall_at_10_gain_pp_min: PositiveFloat
    hops_max: PositiveInt
    termination_rate: Annotated[float, Field(ge=1, le=1, allow_inf_nan=False)]
    budget_overshoot: ZeroInt


class Acceptance(StrictModel):
    structured_routing_min: Rate
    llm_off_invariant: Literal[True]
    numeric_structured_violation: ZeroInt
    numeric_carrier_invariant: Annotated[float, Field(ge=1, le=1, allow_inf_nan=False)]
    single_hop_recall_at_10_min: Rate
    single_hop_mrr_at_10_min: Rate
    table_recall_at_5_min: Rate
    slice_recall_at_10_min: Rate
    scope_contamination: ZeroInt
    severe_source_numeric_errors: ZeroInt
    embedding_model_mismatch: Literal["explicit_failure"]
    multi_hop_if_implemented: MultiHopGates
    p2_binding: Literal["formal_closed_snapshot"]
    p2_v5_archive_commit: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    p2_v5_manifest_sha256: Digest


class HoldoutGates(StrictModel):
    binary_int_gate: Literal["ceil"]
    judge_unrounded_decimal: Literal[True]
    report_decimals: NonnegativeInt
    ci_by_family_bootstrap: Literal[True]
    paired_no_regression_applies_if: Literal["bm25_promoted_on_dev"]
    primary_complete_net_min: NonnegativeInt
    final_complete_net_min: NonnegativeInt
    final_recall_not_worse: Literal[True]
    lexical_complete_net_min: NonnegativeInt
    slice_complete_net_drop_max: NonnegativeInt
    baseline_acceptance_requires_absolute_gates: Literal[True]


class ParameterGrid(StrictModel):
    k1: list[PositiveFloat] = Field(min_length=1)
    b: list[Rate] = Field(min_length=1)


class TrainGrid(StrictModel):
    narrative: ParameterGrid
    table: ParameterGrid


class Bm25(StrictModel):
    representation: Literal["stored_fts"]
    stats_reference: Literal["train_dev_only"]
    inductive: Literal[True]
    oov_df: ZeroInt
    train_grid: TrainGrid


class Consumption(StrictModel):
    metadata_preflight: Literal["not_consumed"]
    preparation: Literal["isolated_logged_no_candidate_execution"]
    first_candidate_access: Literal["persist_irreversible_event_before_read"]
    gold_access: Literal["isolated_scoring_after_candidate_outputs_sealed"]
    on_failure: Literal["remains_consumed"]
    separate_logs: list[Literal["preparatory_download_annotation", "formal_candidate"]] = Field(
        min_length=2, max_length=2
    )

    @model_validator(mode="after")
    def independent_logs(self) -> Consumption:
        if len(set(self.separate_logs)) != 2:
            raise ValueError("准备日志与正式候选消费日志须分别登记")
        return self


class SliceDefinition(StrictModel):
    name: Text
    market: Text
    source_language: Text


class ControlCounts(StrictModel):
    train: PositiveInt
    dev: PositiveInt
    holdout: PositiveInt


class Coverage(StrictModel):
    min_per_required_type_and_slice: PositiveInt
    holdout_min_formula: Text
    required_slice_definitions: list[SliceDefinition] = Field(min_length=1)
    registered_split_type_slice_matrix_sha256: Digest | None
    negative_control_categories: list[Text] = Field(min_length=7, max_length=7)
    negative_control_min_count_per_category: ControlCounts
    negative_control_sha256: Digest | None

    @model_validator(mode="after")
    def all_control_types(self) -> Coverage:
        if set(self.negative_control_categories) != set(CONTROL_TYPES):
            raise ValueError("须登记七类独立负例控制，不得遗漏或重复")
        return self


class Denominators(StrictModel):
    recall: Text
    complete: Text
    routing: Text
    failures: Literal["keep_original_denominator_score_zero"]
    valid_no_evidence: Text
    registered_query_ids_sha256: Digest | None


class Relevance(StrictModel):
    all_required_groups: NonnegativeInt
    some_required_groups: NonnegativeInt
    none: ZeroInt


class NdcgContract(StrictModel):
    version: Text
    relevance: Relevance
    gain: Text
    discount: Text
    k: PositiveInt
    dedup: Text
    ideal: Text
    zero_idcg: Text
    freeze_with: Text


class Metrics(StrictModel):
    mrr: Text
    composite: Text
    evaluator_version_sha256: Digest | None
    ndcg_relevance_gain_ideal_dedup_contract: NdcgContract


class LoadProfile(StrictModel):
    concurrency: PositiveInt
    formal_requests_per_round_min: PositiveInt
    formal_query_population: Text
    warmup_requests: NonnegativeInt
    round_order_seed: NonnegativeInt
    cache: Text
    timer: Text
    timeouts: Text


class RoundUp(StrictModel):
    lexical: PositiveInt
    whole_retrieval: PositiveInt


class BudgetSelection(StrictModel):
    source: Text
    round_aggregation: Text
    multiplier: PositiveFloat
    round_up_ms: RoundUp
    corpus_size_limit: Text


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
    load_profile: LoadProfile
    p95_algorithm: Literal["nearest_rank_ceil_0.95n"]
    effective_config_sha256: Digest | None
    include_failed_timeout_degraded: Literal[True]
    fault_injection: Literal["separate_frozen_suite_no_posthoc_exemptions"]
    budget_selection: BudgetSelection
    pilot_measurement_sha256: Digest | None


class SmallGroupPolicy(StrictModel):
    min_for_ci: PositiveInt
    min_for_strong_generalization_claim: PositiveInt
    under_min_for_ci: Text
    below_ten: Text


class Statistics(StrictModel):
    group_unit: Literal["document_query_family_connected_component"]
    ci_level: float = Field(ge=0.95, le=0.95)
    resampling_method: Literal["paired_cluster_percentile_bootstrap"]
    resamples: int = Field(ge=1000)
    seed: int = Field(ge=0)
    binary_test: Literal["exact_mcnemar"]
    dependent_queries: Literal["mcnemar_descriptive_only_group_ci_required"]
    small_group_policy: SmallGroupPolicy


class OptimizationTarget(StrictModel):
    maximize: Text
    subject_to_train_fpr_max: Rate


class LabelCounts(StrictModel):
    positive: PositiveInt
    negative: PositiveInt


class CalibrationCounts(StrictModel):
    train: LabelCounts
    dev: LabelCounts


class CalibrationThresholds(StrictModel):
    false_positive_rate_max: Rate
    true_positive_rate_min: Rate
    failed_or_unlabeled_keep_denominator: Literal[True]


class Calibration(StrictModel):
    paths: list[Literal["rerank", "rrf", "lexical", "vector"]] = Field(min_length=4, max_length=4)
    fit_split: Literal["train"]
    validate_split: Literal["dev"]
    fit_method: Literal["per_path_empirical_threshold_grid"]
    sufficiency_label_contract: Text
    optimization_target: OptimizationTarget
    threshold_selection_and_ties: Text
    min_positive_negative_per_path: CalibrationCounts
    dev_pass_thresholds: CalibrationThresholds
    data_and_artifact_sha256: Digest | None
    no_valid_calibration: Literal["insufficient_score_uncalibrated"]

    @model_validator(mode="after")
    def all_runtime_paths(self) -> Calibration:
        if len(set(self.paths)) != 4:
            raise ValueError("四条评分路径须逐一注册，不得重复或使用别名")
        return self


class AllowedDifferences(StrictModel):
    unreviewed_differences_max: ZeroInt
    unscored_max: ZeroInt
    allowed: Text
    inventory_changes: Text


class ProducerCompatibility(StrictModel):
    p2_reference_and_p3_candidate_separate: Literal[True]
    source_identity_value_anchor_contract: Text
    allowed_nonsevere_difference_policy: AllowedDifferences
    severe_errors: ZeroInt


class DataBindings(StrictModel):
    """八个键始终必填；草案可声明 null，正式预检逐一要求摘要。"""

    source_roster_sha256: Digest | None
    split_sha256: Digest | None
    train_dev_corpus_sha256: Digest | None
    sealed_input_manifest_sha256: Digest | None
    candidate_matrix_sha256: Digest | None
    producer_model_config_sha256: Digest | None
    p2_approval_integrity_consumption_sha256: Digest | None
    isolation_roles_logs_and_consumption_entry_sha256: Digest | None


class Invalidation(StrictModel):
    guard_drift: Literal["evaluation_invalid"]
    holdout_mislabel_after_unseal: Literal["evaluation_invalid_keep_consumption"]


class ProtocolGates(StrictModel):
    protocol: Literal["lexical-ab-gates-v1"]
    status: Literal["draft-pending-adoption", "adopted-frozen"]
    draft_version: Text
    date: Text
    adoption: Adoption
    gold: GoldRequirements
    budgets: Budgets
    ceiling: Ceiling
    dev_winner: DevWinner
    acceptance: Acceptance
    holdout_independent: HoldoutGates
    bm25: Bm25
    consumption: Consumption
    coverage: Coverage
    denominators: Denominators
    metrics: Metrics
    performance: Performance
    statistics: Statistics
    calibration: Calibration
    producer_compatibility: ProducerCompatibility
    bindings: DataBindings
    invalidation: Invalidation

    def readiness(self, *, require_bindings: bool = False) -> list[str]:
        payload = self.model_dump(mode="json")
        failures = []
        if self.status != "adopted-frozen":
            failures.append("策略尚未采纳/冻结")
        if self.adoption.d2_d3 != "adopted":
            failures.append("adoption.d2_d3 未采纳")
        for key in ("lexical_experiment_rules", "new_thresholds_and_policies"):
            if getattr(self.adoption, key) != "adopted":
                failures.append(f"adoption.{key} 未采纳")
        if self.adoption.record_sha256 is None:
            failures.append("采纳记录 hash 未绑定")
        for path in POLICY_PATHS:
            current: object = payload
            for key in path.split("."):
                current = current.get(key) if isinstance(current, dict) else None
            if current is None or current == {} or current == [] or current == "":
                failures.append(f"策略缺项：{path}")
        if require_bindings:
            for key, value in self.bindings.model_dump().items():
                if value is None:
                    failures.append(f"数据绑定缺项：bindings.{key}")
        return failures


class AccuracyFirstPerformance(Performance):
    """只在新协议中声明报告目标；v1 不接受这个字段。"""

    whole_latency_policy: Literal["report_target"]


class AccuracyFirstGates(ProtocolGates):
    protocol: Literal["lexical-ab-gates-v2-accuracy-first"]  # type: ignore[assignment]
    performance: AccuracyFirstPerformance


def validate_gates(data: object) -> ProtocolGates | AccuracyFirstGates:
    if not isinstance(data, dict):
        raise ValueError("protocol_payload_requires_object")
    if data.get("protocol") == "lexical-ab-gates-v2-accuracy-first":
        return AccuracyFirstGates.model_validate(data)
    return ProtocolGates.model_validate(data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gates", type=Path)
    parser.add_argument("--require-bindings", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        gates = validate_gates(read_json(args.gates.read_bytes()))
        incomplete = gates.readiness(require_bindings=args.require_bindings)
        result = {
            "status": "protocol_incomplete" if incomplete else "protocol_ready",
            "incomplete": incomplete,
            "formal_acceptance": False,
        }
        exit_code = 2 if incomplete else 0
    except (OSError, ValueError, ValidationError) as exc:
        # 不转录 ValidationError 的输入片段，防止采纳/私有绑定内容进入日志。
        result = {
            "status": "invalid_input",
            "error_type": type(exc).__name__,
            "formal_acceptance": False,
        }
        exit_code = 1
    body = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        if args.output.resolve() == args.gates.resolve():
            raise SystemExit("输出不得覆盖 gates 输入")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(body, encoding="utf-8")
    print(body, end="")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

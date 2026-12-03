"""准备检查只回答有哪些输入/政策/真值，不输出财务判断。"""

from collections import defaultdict
from typing import Literal
from uuid import UUID

from app.diligence.contracts import (
    AnalysisPeriod,
    FactsSnapshot,
    FrozenContract,
    GapReason,
    Name,
    RuleDefinition,
    Sha256,
    SnapshotFact,
)
from app.diligence.datasets import LabelFeasibility
from app.rules.catalog import rule_catalog


class InputCoverage(FrozenContract):
    role: Name
    accepted_metric_codes: tuple[Name, ...]
    periods_required: int
    periods_found: int
    fact_ids: tuple[UUID, ...]
    ready: bool
    reason: GapReason | None


class RuleReadiness(FrozenContract):
    rule_code: Name
    definition_sha256: Sha256
    snapshot_sha256: Sha256
    inputs: tuple[InputCoverage, ...]
    evidence_gaps: tuple[Name, ...]
    policy_gaps: tuple[Name, ...]
    comparison_gaps: tuple[Name, ...]
    label_gaps: tuple[Name, ...]
    implementation: Literal["contract_only"] = "contract_only"
    input_ready: bool
    evaluation_ready: Literal[False] = False


def inspect_rule(
    snapshot: FactsSnapshot,
    definition: RuleDefinition,
    *,
    evidence: frozenset[str] = frozenset(),
    policies: frozenset[str] = frozenset(),
) -> RuleReadiness:
    coverage = []
    period_groups: dict[str, list[tuple[set[AnalysisPeriod], int]]] = defaultdict(list)
    for requirement in definition.inputs:
        groups: dict[AnalysisPeriod, list[SnapshotFact]] = defaultdict(list)
        for fact in snapshot.facts:
            if fact.metric_code not in requirement.metric_codes:
                continue
            for period in snapshot.analysis.periods:
                if period.kind == requirement.period_kind and fact.matches_period(period):
                    groups[period].append(fact)
        ambiguous = any(len(facts) != 1 for facts in groups.values())
        insufficient = len(groups) < requirement.periods_required
        # 同一角色的跨期单位/量级不一致不在盘点时自动归一化。
        incomparable = len({(f.unit, f.scale) for facts in groups.values() for f in facts}) > 1
        period_groups[requirement.period_kind.value].append(
            (set(groups), requirement.periods_required)
        )
        reason = (
            GapReason.AMBIGUOUS
            if ambiguous
            else GapReason.PERIOD_INCOMPARABLE
            if incomparable
            else GapReason.MISSING_INPUT
            if insufficient
            else None
        )
        coverage.append(
            InputCoverage(
                role=requirement.role,
                accepted_metric_codes=requirement.metric_codes,
                periods_required=requirement.periods_required,
                periods_found=len(groups),
                fact_ids=tuple(sorted((f.fact_id for fs in groups.values() for f in fs), key=str)),
                ready=reason is None,
                reason=reason,
            )
        )
    evidence_gaps = tuple(r for r in definition.evidence_requirements if r not in evidence)
    policy_gaps = tuple(r for r in definition.policies_required if r not in policies)
    comparison_gaps = tuple(
        f"{kind}: 共同期间不足，不能混用不同年末或期间"
        for kind, groups in period_groups.items()
        if len(set.intersection(*(periods for periods, _ in groups))) < max(n for _, n in groups)
    )
    return RuleReadiness(
        rule_code=definition.code,
        definition_sha256=definition.sha256,
        snapshot_sha256=snapshot.sha256,
        inputs=tuple(coverage),
        evidence_gaps=evidence_gaps,
        policy_gaps=policy_gaps,
        comparison_gaps=comparison_gaps,
        label_gaps=("真实正例 0/5", "真实负例 0/5", "尚无独立复核 gold"),
        input_ready=all(c.ready for c in coverage) and not evidence_gaps and not comparison_gaps,
    )


def inspect_snapshot(snapshot: FactsSnapshot) -> tuple[RuleReadiness, ...]:
    return tuple(inspect_rule(snapshot, rule) for rule in rule_catalog())


def initial_label_feasibility() -> tuple[LabelFeasibility, ...]:
    """未标注的真实文件不是正负 gold；公开来源只是待核验候选。"""
    return tuple(
        LabelFeasibility(
            rule_code=rule.code,
            split=split,
            positive_sources=(),
            negative_sources=(),
            positive_count=0,
            negative_count=0,
            annotation_owner=None,
            review_owner=None,
            license_basis="仅公开申报材料；实际标签逐来源核验许可后登记",
            blockers=(
                "尚未取得并独立复核每条规则的五正五负真实标签",
                "R01～R05 不得将改值、解析错误或口径混用充当真实财务异常"
                if rule.code <= "R05"
                else "阈值须在开发集冻结，留出不能参与调参",
            ),
        )
        for rule in rule_catalog()
        for split in ("dev", "holdout")
    )

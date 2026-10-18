"""R01～R03 的 P2 适配；算法、容差及 Decimal context 均有版本。"""

from __future__ import annotations

from decimal import Context, Decimal, localcontext
from typing import Literal
from uuid import UUID

from app.diligence.contracts import (
    AnalysisPeriod,
    DecimalPolicy,
    FactsSnapshot,
    FrozenContract,
    GapReason,
    Name,
    RuleEvaluation,
    RuleOutcome,
    Sha256,
    SnapshotFact,
)
from app.facts.calculations import check_equation
from app.facts.models import PeriodType
from app.facts.query import FactSource, FactView
from app.rules.catalog import rule_catalog

EQUATIONS = rule_catalog()[:3]


class EquationPolicy(FrozenContract):
    schema_version: Literal["p5-equation-policy-v1"] = "p5-equation-policy-v1"
    calculation_version: Literal["p2-check-equation-relative-1e-6-v1"] = (
        "p2-check-equation-relative-1e-6-v1"
    )
    decimal: DecimalPolicy
    monetary_units: tuple[Name, ...]
    basis: Name


class EquationResult(FrozenContract):
    period: AnalysisPeriod
    evaluation: RuleEvaluation
    input_roles: tuple[tuple[Name, UUID], ...]
    # 数字只存放在 NumericClaim；结果保留声明身份，避免出现无来源的副本。
    residual_claim_id: UUID | None
    tolerance_claim_id: UUID | None


class EquationComputation(FrozenContract):
    rule_code: Name
    snapshot_sha256: Sha256
    period: AnalysisPeriod
    input_roles: tuple[tuple[Name, UUID], ...]
    evaluation: RuleEvaluation
    # 这是计算中间值，不是可直接发布的报告。
    residual: Decimal | None
    tolerance: Decimal | None


def as_fact_view(fact: SnapshotFact) -> FactView:
    return FactView(
        fact_id=fact.fact_id,
        entity_id=fact.entity_id,
        metric_code=fact.metric_code,
        scope=fact.scope.value,
        period_type=fact.period.kind.value,
        period_start=fact.period.start,
        period_end=fact.period.end,
        unit=fact.unit,
        scale=fact.scale,
        currency=fact.currency,
        value=fact.value,
        label=fact.label,
        extractor=fact.extractor,
        confidence=fact.confidence,
        unit_source=fact.unit_source,
        period_precision=fact.period_precision,
        xbrl_agreement=fact.xbrl_agreement.value,
        chosen_reason=None,
        source_authority=fact.source_authority,
        source_format=fact.source_format,
        source=FactSource(
            table_ordinal=fact.source.table_ordinal,
            row=fact.source.row,
            col=fact.source.col,
            cell_id=fact.source.cell_id,
            chunk_id=fact.source.chunk_id,
        ),
    )


def decimal_context(policy: DecimalPolicy) -> Context:
    return Context(prec=policy.precision, rounding=policy.rounding)


def compute_equation(
    snapshot: FactsSnapshot,
    policy: EquationPolicy,
    *,
    rule_code: str,
    period: AnalysisPeriod,
) -> EquationComputation:
    """按显式期间选全部必需角色；不从旧期回填，也不将缺项补零。"""
    definition = next((r for r in EQUATIONS if r.code == rule_code), None)
    if definition is None:
        raise ValueError("首链仅注册 R01～R03")
    if snapshot.decimal_policy != policy.decimal:
        raise ValueError("计算政策与冻结快照的 Decimal context 不一致")
    if period not in snapshot.analysis.periods or period.kind != PeriodType.POINT_IN_TIME:
        raise ValueError("勾稽期间不在冻结的时点范围内")
    selected: list[SnapshotFact] = []
    roles: list[tuple[str, UUID]] = []
    reason = None
    for requirement in definition.inputs:
        matches = [
            f
            for f in snapshot.facts
            if f.period == period and f.metric_code in requirement.metric_codes
        ]
        if len(matches) != 1:
            reason = GapReason.AMBIGUOUS if matches else GapReason.MISSING_INPUT
            break
        selected.append(matches[0])
        roles.append((requirement.role, matches[0].fact_id))
    if not reason and any(f.unit not in policy.monetary_units for f in selected):
        reason = GapReason.SCOPE_MISMATCH
    residual = tolerance = None
    outcome = RuleOutcome.UNASSESSED
    explanation = "必需输入缺失、歧义或单位不可比较；未用其他期间填补"
    if not reason:
        with localcontext(decimal_context(policy.decimal)):
            result = check_equation(
                definition.code,
                as_fact_view(selected[0]),
                [as_fact_view(f) for f in selected[1:]],
                expected_parts=2,
            )
        if result.status == "no_data":
            reason = GapReason.PERIOD_INCOMPARABLE
            explanation = result.reason or "P2 计算拒绝输入"
        else:
            residual, tolerance = result.residual, result.tolerance
            outcome = RuleOutcome.CLEAR if result.status == "pass" else RuleOutcome.TRIGGERED
            explanation = (
                "同口径勾稽在冻结的 P2 容差内"
                if outcome == RuleOutcome.CLEAR
                else "同口径勾稽超出容差；仅异常观察，尚未证明原因或舞弊"
            )
    evaluation = RuleEvaluation(
        rule_code=definition.code,
        rule_version=definition.version,
        snapshot_sha256=snapshot.sha256,
        outcome=outcome,
        input_fact_ids=tuple(f.fact_id for f in selected),
        reason=reason,
        explanation=explanation,
        policy_sha256=policy.sha256,
    )
    return EquationComputation(
        rule_code=rule_code,
        snapshot_sha256=snapshot.sha256,
        period=period,
        input_roles=tuple(roles),
        evaluation=evaluation,
        residual=residual,
        tolerance=tolerance,
    )

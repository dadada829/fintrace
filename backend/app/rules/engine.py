"""十二规则确定性核心。只有已定义的数据缺口会降级，代码/算术异常向外传播。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Literal, Self

from pydantic import model_validator

from app.diligence.contracts import (
    AnalysisPeriod,
    FinancialDecimal,
    FormulaInput,
    FrozenContract,
    Name,
    RuleOutcome,
    Sha256,
    SnapshotFact,
)
from app.diligence.inputs import DiligenceInputs
from app.diligence.peers import PeerComparison, compare_peers
from app.diligence.protocol import ComputationGuard
from app.facts.calculations import check_equation
from app.facts.metric_dict import ANNUAL_COMPARISON_CODES
from app.facts.models import Scope
from app.grounding.text import verify_text_numbers
from app.rules.catalog import rule_catalog
from app.rules.equations import as_fact_view, compute_equation, decimal_context


class InputUnavailableError(ValueError):
    def __init__(self, reason: str, detail: str, peers: PeerComparison | None = None) -> None:
        self.reason, self.detail = reason, detail
        self.peers = peers
        super().__init__(detail)


class Measure(FrozenContract):
    name: Name
    value: FinancialDecimal
    unit: Literal["currency", "ratio", "days"]
    inputs: tuple[FormulaInput, ...]


class RuleResult(FrozenContract):
    code: Name
    version: Literal["2", "3", "4"] = "2"
    period: AnalysisPeriod
    input_sha256: Sha256
    policy_sha256: Sha256
    outcome: RuleOutcome
    reason: Name | None
    explanation: Name
    inputs: tuple[FormulaInput, ...]
    measures: tuple[Measure, ...]
    qualification_hashes: tuple[Sha256, ...] = ()
    peer_comparison: PeerComparison | None = None

    @model_validator(mode="after")
    def supported_version(self) -> Self:
        if self.version == "3" and self.code != "R07":
            raise ValueError("规则版本3仅用于客户应收专项")
        if self.version == "4" and self.code != "R04":
            raise ValueError("规则版本4仅用于已核验负展示成本")
        return self


@dataclass
class Selection:
    bundle: DiligenceInputs
    period: AnalysisPeriod
    selected: list[FormulaInput]

    def fact(self, role: str, code: str, period: AnalysisPeriod | None = None) -> SnapshotFact:
        period = period or self.period
        matches = [
            f
            for f in self.bundle.target.snapshot.facts
            if f.metric_code == code and f.matches_period(period)
        ]
        if len(matches) != 1:
            raise InputUnavailableError(
                "ambiguous" if matches else "missing_input", f"{role} 缺失或有多个口径"
            )
        fact = matches[0]
        if fact.unit not in self.bundle.policy.equations.monetary_units:
            raise InputUnavailableError("unit_mismatch", f"{role} 不属于冻结货币单位")
        self.selected.append(FormulaInput(role=role, fact_id=fact.fact_id))
        return fact

    def value(self, role: str, code: str, period: AnalysisPeriod | None = None) -> Decimal:
        fact = self.fact(role, code, period)
        return fact.value * fact.scale

    def revenue(self, role: str, period: AnalysisPeriod | None = None) -> Decimal:
        code = self.bundle.policy.revenue_metric
        if code is None:
            raise InputUnavailableError("policy_unconfigured", "未冻结唯一收入口径")
        return self.value(role, code, period)

    def previous(self) -> AnalysisPeriod:
        maximum = self.bundle.policy.max_period_day_difference
        if maximum is None:
            raise InputUnavailableError("policy_unconfigured", "未冻结跨期天数比较政策")
        previous = [
            p
            for p in self.bundle.target.snapshot.analysis.periods
            if p.kind == "duration" and p.end < self.period.end
        ]
        if not previous or self.period.start is None:
            raise InputUnavailableError("missing_input", "缺少上一完整可比期间")
        prior = max(previous, key=lambda p: p.end)
        require_adjacent_periods(self.period, prior, maximum)
        return prior

    def measure(self, name: str, value: Decimal, unit: str) -> Measure:
        return Measure.model_validate(
            {"name": name, "value": value, "unit": unit, "inputs": tuple(self.selected)}
        )


def _threshold(value: Decimal | None) -> Decimal:
    if value is None:
        raise InputUnavailableError("policy_unconfigured", "未冻结此规则阈值")
    return value


def _positive(value: Decimal) -> Decimal:
    if value <= 0:
        raise InputUnavailableError(
            "nonpositive_denominator", "分母必须为正，未以零或负分母生成比率"
        )
    return value


def require_adjacent_periods(current: AnalysisPeriod, prior: AnalysisPeriod, maximum: int) -> None:
    if (
        current.start is None
        or prior.start is None
        or prior.end != current.start - timedelta(days=1)
    ):
        raise InputUnavailableError("period_incomparable", "比较期间不连续")
    if abs((current.end - current.start).days - (prior.end - prior.start).days) > maximum:
        raise InputUnavailableError("period_incomparable", "比较期间天数差超过冻结政策")


def r06_growth(
    current_revenue: Decimal,
    prior_revenue: Decimal,
    current_cfo: Decimal,
    prior_cfo: Decimal,
    threshold: Decimal,
) -> tuple[bool, tuple[tuple[str, Decimal], ...]]:
    revenue_growth = (current_revenue - prior_revenue) / _positive(prior_revenue)
    cash_growth = (current_cfo - prior_cfo) / _positive(prior_cfo)
    gap = revenue_growth - cash_growth
    # Both growth rates subtract one, so those terms cancel in the comparison.
    exact_gap = Fraction(current_revenue) / Fraction(prior_revenue) - Fraction(
        current_cfo
    ) / Fraction(prior_cfo)
    return exact_gap > Fraction(threshold), (
        ("revenue_growth", revenue_growth),
        ("cfo_growth", cash_growth),
        ("growth_divergence", gap),
    )


def _same_report_r06_inputs(
    select: Selection, prior: AnalysisPeriod
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    policy = select.bundle.policy
    revenue = ANNUAL_COMPARISON_CODES.get(policy.revenue_metric or "")
    if revenue is None:
        raise InputUnavailableError("policy_unconfigured", "同报告同比缺少已登记的收入列口径")

    scope = select.bundle.target.snapshot.analysis
    if len(scope.documents) != 1 or scope.scope != Scope.CONSOLIDATED or scope.currency != "CNY":
        raise InputUnavailableError(
            "source_identity_unavailable", "同报告同比须绑定一份年报及其人民币合并口径"
        )
    if any(
        period.start != date(period.end.year, 1, 1) or period.end != date(period.end.year, 12, 31)
        for period in (select.period, prior)
    ):
        raise InputUnavailableError("period_incomparable", "所选期间不属于连续自然财年")

    cash = ANNUAL_COMPARISON_CODES["cfo_operating"]
    current_revenue = select.fact("current_revenue", revenue[0])
    prior_revenue = select.fact("prior_revenue", revenue[1], prior)
    current_cash = select.fact("current_cfo", cash[0])
    prior_cash = select.fact("prior_cfo", cash[1], prior)
    for current, comparative in ((current_revenue, prior_revenue), (current_cash, prior_cash)):
        first, second = current.source, comparative.source
        if (
            first.kind != "table_cell"
            or second.kind != "table_cell"
            or (first.table_id, first.table_ordinal, first.row)
            != (second.table_id, second.table_ordinal, second.row)
            or first.col == second.col
            or first.cell_id == second.cell_id
            or (current.unit, current.scale) != (comparative.unit, comparative.scale)
        ):
            raise InputUnavailableError(
                "source_identity_unavailable", "年度本期和比较期须来自同一报表行的两列原格"
            )
    return (
        current_revenue.value * current_revenue.scale,
        prior_revenue.value * prior_revenue.scale,
        current_cash.value * current_cash.scale,
        prior_cash.value * prior_cash.scale,
    )


def _turnover(
    select: Selection, period: AnalysisPeriod, *, balance: str, denominator: str, prefix: str
) -> Decimal:
    if period.start is None:
        raise InputUnavailableError("period_incomparable", "周转计算缺实际期间起点")
    opening_period = AnalysisPeriod(
        kind="point_in_time", start=None, end=period.start - timedelta(days=1)
    )
    ending_period = AnalysisPeriod(kind="point_in_time", start=None, end=period.end)
    opening = select.value(f"{prefix}_opening", balance, opening_period)
    closing = select.value(f"{prefix}_closing", balance, ending_period)
    amount = (
        select.revenue(f"{prefix}_revenue", period)
        if denominator == "revenue"
        else select.value(f"{prefix}_cost", denominator, period)
    )
    if opening < 0 or closing < 0:
        raise InputUnavailableError("negative_balance", "周转余额为负，未按普通周转政策处理")
    return (
        ((opening + closing) / 2)
        / _positive(amount)
        * Decimal((period.end - period.start).days + 1)
    )


def _numeric(
    select: Selection, code: str, peer_cache: dict[str, PeerComparison] | None = None
) -> tuple[bool, tuple[Measure, ...], tuple[str, ...], PeerComparison | None]:
    policy, period = select.bundle.policy, select.period
    qualifications: tuple[str, ...] = ()
    peers = None
    if code == "R13":
        review = select.bundle.interest_expense_review
        if review is None or period not in review.annual_periods:
            raise InputUnavailableError("missing_annual_evidence", "未登记该期间的完整年度证据")
        current = select.value("current_interest_expense", "interest_expense")
        previous = [p for p in review.annual_periods if p.end < period.end]
        if not previous:
            raise InputUnavailableError("missing_input", "缺少上一完整年度利息费用")
        prior = max(previous, key=lambda p: p.end)
        if (
            period.start is None
            or prior.start is None
            or prior.end != period.start - timedelta(days=1)
        ):
            raise InputUnavailableError("period_incomparable", "年度比较期间不连续")
        if (
            abs((period.end - period.start).days - (prior.end - prior.start).days)
            > review.max_period_day_difference
        ):
            raise InputUnavailableError("period_incomparable", "年度天数差超过费用比较政策")
        previous_value = select.value("prior_interest_expense", "interest_expense", prior)
        if current < 0 or previous_value < 0:
            raise InputUnavailableError("negative_expense", "费用为负，未按普通费用变化处理")
        measures = (select.measure("change_amount", current - previous_value, "currency"),)
        if previous_value > 0:
            measures += (
                select.measure("change_rate", (current - previous_value) / previous_value, "ratio"),
            )
        return False, measures, (), None
    if code in ("R01", "R02", "R03"):
        equation = compute_equation(
            select.bundle.target.snapshot, policy.equations, rule_code=code, period=period
        )
        select.selected.extend(FormulaInput(role=r, fact_id=i) for r, i in equation.input_roles)
        if equation.residual is None or equation.tolerance is None:
            raise InputUnavailableError(
                equation.evaluation.reason.value if equation.evaluation.reason else "missing_input",
                equation.evaluation.explanation,
            )
        return (
            equation.evaluation.outcome == RuleOutcome.TRIGGERED,
            (
                select.measure("residual", equation.residual, "currency"),
                select.measure("tolerance", equation.tolerance, "currency"),
            ),
            (),
            None,
        )
    if code in ("R04", "R05"):
        if code == "R04":
            if policy.r04_cost_basis is not None:
                revenue = select.revenue("revenue")
                cost = select.fact("cost", "cost_of_revenue")
                gross = select.value("gross_profit", "gross_profit")
                presentations = [
                    p
                    for p in select.bundle.r04_cost_presentations
                    if p.cost_fact_id == cost.fact_id and select.bundle.admits(p.receipt)
                ]
                if len(presentations) != 1:
                    raise InputUnavailableError(
                        "unqualified_evidence", "成本负展示缺少唯一合格核验记录"
                    )
                presentation = presentations[0]
                presentation.validate_fact(cost, policy.equations.monetary_units)
                normalized = -(cost.value * cost.scale)
                rhs = normalized + gross
                residual = revenue - rhs
                tolerance = Decimal("0.000001") * max(abs(revenue), abs(rhs))
                return (
                    abs(residual) > tolerance,
                    (
                        Measure(
                            name="normalized_cost",
                            value=normalized,
                            unit="currency",
                            inputs=(FormulaInput(role="cost", fact_id=cost.fact_id),),
                        ),
                        select.measure("residual", residual, "currency"),
                        select.measure("tolerance", tolerance, "currency"),
                    ),
                    (presentation.receipt.sha256,),
                    None,
                )
            select.revenue("revenue")
            select.fact("cost", "cost_of_revenue")
            select.fact("gross_profit", "gross_profit")
            ids = {f.fact_id: f for f in select.bundle.target.snapshot.facts}
            revenue_view, cost_view, gross_view = [
                as_fact_view(ids[i.fact_id]) for i in select.selected
            ]
            result = check_equation(code, revenue_view, [cost_view, gross_view], expected_parts=2)
        else:
            compositions = [
                c
                for c in select.bundle.cash_compositions
                if c.period == period and select.bundle.admits(c.receipt)
            ]
            if len(compositions) != 1:
                raise InputUnavailableError(
                    "unqualified_evidence", "现金完整组成项尚无唯一合格核验记录"
                )
            composition = compositions[0]
            try:
                verify_text_numbers(composition.source, select.bundle)
            except ValueError as exc:
                raise InputUnavailableError("unclassified_quote_number", str(exc)) from exc
            close = select.fact("closing", "cash_at_end_of_period")
            parts = [
                select.fact(f"component_{metric}", metric)
                for metric in composition.component_metrics
            ]
            result = check_equation(
                code,
                as_fact_view(close),
                [as_fact_view(f) for f in parts],
                expected_parts=len(parts),
            )
            qualifications = (composition.receipt.sha256,)
        if result.residual is None or result.tolerance is None:
            raise InputUnavailableError("period_incomparable", result.reason or "P2 拒绝勾稽")
        return (
            result.status == "mismatch",
            (
                select.measure("residual", result.residual, "currency"),
                select.measure("tolerance", result.tolerance, "currency"),
            ),
            qualifications,
            None,
        )
    if code == "R06":
        threshold = _threshold(policy.divergence_threshold)
        previous_period = select.previous()
        if policy.r06_input_basis == "same_report_annual_statement_columns":
            values = _same_report_r06_inputs(select, previous_period)
        else:
            values = (
                select.revenue("current_revenue"),
                select.revenue("prior_revenue", previous_period),
                select.value("current_cfo", "cfo_operating"),
                select.value("prior_cfo", "cfo_operating", previous_period),
            )
        triggered, measures = r06_growth(*values, threshold)
        return (
            triggered,
            tuple(select.measure(name, value, "ratio") for name, value in measures),
            (),
            None,
        )
    if code in ("R07", "R08"):
        threshold = _threshold(
            policy.receivable_days_increase if code == "R07" else policy.inventory_days_increase
        )
        prior = select.previous()
        balance, denominator = (
            ("accounts_receivable_net", "revenue")
            if code == "R07"
            else ("inventories", "cost_of_revenue")
        )
        current = _turnover(
            select, period, balance=balance, denominator=denominator, prefix="current"
        )
        previous = _turnover(
            select, prior, balance=balance, denominator=denominator, prefix="prior"
        )
        difference = current - previous
        return (
            difference > threshold,
            (
                select.measure("current_days", current, "days"),
                select.measure("prior_days", previous, "days"),
                select.measure("days_increase", difference, "days"),
            ),
            (),
            None,
        )
    if code == "R09":
        threshold = _threshold(policy.goodwill_equity_threshold)
        goodwill = select.value("goodwill", "goodwill")
        if goodwill < 0:
            raise InputUnavailableError("negative_balance", "商誉为负，须独立政策处理")
        equity = select.value("equity", "total_equity")
        ratio = goodwill / _positive(equity)
        return (
            ratio > threshold,
            (select.measure("goodwill_equity_ratio", ratio, "ratio"),),
            (),
            None,
        )
    if code == "R10":
        if policy.peer_minimum is None or policy.peer_iqr_multiplier is None:
            raise InputUnavailableError("policy_unconfigured", "同业样本量及离群政策尚未冻结")
        revenue = select.revenue("target_revenue")
        gross = select.value("target_gross_profit", "gross_profit")
        margin = gross / _positive(revenue)
        peers = (
            peer_cache[period.sha256]
            if peer_cache is not None
            else compare_peers(select.bundle, period)
        )
        if peers.reason or peers.q1 is None or peers.q3 is None:
            raise InputUnavailableError(
                peers.reason or "insufficient_peers", "没有足够可比独立同业", peers
            )
        for peer in peers.values:
            select.selected.extend(
                FormulaInput(role=f"peer_{peer.entity_id}_{i.role}", fact_id=i.fact_id)
                for i in peer.inputs
            )
        iqr = peers.q3 - peers.q1
        if iqr == 0:
            raise InputUnavailableError(
                "zero_peer_iqr", "同业四分位距为零，未添加任意 epsilon", peers
            )
        lower, upper = (
            peers.q1 - policy.peer_iqr_multiplier * iqr,
            peers.q3 + policy.peer_iqr_multiplier * iqr,
        )
        return (
            not lower <= margin <= upper,
            (
                select.measure("target_margin", margin, "ratio"),
                select.measure("peer_q1", peers.q1, "ratio"),
                select.measure("peer_q3", peers.q3, "ratio"),
                select.measure("lower_fence", lower, "ratio"),
                select.measure("upper_fence", upper, "ratio"),
            ),
            (),
            peers,
        )
    raise ValueError("未注册的数值规则")


def _customer_receivables(select: Selection, input_sha: str, policy_sha: str) -> RuleResult:
    """新政策将计算和阈值判定分开；每个 Measure 只声明自身依赖。"""
    bundle, period = select.bundle, select.period
    amounts = {a.fact_id: a for a in bundle.narrative_amounts}
    statements = {s.sha256: s for s in bundle.receivable_statements}
    qualifications: set[str] = set()
    measures: tuple[Measure, ...] = ()

    def balance(role: str, end: date) -> Decimal:
        point = next((s for s in bundle.customer_balances if s.period.end == end), None)
        if point is None:
            raise InputUnavailableError("missing_input", f"{role} 缺少合格客户分项余额")
        qualifications.add(point.sha256)
        qualifications.update(statements[h].receipt.sha256 for h in point.statement_hashes)
        if point.canonical_fact_id is None:
            comparable = all(
                statements[h].comparability == "verified" for h in point.statement_hashes
            )
            reason = "source_conflict" if comparable else "scope_mismatch"
            raise InputUnavailableError(reason, f"{role} 客户来源冲突或可比性未成立")
        amount = amounts[point.canonical_fact_id]
        value = amount.value * amount.scale
        if value < 0:
            raise InputUnavailableError("negative_balance", "客户应收净额为负，未作普通周转计算")
        select.selected.append(FormulaInput(role=role, fact_id=amount.fact_id))
        return value

    def turnover(target: AnalysisPeriod, prefix: str) -> tuple[Decimal, tuple[FormulaInput, ...]]:
        if (
            target.start is None
            or target.start != date(target.end.year, 1, 1)
            or target.end != date(target.end.year, 12, 31)
        ):
            raise InputUnavailableError("period_incomparable", "客户周转首版只接受明确完整日历年度")
        first = len(select.selected)
        opening = balance(f"{prefix}_opening", target.start - timedelta(days=1))
        closing = balance(f"{prefix}_closing", target.end)
        revenue = select.revenue(f"{prefix}_revenue", target)
        days = (
            ((opening + closing) / 2)
            / _positive(revenue)
            * Decimal((target.end - target.start).days + 1)
        )
        return days, tuple(select.selected[first:])

    reason = None
    try:
        prior = select.previous()
        current, current_inputs = turnover(period, "current")
        previous, prior_inputs = turnover(prior, "prior")
        difference = current - previous
        measures = (
            Measure(name="current_days", value=current, unit="days", inputs=current_inputs),
            Measure(name="prior_days", value=previous, unit="days", inputs=prior_inputs),
            Measure(
                name="days_increase", value=difference, unit="days", inputs=tuple(select.selected)
            ),
        )
        threshold = bundle.policy.receivable_days_increase
        if threshold is None:
            outcome, reason = RuleOutcome.UNASSESSED, "policy_unconfigured"
            explanation = "客户应收周转已计算；未冻结提醒阈值，未作触发判断"
        else:
            triggered = difference > threshold
            outcome = RuleOutcome.TRIGGERED if triggered else RuleOutcome.CLEAR
            explanation = (
                "客户应收周转天数增量超过冻结阈值"
                if triggered
                else "客户应收周转天数增量未超过冻结阈值"
            )
    except InputUnavailableError as exc:
        outcome, reason, explanation = RuleOutcome.UNASSESSED, exc.reason, exc.detail
    return RuleResult(
        code="R07",
        version="3",
        period=period,
        input_sha256=input_sha,
        policy_sha256=policy_sha,
        outcome=outcome,
        reason=reason,
        explanation=explanation,
        inputs=tuple(select.selected),
        measures=measures,
        qualification_hashes=tuple(sorted(qualifications)),
    )


def evaluate_rules(
    inputs: DiligenceInputs,
    *,
    cancelled: Callable[[], bool] = lambda: False,
    codes: tuple[str, ...] | None = None,
    peer_cache: dict[str, PeerComparison] | None = None,
) -> tuple[RuleResult, ...]:
    definitions = rule_catalog(include_interest_expense=inputs.interest_expense_review is not None)
    if codes is not None and (
        not codes
        or len(set(codes)) != len(codes)
        or not set(codes) <= {r.code for r in definitions}
    ):
        raise ValueError("规则选择为空、重复或未登记")
    guard = ComputationGuard(inputs.resources, cancelled)
    input_sha, policy_sha = inputs.sha256, inputs.policy.sha256
    results = []
    with localcontext(decimal_context(inputs.policy.equations.decimal)):
        for definition in definitions:
            if codes is not None and definition.code not in codes:
                continue
            kind = (
                "point_in_time" if definition.code in ("R01", "R02", "R03", "R09") else "duration"
            )
            periods = sorted(
                (p for p in inputs.target.snapshot.analysis.periods if p.kind == kind),
                key=lambda p: p.end,
            )
            customer_policy = (
                definition.code == "R07" and inputs.policy.receivable_basis is not None
            )
            version = (
                "3"
                if customer_policy
                else (
                    "4"
                    if definition.code == "R04" and inputs.policy.r04_cost_basis is not None
                    else "2"
                )
            )
            if not periods:
                period = inputs.target.snapshot.analysis.periods[0]
                results.append(
                    RuleResult(
                        code=definition.code,
                        version=version,
                        period=period,
                        input_sha256=input_sha,
                        policy_sha256=policy_sha,
                        outcome=RuleOutcome.UNASSESSED,
                        reason="missing_period",
                        explanation="目标范围不包含此规则所需期间类型",
                        inputs=(),
                        measures=(),
                    )
                )
                continue
            for period in periods:
                guard.checkpoint()
                select = Selection(inputs, period, [])
                if customer_policy:
                    results.append(_customer_receivables(select, input_sha, policy_sha))
                    continue
                reason = None
                measures: tuple[Measure, ...] = ()
                qualifications: tuple[str, ...] = ()
                peers = None
                try:
                    if definition.code in ("R11", "R12"):
                        if (
                            definition.code == "R12"
                            and inputs.schema_version == "p5-diligence-inputs-v3"
                            and inputs.report_available_on is None
                        ):
                            raise InputUnavailableError(
                                "missing_publication", "主财报公开日期未经核验"
                            )
                        disclosures = [
                            d
                            for d in inputs.disclosures
                            if d.rule_code == definition.code
                            and d.period == period
                            and inputs.admits(d.receipt)
                        ]
                        if not disclosures:
                            raise InputUnavailableError(
                                "unqualified_evidence", "没有针对该期间和命题的合格文本核验"
                            )
                        for disclosure in disclosures:
                            try:
                                verify_text_numbers(disclosure.source, inputs)
                            except ValueError as exc:
                                raise InputUnavailableError(
                                    "unclassified_quote_number", str(exc)
                                ) from exc
                        contextual = (
                            definition.code == "R12"
                            and inputs.policy.policy_change_scope == "current_and_announced_future"
                            and all(d.change_context is not None for d in disclosures)
                        )
                        if contextual:
                            by_event: dict[str, tuple[bool | None, AnalysisPeriod, str]] = {}
                            for d in disclosures:
                                context = d.change_context
                                if context is None:
                                    raise ValueError("变更事件缺少时点")
                                key = context.event_key
                                judgment = (d.material, context.effective_period, context.timing)
                                if key in by_event and by_event[key] != judgment:
                                    raise InputUnavailableError(
                                        "source_conflict", "同一变更事件有相互冲突的核验判断"
                                    )
                                by_event[key] = judgment
                            positives = [d for d in disclosures if d.material is True]
                            if positives:
                                disclosures = positives
                            elif any(d.material is None for d in disclosures):
                                raise InputUnavailableError(
                                    "policy_unconfigured", "变更事件尚无明确重大性核验"
                                )
                        elif len({(d.classification, d.material) for d in disclosures}) != 1:
                            raise InputUnavailableError(
                                "source_conflict", "同一披露有相互冲突的核验判断"
                            )
                        disclosure = disclosures[0]
                        if definition.code == "R12" and disclosure.material is None:
                            raise InputUnavailableError(
                                "policy_unconfigured", "政策变更尚无明确重大性核验"
                            )
                        triggered = (
                            disclosure.classification != "unmodified"
                            if definition.code == "R11"
                            else disclosure.classification == "policy_changed"
                            and disclosure.material is True
                        )
                        qualifications = tuple(sorted({d.receipt.sha256 for d in disclosures}))
                    else:
                        triggered, measures, qualifications, peers = _numeric(
                            select, definition.code, peer_cache
                        )
                    outcome = RuleOutcome.TRIGGERED if triggered else RuleOutcome.CLEAR
                    explanation = (
                        "确定性检查产生异常观察，成因需单独核验"
                        if triggered
                        else "在冻结政策和合格输入范围内未触发此规则"
                    )
                    if definition.code == "R13":
                        explanation = "利息费用年度变化仅描述已披露金额，不作风险或成因判断"
                        if not any(m.name == "change_rate" for m in measures):
                            outcome, reason = RuleOutcome.UNASSESSED, "nonpositive_denominator"
                            explanation += "；上期为零，保留变化金额，同比未评估"
                except InputUnavailableError as exc:
                    outcome, reason, explanation = RuleOutcome.UNASSESSED, exc.reason, exc.detail
                    peers = exc.peers
                results.append(
                    RuleResult(
                        code=definition.code,
                        version=version,
                        period=period,
                        input_sha256=input_sha,
                        policy_sha256=policy_sha,
                        outcome=outcome,
                        reason=reason,
                        explanation=explanation,
                        inputs=tuple(select.selected),
                        measures=measures,
                        qualification_hashes=qualifications,
                        peer_comparison=peers,
                    )
                )
    return tuple(results)

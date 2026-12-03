"""Decimal 计算与勾稽；派生结果携带输入事实，不能伪装成原文单格。"""

from __future__ import annotations

import ast
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from app.facts.metric_dict import OPENING_BALANCE_CODES, by_code
from app.facts.query import FactView


@dataclass(frozen=True)
class CalculationResult:
    metric_code: str
    value: Decimal | None
    formula: str
    input_fact_ids: tuple[uuid.UUID, ...]
    reason: str | None = None


@dataclass(frozen=True)
class ConsistencyFinding:
    rule: str
    status: str
    residual: Decimal | None
    tolerance: Decimal | None
    input_fact_ids: tuple[uuid.UUID, ...]
    reason: str | None = None


def _evaluate(node: ast.AST, values: dict[str, Decimal]) -> Decimal:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body, values)
    if isinstance(node, ast.Name):
        return values[node.id]
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return Decimal(node.value)
    if isinstance(node, ast.BinOp):
        left, right = _evaluate(node.left, values), _evaluate(node.right, values)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
    raise ValueError("公式只允许指标名、整数和加减乘除")


def evaluate_formula(formula: str, values: dict[str, Decimal]) -> Decimal:
    return _evaluate(ast.parse(formula, mode="eval"), values)


def _invalid_input(f: FactView) -> bool:
    return (
        f.scale <= 0
        or f.currency is None
        or f.period_precision != "exact"
        or f.source.cell_id is None
        or f.xbrl_agreement == "mismatch"
        or not f.value.is_finite()
        or (f.period_type == "point_in_time" and f.period_start is not None)
        or (f.period_start is not None and f.period_start > f.period_end)
    )


def _validate(facts: Sequence[FactView]) -> str | None:
    if not facts:
        return "缺少输入事实"
    if any(_invalid_input(f) for f in facts):
        return "输入缺少币种、精确期间或来源，不能计算"
    if len({(f.entity_id, f.scope, f.currency, f.period_end) for f in facts}) != 1:
        return "输入主体、口径、币种或期末不同"
    durations = [f for f in facts if f.period_type == "duration"]
    if durations and (
        any(f.period_start is None for f in durations)
        or len({f.period_start for f in durations}) != 1
    ):
        return "发生额期间起点缺失或不同"
    return None


def calculate_metric(
    code: str, facts: Sequence[FactView], *, formula_override: str | None = None
) -> CalculationResult:
    metric = by_code(code)
    if metric is None or not metric.is_computed or not metric.calc_formula:
        return CalculationResult(code, None, "", (), "指标不是可计算指标")
    formula = formula_override or metric.calc_formula
    names = {
        node.id for node in ast.walk(ast.parse(formula, mode="eval")) if isinstance(node, ast.Name)
    }
    average_codes = {"average_equity": "total_equity", "average_assets": "total_assets"}
    direct_names = names - average_codes.keys()
    target_end = max(
        (fact.period_end for fact in facts if fact.metric_code in direct_names), default=None
    )
    inputs: list[FactView] = []
    values: dict[str, Decimal] = {}
    # roe/roa 使用期初与期末平均余额，不能把期末余额冒充平均余额。
    for name in sorted(direct_names):
        selected = [
            fact for fact in facts if fact.metric_code == name and fact.period_end == target_end
        ]
        if len(selected) != 1:
            return CalculationResult(code, None, formula, (), f"输入 {name} 缺失或存在歧义")
        inputs.extend(selected)
    reason = _validate(inputs)
    if reason:
        return CalculationResult(code, None, formula, tuple(f.fact_id for f in inputs), reason)
    values.update({f.metric_code: f.scaled_value for f in inputs})
    for name in sorted(names & average_codes.keys()):
        duration = next((f for f in inputs if f.period_type == "duration"), None)
        if duration is None or duration.period_start is None:
            return CalculationResult(code, None, formula, (), "平均余额缺少发生额期间")
        ending = [
            f
            for f in facts
            if f.metric_code == average_codes[name] and f.period_end == duration.period_end
        ]
        opening_end = duration.period_start - timedelta(days=1)
        balance_code = average_codes[name]
        opening = [
            f
            for f in facts
            if f.metric_code == OPENING_BALANCE_CODES[balance_code] and f.period_end == opening_end
        ] or [f for f in facts if f.metric_code == balance_code and f.period_end == opening_end]
        if len(ending) != 1 or len(opening) != 1:
            return CalculationResult(code, None, formula, (), "平均余额缺少唯一的期初或期末事实")
        for balance in [*opening, *ending]:
            if (
                (balance.entity_id, balance.scope, balance.currency, balance.period_precision)
                != (
                    duration.entity_id,
                    duration.scope,
                    duration.currency,
                    "exact",
                )
                or _invalid_input(balance)
                or balance.period_type != "point_in_time"
            ):
                return CalculationResult(code, None, formula, (), "平均余额输入口径不一致或无来源")
        values[name] = (opening[0].scaled_value + ending[0].scaled_value) / 2
        inputs.extend([opening[0], ending[0]])
    try:
        value = evaluate_formula(formula, values)
    except (ArithmeticError, ValueError, KeyError) as exc:
        return CalculationResult(
            code, None, formula, tuple(f.fact_id for f in inputs), f"不可计算：{type(exc).__name__}"
        )
    return CalculationResult(code, value, formula, tuple(f.fact_id for f in inputs))


def check_equation(
    rule: str, total: FactView | None, parts: Sequence[FactView], *, expected_parts: int
) -> ConsistencyFinding:
    if total is None or len(parts) != expected_parts:
        return ConsistencyFinding(rule, "no_data", None, None, (), "缺少必需的总计或组成项")
    inputs = [total, *parts]
    reason = _validate(inputs)
    if reason:
        return ConsistencyFinding(rule, "no_data", None, None, (), reason)
    rhs = sum((fact.scaled_value for fact in parts), Decimal(0))
    residual = total.scaled_value - rhs
    tolerance = Decimal("0.000001") * max(abs(total.scaled_value), abs(rhs))
    return ConsistencyFinding(
        rule,
        "pass" if abs(residual) <= tolerance else "mismatch",
        residual,
        tolerance,
        tuple(f.fact_id for f in inputs),
    )


def check_balance_sheet(facts: Sequence[FactView]) -> ConsistencyFinding:
    def one(code: str) -> FactView | None:
        matches = [fact for fact in facts if fact.metric_code == code]
        return matches[0] if len(matches) == 1 else None

    total = one("total_assets")
    parts = [one("total_liabilities"), one("total_equity")]
    return check_equation(
        "资产=负债+权益", total, [part for part in parts if part is not None], expected_parts=2
    )

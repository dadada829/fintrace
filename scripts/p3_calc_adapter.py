"""仅从交付公式和完整真实输入建立 P3 Calc 载体；不读取题目或期望答案。"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.p3_gold_contract import AnswerSlot, Calculation, FactTruth

# 与冻结公式契约逐字一致。没有具名角色的 numerator/denominator 不能从
# input_fact_ids 的排列或答案值猜测；delta/rate 等旧混合公式同样拒绝。
FORMULAS = {
    "current - base": ("absolute-delta-v1", ("current", "base")),
    "current / base - 1": ("growth-rate-v1", ("current", "base")),
    "total_liabilities / total_assets": (
        "metric-debt_to_assets-v1",
        ("total_liabilities", "total_assets"),
    ),
    "gross_profit / total_revenue": ("metric-gross_margin-v1", ("gross_profit", "total_revenue")),
    "operating_income / total_revenue": (
        "metric-operating_margin-v1",
        ("operating_income", "total_revenue"),
    ),
    "net_income / total_revenue": ("metric-net_margin-v1", ("net_income", "total_revenue")),
    "net_income / ((opening_total_equity + ending_total_equity) / 2)": (
        "metric-roe-v1",
        ("net_income", "opening_total_equity", "ending_total_equity"),
    ),
    "net_income / ((opening_total_assets + ending_total_assets) / 2)": (
        "metric-roa-v1",
        ("net_income", "opening_total_assets", "ending_total_assets"),
    ),
    "total_current_assets / total_current_liabilities": (
        "metric-current_ratio-v1",
        ("total_current_assets", "total_current_liabilities"),
    ),
    "total_liabilities / total_equity": (
        "metric-debt_to_equity-v1",
        ("total_liabilities", "total_equity"),
    ),
}


def _ordered_inputs(roles: tuple[str, ...], inputs: list[FactTruth]) -> list[FactTruth]:
    if roles == ("current", "base"):
        return sorted(inputs, key=lambda f: f.identity.period_end, reverse=True)
    ordered = []
    for role in roles:
        code = role.removeprefix("opening_").removeprefix("ending_")
        matches = [f for f in inputs if f.identity.metric_code == code]
        if role.startswith(("opening_", "ending_")):
            matches = [f for f in matches if f.identity.period_type == "point_in_time"]
            if matches:
                choose = min if role.startswith("opening_") else max
                end = choose(f.identity.period_end for f in matches)
                matches = [f for f in matches if f.identity.period_end == end]
        if len(matches) != 1:
            raise ValueError("returned_calculation_input_role_ambiguous")
        ordered.append(matches[0])
    if len({id(f) for f in ordered}) != len(inputs):
        raise ValueError("returned_calculation_input_roles_incomplete")
    return ordered


def _periods_comparable(inputs: list[FactTruth], *, cross_period: bool) -> None:
    if len(inputs) == 3:
        return  # 发生额 + 真实期初/期末余额由 Calculation 的冻结契约校验。
    first, second = (f.identity for f in inputs)
    if first.period_type != second.period_type:
        raise ValueError("returned_calculation_period_type_incomparable")
    if first.period_type != "duration":
        return
    if first.period_start is None or second.period_start is None:
        raise ValueError("returned_calculation_duration_start_missing")
    if not cross_period:
        if first.period_start != second.period_start:
            raise ValueError("returned_calculation_duration_start_incomparable")
        return
    first_days = (
        date.fromisoformat(first.period_end) - date.fromisoformat(first.period_start)
    ).days
    second_days = (
        date.fromisoformat(second.period_end) - date.fromisoformat(second.period_start)
    ).days
    if abs(first_days - second_days) > 1 or first.period_start <= second.period_end:
        raise ValueError("returned_calculation_duration_incomparable")


def adapt_calculation(item: Mapping[str, Any], facts: Mapping[str, FactTruth]) -> AnswerSlot:
    """公式字面确定版本，真实身份确定角色，Decimal 重算核对交付值及口径。

    入参只有实际 Calc item 及其已核验输入事实；任何 Gold Case/expected value
    都不参与角色分配。input_fact_ids 是输入集合，不能当作具名角色顺序。
    """
    if item.get("source_type") != "calc" or item.get("value_source_tier") != "deterministic_calc":
        raise ValueError("returned_calculation_carrier_invalid")
    ids = item.get("input_fact_ids")
    if (
        not isinstance(ids, list)
        or not 2 <= len(ids) <= 3
        or any(not isinstance(k, str) for k in ids)
        or len(set(ids)) != len(ids)
        or set(ids) != set(facts)
    ):
        raise ValueError("returned_calculation_input_ids_incomplete_or_duplicated")
    formula = item.get("calc_formula")
    definition = FORMULAS.get(formula) if isinstance(formula, str) else None
    if definition is None:
        raise ValueError("returned_calculation_formula_not_unambiguously_versioned")
    version, roles = definition
    if len(roles) != len(ids):
        raise ValueError("returned_calculation_formula_input_count_mismatch")
    inputs = _ordered_inputs(roles, [facts[k] for k in ids])
    _periods_comparable(inputs, cross_period=roles == ("current", "base"))
    calc = Calculation.model_validate(
        {
            "formula_version": version,
            "formula": item["calc_formula"],
            "input_roles": list(roles),
            "inputs": inputs,
        }
    )
    return AnswerSlot(
        slot_id=item["evidence_id"],
        carrier="deterministic_calc",
        value=item["value"],
        unit=item["unit"],
        scale=item["scale"],
        currency=item["currency"],
        fact=None,
        calculation=calc,
        cell_source=None,
    )

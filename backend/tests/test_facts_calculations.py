"""计算用真实报表数值，补充负向口径和公式安全回归。"""

import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.facts.calculations import calculate_metric, check_balance_sheet, evaluate_formula
from app.facts.metric_dict import all_metrics, match_metric
from app.facts.query import FactSource, FactView


def fact(code, value, **overrides):
    base = FactView(
        uuid.uuid4(),
        uuid.UUID(int=1),
        code,
        "consolidated",
        "point_in_time",
        date(2024, 12, 31),
        None,
        "million",
        1_000_000,
        "CNY",
        Decimal(value),
        code,
        "rule",
        Decimal("0.9"),
        "table",
        "exact",
        "no_data",
        FactSource(5, 25, 2, uuid.uuid4(), uuid.uuid4()),
        None,
    )
    return replace(base, **overrides)


def test_real_pingan_bank_balance_equation_and_ratio():
    # 平安银行 2024 年合并资产负债表，单位百万元。
    facts = [
        fact("total_assets", "5769270"),
        fact("total_liabilities", "5274428"),
        fact("total_equity", "494842"),
    ]
    result = check_balance_sheet(facts)
    assert result.status == "pass" and result.residual == 0
    ratio = calculate_metric("debt_to_assets", facts)
    assert ratio.value == Decimal("5274428") / Decimal("5769270")
    assert len(ratio.input_fact_ids) == 2


def test_mismatch_and_scope_mixing_are_observable():
    facts = [
        fact("total_assets", "5769270"),
        fact("total_liabilities", "5274428"),
        fact("total_equity", "1"),
    ]
    assert check_balance_sheet(facts).status == "mismatch"
    facts[-1] = replace(facts[-1], scope="parent")
    assert check_balance_sheet(facts).status == "no_data"


def test_roe_requires_opening_balance_and_uses_average():
    income = fact("net_income", "44508", period_type="duration", period_start=date(2024, 1, 1))
    ending = fact("total_equity", "494842")
    assert calculate_metric("roe", [income, ending]).value is None
    opening = fact("total_equity", "472328", period_end=date(2023, 12, 31))
    result = calculate_metric("roe", [income, ending, opening])
    assert result.value == Decimal("44508") / ((Decimal("494842") + Decimal("472328")) / 2)
    assert len(result.input_fact_ids) == 3


@pytest.mark.parametrize("formula", ["__import__('os')", "x.__class__", "x ** 2", "x[0]"])
def test_formula_rejects_unlisted_syntax(formula):
    with pytest.raises(ValueError):
        evaluate_formula(formula, {"x": Decimal(1)})


def test_roe_prefers_reported_opening_balance_over_prior_closing_value():
    income = fact("net_income", "25", period_type="duration", period_start=date(2024, 1, 1))
    closing = fact("total_equity", "300")
    prior = fact("total_equity", "100", period_end=date(2023, 12, 31))
    restated = fact("opening_total_equity", "200", period_end=date(2023, 12, 31))

    result = calculate_metric("roe", [income, prior, restated, closing])

    assert result.value == Decimal("0.1")
    assert result.input_fact_ids == (income.fact_id, restated.fact_id, closing.fact_id)


def test_zero_denominator_and_missing_period_are_gaps():
    inputs = [
        fact("net_income", "10", period_type="duration", period_start=date(2024, 1, 1)),
        fact("total_revenue", "0", period_type="duration", period_start=date(2024, 1, 1)),
    ]
    assert calculate_metric("net_margin", inputs).value is None
    inputs[1] = replace(inputs[1], period_start=None)
    assert "期间" in calculate_metric("net_margin", inputs).reason


def test_metric_dictionary_coverage_and_distinct_chinese_revenue():
    assert len(all_metrics()) >= 80
    assert match_metric("营业总收入").code == "total_operating_revenue"
    assert match_metric("营业收入").code == "total_revenue"

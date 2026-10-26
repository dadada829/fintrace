"""真实源行重放及金额、年度和精度边界检查。"""
# ruff: noqa: S101

import copy
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagnose
from diagnose import BASE, ROOT, SOURCES, calculate, extract, load, sha


@pytest.mark.parametrize("ticker", SOURCES)
def test_actual_original_rows_and_snapshot_totals_replay(ticker):
    frozen = next(s for s in load(BASE / "source-cells.json") if s["ticker"] == ticker)
    assert extract(ticker) == frozen
    assert len(frozen["cells"]) == 7
    assert frozen["period"] == {"start": "2025-02-01", "end": "2026-01-31"}
    assert sha((ROOT / frozen["snapshot_path"]).read_bytes()) == frozen["snapshot_file_sha256"]
    result = next(r for r in load(BASE / "diagnostics.json") if r["ticker"] == ticker)
    assert calculate(frozen) == result
    assert result["diagnostic_only"]
    assert not any(
        result[k]
        for k in (
            "replacement_fact_created",
            "business_peer_admitted",
            "economic_group_verified",
            "new_human_approval",
        )
    )


@pytest.mark.parametrize("metric", ["subscription_revenue", "service_cost", "gross_profit"])
def test_changed_component_cannot_reconcile(metric):
    source = copy.deepcopy(load(BASE / "source-cells.json")[0])
    source["cells"][metric]["value"] = str(Decimal(source["cells"][metric]["value"]) + 1)
    with pytest.raises(ValueError, match="不守恒"):
        calculate(source)


@pytest.mark.parametrize("metric", ["total_revenue", "subscription_revenue", "service_revenue"])
def test_zero_denominator_is_not_replaced_with_zero_ratio(metric):
    source = copy.deepcopy(load(BASE / "source-cells.json")[0])
    source["cells"][metric]["value"] = "0"
    with pytest.raises(ValueError, match="非正"):
        calculate(source)


@pytest.mark.parametrize("ticker", SOURCES)
def test_global_low_decimal_precision_does_not_change_diagnostic(ticker):
    source = next(s for s in load(BASE / "source-cells.json") if s["ticker"] == ticker)
    expected = calculate(source)
    with localcontext() as context:
        context.prec = 2
        assert calculate(source) == expected


def test_service_loss_and_weighted_margin_identity_are_preserved():
    results = load(BASE / "diagnostics.json")
    assert results[0]["service_gross_profit_original_unit"] == "-19"
    assert Fraction(results[0]["ratios"]["service_margin"]["fraction"]) < 0
    assert Fraction(results[1]["ratios"]["service_margin"]["fraction"]) > 0
    for result in results:
        ratio = {k: Fraction(v["fraction"]) for k, v in result["ratios"].items()}
        assert ratio["consolidated_minus_subscription_margin"] == ratio["service_revenue_share"] * (
            ratio["service_margin"] - ratio["subscription_margin"]
        )


def test_other_page_cannot_replace_statement(monkeypatch):
    path, _, unit, scale = SOURCES["OKTA"]
    monkeypatch.setitem(diagnose.SOURCES, "OKTA", (path, 175, unit, scale))
    with pytest.raises(ValueError):
        extract("OKTA")

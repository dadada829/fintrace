"""真实源格上的周转公式一致性与源单位、期间、维度拒绝边界。"""

import copy
import json
from decimal import Decimal, localcontext
from types import SimpleNamespace

import pytest
from scripts import p5_prepare_turnover_review as review

from app.diligence.contracts import AnalysisPeriod
from app.rules.engine import _turnover
from app.rules.equations import decimal_context

CASES = json.loads((review.OUT / "cases.json").read_bytes())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["display_id"])
def test_real_turnover_calculation_matches_rule_engine(case):
    cells = case["source_cells"]
    for prefix, selected, opening, closing in (
        ("prior", case["prior_period"], "prior_opening", "shared_balance"),
        ("current", case["period"], "shared_balance", "current_closing"),
    ):
        values = {
            f"{prefix}_opening": Decimal(cells[opening]["value"]),
            f"{prefix}_closing": Decimal(cells[closing]["value"]),
            f"{prefix}_cost": Decimal(cells[f"{prefix}_amount"]["value"]),
            f"{prefix}_revenue": Decimal(cells[f"{prefix}_amount"]["value"]),
        }
        select = SimpleNamespace(
            value=lambda role, *_, values=values: values[role],
            revenue=lambda role, *_, values=values: values[role],
        )
        with localcontext(decimal_context(review.DECIMAL_POLICY)):
            actual = _turnover(
                select,
                AnalysisPeriod.model_validate(selected),
                balance=review.METRICS[case["rule_code"]][0],
                denominator="revenue" if case["rule_code"] == "R07" else "cost_of_revenue",
                prefix=prefix,
            )
        assert actual == Decimal(case[f"{prefix}_turnover_days"])
    if Decimal(case["days_increase"]) > 0:
        assert case["directional_judgment"] == "increased"
        assert case["risk_label"] is None
    else:
        assert case["directional_judgment"] == "not_increased"
        assert case["risk_label"] is False
    assert case["independent_review"] is False


@pytest.fixture(scope="module")
def microsoft_prior():
    return review.parsed_tables((review.CACHE / "msft-2024.html").read_bytes())


def test_balance_uses_statement_instead_of_duplicate_inventory_note(microsoft_prior):
    spec = review.SUPPLEMENTS["msft-2025"]
    result = review.balance_cell(
        microsoft_prior, spec["source_sha256"], "2023-06-30", "InventoryNet"
    )
    assert (result["table_ordinal"], result["value"]) == (26, "2500")


@pytest.mark.parametrize("changed", ["currency", "period", "dimension", "scale"])
def test_source_cell_rejects_wrong_financial_basis(microsoft_prior, changed):
    parsed = copy.deepcopy(microsoft_prior)
    table = next(t for t in parsed[0] if t.ordinal == 26)
    loc = (14, 7)
    context = table.cell_context_refs[loc]
    if changed == "currency":
        table.cell_currencies[loc] = "EUR"
    elif changed == "period":
        table.cell_periods[loc] = ("2024-06-30", None)
    elif changed == "dimension":
        parsed[1][context] += (
            '<xbrldi:explicitMember dimension="segment">other</xbrldi:explicitMember>'
        )
    else:
        for attrs in parsed[2][(context, "InventoryNet", Decimal("2500"))]:
            attrs["scale"] = "3"
    with pytest.raises(ValueError, match="源格金额"):
        review.source_cell(
            parsed,
            review.SUPPLEMENTS["msft-2025"]["source_sha256"],
            table,
            *loc,
            {"kind": "point_in_time", "start": None, "end": "2023-06-30"},
            "InventoryNet",
        )


def test_turnover_rejects_nonpositive_denominator():
    with pytest.raises(ValueError, match="非正分母"):
        review.turnover(Decimal("2500"), Decimal("1246"), Decimal("0"), "2023-07-01", "2024-06-30")

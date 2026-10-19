"""真实源格上的显示符号、绝对单位与业务/规则标签边界。"""

import copy
import json
from decimal import Decimal, localcontext
from types import SimpleNamespace

import pytest
from scripts import p5_prepare_retailer_incidents as retail

from app.diligence.contracts import AnalysisPeriod
from app.rules.engine import _turnover
from app.rules.equations import decimal_context

CASES = json.loads((retail.OUT / "cases.json").read_bytes())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["display_id"])
def test_real_retailer_cases_match_rule_formula(case):
    cells = case["source_cells"]
    for prefix, period, opening, closing in (
        ("prior", case["prior_period"], "prior_opening", "shared_balance"),
        ("current", case["period"], "shared_balance", "current_closing"),
    ):
        values = {
            f"{prefix}_opening": Decimal(cells[opening]["value"]),
            f"{prefix}_closing": Decimal(cells[closing]["value"]),
            f"{prefix}_cost": Decimal(cells[f"{prefix}_amount"]["value"]),
        }
        select = SimpleNamespace(value=lambda role, *_, values=values: values[role])
        with localcontext(decimal_context(retail.turnover.DECIMAL_POLICY)):
            actual = _turnover(
                select,
                AnalysisPeriod.model_validate(period),
                balance="inventories",
                denominator="cost_of_revenue",
                prefix=prefix,
            )
        assert actual == Decimal(case[f"{prefix}_turnover_days"])
    assert case["actual_period_days"] == [364, 364]


def test_thousand_dollar_cells_preserve_absolute_usd_values():
    case = next(c for c in CASES if c["source_id"] == "dg-2024")
    cost = case["source_cells"]["current_amount"]
    assert cost["inline_scale"] == 3
    assert cost["inline_value"] == "28594811"
    assert cost["value"] == "28594811000"
    assert case["source_cells"]["current_closing"]["value"] == "6711242000"


@pytest.fixture(scope="module")
def nordstrom_current():
    spec = next(
        s
        for s in json.loads((retail.OUT / "sources.json").read_bytes())
        if s["source_id"] == "jwn-2022"
    )
    parsed = retail.turnover.parsed_tables((retail.ROOT / spec["local_path"]).read_bytes())
    return spec, parsed


def test_subtracted_cost_requires_explicit_display_mapping(nordstrom_current):
    spec, parsed = nordstrom_current
    table = next(t for t in parsed[0] if t.ordinal == 35)
    concept = "CostOfSalesAndRelatedBuyingAndOccupancyCosts"
    with pytest.raises(ValueError, match="显示值与 inline"):
        retail.numeric_cell(parsed, spec, table, (5, 3), concept)
    cell = retail.numeric_cell(parsed, spec, table, (5, 3), concept, True)
    assert cell["display_value"] == "-10019"
    assert cell["inline_value"] == "10019"
    assert cell["value"] == "10019000000"
    assert cell["presentation_adjustment"] != "none"


@pytest.mark.parametrize(
    "changed", ["negative_tag", "unit", "concept", "currency", "dimension", "scale"]
)
def test_mapping_does_not_absorb_source_contradictions(nordstrom_current, changed):
    spec, original = nordstrom_current
    parsed = copy.deepcopy(original)
    table = next(t for t in parsed[0] if t.ordinal == 35)
    concept = "CostOfSalesAndRelatedBuyingAndOccupancyCosts"
    if changed == "concept":
        table.cell_concepts[(5, 3)] = "OtherAmount"
    elif changed == "currency":
        table.cell_currencies[(5, 3)] = "EUR"
    elif changed == "dimension":
        parsed[1][table.cell_context_refs[(5, 3)]] += (
            '<xbrldi:explicitMember dimension="segment">other</xbrldi:explicitMember>'
        )
    else:
        key = (table.cell_context_refs[(5, 3)], concept, Decimal("10019"))
        for attrs in parsed[2][key]:
            field, value = {
                "negative_tag": ("sign", "-"),
                "unit": ("unitref", "other_unit"),
                "scale": ("scale", "4"),
            }[changed]
            attrs[field] = value
    with pytest.raises(ValueError):
        retail.numeric_cell(parsed, spec, table, (5, 3), concept, True)


def test_business_issue_label_does_not_force_increasing_days_or_gold():
    assert [c["directional_candidate_label"] for c in CASES] == [False, True, False]
    assert all(c["business_issue_candidate_label"] for c in CASES)
    assert all(c["rule_gold_label"] is None and not c["is_gold"] for c in CASES)
    summary = json.loads((retail.OUT / "summary.json").read_bytes())
    assert summary["supplemental_candidate_cases"] == 4
    assert (
        summary["original_packet_reviewed_cases"] + summary["original_packet_unreviewed_cases"]
        == 192
    )

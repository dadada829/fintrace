"""原文失败直接固化：季度混入、跨格符号、附注列和同页口径。"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.p2_annotate_pdf_core import amount_cells, in_scope_row  # noqa: E402
from scripts.p2_annotate_sec_core import annual_period, number, original_amount  # noqa: E402
from scripts.p2_original_html import OriginalDOM, text_of  # noqa: E402

FIXTURE = json.loads(
    (ROOT / "backend/tests/fixtures/p2/core-annotation-regressions-v1.json").read_bytes()
)


@pytest.mark.parametrize("case", FIXTURE["sec_quarters"], ids=lambda c: c["case_id"])
def test_actual_tsla_before_adoption_quarters_cannot_enter_annual_core(case):
    assert not annual_period(case["period"])


@pytest.mark.parametrize(
    "case", FIXTURE["pdf_columns"], ids=lambda c: Path(c["source"]["path"]).stem
)
def test_actual_note_number_does_not_shift_current_and_previous_amount_columns(case):
    cells = amount_cells(case["words"], case["row_boxes"], case["numeric_left"])
    assert [c[1] for c in cells] == case["expected_cols"]
    assert [c[3] for c in cells] == case["expected_values"]


@pytest.mark.parametrize("case", FIXTURE["pdf_scope"], ids=lambda c: c["label"])
def test_actual_parent_continuation_and_consolidated_income_share_a_page(case):
    assert bool(in_scope_row(case["statement"], case["bbox"], case["scope_y"])) is case["expected"]


def test_actual_msft_positive_source_coordinates_match_previously_verified_gold():
    case = next(c for c in FIXTURE["sec_tables"] if c["table_ordinal"] == 25)
    dom = OriginalDOM(case["html"].encode())
    table = next(dom.root.iter("table"))
    locations = dom.table_locations(table)
    old = json.loads((ROOT / "backend/tests/fixtures/p2/p2-data-pilot-v2.json").read_bytes())
    source = next(f for f in old["facts"] if f["case_id"] == "msft-total_assets-2025")
    cell = next(
        c
        for c, at in locations.items()
        if at == (source["sources"][0]["row"], source["sources"][0]["col"])
    )
    assert number(text_of(cell)) == Decimal(source["value"])


def split_bracket_case():
    case = next(c for c in FIXTURE["sec_tables"] if c["table_ordinal"] == 26)
    dom = OriginalDOM(case["html"].encode())
    node = next(
        n
        for n in dom.root.iter("ix:nonfraction")
        if n.get("name") == "us-gaap:NetCashProvidedByUsedInFinancingActivities"
    )
    cell = dom.ancestor(node, {"td", "th"})
    assert cell is not None
    return dom, cell


def test_actual_msft_negative_requires_the_original_closing_cell():
    dom, cell = split_bracket_case()
    value, proof = original_amount(dom, cell)
    assert value == Decimal("-51699") and proof == "下一原格独立右括号"
    parent = dom.parents[cell]
    sibling = parent[list(parent).index(cell) + 1]
    sibling.text = ""
    for child in list(sibling):
        sibling.remove(child)
    with pytest.raises(ValueError, match="不能确认右括号"):
        original_amount(dom, cell)


def test_actual_msft_comma_and_internal_multiple_values_are_not_guessed():
    with pytest.raises(ValueError, match="唯一十进制"):
        number("619,03")  # 真实原格 619,003 删除末位后不再是千分位。
    with pytest.raises(ValueError, match="唯一十进制"):
        number("619,003\n512,163")  # 两个真实年度原值不能拼成一个金额。

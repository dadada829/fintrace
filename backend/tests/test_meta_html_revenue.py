"""Meta 真实 iXBRL 主表裸 Revenue 标签消歧及拒收边界。"""

import copy
import json
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.metric_dict import match_metric
from app.facts.models import Scope
from app.ingest.models import Extractor, ExtractQuality, StatementKind, TableData

FIXTURE = Path(__file__).parent / "fixtures/p2/meta-html-revenue-v1/tables.json"


def actual_table(ordinal=26):
    records = json.loads(FIXTURE.read_bytes())["tables"]
    record = next(t for t in records if t["ordinal"] == ordinal)
    for name in ("cell_concepts", "cell_periods", "cell_currencies"):
        record[name] = {(r, c): v for r, c, v in record[name]}
    record["cell_periods"] = {at: tuple(period) for at, period in record["cell_periods"].items()}
    record["quality"] = ExtractQuality(**record["quality"])
    record["extractor"] = Extractor(record["extractor"])
    record["statement_kind"] = StatementKind(record["statement_kind"])
    return TableData(**record)


def revenue(table):
    return [
        f
        for f in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if f.metric_code == "total_revenue"
    ]


def test_actual_primary_revenue_has_three_exact_years_and_cells():
    found = revenue(actual_table())
    assert [(str(f.period_end), str(f.value), f.source_cell) for f in found] == [
        ("2025-12-31", "200966", (3, 4)),
        ("2024-12-31", "164501", (3, 10)),
        ("2023-12-31", "134902", (3, 16)),
    ]
    assert all(f.is_complete() and f.scale == 1_000_000 and f.currency == "USD" for f in found)


@pytest.mark.parametrize("ordinal", [9, 10, 64])
def test_actual_mda_percentage_and_segment_tables_are_not_primary_revenue(ordinal):
    assert not revenue(actual_table(ordinal))


@pytest.mark.parametrize(
    "change",
    [
        "mda",
        "parent_title",
        "no_title",
        "fragmented_label",
        "no_concept",
        "no_currency",
        "nonmonetary_cells",
        "wrong_statement",
        "not_first_money_row",
    ],
)
def test_primary_disambiguation_requires_bound_title_label_money_and_position(change):
    table = actual_table()
    if change == "mda":
        table.source_authority = "mda"
    elif change == "parent_title":
        table.title = "Parent Company Statements of Income"
    elif change == "no_title":
        table.title = None
    elif change == "fragmented_label":
        table.grid[3][0] = "Revenue from third parties"
    elif change == "no_concept":
        table.cell_concepts = {}
    elif change == "no_currency":
        table.currency = None
    elif change == "nonmonetary_cells":
        table.cell_currencies = {}
    elif change == "wrong_statement":
        table.statement_kind = StatementKind.BALANCE_SHEET
    else:
        table.grid[1][0] = "Other revenue"
        table.grid[1][4] = "100"
    assert not revenue(table)


def test_bare_revenue_is_not_added_to_global_dictionary():
    assert match_metric("Revenue") is None


def test_named_net_sales_retains_existing_metric_choice():
    table = copy.deepcopy(actual_table())
    table.grid[3][0] = "Net sales"
    facts = [
        f
        for f in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if f.source_cell and f.source_cell[0] == 3
    ]
    assert len(facts) == 3
    assert {f.metric_code for f in facts} == {"net_sales"}

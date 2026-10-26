"""Oracle FY2024 真实复数 Revenues 主表及相邻表的权威度边界。"""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.facts.authority import table_authority
from app.ingest.models import Extractor, StatementKind, TableData


def actual(ordinal=35):
    path = Path(__file__).parent / "fixtures/p2/oracle-revenues-authority-v1/tables.json"
    row = next(r for r in json.loads(path.read_bytes()) if r["ordinal"] == ordinal)
    return TableData(
        ordinal=row["ordinal"],
        grid=row["grid"],
        title=row["title"],
        extractor=Extractor.HTML_TABLE,
        statement_kind=StatementKind(row["statement_kind"]),
        source_authority=row["source_authority"],
        header_rows=row["header_rows"],
        label_column=row["label_column"],
    )


def test_actual_plural_revenues_primary_statement_is_qualified():
    table = actual()
    assert table.title is None and table.grid[3][0] == "Revenues:"
    assert table_authority(table) == "statement"


@pytest.mark.parametrize("ordinal,expected", [(13, "unknown"), (14, "unknown"), (36, "statement")])
def test_actual_segment_and_comprehensive_income_controls_keep_authority(ordinal, expected):
    assert table_authority(actual(ordinal)) == expected


@pytest.mark.parametrize("remove", ["Revenues:", "Net income"])
def test_missing_required_primary_section_is_rejected(remove):
    table = actual()
    table.grid = [row for row in table.grid if row[0] != remove]
    assert table_authority(table) == "unknown"


def test_revenue_amount_without_detailed_section_cannot_gain_authority():
    table = actual()
    table.grid = [row for row in table.grid if row[0] != "Revenues:"]
    table.grid[7][0] = "Revenues"
    assert table_authority(table) == "unknown"


@pytest.mark.parametrize("kind", [StatementKind.OTHER, StatementKind.BALANCE_SHEET])
def test_income_labels_do_not_override_wrong_statement_kind(kind):
    assert table_authority(replace(actual(), statement_kind=kind)) == "unknown"


@pytest.mark.parametrize(
    "title,expected",
    [("Management financial performance", "mda"), ("Primary beneficiaries of major VIEs", "note")],
)
def test_existing_lower_authority_guards_take_precedence(title, expected):
    assert table_authority(replace(actual(), title=title)) == expected

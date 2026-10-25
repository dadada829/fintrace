"""Chevron/Berkshire 真实 HTML 网格和标题的原生输入回归。"""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.facts.authority import table_authority
from app.facts.extractor import resolve_scopes
from app.facts.models import Scope
from app.ingest.models import BlockData, BlockKind, StatementKind, TableData

FIXTURES = Path(__file__).parent / "fixtures/p2/r09-html-input-v1"


def _records(case_id):
    return json.loads((FIXTURES / f"{case_id}.json").read_bytes())["tables"]


def _table(record):
    return TableData(
        ordinal=record["ordinal"],
        grid=record["grid"],
        title=record["title"],
        statement_kind=StatementKind(record["statement_kind"]),
        source_authority=record["authority"],
        header_rows=record["header_rows"],
    )


def _blocks(records):
    blocks = {b["order_index"]: b for record in records for b in record["nearby_blocks"]}
    return [
        BlockData(**(b | {"block_type": BlockKind(b["block_type"])}))
        for _, b in sorted(blocks.items())
    ]


def test_chevron_actual_primary_structure_survives_leading_layout_columns():
    record = next(t for t in _records("N2") if t["ordinal"] == 156)
    assert record["grid"][4][:4] == ["", None, None, "Assets"]
    assert table_authority(_table(record)) == "statement"


@pytest.mark.parametrize("missing", ["Assets", "Total Assets", "Liabilities and Equity"])
def test_chevron_missing_primary_sections_do_not_get_statement_authority(missing):
    record = next(t for t in _records("N2") if t["ordinal"] == 156)
    table = _table(record)
    table.grid = [
        row for row in table.grid if not any(c and c.casefold() == missing.casefold() for c in row)
    ]
    assert table_authority(table) == "unknown"


def test_chevron_actual_segment_table_does_not_become_primary():
    record = next(t for t in _records("N2") if t["ordinal"] == 198)
    assert table_authority(_table(record)) == "unknown"


def test_berkshire_actual_parent_heading_cannot_inherit_consolidated_scope():
    records = _records("N5")
    scopes = resolve_scopes([_table(r) for r in records], _blocks(records))
    assert scopes[34] == Scope.CONSOLIDATED
    assert scopes[113] == Scope.PARENT


@pytest.mark.parametrize("suffix", [", a Delaware corporation", " and its subsidiaries", "."])
def test_parent_company_inside_prose_does_not_change_section_scope(suffix):
    records = _records("N5")
    blocks = [
        replace(block, text=block.text + suffix)
        if block.text == "BERKSHIRE HATHAWAY INC. (Parent Company)"
        else block
        for block in _blocks(records)
    ]
    assert resolve_scopes([_table(r) for r in records], blocks)[113] == Scope.CONSOLIDATED

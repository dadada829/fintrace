"""新增真实形态的开发回归；IFRS、日期、注释、原主表及可见合计防线。"""

import copy
import json
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.committer import _load_note_tables
from app.facts.note_semantics import qualify_note
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-10-31-other-b1-regions-evidence/development-expanded"
REFS = json.loads((BASE / "independent-expected.json").read_bytes())["references"]


@pytest.fixture(scope="module")
def sources():
    return {
        path: {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}
        for path in {ref["source"] for ref in REFS}
    }


@pytest.mark.parametrize("ref", REFS)
def test_full_registered_source_reference(sources, ref):
    value, reason = qualify_note(
        sources[ref["source"]][ref["table_ordinal"]], ref["row"], ref["col"]
    )
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert value is not None and reason is None
    assert (value.metric_code, value.value, value.period_end.isoformat()) == (
        ref["metric_code"],
        Decimal(ref["value"]),
        ref["period_end"],
    )
    assert (value.period_start, value.currency, value.unit, value.scale) == (
        None,
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )


def test_same_local_name_does_not_admit_ifrs_namespace(sources):
    table = sources["backend/var/samples/other-b1-regions/tme-2024.htm"][83]
    binding = table.inline_source_evidence.cells[(6, 3)][0]
    assert dict(binding["attributes"])["name"] == "ifrs-full:Goodwill"
    assert qualify_note(table, 6, 3)[1] == "unsupported_type"


def test_partial_month_day_is_checked_against_context(sources):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-regions/iq-2024.htm"][71])
    assert qualify_note(table, 5, 3)[0] is not None
    table.grid[5][0] = "Balance as of January 1"
    assert qualify_note(table, 5, 3)[1] == "period_conflict"


def test_allowance_annotation_dates_do_not_replace_column_period(sources):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-regions/iq-2024.htm"][44])
    first, _ = qualify_note(table, 9, 7)
    second, _ = qualify_note(table, 9, 11)
    assert first is not None and second is not None
    assert first.period_end.isoformat() == "2023-12-31"
    assert second.period_end.isoformat() == "2024-12-31"
    table.grid[9][0] += " and prepaid expenses"
    assert qualify_note(table, 9, 7)[0] is None


@pytest.mark.parametrize("change", ["heading", "amount", "unit", "column"])
def test_combined_contra_requires_visible_role_math_and_original_primary(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-regions/iq-2024.htm"][66])
    assert qualify_note(table, 11, 11)[0] is not None
    if change == "heading":
        blocks = table.inline_source_evidence.scope_context["blocks"]
        for block in blocks:
            if "".join((block["text"] or "").split()).casefold() == "consolidatedbalancesheets":
                block["text"] = "Other assets"
    elif change == "amount":
        table.grid[11][7] = "(1,183,536"
    elif change == "column":
        table.grid[2][6] = "Unrelated amount"
    else:
        binding = table.inline_source_evidence.cells[(11, 7)][0]
        attrs = dict(binding["attributes"])
        attrs["unitref"] = "unrelated"
        binding["attributes"] = list(attrs.items())
    assert qualify_note(table, 11, 11)[0] is None


@pytest.mark.parametrize("change", ["component", "deduction", "net_heading", "target_namespace"])
def test_custom_gross_is_not_mapped_without_visible_book_value_proof(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-regions/tcom-2024.htm"][309])
    assert qualify_note(table, 29, 3)[0] is not None
    if change == "component":
        table.grid[3][3] = "1,879"
    elif change == "deduction":
        table.grid[12][0] = "Unrelated amount"
    elif change == "net_heading":
        table.grid[20][0] = "Estimated amortization"
    else:
        binding = table.inline_source_evidence.cells[(29, 3)][0]
        attrs = dict(binding["attributes"])
        attrs["name"] = "tcom:IntangibleAssetsNetExcludingGoodwill"
        binding["attributes"] = list(attrs.items())
    assert qualify_note(table, 29, 3)[0] is None


async def test_new_proofs_survive_persistent_adapter(sources):
    for name, ordinal, row, col in [("iq", 66, 11, 11), ("tcom", 309, 29, 3), ("iq", 44, 9, 11)]:
        table = sources[f"backend/var/samples/other-b1-regions/{name}-2024.htm"][ordinal]
        table_id, doc_id = uuid.uuid4(), uuid.uuid4()
        record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
        cells = [SimpleNamespace(**cell) for cell in build_cell_rows(table, table_id=table_id)]
        session = SimpleNamespace(
            scalars=AsyncMock(
                side_effect=[
                    SimpleNamespace(all=lambda record=record: [record]),
                    SimpleNamespace(all=lambda cells=cells: cells),
                ]
            )
        )
        restored = (await _load_note_tables(session, doc_id, {ordinal}))[ordinal]
        expected, _ = qualify_note(table, row, col)
        assert expected is not None
        assert qualify_note(restored, row, col) == (expected, None)

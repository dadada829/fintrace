"""真实重复日期和混合附注的回归；没有局部证据就拒收。"""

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
BASE = ROOT / "docs/implementation/2026-10-31-other-b1-regions-evidence"
REFS = json.loads((BASE / "independent-expected.json").read_bytes())["references"]


@pytest.fixture(scope="module")
def sources():
    return {
        path: {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}
        for path in {ref["source"] for ref in REFS}
    }


@pytest.mark.parametrize("ref", REFS)
def test_real_region_reference(sources, ref):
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


@pytest.mark.parametrize(
    "change", ["missing_date", "wrong_date", "gross_context", "amount", "global_conflict"]
)
def test_goodwill_region_requires_its_own_original_proof(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/sohu-2024.htm"][440])
    assert qualify_note(table, 28, 11)[0] is not None
    if change == "missing_date":
        table.grid[21][0] = ""
    elif change == "wrong_date":
        table.grid[21][0] = "Balance as of December 31, 2022"
    elif change == "global_conflict":
        table.grid[1][10] = "Total 2020"
    elif change == "amount":
        table.grid[23][11] = "249,696"
    else:
        binding = table.inline_source_evidence.cells[(23, 11)][0]
        attrs = dict(binding["attributes"])
        attrs["contextref"] = "unrelated"
        binding["attributes"] = list(attrs.items())
    assert qualify_note(table, 28, 11)[0] is None


@pytest.mark.parametrize("change", ["date", "layout_heading"])
def test_repeated_intangible_header_and_layout_title_are_required(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/sohu-2024.htm"][442])
    assert qualify_note(table, 21, 15)[0] is not None
    if change == "date":
        table.grid[13][2] = "As of December 31, 2023"
    else:
        sections = table.inline_source_evidence.scope_context["section_tables"]
        assert any(s["ordinal"] == 441 for s in sections)
        table.inline_source_evidence.scope_context["section_tables"] = [
            s for s in sections if s["ordinal"] != 441
        ]
    assert qualify_note(table, 21, 15)[0] is None


@pytest.mark.parametrize(
    "change", ["topic", "closing_context", "duplicate_gross", "amount_after_net"]
)
def test_mixed_receivable_does_not_borrow_other_regions_or_periods(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/wb-2024.htm"][383])
    assert qualify_note(table, 16, 3)[0] is not None
    if change == "topic":
        table.grid[5][0] = "Prepaid expenses:"
    elif change == "amount_after_net":
        table.grid[17][3] = "1"
    elif change == "duplicate_gross":
        binding = table.inline_source_evidence.cells[(6, 3)][0]
        attrs = dict(binding["attributes"])
        attrs["contextref"] = dict(table.inline_source_evidence.cells[(9, 3)][0]["attributes"])[
            "contextref"
        ]
        binding["attributes"] = list(attrs.items())
    else:
        binding = table.inline_source_evidence.cells[(15, 3)][0]
        attrs = dict(binding["attributes"])
        attrs["contextref"] = dict(table.inline_source_evidence.cells[(11, 3)][0]["attributes"])[
            "contextref"
        ]
        binding["attributes"] = list(attrs.items())
    assert qualify_note(table, 16, 3)[0] is None


async def test_regions_and_layout_evidence_survive_persistent_adapter(sources):
    for name, ordinal, row, col in [
        ("sohu", 440, 28, 11),
        ("sohu", 442, 21, 15),
        ("wb", 383, 16, 3),
    ]:
        table = sources[f"backend/var/samples/other-b1-followup/{name}-2024.htm"][ordinal]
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
        assert restored.cell_concepts == {}
        expected, _ = qualify_note(table, row, col)
        assert expected is not None
        assert qualify_note(restored, row, col) == (expected, None)

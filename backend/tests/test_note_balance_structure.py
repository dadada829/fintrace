"""源自真实无标签合计失败；任何组成证明缺失均拒收。"""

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
BASE = ROOT / "docs/implementation/2026-10-31-other-b1-structural-evidence"
REFS = json.loads((BASE / "independent-expected.json").read_bytes())["references"]


@pytest.fixture(scope="module")
def sources():
    return {
        path: {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}
        for path in {ref["source"] for ref in REFS}
    }


@pytest.mark.parametrize("ref", REFS)
def test_raw_structure_development_reference(sources, ref):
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


@pytest.mark.parametrize("ordinal,row,col", [(527, 5, 3), (536, 10, 3)])
@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "duplicate",
        "hidden",
        "context",
        "unit",
        "scale",
        "namespace",
        "format",
        "nil",
        "continued",
    ],
)
def test_component_raw_binding_is_required(sources, ordinal, row, col, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/bidu-2024.htm"][ordinal])
    target = (8, 3) if ordinal == 527 else (10, 15)
    assert qualify_note(table, *target)[0] is not None
    bindings = table.inline_source_evidence.cells[(row, col)]
    binding = bindings[0]
    attrs = dict(binding["attributes"])
    if change == "missing":
        bindings.clear()
    elif change == "duplicate":
        bindings.append(copy.deepcopy(binding))
    elif change == "hidden":
        binding["hidden"] = True
    elif change == "namespace":
        prefix = attrs["name"].split(":")[0]
        binding["namespaces"][prefix] = "https://example.invalid/us-gaap/2024"
    elif change == "format":
        attrs["format"] = "unknown:format"
    elif change == "nil":
        attrs["alternate:nil"] = "true"
    elif change == "continued":
        attrs["continuedat"] = "other-fragment"
    else:
        key = {"context": "contextref", "unit": "unitref", "scale": "scale"}[change]
        attrs[key] = "different"
    binding["attributes"] = list(attrs.items())
    assert qualify_note(table, *target)[0] is None


@pytest.mark.parametrize("change", ["amount", "closing_bracket", "label", "unbound_amount"])
def test_unlabelled_receivable_requires_visible_reconciliation(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/bidu-2024.htm"][527])
    assert qualify_note(table, 8, 3)[0] is not None
    if change == "amount":
        table.grid[5][3] = "14,025"
    elif change == "closing_bracket":
        table.grid[6][4] = ""
    elif change == "label":
        table.grid[6][table.label_column] = "Long-term loan allowance"
    else:
        table.grid[7][3] = "10"
    assert qualify_note(table, 8, 3)[0] is None


def test_blank_intangible_still_requires_primary_total_boundary(sources):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/bidu-2024.htm"][536])
    assert qualify_note(table, 10, 15)[0] is not None
    table.inline_source_evidence.scope_context["balance_sources"] = []
    assert qualify_note(table, 10, 15)[1] == "intangible_scope_unproven"


def test_ending_goodwill_cannot_be_changed_to_opening_balance(sources):
    table = copy.deepcopy(sources["backend/var/samples/other-b1-followup/ntes-2024.htm"][519])
    assert qualify_note(table, 7, 2)[0] is not None
    table.grid[7][table.label_column] = "Beginning balance"
    assert qualify_note(table, 7, 2)[1] == "unsupported_type"


async def test_structure_proof_survives_persistent_adapter_without_parser_cache(sources):
    for name, ordinal, row, col in [
        ("bidu", 527, 8, 3),
        ("bidu", 536, 10, 15),
        ("ntes", 519, 7, 2),
    ]:
        table = sources[f"backend/var/samples/other-b1-followup/{name}-2024.htm"][ordinal]
        table_id, doc_id = uuid.uuid4(), uuid.uuid4()
        record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
        cells = [SimpleNamespace(**c) for c in build_cell_rows(table, table_id=table_id)]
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
        expected, reason = qualify_note(table, row, col)
        assert expected is not None and reason is None
        assert qualify_note(restored, row, col) == (expected, None)

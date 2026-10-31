"""真实递延收入附注的三口径、拒绝边界及持久原件重建。"""

import copy
import json
import uuid
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.committer import _load_note_tables
from app.facts.note_semantics import extract_note_table, note_candidate_reason, qualify_note
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-10-31-other-b2-evidence/development"
REFERENCES = json.loads((BASE / "independent-expected.json").read_bytes())["references"]
REFERENCES += json.loads(
    (BASE.parent / "development-followup/independent-expected.json").read_bytes()
)["references"]
REFERENCES += json.loads(
    (BASE.parent / "development-netapp/independent-expected.json").read_bytes()
)["references"]
CSCO = "backend/var/p2-data/core-originals-v4/csco-2025.htm"
CRM = "backend/var/samples/other-b2/crm-2025.htm"


@pytest.fixture(scope="module")
def sources():
    return {
        path: {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}
        for path in {r["source"] for r in REFERENCES}
    }


@pytest.mark.parametrize("ref", REFERENCES)
def test_frozen_real_maturity_sources(sources, ref):
    value, reason = qualify_note(
        sources[ref["source"]][ref["table_ordinal"]], ref["row"], ref["col"]
    )
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None and value is not None
    assert (value.metric_code, value.value, value.period_end.isoformat(), value.period_start) == (
        ref["metric_code"],
        Decimal(ref["value"]),
        ref["period_end"],
        None,
    )
    assert (value.unit, value.scale, value.currency) == (ref["unit"], ref["scale"], ref["currency"])


@pytest.mark.parametrize(
    "label", ["Noncurrent", "Total", "Short-term RPO", "Current assets", "Revenue recognized"]
)
def test_visible_current_class_cannot_change_while_binding_stays_current(sources, label):
    table = copy.deepcopy(sources[CSCO][84])
    table.grid[6][0] = label
    assert qualify_note(table, 6, 7)[0] is None


@pytest.mark.parametrize("change", ["concept", "namespace", "topic", "amount", "year"])
def test_current_note_needs_original_role_topic_and_amount(sources, change):
    table = copy.deepcopy(sources[CSCO][84])
    binding = table.inline_source_evidence.cells[(6, 7)][0]
    attrs = dict(binding["attributes"])
    if change == "concept":
        attrs["name"] = "us-gaap:ContractWithCustomerLiabilityNoncurrent"
    elif change == "namespace":
        prefix = attrs["name"].partition(":")[0]
        binding["namespaces"][prefix] = "https://example.invalid/custom"
    elif change == "topic":
        for block in table.inline_source_evidence.scope_context["blocks"]:
            if block["text"] == "Deferred Revenue":
                block["text"] = "Other balances"
    elif change == "amount":
        table.grid[6][7] = "1"
    else:
        table.grid[1][6] = "July 26, 2026"
    binding["attributes"] = list(attrs.items())
    assert qualify_note(table, 6, 7)[0] is None


@pytest.mark.parametrize("row,col", [(4, 7), (6, 7), (7, 6)])
def test_canonical_maturity_and_legacy_cannot_be_forged(sources, row, col):
    table = sources[CSCO][84]
    candidate = next(c for c in extract_note_table(table).candidates if c.source_cell == (row, col))
    identity = {
        "entity_cik": table.inline_source_evidence.scope_context["cik"],
        "source_hash": table.inline_source_evidence.source_sha256,
    }
    assert note_candidate_reason(table, candidate, **identity) is None
    for metric in (
        "deferred_revenue",
        "deferred_revenue_total",
        "deferred_revenue_current",
        "deferred_revenue_noncurrent",
    ):
        if metric != candidate.metric_code:
            assert (
                note_candidate_reason(
                    table,
                    replace(candidate, metric_code=metric, label="Total deferred revenue"),
                    **identity,
                )
                == "candidate_mismatch"
            )


@pytest.mark.parametrize("row,col", [(4, 7), (6, 7), (7, 6)])
async def test_persisted_note_rebuilds_all_three_maturities_without_cache(sources, row, col):
    table = sources[CSCO][84]
    table_id, doc_id = uuid.uuid4(), uuid.uuid4()
    record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
    cells = [SimpleNamespace(**c) for c in build_cell_rows(table, table_id=table_id)]
    session = SimpleNamespace(
        scalars=AsyncMock(
            side_effect=[SimpleNamespace(all=lambda: [record]), SimpleNamespace(all=lambda: cells)]
        )
    )
    restored = (await _load_note_tables(session, doc_id, {84}))[84]
    assert restored.cell_concepts == {}
    expected, _ = qualify_note(table, row, col)
    assert expected is not None
    assert qualify_note(restored, row, col) == (expected, None)


@pytest.mark.parametrize("change", ["missing", "class", "concept", "amount", "currency"])
def test_unqualified_ending_revenue_requires_original_classified_primary(sources, change):
    table = copy.deepcopy(sources[CRM][43])
    scope = table.inline_source_evidence.scope_context
    assert qualify_note(table, 10, 16)[0].metric_code == "deferred_revenue_current"
    if change == "missing":
        scope.pop("balance_sources")
    for primary in scope.get("balance_sources", []):
        if change == "class":
            for line in primary["grid"]:
                if (line[0] or "").casefold().strip(" :") == "current liabilities":
                    line[0] = "Other liabilities"
        if change == "currency":
            primary["currency"] = "EUR"
        for cell in primary["cells"]:
            for binding in cell["bindings"]:
                attrs = dict(binding["attributes"])
                if attrs.get("name", "").endswith(":ContractWithCustomerLiabilityCurrent"):
                    if change == "concept":
                        attrs["name"] = "us-gaap:ContractWithCustomerLiabilityNoncurrent"
                    elif change == "amount":
                        binding["text"] = "1"
                    binding["attributes"] = list(attrs.items())
    assert qualify_note(table, 10, 16) == (None, "maturity_unproven")


def test_plain_total_cannot_borrow_topic_from_earlier_sections(sources):
    table = copy.deepcopy(sources["backend/var/samples/other-b2/ntap-2025.htm"][55])
    assert qualify_note(table, 5, 3)[0] is not None
    blocks = table.inline_source_evidence.scope_context["blocks"]
    index = next(i for i, block in enumerate(blocks) if block["ordinal"] == 55)
    blocks[index - 1]["text"] = "The following table summarizes other balances."
    assert qualify_note(table, 5, 3)[0] is None

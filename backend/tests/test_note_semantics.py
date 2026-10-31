"""ADR-0069 开发原件与技术变异；不增加独立业务标签。"""

import copy
import json
import uuid
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.extractor import extract_table
from app.facts.models import ExtractorKind, Scope
from app.facts.note_semantics import note_candidate_reason, qualify_note
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]


def test_real_tax_rate_reconciliation_is_outside_first_batch():
    raw = (ROOT / "backend/var/samples/p3-public-source-completion-v1/nvda-2024.htm").read_bytes()
    parsed = parse_html_filing(raw)
    table = next(t for t in parsed.tables if t.ordinal == 53)
    result = extract_table(table)
    assert not result.candidates
    assert len(result.gaps) == 3
    assert all("unsupported_type" in gap.reason for gap in result.gaps)


@pytest.fixture(scope="module")
def cases():
    plan = json.loads(
        (ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes()
    )
    cases = []
    for document in plan["documents"]:
        parsed = parse_html_filing((ROOT / document["path"]).read_bytes())
        for ref in document["references"]:
            table = next(t for t in parsed.tables if t.ordinal == ref["table_ordinal"])
            cases.append((table, ref))
    return cases


@pytest.mark.parametrize("index", range(17))
def test_real_reference_qualifies_and_candidate_is_rechecked(cases, index):
    table, ref = cases[index]
    value, error = qualify_note(table, ref["row"], ref["col"])
    assert error is None and value is not None
    assert value.metric_code == ref["metric_code"]
    assert value.value == Decimal(ref["value"])
    assert value.period_end.isoformat() == ref["period_end"]
    assert (value.period_start.isoformat() if value.period_start else None) == ref["period_start"]
    assert (value.unit, value.scale, value.currency) == (ref["unit"], ref["scale"], ref["currency"])
    result = extract_table(table)
    candidate = next(c for c in result.candidates if c.source_cell == (ref["row"], ref["col"]))
    evidence = table.inline_source_evidence
    assert (
        note_candidate_reason(
            table,
            candidate,
            entity_cik=evidence.scope_context["cik"],
            source_hash=evidence.source_sha256,
        )
        is None
    )
    assert candidate.scope is Scope.CONSOLIDATED and candidate.source_authority == "note"


@pytest.mark.parametrize(
    "change",
    [
        {"source_authority": "statement"},
        {"extractor": ExtractorKind.XBRL},
        {"value": Decimal("1")},
        {"currency": "HKD"},
        {"scale": 1},
        {"metric_code": "total_assets"},
        {"scope": Scope.PARENT},
        {"period_start": None, "period_type": None},
    ],
)
def test_forged_candidate_is_rejected_before_duplicate_resolution(cases, change):
    table, ref = cases[0]
    original = next(
        c for c in extract_table(table).candidates if c.source_cell == (ref["row"], ref["col"])
    )
    evidence = table.inline_source_evidence
    assert (
        note_candidate_reason(
            table,
            replace(original, **change),
            entity_cik=evidence.scope_context["cik"],
            source_hash=evidence.source_sha256,
        )
        is not None
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "context_missing",
        "duplicate",
        "hidden",
        "multiple",
        "scope_missing",
        "year_conflict",
        "scale",
        "format",
        "namespace",
    ],
)
def test_source_mutations_cannot_grant_note_qualification(cases, mutation):
    table, ref = cases[0]
    table = copy.deepcopy(table)
    e = table.inline_source_evidence
    binding = e.cells[ref["row"], ref["col"]][0]
    if mutation == "context_missing":
        e.contexts.clear()
    elif mutation == "duplicate":
        for values in e.contexts.values():
            values.append(copy.deepcopy(values[0]))
    elif mutation == "hidden":
        binding["hidden"] = True
    elif mutation == "multiple":
        e.cells[ref["row"], ref["col"]].append(copy.deepcopy(binding))
    elif mutation == "scope_missing":
        e.scope_context["blocks"] = []
    elif mutation == "year_conflict":
        for row in table.grid[: table.header_rows]:
            for col, cell in enumerate(row):
                if cell:
                    row[col] = cell.replace("2025", "2099")
    else:
        attributes = dict(binding["attributes"])
        if mutation == "namespace":
            binding["namespaces"]["us-gaap"] = "urn:untrusted"
        else:
            attributes[mutation] = "0" if mutation == "scale" else "unknown:transform"
        binding["attributes"] = list(attributes.items())
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("index", range(17))
async def test_persistent_source_adapter_reconstructs_same_qualification(cases, index):
    from app.facts.committer import _load_note_tables

    table, ref = cases[index]
    table_id, doc_id = uuid.uuid4(), uuid.uuid4()
    record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
    cells = [SimpleNamespace(**cell) for cell in build_cell_rows(table, table_id=table_id)]
    session = SimpleNamespace(
        scalars=AsyncMock(
            side_effect=[SimpleNamespace(all=lambda: [record]), SimpleNamespace(all=lambda: cells)]
        )
    )
    restored = (await _load_note_tables(session, doc_id, {table.ordinal}))[table.ordinal]
    source = table.inline_source_evidence
    candidate = next(
        c for c in extract_table(table).candidates if c.source_cell == (ref["row"], ref["col"])
    )
    assert (
        note_candidate_reason(
            restored,
            candidate,
            entity_cik=source.scope_context["cik"],
            source_hash=source.source_sha256,
        )
        is None
    )
    assert (
        note_candidate_reason(restored, candidate, entity_cik="1", source_hash=source.source_sha256)
        == "entity_mismatch"
    )
    assert (
        note_candidate_reason(
            restored, candidate, entity_cik=source.scope_context["cik"], source_hash="0" * 64
        )
        == "source_mismatch"
    )

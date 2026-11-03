"""B2.3：冻结真实借款原件、分类余额、减项符号与持久恢复。"""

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
from app.facts.note_debt import DEBT_METRICS
from app.facts.note_semantics import extract_note_table, note_candidate_reason, qualify_note
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-02-other-b23-evidence"
REFERENCES = json.loads((BASE / "candidate-20261103/independent-expected.json").read_bytes())[
    "references"
]
POSITIVES = [ref for ref in REFERENCES if ref["expected_qualified"]]


@pytest.fixture(scope="module")
def sources():
    from functools import lru_cache

    @lru_cache(maxsize=4)
    def load(path):
        return {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}

    class Sources:
        def __getitem__(self, path):
            return load(path)

    return Sources()


@pytest.fixture(scope="module")
def candidates(sources):
    return {
        (path, ordinal): extract_note_table(sources[path][ordinal]).candidates
        for path, ordinal in sorted({(ref["source"], ref["table_ordinal"]) for ref in POSITIVES})
    }


@pytest.mark.parametrize("ref", REFERENCES)
def test_frozen_real_debt_references(sources, ref):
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


@pytest.mark.parametrize("ref", POSITIVES)
@pytest.mark.asyncio(loop_scope="module")
async def test_original_debt_identity_survives_persistence_without_caches(sources, ref):
    table = sources[ref["source"]][ref["table_ordinal"]]
    table_id, doc_id = uuid.uuid4(), uuid.uuid4()
    record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
    cells = [SimpleNamespace(**cell) for cell in build_cell_rows(table, table_id=table_id)]
    session = SimpleNamespace(
        scalars=AsyncMock(
            side_effect=[
                SimpleNamespace(all=lambda: [record]),
                SimpleNamespace(all=lambda: cells),
            ]
        )
    )
    restored = (await _load_note_tables(session, doc_id, {table.ordinal}))[table.ordinal]
    assert restored.cell_concepts == {}
    expected, reason = qualify_note(table, ref["row"], ref["col"])
    assert expected is not None and reason is None
    assert qualify_note(restored, ref["row"], ref["col"]) == (expected, None)


@pytest.mark.parametrize("ref", POSITIVES)
def test_debt_maturity_and_legacy_identity_cannot_be_forged(sources, candidates, ref):
    table = sources[ref["source"]][ref["table_ordinal"]]
    candidate = next(
        c
        for c in candidates[(ref["source"], ref["table_ordinal"])]
        if c.source_cell == (ref["row"], ref["col"])
    )
    identity = {
        "entity_cik": table.inline_source_evidence.scope_context["cik"],
        "source_hash": table.inline_source_evidence.source_sha256,
    }
    assert note_candidate_reason(table, candidate, **identity) is None
    for metric in DEBT_METRICS:
        if metric != candidate.metric_code:
            assert (
                note_candidate_reason(table, replace(candidate, metric_code=metric), **identity)
                == "candidate_mismatch"
            )


@pytest.mark.parametrize("change", ["amount", "context", "hidden", "nil", "namespace"])
def test_empty_numeric_decoration_cannot_conceal_another_binding(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b23/ppg-2024.htm"][75])
    original = table.inline_source_evidence.cells[2, 3]
    assert len(original) == 2 and original[0]["text"] == ""
    assert qualify_note(table, 2, 3)[0].value == 7
    assert len(table.inline_source_evidence.cells[2, 3]) == 2
    other = original[0]
    if change == "amount":
        other["text"] = "7"
    elif change == "hidden":
        other["hidden"] = True
    elif change == "namespace":
        other["namespaces"]["us-gaap"] = "https://example.invalid/custom"
    else:
        key, value = (
            ("contextref", "another-context") if change == "context" else ("xsi:nil", "true")
        )
        other["attributes"] = [(k, v) for k, v in other["attributes"] if k != key] + [(key, value)]
    assert qualify_note(table, 2, 3)[0] is None


@pytest.mark.parametrize("change", ["year", "amount", "another_row", "fair_value", "principal"])
def test_rate_description_cannot_replace_column_year_or_other_money(sources, change):
    table = copy.deepcopy(sources["backend/var/samples/other-b23/ppg-2024.htm"][75])
    assert qualify_note(table, 2, 9)[0].value == 4
    if change == "year":
        table.grid[1][9] = "2022"
    elif change == "amount":
        table.grid[2][9] = "$5"
    elif change in {"fair_value", "principal"}:
        table.grid[0][9] = "Fair value" if change == "fair_value" else "Principal amount"
    else:
        table.grid[0][0], table.grid[0][9] = "Other borrowings", "10"
    assert qualify_note(table, 2, 9)[0] is None


def test_multi_registrant_table_never_resolves_document_issuer_or_other_entity(sources):
    from app.facts.issuer import identify_issuer

    path = "backend/var/samples/other-b23/hun-2024.htm"
    raw = (ROOT / path).read_bytes()
    resolution = identify_issuer(raw, parse_html_filing(raw))
    assert resolution.identity is None and resolution.reason == "issuer_conflict"
    table = sources[path][164]
    source_hash = table.inline_source_evidence.source_sha256
    assert qualify_note(table, 8, 3, entity_cik="1307954", source_hash=source_hash)[0] is not None
    assert qualify_note(table, 8, 3, entity_cik="1089748", source_hash=source_hash) == (
        None,
        "entity_mismatch",
    )


@pytest.mark.parametrize("ref", POSITIVES)
def test_every_qualified_debt_cell_has_original_row_chunk(sources, ref):
    from app.chunking.tables import ChunkType, chunk_table

    table = sources[ref["source"]][ref["table_ordinal"]]
    chunks = [
        c for c in chunk_table(table) if c.chunk_type == ChunkType.ROW and c.row_idx == ref["row"]
    ]
    assert len(chunks) == 1
    if "原文：" in chunks[0].text:
        assert chunks[0].text.endswith(" | ".join(cell for cell in table.grid[ref["row"]] if cell))
    else:
        import re

        from app.ingest.normalize import parse_number

        visible = parse_number(table.grid[ref["row"]][ref["col"]])
        assert chunks[0].text.strip()
        if visible is not None:
            rendered_numbers = {Decimal(n) for n in re.findall(r"-?\d+(?:\.\d+)?", chunks[0].text)}
            assert visible in rendered_numbers


def test_guarantor_summary_cannot_shadow_original_consolidated_debt():
    from app.facts.extractor import extract_facts, resolve_scopes
    from app.facts.models import Scope

    raw = (ROOT / "backend/var/samples/other-b2/dell-2025.htm").read_bytes()
    parsed = parse_html_filing(raw)
    scopes = resolve_scopes(parsed.tables, parsed.blocks)
    assert 25 not in scopes
    assert scopes[27] is Scope.CONSOLIDATED
    assert any(table.ordinal == 25 and table.grid for table in parsed.tables)
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    actual = {
        (c.period_end.isoformat(), c.value)
        for c in candidates
        if c.metric_code == "long_term_debt"
        and c.source_authority == "statement"
        and c.scope is Scope.CONSOLIDATED
    }
    assert actual == {("2025-01-31", Decimal("19363")), ("2024-02-02", Decimal("19012"))}


def test_finance_lease_mixed_primary_cannot_shadow_pure_debt_note():
    from app.facts.extractor import extract_facts

    raw = (ROOT / "backend/var/samples/other-b23/vfc-2024.htm").read_bytes()
    parsed = parse_html_filing(raw)
    candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
    assert not any(
        c.source_table_ordinal == 96
        and c.metric_code in {"long_term_debt", "long_term_debt_current"}
        for c in candidates
    )
    current = next(
        c
        for c in candidates
        if c.source_table_ordinal == 124 and c.metric_code == "long_term_debt_current"
    )
    noncurrent = next(
        c for c in candidates if c.source_table_ordinal == 124 and c.metric_code == "long_term_debt"
    )
    assert (current.value, noncurrent.value) == (Decimal("999740"), Decimal("4687106"))
    assert any(g.table_ordinal == 96 and "融资租赁" in g.reason for g in gaps)


def test_restored_debt_note_enumeration_uses_original_bindings(sources):
    table = sources["backend/var/samples/other-b23/vfc-2024.htm"][124]
    restored = replace(table, cell_concepts={}, cell_periods={}, cell_dimensions={})
    actual = {(c.metric_code, c.value) for c in extract_note_table(restored).candidates}
    assert ("long_term_debt_current", Decimal("999740")) in actual
    assert ("long_term_debt", Decimal("4687106")) in actual
    forged_cache = replace(
        restored, cell_concepts={(13, 6): "LongTermDebtAndCapitalLeaseObligationsCurrent"}
    )
    assert {(c.metric_code, c.value) for c in extract_note_table(forged_cache).candidates} == actual

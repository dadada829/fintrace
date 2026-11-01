"""B2.2：冻结真实投资原件、完整组合证明、拒绝边界与持久恢复。"""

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
from app.facts.note_investments import INVESTMENT_METRICS, investment_fixed_zero
from app.facts.note_semantics import extract_note_table, note_candidate_reason, qualify_note
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-10-31-other-b22-evidence"
DEVELOPMENT = (
    "development",
    "development-meta",
    "development-followup",
    "development-regional",
    "development-portfolio",
    "development-blank",
    "development-valuation",
    "development-classification",
    "development-subtotal",
    "development-parenthetical",
    "development-shared-heading",
    "development-column-portfolio",
)
REFERENCES = [
    ref
    for name in DEVELOPMENT
    for ref in json.loads((BASE / name / "independent-expected.json").read_bytes())["references"]
]
POSITIVES = [ref for ref in REFERENCES if ref["expected_qualified"]]
FSLY = "backend/var/samples/other-b22/fsly-2024.htm"
META = "backend/var/samples/p1-unseen/meta-2024.htm"


@pytest.fixture(scope="module")
def sources():
    return {
        path: {
            table.ordinal: table for table in parse_html_filing((ROOT / path).read_bytes()).tables
        }
        for path in {ref["source"] for ref in REFERENCES}
    }


@pytest.fixture(scope="module")
def candidates(sources):
    return {
        (path, ordinal): extract_note_table(sources[path][ordinal]).candidates
        for path, ordinal in {(ref["source"], ref["table_ordinal"]) for ref in POSITIVES}
    }


@pytest.mark.parametrize("ref", REFERENCES)
def test_frozen_real_investment_references(sources, ref):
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
async def test_original_investment_identity_survives_persistence_without_caches(sources, ref):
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
def test_investment_maturity_and_legacy_identity_cannot_be_forged(sources, candidates, ref):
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
    for metric in INVESTMENT_METRICS | {"marketable_securities"}:
        if metric != candidate.metric_code:
            assert (
                note_candidate_reason(table, replace(candidate, metric_code=metric), **identity)
                == "candidate_mismatch"
            )


@pytest.mark.parametrize(
    "header",
    [
        "Amortized cost",
        "Unrealized gains",
        "Unrealized losses",
        "Cash and marketable securities",
        "Level 1",
        "Level 2",
        "Level 3",
        "Significant unobservable inputs",
    ],
)
def test_matching_amount_does_not_make_partial_or_cost_column_a_full_balance(sources, header):
    table = copy.deepcopy(sources[META][36])
    # Preserve original binding and amount; mutate only the visible column role.
    table.grid[1][6] = header
    assert qualify_note(table, 15, 6)[0] is None


@pytest.mark.parametrize(
    "source,ordinal,row,col",
    [
        (META, 36, 15, 6),
        ("backend/var/samples/other-b22/jblu-2024.htm", 62, 12, 7),
        ("backend/var/samples/other-b22/pdd-2024.htm", 287, 8, 2),
        ("backend/var/samples/other-b22/akro-2024.htm", 27, 4, 3),
    ],
)
@pytest.mark.parametrize("change", ["missing", "currency", "amount", "class", "namespace"])
def test_ambiguous_label_requires_original_complete_classified_primary(
    sources, source, ordinal, row, col, change
):
    table = copy.deepcopy(sources[source][ordinal])
    assert qualify_note(table, row, col)[0] is not None
    scope = table.inline_source_evidence.scope_context
    if change == "missing":
        scope.pop("balance_sources")
    for primary in scope.get("balance_sources", []):
        if change == "currency":
            primary["currency"] = "EUR"
        if change == "class":
            for line in primary["grid"]:
                for index, label in enumerate(line):
                    if label and any(
                        word in label.casefold()
                        for word in ("marketable", "short", "current assets")
                    ):
                        line[index] = "Other assets"
        for cell in primary["cells"]:
            for binding in cell["bindings"]:
                if change == "amount":
                    binding["text"] = "1"
                if change == "namespace":
                    prefix = dict(binding["attributes"])["name"].split(":")[0]
                    binding["namespaces"][prefix] = "https://example.invalid/custom"
    assert qualify_note(table, row, col)[0] is None


@pytest.mark.parametrize("visible", ["-", "–", "—", "0"])
def test_standard_fixed_zero_needs_visible_zero_and_original_transform_namespace(visible):
    binding = {
        "attributes": [("format", "ixt:fixed-zero")],
        "namespaces": {"ixt": "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12"},
    }
    assert investment_fixed_zero(binding, visible)
    assert not investment_fixed_zero(binding, "1")
    binding["namespaces"]["ixt"] = "https://example.invalid/transform"
    assert not investment_fixed_zero(binding, visible)


def test_fixed_zero_cannot_override_nonzero_visible_amount(sources):
    table = copy.deepcopy(sources[FSLY][32])
    assert qualify_note(table, 18, 7)[0].value == 0
    table.grid[18][7] = "1"
    assert qualify_note(table, 18, 7)[0] is None


def test_paired_date_introduction_requires_matching_table_date(sources):
    path = "backend/var/samples/other-b22/wmk-2024.htm"
    original = sources[path][45]
    assert qualify_note(original, 10, 12)[0] is not None
    changed = copy.deepcopy(original)
    for block in changed.inline_source_evidence.scope_context["blocks"]:
        if (block.get("text") or "").startswith("Marketable securities, as of"):
            block["text"] = block["text"].replace("December 30, 2023", "December 30, 2022")
    value, reason = qualify_note(changed, 10, 12)
    assert value is None and reason == "investment_scope_unproven"


INDEPENDENT_POSITIVES = [
    ref
    for batch in (
        "independent-retained",
        "independent-finalcheck-retained",
        "independent-portfolios-retained",
        "independent-shortterm-originals",
        "independent-complete-20261101",
    )
    for ref in json.loads((BASE / batch / "independent-expected.json").read_bytes())["references"]
    if ref["expected_qualified"]
]


@pytest.fixture(scope="module")
def independent_sources():
    return {
        path: {
            table.ordinal: table for table in parse_html_filing((ROOT / path).read_bytes()).tables
        }
        for path in {ref["source"] for ref in INDEPENDENT_POSITIVES}
    }


@pytest.mark.parametrize("ref", INDEPENDENT_POSITIVES)
@pytest.mark.asyncio(loop_scope="module")
async def test_independent_investment_identity_survives_persistence(independent_sources, ref):
    await test_original_investment_identity_survives_persistence_without_caches(
        independent_sources, ref
    )


def test_original_fixed_zero_row_retains_literal_source_chunk(sources):
    from app.chunking.tables import ChunkType, chunk_table

    table = sources["backend/var/samples/other-b22/clearone-2024.htm"][144]
    value, reason = qualify_note(table, 6, 15)
    assert reason is None and value.value == 0
    chunks = [c for c in chunk_table(table) if c.chunk_type == ChunkType.ROW and c.row_idx == 6]
    assert len(chunks) == 1
    assert chunks[0].text.endswith(" | ".join(cell for cell in table.grid[6] if cell))


@pytest.mark.parametrize("change", ["missing", "hidden", "namespace"])
def test_dash_only_row_requires_visible_original_standard_zero_binding(sources, change):
    from app.chunking.tables import ChunkType, chunk_table

    table = copy.deepcopy(sources["backend/var/samples/other-b22/clearone-2024.htm"][144])
    if change == "missing":
        table.inline_source_evidence = None
    else:
        for (row, _col), bindings in table.inline_source_evidence.cells.items():
            if row != 6:
                continue
            for binding in bindings:
                if change == "hidden":
                    binding["hidden"] = True
                else:
                    prefix = dict(binding["attributes"]).get("format", "").split(":")[0]
                    binding["namespaces"][prefix] = "https://example.invalid/transform"
    assert not any(c.chunk_type == ChunkType.ROW and c.row_idx == 6 for c in chunk_table(table))

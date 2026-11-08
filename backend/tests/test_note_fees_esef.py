"""ESEF 开发原件：完整冻结分母、来源边界及持久证明。"""

import copy
import hashlib
import json
import uuid
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.diligence.note_values import freeze_note_value, qualified_note_value
from app.facts.committer import _load_note_tables
from app.facts.extractor import extract_facts
from app.facts.issuer import canonical_lei, identify_issuer, source_registrant_name
from app.facts.note_fees import FEE_EXPENSE_METRIC, FEE_METRICS
from app.facts.note_fees_esef import SCHEMA
from app.facts.note_semantics import _nodes, qualify_note
from app.facts.production import checked_identity
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.models import Extractor, PageData, ParseResult, SourceKind
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-07-other-b5-evidence"
FROZEN = json.loads(
    (BASE / "b52-fees-esef-development-v1/development-expected-v1.json").read_bytes()
)
REFERENCES = FROZEN["references"]
FOLLOWUP = json.loads(
    (BASE / "b52-fees-esef-independent-a/development-expected-v2.json").read_bytes()
)["references"]
FOLLOWUP += json.loads(
    (BASE / "b52-fees-esef-independent-b/independent-expected-v1.json").read_bytes()
)["references"]
LEI = "NHBDILHZTYCNBV5UYZ31"


@lru_cache(maxsize=5)
def original(path=REFERENCES[0]["source"]):
    raw = (ROOT / path).read_bytes()
    expected_hash = (
        FROZEN["source_sha256"]
        if path == REFERENCES[0]["source"]
        else next(ref["source_sha256"] for ref in FOLLOWUP if ref["source"] == path)
    )
    assert hashlib.sha256(raw).hexdigest() == expected_hash
    return parse_html_filing(raw)


def table_for(ref):
    return next(t for t in original(ref["source"]).tables if t.ordinal == ref["table_ordinal"])


def positive(metric="fee_commission_income"):
    return next(r for r in REFERENCES if r["expected_qualified"] and r["metric_code"] == metric)


@pytest.mark.parametrize("ref", REFERENCES + FOLLOWUP)
def test_frozen_original_esef_fees(ref):
    value, reason = qualify_note(table_for(ref), ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None
    assert (value.metric_code, str(value.value), value.currency, value.unit, value.scale) == (
        ref["metric_code"],
        ref["value"],
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )
    assert (value.period_start.isoformat(), value.period_end.isoformat()) == (
        ref["period_start"],
        ref["period_end"],
    )


def test_snapshot_replays_exact_six_note_candidates_without_numeric_tag_caches():
    tables = [copy.deepcopy(t) for t in original().tables if t.ordinal in {60, 61, 62}]
    for table in tables:
        table.cell_concepts.clear()
        table.cell_periods.clear()
        table.cell_currencies.clear()
        table.cell_context_refs.clear()
        table.cell_dimensions.clear()
        table.cell_unit_refs.clear()
    parsed = ParseResult(
        source_kind=SourceKind.HTML_FILING,
        extractor=Extractor.HTML_TABLE,
        pages=[PageData(page_no=0, tables=tables)],
    )
    restored = restore_source(*freeze_source(parsed))
    candidates, _ = extract_facts(restored.tables, restored.blocks)
    actual = {
        (c.source_table_ordinal, *c.source_cell, c.metric_code, str(c.value))
        for c in candidates
        if c.source_authority == "note" and c.metric_code in FEE_METRICS
    }
    expected = {
        (r["table_ordinal"], r["row"], r["col"], r["metric_code"], r["value"])
        for r in REFERENCES
        if r["expected_qualified"]
    }
    assert len(actual) == 6 and actual == expected


@pytest.mark.parametrize(
    "change",
    [
        "missing_chain",
        "wrong_continuation",
        "wrong_chain_tag",
        "wrong_table_member",
        "wrong_lei",
        "missing_context",
        "interim_context",
        "component_label",
        "wrong_year",
        "missing_primary",
        "parent_primary",
        "primary_value",
        "primary_period",
        "primary_currency",
        "primary_scale",
        "net_is_not_difference",
    ],
)
def test_original_financial_evidence_is_required(change):
    ref = positive()
    table = copy.deepcopy(table_for(ref))
    evidence = table.inline_source_evidence
    scope = evidence.scope_context
    primary = scope["primary_sources"][0]
    if change == "missing_chain":
        scope.pop("disclosure_chain")
    elif change == "wrong_continuation":
        scope["disclosure_chain"][0]["attributes"]["continuedAt"] = "different-block"
    elif change == "wrong_chain_tag":
        scope["disclosure_chain"][1]["tag"] = "unrelated-element"
    elif change == "wrong_table_member":
        for part in scope["disclosure_chain"]:
            part["table_ordinals"] = []
    elif change == "wrong_lei":
        scope["identity"]["value"] = "529900ODI3047E2LIV03"
    elif change == "missing_context":
        evidence.contexts.clear()
    elif change == "interim_context":
        context = next(iter(evidence.contexts.values()))[0]
        _nodes(context, "startdate")[0]["text"] = "2024-07-01"
    elif change == "component_label":
        table.grid[ref["row"]][0] = "Courtage"
    elif change == "wrong_year":
        table.grid[0][ref["col"]] = "2022"
    elif change == "missing_primary":
        scope["primary_sources"] = []
    elif change == "parent_primary":
        primary["captions"] = ["Årsredovisning 2024", "Resultaträkning Moderbolaget"]
    elif change == "primary_value":
        primary["cells"][0]["bindings"][0]["text"] = "1"
    elif change == "primary_period":
        for contexts in primary["contexts"].values():
            for context in contexts:
                for node in _nodes(context, "startdate"):
                    node["text"] = "invalid-date"
    elif change == "primary_currency":
        for units in primary["units"].values():
            for unit in units:
                for node in _nodes(unit, "measure"):
                    node["text"] = "iso4217:USD"
    elif change == "primary_scale":
        for cell in primary["cells"]:
            cell["bindings"][0]["attributes"] = [
                (k, "3" if k == "scale" else v) for k, v in cell["bindings"][0]["attributes"]
            ]
    else:
        # 三口径仍有数值；净额原格不符时不能由收入减支出补写。
        table.grid[15][ref["col"]] = "11725"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_commit_boundary_checks_lei_and_source_digest():
    ref = positive()
    table = table_for(ref)
    assert qualify_note(table, ref["row"], ref["col"], entity_identifier=("lei", LEI))[0]
    assert qualify_note(table, ref["row"], ref["col"], entity_identifier=("sec-cik", "1")) == (
        None,
        "entity_mismatch",
    )
    assert qualify_note(table, ref["row"], ref["col"], source_hash="0" * 64) == (
        None,
        "source_mismatch",
    )


def test_negative_expense_has_its_own_p5_proof_version():
    ref = positive(FEE_EXPENSE_METRIC)
    table = table_for(ref)
    raw = table.raw_text_at(ref["row"], ref["col"])
    proof, digest = freeze_note_value(
        table, ref["row"], ref["col"], raw, proof_version="p5-b52-esef-fee-expense-v1"
    )
    args = (proof, digest, FROZEN["source_sha256"], table.ordinal, ref["row"], ref["col"], raw)
    value = qualified_note_value(*args, proof_version="p5-b52-esef-fee-expense-v1")
    assert value.value == Decimal(ref["value"]) > 0
    for old in ("p5-b52-fee-expense-v1", "p5-b3-note-value-v2", "p5-b4-note-zero-v1"):
        with pytest.raises(ValueError, match="ESEF"):
            qualified_note_value(*args, proof_version=old)
    assert table.inline_source_evidence.schema_version == SCHEMA


def test_original_lei_and_ifrs_subject_name_keep_true_provenance():
    raw = (ROOT / REFERENCES[0]["source"]).read_bytes()
    identity = identify_issuer(raw, original()).identity
    assert identity == checked_identity("lei", LEI.lower(), "Handelsbanken")
    assert source_registrant_name(raw, SourceKind.HTML_FILING) == (
        "Handelsbanken",
        "ifrs-entity-name",
    )


@pytest.mark.parametrize("value", ["NHBDILHZTYCNBV5UYZ30", "１２３", "12345678901234567890"])
def test_invalid_lei_does_not_bind_an_entity(value):
    with pytest.raises(ValueError):
        canonical_lei(value)


@pytest.mark.parametrize(
    "change",
    [
        "missing_unit_declaration",
        "inherited_header_missing",
        "inherited_header_conflict",
        "projection_original_text",
        "projection_fragment",
        "primary_net_difference",
    ],
)
def test_column_note_requires_its_original_units_headers_and_fragments(change):
    ref = next(
        r
        for r in FOLLOWUP
        if r["expected_qualified"]
        and r["metric_code"] == "net_fee_commission_income"
        and r["source"].endswith("esef-swedbank-2024.xhtml")
        and r["table_ordinal"] == (67 if change.startswith("inherited") else 66)
    )
    table = copy.deepcopy(table_for(ref))
    scope = table.inline_source_evidence.scope_context
    if change == "missing_unit_declaration":
        scope.pop("note_unit_declaration")
    elif change == "inherited_header_missing":
        scope.pop("fee_column_header")
    elif change == "inherited_header_conflict":
        scope["fee_column_header"]["headers"][0][5] = "Provisionskostnader"
    elif change == "projection_original_text":
        scope["cell_projections"][0]["original_text"] = "9352"
    elif change == "projection_fragment":
        scope["cell_projections"][0]["fragments"][1]["text"] = "16715"
    else:
        table.grid[ref["row"]][ref["col"]] = "16715"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_group_named_reporting_entity_cannot_authorize_a_parent_primary():
    ref = next(
        r
        for r in FOLLOWUP
        if r["expected_qualified"] and r["source"].endswith("esef-nordea-2024.xhtml")
    )
    table = copy.deepcopy(table_for(ref))
    scope = table.inline_source_evidence.scope_context
    scope["primary_sources"][0]["captions"] = [
        "Årsredovisning 2024",
        "Resultaträkning Moderbolaget",
    ]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_parent_fee_columns_remain_excluded_even_when_values_match_group():
    ref = next(
        r
        for r in FOLLOWUP
        if r["expected_qualified"] and r["source"].endswith("esef-seb-2024.xhtml")
    )
    table = copy.deepcopy(table_for(ref))
    for line in table.grid[table.header_rows :]:
        line[3:5] = line[1:3]
    assert qualify_note(table, ref["row"], 3)[0] is None


def test_note_reported_net_is_not_replaced_by_rounded_primary_difference():
    ref = next(
        r
        for r in FOLLOWUP
        if r["expected_qualified"]
        and r["source"].endswith("esef-avanza-2024.xhtml")
        and r["metric_code"] == "net_fee_commission_income"
        and r["period_end"] == "2024-12-31"
    )
    table = copy.deepcopy(table_for(ref))
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value.value == Decimal("2309")
    assert Decimal("2704") - Decimal("396") == Decimal("2308")
    table.grid[ref["row"]][ref["col"]] = "2308"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


async def test_persisted_projection_restores_original_amount_fragments():
    ref = next(
        r
        for r in FOLLOWUP
        if r["expected_qualified"]
        and r["source"].endswith("esef-swedbank-2024.xhtml")
        and r["table_ordinal"] == 66
    )
    original_table = table_for(ref)
    table_id, doc_id = uuid.uuid4(), uuid.uuid4()
    record = SimpleNamespace(**build_table_row(original_table, table_id=table_id, doc_id=doc_id))
    cells = [
        SimpleNamespace(
            table_id=table_id,
            row_idx=r,
            col_idx=c,
            norm_text=text,
            raw_text=original_table.raw_text_at(r, c),
            row_span=1,
            col_span=1,
        )
        for r, line in enumerate(original_table.grid)
        for c, text in enumerate(line)
    ]
    session = SimpleNamespace(
        scalars=AsyncMock(
            side_effect=[
                SimpleNamespace(all=lambda: [record]),
                SimpleNamespace(all=lambda: cells),
            ]
        )
    )
    restored = (await _load_note_tables(session, doc_id, {66}))[66]
    assert all(
        restored.raw_text_at(r, c) == original_table.raw_text_at(r, c)
        for r in range(original_table.n_rows)
        for c in range(original_table.n_cols)
    )
    for col in (4, 5):
        value, reason = qualify_note(restored, 15, col)
        assert reason is None
        assert value.value == (Decimal("9352") if col == 4 else Decimal("16716"))

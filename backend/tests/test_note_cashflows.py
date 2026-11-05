"""B4 冻结真实原件；变异仅用于隔离的工程拒绝测试，不计独立业务覆盖。"""

import copy
import json
import uuid
from dataclasses import replace
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.diligence.contracts import SnapshotFact
from app.diligence.report_reader import _source_view
from app.diligence.snapshot import qualify_fact
from app.facts.committer import commit_facts
from app.facts.note_cashflows import CASH_FLOW_METRICS
from app.facts.note_semantics import extract_note_table, note_candidate_reason, qualify_note
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_table_row
from tests.test_note_durations import restore_table
from tests.test_p5_note_values import source_rows

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-05-other-b4-evidence"
REFERENCES = [
    ref
    for batch in ("development", "development-b")
    for ref in json.loads((BASE / batch / "independent-expected.json").read_bytes())["references"]
]
POSITIVES = [r for r in REFERENCES if r["expected_qualified"]]


@pytest.fixture(scope="module")
def originals():
    @lru_cache(maxsize=15)
    def load(path):
        return parse_html_filing((ROOT / path).read_bytes())

    return load


def source_table(originals, ref):
    return next(t for t in originals(ref["source"]).tables if t.ordinal == ref["table_ordinal"])


def candidate_at(table, ref):
    return next(
        c for c in extract_note_table(table).candidates if c.source_cell == (ref["row"], ref["col"])
    )


@pytest.mark.parametrize("ref", REFERENCES)
def test_frozen_original_cash_payment_references(originals, ref):
    value, reason = qualify_note(source_table(originals, ref), ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None
    assert (value.metric_code, str(value.value), value.period_start.isoformat()) == (
        ref["metric_code"],
        ref["value"],
        ref["period_start"],
    )
    assert (value.period_end.isoformat(), value.currency, value.unit, value.scale) == (
        ref["period_end"],
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )


@pytest.mark.parametrize("ref", POSITIVES)
async def test_cash_payment_original_identity_survives_storage_and_snapshot(originals, ref):
    table = source_table(originals, ref)
    persisted = await restore_table(table)
    assert not persisted.cell_concepts
    snap = restore_source(*freeze_source(originals(ref["source"])))
    frozen = next(t for t in snap.tables if t.ordinal == table.ordinal)
    expected = qualify_note(table, ref["row"], ref["col"])
    assert expected[0] is not None
    for restored in (persisted, frozen):
        assert qualify_note(restored, ref["row"], ref["col"]) == expected
        assert restored.grid[ref["row"]][ref["col"]] == table.grid[ref["row"]][ref["col"]]
        assert candidate_at(restored, ref).value == Decimal(ref["value"])


@pytest.mark.parametrize("ref", POSITIVES)
def test_cashflow_candidates_cannot_relabel_amount_or_authority(originals, ref):
    table = source_table(originals, ref)
    candidate = candidate_at(table, ref)
    evidence = table.inline_source_evidence
    identity = {"entity_cik": evidence.scope_context["cik"], "source_hash": evidence.source_sha256}
    assert note_candidate_reason(table, candidate, **identity) is None
    for fields in (
        {"metric_code": next(m for m in CASH_FLOW_METRICS if m != candidate.metric_code)},
        {"value": candidate.value + 1},
        {"source_authority": "statement"},
        {"scale": 1},
    ):
        assert note_candidate_reason(table, replace(candidate, **fields), **identity) is not None
    assert note_candidate_reason(table, candidate, **{**identity, "entity_cik": "1"}) is not None
    assert note_candidate_reason(table, candidate, **{**identity, "source_hash": "0" * 64})


@pytest.fixture
def repurchase(originals):
    ref = next(
        r for r in POSITIVES if r["metric_code"] == "share_repurchases" and r["value"] != "0"
    )
    return copy.deepcopy(source_table(originals, ref)), ref


@pytest.mark.parametrize(
    "label",
    [
        "Repurchases of common stock declared",
        "Repurchases of common stock net of proceeds",
        "Noncash repurchases of common stock",
        "Common stock repurchase authorization remaining",
        "Shares repurchased",
        "Repurchases of common stock for employee tax withholding",
    ],
)
def test_payment_tag_does_not_override_wrong_or_partial_label(repurchase, label):
    table, ref = repurchase
    table.grid[ref["row"]][table.label_column] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("header", ["Three months ended", "Nine months ended", "Year to date"])
def test_full_year_context_does_not_override_interim_cashflow_header(repurchase, header):
    table, ref = repurchase
    table.grid[1][ref["col"]] = header + " 2022"
    assert qualify_note(table, ref["row"], ref["col"])[1] == "period_conflict"


def test_negative_payment_binding_is_not_a_gross_cash_payment(repurchase):
    table, ref = repurchase
    table.inline_source_evidence.cells[ref["row"], ref["col"]][0]["attributes"].append(
        ("sign", "-")
    )
    assert qualify_note(table, ref["row"], ref["col"])[1] == "value_mismatch"


@pytest.mark.parametrize("change", ["missing_transform", "namespace", "nonzero", "blank"])
def test_dash_needs_original_standard_zero_binding(originals, change):
    ref = next(r for r in POSITIVES if r["value"] == "0")
    table = copy.deepcopy(source_table(originals, ref))
    binding = table.inline_source_evidence.cells[ref["row"], ref["col"]][0]
    if change == "missing_transform":
        binding["attributes"] = [(k, v) for k, v in binding["attributes"] if k != "format"]
    elif change == "namespace":
        binding["namespaces"]["ixt"] = "https://example.test/unsupported"
    else:
        table.grid[ref["row"]][ref["col"]] = "1" if change == "nonzero" else ""
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("ref", POSITIVES)
async def test_committer_rechecks_cash_payments_before_writing(originals, ref, monkeypatch):
    table = await restore_table(source_table(originals, ref))
    candidate = candidate_at(table, ref)
    doc_id = uuid.uuid4()
    evidence = table.inline_source_evidence
    metadata = build_table_row(table, table_id=uuid.uuid4(), doc_id=doc_id)["extract_quality"]
    raw = table.grid[ref["row"]][ref["col"]]
    cell = SimpleNamespace(
        cell_id=uuid.uuid4(), norm_text=raw, raw_text=raw, value_num=parse_number(raw)
    )
    monkeypatch.setattr(
        "app.facts.committer._load_sources",
        AsyncMock(return_value={(table.ordinal, ref["row"], ref["col"]): (cell, uuid.uuid4())}),
    )
    monkeypatch.setattr(
        "app.facts.committer._load_note_tables", AsyncMock(return_value={table.ordinal: table})
    )
    gaps, facts = [], []
    monkeypatch.setattr(
        "app.facts.committer._gap_writer",
        AsyncMock(return_value=lambda **x: gaps.append(x) or True),
    )
    session = SimpleNamespace(
        flush=AsyncMock(),
        add=facts.append,
        get=AsyncMock(
            side_effect=[
                SimpleNamespace(file_hash=evidence.source_sha256),
                SimpleNamespace(cik=evidence.scope_context["cik"]),
            ]
        ),
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(all=lambda: [(table.ordinal, metadata)]),
                SimpleNamespace(scalar_one_or_none=lambda: None),
            ]
        ),
    )
    report = await commit_facts(
        session, entity_id=uuid.uuid4(), document_id=doc_id, candidates=[candidate]
    )
    assert report.written == 1 and report.gaps == 0, gaps
    assert len(facts) == 1 and facts[0].value_num == Decimal(ref["value"])


@pytest.mark.parametrize("ref", POSITIVES)
def test_p5_consumes_original_cashflows_and_proves_only_standard_zero(originals, ref):
    table = source_table(originals, ref)
    rows = source_rows(table, ref["row"], ref["col"])
    rows[0].label = candidate_at(table, ref).label
    fact = qualify_fact(*rows, note_table=table)
    assert fact.value == Decimal(ref["value"])
    assert fact.source.raw_text == table.raw_text_at(ref["row"], ref["col"])
    assert SnapshotFact.model_validate_json(fact.model_dump_json()) == fact
    if ref["value"] == "0":
        assert fact.source.normalization_proof.version == "p5-b4-note-zero-v1"
        assert _source_view(fact)["normalization_proof"]["transformation"] == "fixed_zero"
        payload = fact.model_dump(mode="json")
        payload["source"].pop("normalization_proof")
        with pytest.raises(ValueError):
            SnapshotFact.model_validate(payload)
    else:
        assert fact.source.normalization_proof is None
        assert fact.source.cell_value == fact.value


@pytest.mark.parametrize("change", ["version", "metric", "value", "raw", "digest", "cell_value"])
def test_b4_zero_proof_cannot_be_rebound_or_treated_as_b3(originals, change):
    ref = next(r for r in POSITIVES if r["value"] == "0")
    table = source_table(originals, ref)
    payload = qualify_fact(
        *source_rows(table, ref["row"], ref["col"]), note_table=table
    ).model_dump(mode="json")
    if change == "version":
        payload["source"]["normalization_proof"]["version"] = "p5-b3-note-value-v2"
    elif change == "metric":
        payload["metric_code"] = "cash_dividends_paid"
    elif change == "value":
        payload["value"] = "1"
    elif change == "raw":
        payload["source"]["raw_text"] = "1"
    elif change == "cell_value":
        payload["source"]["cell_value"] = "1"
    else:
        payload["source"]["normalization_proof"]["payload_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        SnapshotFact.model_validate(payload)

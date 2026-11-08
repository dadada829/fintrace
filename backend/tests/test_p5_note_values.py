"""真实 B3 来源的消费合同；UUID 与明确标出的变体仅为隔离工程夹具。"""

import copy
import json
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.diligence import report_reader
from app.diligence.contracts import Citation, SnapshotFact
from app.diligence.report import _direct_claim
from app.diligence.report_reader import _source_view
from app.diligence.snapshot import qualify_fact
from app.errors import RunStateConflictError
from app.facts.note_semantics import qualify_note
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_html_filing

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def oracle():
    parsed = parse_html_filing(
        (ROOT / "backend/var/samples/p3-public-source-completion-v1/orcl-2024.htm").read_bytes()
    )
    return next(t for t in parsed.tables if t.ordinal == 66)


def source_rows(original, row=11, col=3):
    value, reason = qualify_note(original, row, col)
    assert value is not None, reason
    doc, table_id, cell_id, chunk_id, entity_id = [uuid.uuid4() for _ in range(5)]
    table = SimpleNamespace(
        doc_id=doc,
        table_id=table_id,
        ordinal=original.ordinal,
        extractor=original.extractor,
        unit=original.unit,
        scale=original.scale,
        currency=original.currency,
        page_no=None,
    )
    cell = SimpleNamespace(
        cell_id=cell_id,
        table_id=table_id,
        row_idx=row,
        col_idx=col,
        raw_text=original.raw_text_at(row, col),
        value_num=parse_number(original.grid[row][col]),
        bbox=None,
        page_no=None,
        header_path=[],
    )
    chunk = SimpleNamespace(
        chunk_id=chunk_id, doc_id=doc, table_id=table_id, row_idx=row, chunk_type="row"
    )
    fact = SimpleNamespace(
        fact_id=uuid.uuid4(),
        entity_id=entity_id,
        metric_code=value.metric_code,
        value_num=value.value,
        source_cell_id=cell_id,
        source_chunk_id=chunk_id,
        source_table_ordinal=original.ordinal,
        source_row=row,
        source_col=col,
        scope="consolidated",
        period_type="duration",
        period_start=value.period_start,
        period_end=value.period_end,
        unit=value.unit,
        scale=value.scale,
        currency=value.currency,
        label="Interest expense",
        extractor="rule",
        confidence=Decimal("0.5"),
        unit_source="table",
        period_precision="exact",
        xbrl_agreement="no_data",
        source_authority="note",
        source_format="html_table",
    )
    return fact, cell, table, chunk, original.inline_source_evidence.source_sha256


def qualified(original):
    return qualify_fact(*source_rows(original), note_table=original)


def test_original_positive_expense_keeps_negative_display_and_replays(oracle):
    fact = qualified(oracle)
    assert fact.value == Decimal("3514")
    assert fact.source.cell_value == Decimal("-3514")
    assert fact.source.raw_text == oracle.raw_text_at(11, 3)
    assert SnapshotFact.model_validate_json(fact.model_dump_json()) == fact
    source = _source_view(fact)
    assert source["normalization_proof"]["source_value"] == "-3514"
    assert source["normalization_proof"]["qualified_value"] == "3514"
    assert "payload_json" not in source["normalization_proof"]


def test_archived_proof_keeps_full_original_qualification_and_digest(oracle):
    rows = source_rows(oracle)
    legacy = qualify_fact(*rows, note_table=oracle)
    archived = qualify_fact(*rows, note_table=oracle, proof_version="p5-b3-note-value-v2")
    old_proof = legacy.source.normalization_proof
    new_proof = archived.source.normalization_proof
    assert old_proof.payload_sha256 == new_proof.payload_sha256
    assert legacy.source.qualified_note_value() == archived.source.qualified_note_value()
    assert len(new_proof.payload_json.encode()) < len(old_proof.payload_json.encode()) / 2
    assert SnapshotFact.model_validate_json(archived.model_dump_json()) == archived
    assert _source_view(archived)["normalization_proof"]["source_value"] == "-3514"
    assert legacy.source.normalization_proof.version == "p5-b3-note-value-v1"


@pytest.mark.parametrize("change", ["version", "length", "data", "digest", "outer_version"])
def test_archived_proof_rejects_invalid_envelope_or_source_identity(oracle, change):
    fact = qualify_fact(
        *source_rows(oracle), note_table=oracle, proof_version="p5-b3-note-value-v2"
    )
    data = fact.model_dump(mode="json")
    proof = data["source"]["normalization_proof"]
    archive = json.loads(proof["payload_json"])
    if change == "version":
        archive["version"] = "unknown"
    elif change == "length":
        archive["decoded_bytes"] += 1
    elif change == "data":
        archive["zlib_base64"] = "invalid encoding!"
    elif change == "digest":
        proof["payload_sha256"] = "0" * 64
    else:
        proof["version"] = "p5-b3-note-value-v1"
    proof["payload_json"] = json.dumps(archive)
    with pytest.raises(ValueError):
        SnapshotFact.model_validate(data)


def test_missing_original_proof_does_not_authorize_absolute_value(oracle):
    with pytest.raises(ValueError):
        qualify_fact(*source_rows(oracle))


@pytest.mark.parametrize(
    "change",
    [
        "proof_missing",
        "proof_digest",
        "file",
        "row",
        "ordinal",
        "value",
        "metric",
        "period",
        "unit",
        "scale",
        "currency",
        "raw",
        "col",
        "agreement",
        "scope",
        "authority",
    ],
)
def test_frozen_note_proof_cannot_be_rebound_or_claim_a_different_value(oracle, change):
    payload = qualified(oracle).model_dump(mode="json")
    if change == "proof_missing":
        payload["source"].pop("normalization_proof")
    elif change == "proof_digest":
        payload["source"]["normalization_proof"]["payload_sha256"] = "0" * 64
    elif change == "file":
        payload["source"]["file_sha256"] = "0" * 64
    elif change == "row":
        payload["source"]["row"] += 1
    elif change == "ordinal":
        payload["source"]["table_ordinal"] += 1
    elif change == "value":
        payload["value"] = "3515"
    elif change == "metric":
        payload["metric_code"] = "interest_income"
    elif change == "period":
        payload["period"]["end"] = "2024-05-30"
    elif change == "unit":
        payload["unit"] = "thousand"
    elif change == "scale":
        payload["scale"] = 1000
    elif change == "currency":
        payload["currency"] = "EUR"
    elif change == "raw":
        payload["source"]["raw_text"] = "(3515)"
    elif change == "col":
        payload["source"]["col"] += 1
    elif change == "agreement":
        payload["xbrl_agreement"] = "mismatch"
    elif change == "scope":
        payload["scope"] = "parent"
    else:
        payload["source_authority"] = "statement"
    with pytest.raises(ValueError):
        SnapshotFact.model_validate(payload)


@pytest.mark.parametrize("change", ["hidden", "negative_binding", "missing_scope", "namespace"])
def test_rehashing_an_unqualified_source_still_cannot_prove_positive_expense(oracle, change):
    original = copy.deepcopy(oracle)
    binding = original.inline_source_evidence.cells[11, 3][0]
    if change == "hidden":
        binding["hidden"] = True
    elif change == "negative_binding":
        attrs = dict(binding["attributes"])
        attrs["sign"] = "-"
        binding["attributes"] = list(attrs.items())
    elif change == "missing_scope":
        original.inline_source_evidence.scope_context = None
    else:
        prefix = dict(binding["attributes"])["name"].split(":")[0]
        binding["namespaces"][prefix] = "https://example.com/taxonomy"
    # 传入正确原格/事实，但使用不合格的完整证明；重新摘要不能授予资格。
    with pytest.raises(ValueError):
        qualify_fact(*source_rows(oracle), note_table=original)


def test_synthetic_fixed_zero_does_not_expand_b3_admission(oracle):
    original = copy.deepcopy(oracle)
    original.grid[11][3] = "—"
    original.raw_overrides.pop((11, 3), None)
    binding = original.inline_source_evidence.cells[11, 3][0]
    binding["text"] = "—"
    attrs = dict(binding["attributes"])
    attrs["format"] = attrs["format"].split(":")[0] + ":fixed-zero"
    binding["attributes"] = list(attrs.items())
    with pytest.raises(ValueError):
        qualify_fact(*source_rows(oracle), note_table=original)


def citation_fixture(monkeypatch, fact):
    # 发布信封是明确隔离的工程夹具；费用及完整来源来自真实原件。
    claim = _direct_claim(fact, "0" * 64)
    citation = Citation(
        citation_id=uuid.uuid4(),
        source=fact.source,
        claim_ids=(claim.claim_id,),
        supports="隔离 QA 引用投影夹具，不代表实际报告发布",
    )
    document = SimpleNamespace(
        published_sha256="0" * 64,
        payload={
            "report": {
                "claims": [claim.model_dump(mode="json")],
                "citations": [citation.model_dump(mode="json")],
                "findings": [],
            }
        },
    )
    monkeypatch.setattr(report_reader, "report_document", AsyncMock(return_value=document))
    monkeypatch.setattr(report_reader, "_load_facts", AsyncMock(return_value={fact.fact_id: fact}))
    return document, citation.citation_id


async def test_citation_detail_summarizes_proof_without_mutating_frozen_report(oracle, monkeypatch):
    fact = qualified(oracle)
    document, citation_id = citation_fixture(monkeypatch, fact)
    frozen = copy.deepcopy(document.payload)
    view = await report_reader.citation_detail(None, None, uuid.uuid4(), citation_id)
    assert document.payload == frozen
    assert "payload_json" not in view.model_dump_json()
    assert view.citation["source"] == view.claims[0].source
    assert view.citation["source"]["normalization_proof"]["source_value"] == "-3514"
    assert view.citation["source"]["normalization_proof"]["qualified_value"] == "3514"
    assert len(view.model_dump_json().encode()) < len(json.dumps(frozen).encode())


@pytest.mark.parametrize("endpoint", ["claim", "citation"])
async def test_normalized_calculation_input_keeps_its_exact_source_link(
    oracle, monkeypatch, endpoint
):
    fact = qualified(oracle)
    document, citation_id = citation_fixture(monkeypatch, fact)
    claim = document.payload["report"]["claims"][0]
    claim.update(
        source_kind="calculation",
        source_id=None,
        formula_id="isolated-source-link-fixture",
        formula_version="test-only",
        inputs=[{"role": "fixture_input", "fact_id": str(fact.fact_id)}],
    )
    frozen = copy.deepcopy(document.payload)
    if endpoint == "claim":
        detail = await report_reader.claim_detail(
            None, None, uuid.uuid4(), uuid.UUID(claim["claim_id"])
        )
        view = detail.claim
    else:
        detail = await report_reader.citation_detail(None, None, uuid.uuid4(), citation_id)
        view = detail.claims[0]
    assert view.inputs[0].citation_ids == [citation_id]
    assert view.inputs[0].source == _source_view(fact)
    assert document.payload == frozen


@pytest.mark.parametrize("change", ["missing_fact", "file", "cell"])
async def test_citation_proof_requires_the_exact_frozen_fact(oracle, monkeypatch, change):
    fact = qualified(oracle)
    document, citation_id = citation_fixture(monkeypatch, fact)
    source = document.payload["report"]["citations"][0]["source"]
    if change == "missing_fact":
        monkeypatch.setattr(report_reader, "_load_facts", AsyncMock(return_value={}))
    elif change == "file":
        source["file_sha256"] = "0" * 64
    else:
        source["cell_id"] = str(uuid.uuid4())
    with pytest.raises(RunStateConflictError):
        await report_reader.citation_detail(None, None, uuid.uuid4(), citation_id)

"""真实定位文本的开发回归；保留两项原始正例的资格缺口。"""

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

from app.diligence.contracts import CellSource, NoteNormalizationProof
from app.diligence.note_values import freeze_note_value, qualified_note_value
from app.diligence.report_reader import _source_view
from app.facts.committer import _load_note_tables
from app.facts.extractor import extract_facts
from app.facts.note_fees import FEE_METRICS
from app.facts.note_fees_esef_text import TEXT_PROOF, TEXT_SCHEMA, text_source_anchor
from app.facts.note_semantics import _nodes, qualify_note
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.models import Extractor
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-07-other-b5-evidence/b52-fees-esef-independent-c"
FROZEN = json.loads((BASE / "text-development-expected-v2.json").read_bytes())
REFERENCES = FROZEN["references"]


def semantic_gap(ref):
    return ref.get("metric_code") == "fee_commission_expense" and "nordnet" in ref["source"]


@lru_cache(maxsize=2)
def original(source):
    raw = (ROOT / source).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == next(
        r["source_sha256"] for r in REFERENCES if r["source"] == source
    )
    return parse_html_filing(raw)


def locate(ref):
    return [
        (table, row, col)
        for table in original(ref["source"]).tables
        if table.inline_source_evidence
        and table.inline_source_evidence.schema_version == TEXT_SCHEMA
        for key, anchor in table.inline_source_evidence.scope_context["text_projection"][
            "anchors"
        ].items()
        if (anchor["element_id"], anchor["start"], anchor["end"])
        == (ref["element_id"], ref["start"], ref["end"])
        for row, col in [tuple(map(int, key.split(",")))]
    ]


@pytest.mark.parametrize("ref", REFERENCES)
def test_complete_development_denominator_and_known_semantic_gap(ref):
    found = locate(ref)
    if not found:
        # 原冻结中六个年度头数字片段并非财务金额，不能投影为金额格。
        assert not ref["expected_qualified"]
        assert "2024" in ref["original_text"] and "2023" in ref["original_text"]
        return
    assert len(found) == 1
    table, row, col = found[0]
    assert table.raw_text_at(row, col) == ref["raw_text"]
    value, reason = qualify_note(table, row, col, source_hash=ref["source_sha256"])
    if semantic_gap(ref):
        assert ref["expected_qualified"] and value is None and reason == "scope_unproven"
    elif not ref["expected_qualified"]:
        assert value is None
    else:
        assert reason is None and value is not None
        assert (value.metric_code, value.value, value.currency, value.scale) == (
            ref["metric_code"],
            Decimal(ref["value"]),
            ref["currency"],
            ref["scale"],
        )
        assert (str(value.period_start), str(value.period_end)) == (
            ref["period_start"],
            ref["period_end"],
        )


def test_snapshot_replays_ten_candidates_without_completing_missing_expense():
    actual = []
    for source in sorted({r["source"] for r in REFERENCES}):
        restored = restore_source(*freeze_source(original(source)))
        candidates, _ = extract_facts(restored.tables, restored.blocks)
        actual.extend(
            (source, c.metric_code, str(c.value), str(c.period_end))
            for c in candidates
            if c.source_authority == "note" and c.metric_code in FEE_METRICS
        )
    expected = [
        (r["source"], r["metric_code"], r["value"], r["period_end"])
        for r in REFERENCES
        if r["expected_qualified"] and not semantic_gap(r)
    ]
    assert len(actual) == len(expected) == 10 and set(actual) == set(expected)
    assert sum(r["expected_qualified"] for r in REFERENCES) == 12
    assert len(REFERENCES) == 60


def source_payload(ref):
    table, row, col = locate(ref)[0]
    raw = table.raw_text_at(row, col)
    payload, digest = freeze_note_value(table, row, col, raw, proof_version=TEXT_PROOF)
    return {
        "kind": "html_text",
        "doc_id": uuid.uuid4(),
        "file_sha256": ref["source_sha256"],
        "table_id": uuid.uuid4(),
        "table_ordinal": table.ordinal,
        "cell_id": uuid.uuid4(),
        "row": row,
        "col": col,
        "chunk_id": uuid.uuid4(),
        "raw_text": raw,
        "raw_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "header_path": ("2024",),
        "cell_value": parse_number(table.grid[row][col]),
        "text_locator": text_source_anchor(table, row, col),
        "normalization_proof": NoteNormalizationProof(
            version=TEXT_PROOF, payload_json=payload, payload_sha256=digest
        ),
    }


@pytest.mark.parametrize(
    "ref", [r for r in REFERENCES if r["expected_qualified"] and not semantic_gap(r)]
)
def test_all_text_amounts_use_original_dom_proof_and_readable_summary(ref):
    source = CellSource.model_validate(source_payload(ref))
    assert CellSource.model_validate_json(source.model_dump_json()) == source
    assert source.qualified_note_value().value == Decimal(ref["value"])
    locator = source.text_locator
    assert locator.row_text[locator.start : locator.end] == ref["raw_text"]
    summary = _source_view(SimpleNamespace(source=source, value=Decimal(ref["value"])))
    assert summary["kind"] == "html_text"
    assert summary["text_locator"] == locator.model_dump()
    assert summary["normalization_proof"]["transformation"] == "text_amount"
    assert "payload_json" not in summary["normalization_proof"]
    proof = source.normalization_proof
    for old in ("p5-b52-esef-fee-expense-v1", "p5-b52-fee-expense-v1", "p5-b3-note-value-v2"):
        with pytest.raises(ValueError):
            qualified_note_value(
                proof.payload_json,
                proof.payload_sha256,
                ref["source_sha256"],
                source.table_ordinal,
                source.row,
                source.col,
                source.raw_text,
                old,
            )


@pytest.mark.parametrize("change", ["element", "interval", "row_text", "kind", "missing_locator"])
def test_source_identity_must_replay_its_exact_original_locator(change):
    ref = next(r for r in REFERENCES if r["expected_qualified"])
    payload = source_payload(ref)
    if change == "element":
        payload["text_locator"]["element_id"] = "unrelated-node"
    elif change == "interval":
        payload["text_locator"]["start"] += 1
    elif change == "row_text":
        payload["text_locator"]["row_text"] += " extra text"
    elif change == "kind":
        payload["kind"] = "table_cell"
    else:
        payload.pop("text_locator")
    with pytest.raises(ValueError):
        CellSource.model_validate(payload)


@pytest.mark.parametrize(
    "change", ["raw_xml", "raw_text", "anchor", "grid", "primary", "period", "transform", "unit"]
)
def test_original_text_and_financial_scope_are_required(change):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "sbab" in r["source"])
    original_table, row, col = locate(ref)[0]
    table = copy.deepcopy(original_table)
    scope = table.inline_source_evidence.scope_context
    if change == "raw_xml":
        scope["text_projection"]["parts"][-1]["original_xml"] = "<incomplete"
    elif change == "raw_text":
        scope["text_projection"]["parts"][-1]["text"] += "extra text"
    elif change == "anchor":
        scope["text_projection"]["anchors"][f"{row},{col}"]["start"] += 1
    elif change == "grid":
        table.grid[row][col] = "99"
    elif change == "primary":
        scope["primary_sources"] = []
    elif change == "period":
        context = next(iter(table.inline_source_evidence.contexts.values()))[0]
        _nodes(context, "startdate")[0]["text"] = "2023-07-01"
    elif change == "transform":
        for primary in scope["primary_sources"]:
            for cell in primary["cells"]:
                binding = cell["bindings"][0]
                binding["attributes"] = [
                    (k, "ixt4:unregistered" if k == "format" else v)
                    for k, v in binding["attributes"]
                ]
    else:
        table.currency = "EUR"
    assert qualify_note(table, row, col)[0] is None


async def test_l1_persistent_view_restores_raw_node_and_amounts():
    ref = next(r for r in REFERENCES if r["expected_qualified"])
    table, row, col = locate(ref)[0]
    table_id, doc_id = uuid.uuid4(), uuid.uuid4()
    record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
    cells = [
        SimpleNamespace(
            table_id=table_id,
            row_idx=r,
            col_idx=c,
            norm_text=text,
            raw_text=table.raw_text_at(r, c),
            row_span=1,
            col_span=1,
        )
        for r, line in enumerate(table.grid)
        for c, text in enumerate(line)
    ]
    session = SimpleNamespace(
        scalars=AsyncMock(
            side_effect=[SimpleNamespace(all=lambda: [record]), SimpleNamespace(all=lambda: cells)]
        )
    )
    restored = (await _load_note_tables(session, doc_id, {table.ordinal}))[table.ordinal]
    assert restored.extractor is Extractor.HTML_TEXT
    assert text_source_anchor(restored, row, col) == text_source_anchor(table, row, col)
    assert qualify_note(restored, row, col) == qualify_note(table, row, col)


def test_reported_net_without_primary_net_requires_both_supporting_original_totals():
    ref = next(
        r
        for r in REFERENCES
        if r.get("metric_code") == "net_fee_commission_income" and "sbab" in r["source"]
    )
    original_table, row, col = locate(ref)[0]
    table = copy.deepcopy(original_table)
    for primary in table.inline_source_evidence.scope_context["primary_sources"]:
        for cell in primary["cells"]:
            binding = cell["bindings"][0]
            if dict(binding["attributes"]).get("name", "").endswith(":FeeAndCommissionIncome"):
                binding["text"] = "1"
                primary["grid"][cell["row"]][cell["col"]] = "1"
    assert qualify_note(table, row, col)[0] is None

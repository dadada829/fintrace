"""B5.1 真实开发参考与隔离的工程变异；不代替独立发行人验收。"""

import copy
import gzip
import json
import uuid
from dataclasses import replace
from decimal import Decimal
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.facts.committer import commit_facts
from app.facts.extractor import extract_facts
from app.facts.metric_dict import match_metric
from app.facts.note_semantics import extract_note_table, note_candidate_reason, qualify_note
from app.facts.source_semantics import metric_source_reason, source_metric_contexts
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.normalize import parse_number
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_table_row
from tests.test_note_durations import restore_table
from tests.test_p5_note_values import source_rows

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-07-other-b5-evidence"
REFERENCES = [
    ref
    for batch in ("development", "independent-a")
    for ref in json.loads((BASE / batch / "independent-expected.json").read_bytes())["references"]
]
_TRANSFERRED = {"860413", "1964333", "775215"}
_C_SOURCES = {
    source["path"]
    for source in json.loads((BASE / "independent-c/registration.json").read_bytes())[
        "independent_sources"
    ]
    if source["cik"] in _TRANSFERRED
}
REFERENCES += [
    ref
    for ref in json.loads((BASE / "independent-c/independent-expected.json").read_bytes())[
        "references"
    ]
    if ref["source"] in _C_SOURCES
]
REFERENCES += [
    ref
    for ref in json.loads((BASE / "independent-d/independent-expected.json").read_bytes())[
        "references"
    ]
    if ref["source"].endswith(("tcbk-2024.htm", "fbnc-2024.htm"))
]
REFERENCES += json.loads(
    gzip.decompress((BASE / "independent-e/independent-expected.json.gz").read_bytes())
)["references"]
_F_DEVELOPMENT = {"nrim-2024.htm", "pcb-2024.htm", "opbk-2024.htm"}
REFERENCES += [
    ref
    for ref in json.loads(
        gzip.decompress((BASE / "independent-f/independent-expected.json.gz").read_bytes())
    )["references"]
    if Path(ref["source"]).name in _F_DEVELOPMENT
]
POSITIVES = [r for r in REFERENCES if r["expected_qualified"]]


@pytest.fixture(scope="module")
def originals():
    @cache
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
def test_frozen_original_banking_balances(originals, ref):
    value, reason = qualify_note(source_table(originals, ref), ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None
    assert (value.metric_code, str(value.value), value.period_start) == (
        ref["metric_code"],
        ref["value"],
        None,
    )
    assert (value.period_end.isoformat(), value.currency, value.unit, value.scale) == (
        ref["period_end"],
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )


@pytest.mark.parametrize("ref", POSITIVES)
async def test_banking_identity_survives_persistent_reconstruction(originals, ref):
    table = source_table(originals, ref)
    persisted = await restore_table(table)
    assert not persisted.cell_concepts
    assert qualify_note(persisted, ref["row"], ref["col"]) == qualify_note(
        table, ref["row"], ref["col"]
    )
    assert candidate_at(persisted, ref).value == Decimal(ref["value"])


@pytest.mark.parametrize("path", sorted({r["source"] for r in POSITIVES}))
def test_banking_snapshot_keeps_original_bindings(originals, path):
    restored = restore_source(*freeze_source(originals(path)))
    for ref in [r for r in POSITIVES if r["source"] == path]:
        table = next(t for t in restored.tables if t.ordinal == ref["table_ordinal"])
        assert qualify_note(table, ref["row"], ref["col"])[0].value == Decimal(ref["value"])


@pytest.mark.parametrize("ref", POSITIVES)
def test_banking_candidate_cannot_change_identity(originals, ref):
    table = source_table(originals, ref)
    candidate = candidate_at(table, ref)
    evidence = table.inline_source_evidence
    identity = {"entity_cik": evidence.scope_context["cik"], "source_hash": evidence.source_sha256}
    assert note_candidate_reason(table, candidate, **identity) is None
    for fields in (
        {"value": candidate.value + 1},
        {"metric_code": "goodwill"},
        {"source_authority": "statement"},
        {"period_start": candidate.period_end},
    ):
        assert note_candidate_reason(table, replace(candidate, **fields), **identity)
    assert note_candidate_reason(table, candidate, **{**identity, "entity_cik": "1"})


@pytest.mark.parametrize(
    "label",
    [
        "Loans, net",
        "Average loans",
        "Total commercial loans",
        "Total loans held for sale",
        "Total pledged loans",
        "Allowance for loan losses",
        "Total loans and accrued interest",
    ],
)
def test_standard_tag_does_not_override_wrong_loan_label(originals, label):
    ref = next(r for r in POSITIVES if r["metric_code"] == "total_loans")
    table = copy.deepcopy(source_table(originals, ref))
    table.grid[ref["row"]][table.label_column] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None
    assert match_metric(label) is None or match_metric(label).code != "total_loans"


@pytest.mark.parametrize(
    "label",
    [
        "Loans",
        "Time deposits",
        "Interest bearing deposits",
        "Noninterest bearing deposits",
        "Uninsured deposits",
        "Average deposits",
        "Deposits in banks",
        "Brokered deposits",
    ],
)
def test_standard_tag_does_not_override_wrong_deposit_label(originals, label):
    ref = next(r for r in POSITIVES if r["metric_code"] == "deposits")
    table = copy.deepcopy(source_table(originals, ref))
    table.grid[ref["row"]][table.label_column] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None
    assert match_metric(label) is None or match_metric(label).code != "deposits"


@pytest.mark.parametrize(
    "header",
    [
        "Allowance",
        "Individually Evaluated for Credit Loss",
        "Average Balance",
        "Commercial loans",
        "Fair value",
        "2020",
    ],
)
def test_total_loan_column_cannot_be_a_component_or_conflicting_year(originals, header):
    ref = next(r for r in POSITIVES if r["label"] == "Total")
    table = copy.deepcopy(source_table(originals, ref))
    for row in range(table.header_rows):
        table.grid[row][ref["col"]] = header
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("ref", POSITIVES)
async def test_committer_rebuilds_banking_boundary(originals, ref, monkeypatch):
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
        AsyncMock(return_value=lambda **fields: gaps.append(fields) or True),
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
    result = await commit_facts(
        session, entity_id=uuid.uuid4(), document_id=doc_id, candidates=[candidate]
    )
    assert result.written == 1 and result.gaps == 0, gaps
    assert facts[0].value_num == Decimal(ref["value"])


@pytest.mark.parametrize("ref", POSITIVES)
def test_p5_consumes_banking_without_unit_or_value_conversion(originals, ref):
    table = source_table(originals, ref)
    rows = source_rows(table, ref["row"], ref["col"])
    rows[0].period_type = "point_in_time"
    rows[0].label = ref["label"]
    fact = qualify_fact(*rows, note_table=table)
    assert fact.value == Decimal(ref["value"])
    assert fact.source.normalization_proof is None
    assert SnapshotFact.model_validate_json(fact.model_dump_json()) == fact


@pytest.mark.parametrize(
    "label",
    [
        "Total loans, net of deferred loan fees",
        "Loans receivable, net of unearned income",
        "Loans held for investment, before allowance for loan losses",
    ],
)
def test_deferred_items_and_before_allowance_are_distinct_from_net_credit_losses(originals, label):
    ref = next(r for r in POSITIVES if r["metric_code"] == "total_loans")
    table = copy.deepcopy(source_table(originals, ref))
    table.grid[ref["row"]][table.label_column] = label
    assert qualify_note(table, ref["row"], ref["col"])[0].value == Decimal(ref["value"])
    assert match_metric(label).code == "total_loans"


@pytest.mark.parametrize("change", ["missing", "width", "date", "unrelated_paragraph", "new_note"])
def test_continuation_needs_original_header_connection_and_visible_date(originals, change):
    from app.facts.note_banking import capture_banking_headers
    from app.ingest.models import BlockData, BlockKind

    ref = next(
        r for r in POSITIVES if r["source"].endswith("bhrb-2024.htm") and r["table_ordinal"] == 62
    )
    parsed = copy.deepcopy(originals(ref["source"]))
    table = next(t for t in parsed.tables if t.ordinal == ref["table_ordinal"])
    proof = table.inline_source_evidence.scope_context["banking_header"]
    assert proof["ordinal"] != table.ordinal
    if change == "missing":
        table.inline_source_evidence.scope_context.pop("banking_header")
    elif change == "width":
        proof["n_cols"] += 1
    elif change == "date":
        proof["introduction"] = proof["introduction"].replace("2023", "2020")
    else:
        index = next(
            i for i, b in enumerate(parsed.blocks) if b.source_table_ordinal == table.ordinal
        )
        parsed.blocks.insert(
            index,
            BlockData(
                block_type=BlockKind.PARA,
                order_index=-1,
                text=(
                    "Note 99 - Other balances (continued)"
                    if change == "new_note"
                    else "The following table describes a different topic."
                ),
            ),
        )
        table.inline_source_evidence.scope_context["banking_header"] = capture_banking_headers(
            parsed
        )[table.ordinal]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_nonempty_trailing_layout_column_breaks_banking_header_inheritance(originals):
    from app.facts.note_banking import capture_banking_headers

    parsed = copy.deepcopy(originals("backend/var/samples/other-b5/tcbk-2024.htm"))
    target = next(t for t in parsed.tables if t.ordinal == 88)
    assert qualify_note(target, 7, 52)[0] is not None
    wider = next(t for t in parsed.tables if t.ordinal == 87)
    assert wider.n_cols > target.n_cols
    wider.grid[3][target.n_cols] = "1"
    target.inline_source_evidence.scope_context["banking_header"] = capture_banking_headers(parsed)[
        88
    ]
    assert qualify_note(target, 7, 52)[0] is None


def test_combined_loan_acl_label_requires_independently_rebuilt_column_boundary():
    concept = "FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLoss"
    assert metric_source_reason("total_loans", "Portfolio loans and related ACL", concept)
    assert (
        metric_source_reason(
            "total_loans",
            "Portfolio loans and related ACL",
            concept,
            {"banking_boundary": "total_loans"},
        )
        is None
    )


def test_real_average_balance_analysis_is_not_a_period_end_statement(originals):
    parsed = originals("backend/var/samples/other-b5/fbnc-2024.htm")
    table = next(t for t in parsed.tables if t.ordinal == 12)
    assert table.statement_kind == "balance_sheet"
    candidates, _ = extract_facts([table], parsed.blocks)
    assert not any(c.metric_code in {"total_loans", "deposits"} for c in candidates)
    assert source_metric_contexts(table)["6"]["banking_period"] == "average"
    mixed = copy.deepcopy(table)
    mixed.spans[1, 0] = (1, 1)
    assert "banking_period" not in source_metric_contexts(mixed).get("6", {})


async def test_persisted_average_source_rejects_forged_period_end_before_duplicates(
    originals, monkeypatch
):
    ref = next(r for r in POSITIVES if r["source"].endswith("fbnc-2024.htm"))
    table = next(t for t in originals(ref["source"]).tables if t.ordinal == 12)
    candidate = replace(
        candidate_at(source_table(originals, ref), ref),
        source_authority="statement",
        source_table_ordinal=12,
        source_cell=(6, 4),
        value=Decimal("8046681"),
        label="Loans",
    )
    metadata = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())["extract_quality"]
    cell = SimpleNamespace(
        cell_id=uuid.uuid4(),
        raw_text="8,046,681",
        norm_text="8,046,681",
        value_num=Decimal("8046681"),
    )
    monkeypatch.setattr(
        "app.facts.committer._load_sources",
        AsyncMock(return_value={(12, 6, 4): (cell, uuid.uuid4())}),
    )
    monkeypatch.setattr("app.facts.committer._load_note_tables", AsyncMock(return_value={}))
    gaps = []
    monkeypatch.setattr(
        "app.facts.committer._gap_writer",
        AsyncMock(return_value=lambda **fields: gaps.append(fields) or True),
    )
    session = SimpleNamespace(
        flush=AsyncMock(),
        add=lambda _: pytest.fail("平均余额不能写入"),
        get=AsyncMock(
            side_effect=[SimpleNamespace(file_hash="test"), SimpleNamespace(cik="811589")]
        ),
        execute=AsyncMock(return_value=SimpleNamespace(all=lambda: [(12, metadata)])),
    )
    report = await commit_facts(
        session, entity_id=uuid.uuid4(), document_id=uuid.uuid4(), candidates=[candidate]
    )
    assert report.gaps == 1 and report.written == report.duplicates == 0
    assert "平均余额" in gaps[0]["reason"]
    assert session.execute.await_count == 1


def test_bare_bank_total_requires_original_topic(originals):
    ref = next(
        r for r in POSITIVES if r["source"].endswith("cznc-2024.htm") and r["table_ordinal"] == 114
    )
    table = copy.deepcopy(source_table(originals, ref))
    evidence = table.inline_source_evidence
    evidence.scope_context["banking_header"]["introduction"] = "A different topic."
    for block in evidence.scope_context["blocks"]:
        if block["kind"] != "table":
            block["text"] = "A different topic."
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_substantive_table_breaks_continuation_even_without_bound_amounts(originals):
    from app.facts.note_banking import capture_banking_headers

    parsed = copy.deepcopy(originals("backend/var/samples/other-b5/amal-2024.htm"))
    furniture = next(t for t in parsed.tables if t.ordinal == 78)
    furniture.grid[1][0] = "Other balances"
    target = next(t for t in parsed.tables if t.ordinal == 79)
    target.inline_source_evidence.scope_context["banking_header"] = capture_banking_headers(parsed)[
        79
    ]
    assert qualify_note(target, 34, 25)[0] is None


@pytest.mark.parametrize("heading", ["Commercial loans", "Pass loans", "Deposits", ""])
def test_subtotal_cannot_borrow_full_loan_topic_from_another_region(originals, heading):
    table = copy.deepcopy(
        next(
            t
            for t in originals("backend/var/samples/other-b5/opbk-2024.htm").tables
            if t.ordinal == 79
        )
    )
    assert qualify_note(table, 52, 55)[0] is not None
    table.grid[47][0] = heading
    assert qualify_note(table, 52, 55)[0] is None


@pytest.mark.parametrize("header", ["Unpaid Principal", "Difference", "Fair value"])
def test_amortized_cost_total_cannot_use_competing_amount_column(originals, header):
    table = copy.deepcopy(
        next(
            t
            for t in originals("backend/var/samples/other-b5/nrim-2024.htm").tables
            if t.ordinal == 65
        )
    )
    assert qualify_note(table, 16, 3)[0] is not None
    table.grid[2][3] = header
    assert qualify_note(table, 16, 3)[0] is None

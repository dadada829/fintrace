"""B3 冻结真实财报参考；开发资格、持久复查和拒绝边界分别验证。"""

import copy
import json
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.committer import _existing_source_rejection, _load_note_tables, commit_facts
from app.facts.extractor import extract_facts
from app.facts.note_durations import DURATION_METRICS, expense_source_sign_conflict
from app.facts.note_semantics import (
    _annual_sources,
    extract_note_table,
    note_candidate_reason,
    qualify_note,
)
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.normalize import detect_currency, parse_number
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-04-other-b3-evidence/development"
REFERENCES = json.loads((BASE / "independent-expected.json").read_bytes())["references"]
POSITIVES = [ref for ref in REFERENCES if ref["expected_qualified"]]


@pytest.fixture(scope="module")
def originals():
    @lru_cache(maxsize=9)
    def load(path):
        return parse_html_filing((ROOT / path).read_bytes())

    return load


def source_table(originals, ref):
    return next(t for t in originals(ref["source"]).tables if t.ordinal == ref["table_ordinal"])


@pytest.mark.parametrize("ref", REFERENCES)
def test_frozen_financial_duration_references(originals, ref):
    value, reason = qualify_note(source_table(originals, ref), ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None and value is not None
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


async def restore_table(table):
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
    return (await _load_note_tables(session, doc_id, {table.ordinal}))[table.ordinal]


@pytest.mark.parametrize("ref", POSITIVES)
async def test_duration_identity_and_display_sign_survive_persistence(originals, ref):
    table = source_table(originals, ref)
    restored = await restore_table(table)
    assert not restored.cell_concepts
    expected = qualify_note(table, ref["row"], ref["col"])
    assert expected[0] is not None
    assert qualify_note(restored, ref["row"], ref["col"]) == expected
    assert restored.grid[ref["row"]][ref["col"]] == table.grid[ref["row"]][ref["col"]]
    candidate = next(
        c
        for c in extract_note_table(restored).candidates
        if c.source_cell == (ref["row"], ref["col"])
    )
    assert candidate.value == Decimal(ref["value"])


@pytest.mark.parametrize("ref", POSITIVES)
def test_duration_candidate_cannot_change_identity_or_authority(originals, ref):
    table = source_table(originals, ref)
    candidate = next(
        c for c in extract_note_table(table).candidates if c.source_cell == (ref["row"], ref["col"])
    )
    evidence = table.inline_source_evidence
    identity = {"entity_cik": evidence.scope_context["cik"], "source_hash": evidence.source_sha256}
    assert note_candidate_reason(table, candidate, **identity) is None
    changes = [
        {"metric_code": metric} for metric in DURATION_METRICS if metric != candidate.metric_code
    ]
    changes += [
        {"source_authority": "statement"},
        {"source_format": "xbrl"},
        {"period_start": date(2024, 1, 1)},
        {"value": -candidate.value},
        {"scale": 1},
    ]
    for change in changes:
        if all(getattr(candidate, key) == value for key, value in change.items()):
            continue
        assert note_candidate_reason(table, replace(candidate, **change), **identity) is not None


@pytest.fixture
def expense_table(originals):
    ref = next(r for r in POSITIVES if r["metric_code"] == "research_and_development")
    return copy.deepcopy(source_table(originals, ref)), ref


@pytest.mark.parametrize(
    "label",
    [
        "Capitalized research and development",
        "Research and development stock-based compensation",
        "Research and development excluding acquired technology",
        "Research and development cash paid",
    ],
)
def test_standard_expense_tag_does_not_override_partial_label(expense_table, label):
    table, ref = expense_table
    table.grid[ref["row"]][table.label_column] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("period", ["Three months ended", "Nine months ended", "Year to date"])
def test_annual_primary_cannot_override_explicit_interim_header(expense_table, period):
    table, ref = expense_table
    assert table.inline_source_evidence.scope_context["annual_sources"]
    table.grid[0][ref["col"]] = period
    assert qualify_note(table, ref["row"], ref["col"])[1] == "period_conflict"


def test_full_year_header_cannot_override_quarter_context(expense_table):
    table, ref = expense_table
    evidence = table.inline_source_evidence
    attrs = dict(evidence.cells[ref["row"], ref["col"]][0]["attributes"])

    def shorten(node):
        if node["tag"].split(":")[-1] == "startdate":
            node["text"] = "2024-03-01"
        for child in node.get("children", []):
            shorten(child)

    shorten(evidence.contexts[attrs["contextref"]][0])
    assert qualify_note(table, ref["row"], ref["col"])[1] == "period_conflict"


def test_original_negative_expense_is_preserved(expense_table):
    table, ref = expense_table
    binding = table.inline_source_evidence.cells[ref["row"], ref["col"]][0]
    binding["attributes"].append(("sign", "-"))
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value.value == -Decimal(ref["value"])


@pytest.mark.parametrize("signed", [False, True])
def test_income_sign_is_never_normalized_as_expense(originals, signed):
    ref = next(r for r in POSITIVES if r["metric_code"] == "interest_income")
    table = copy.deepcopy(source_table(originals, ref))
    table.grid[ref["row"]][ref["col"]] = f"({ref['value']})"
    if signed:
        table.inline_source_evidence.cells[ref["row"], ref["col"]][0]["attributes"].append(
            ("sign", "-")
        )
    value, reason = qualify_note(table, ref["row"], ref["col"])
    if signed:
        assert reason is None and value.value == -Decimal(ref["value"])
    else:
        assert value is None and reason == "value_mismatch"


@pytest.mark.parametrize("currency", ["Europe", "European sales", "Neurotechnology"])
def test_geography_and_words_are_not_eur_currency_codes(currency):
    assert detect_currency(currency) is None
    assert detect_currency("(EUR in millions)") == "EUR"


@pytest.mark.parametrize("name", ["orcl-2024.htm", "aapl-10k.htm", "cat-2024.htm"])
def test_duration_snapshot_keeps_original_proofs(originals, name):
    refs = [r for r in POSITIVES if Path(r["source"]).name == name]
    restored = restore_source(*freeze_source(originals(refs[0]["source"])))
    tables = {t.ordinal: t for t in restored.tables}
    for ref in refs:
        value, reason = qualify_note(tables[ref["table_ordinal"]], ref["row"], ref["col"])
        assert reason is None and value.value == Decimal(ref["value"])


@pytest.mark.parametrize("name", ["cat-2024.htm", "shw-2024.htm"])
@pytest.mark.parametrize("change", ["missing", "title", "quarter", "entity", "date", "column"])
def test_bare_year_duration_requires_original_annual_proof(originals, name, change):
    ref = next(
        r for r in POSITIVES if Path(r["source"]).name == name and r["table_ordinal"] in {136, 77}
    )
    table = copy.deepcopy(source_table(originals, ref))
    scope = table.inline_source_evidence.scope_context
    assert scope["annual_sources"]
    # 源附注与主表可能共享同一个 context；此处仅破坏补证，不改目标原格。
    scope["annual_sources"] = copy.deepcopy(scope["annual_sources"])
    if change == "missing":
        scope.pop("annual_sources")
    for source in scope.get("annual_sources", []):
        if change == "title":
            source["title"] = "Parent company statements of income"
        if change == "quarter":
            source["grid"] = [
                [
                    cell.replace("Years Ended", "Three Months Ended").replace(
                        "Year Ended", "Three Months Ended"
                    )
                    if cell
                    else cell
                    for cell in row
                ]
                for row in source["grid"]
            ]
        if change == "column":
            source["grid"] = [
                [cell.replace("2024", "2020") if cell else cell for cell in row]
                for row in source["grid"]
            ]

        def mutate(node):
            local = node["tag"].split(":")[-1]
            if change == "entity" and local == "identifier":
                node["text"] = "999999"
            if change == "date" and local == "startdate":
                node["text"] = "2024-04-01"
            for child in node.get("children", []):
                mutate(child)

        for contexts in source["contexts"].values():
            for context in contexts:
                mutate(context)
    assert qualify_note(table, ref["row"], ref["col"])[1] == "period_conflict"


@pytest.mark.parametrize(
    "title",
    [
        "See STATEMENTS OF CONSOLIDATED INCOME",
        "Parent company STATEMENTS OF CONSOLIDATED INCOME",
        "Notes to STATEMENTS OF CONSOLIDATED INCOME",
    ],
)
def test_annual_source_title_cannot_be_a_narrative_reference(originals, title):
    parsed = originals("backend/var/samples/other-b23/shw-2024.htm")
    source = next(t for t in parsed.tables if t.ordinal == 24)
    index = next(i for i, b in enumerate(parsed.blocks) if b.source_table_ordinal == 24)
    blocks = [replace(parsed.blocks[index - 1], text=title), parsed.blocks[index]]
    assert _annual_sources(SimpleNamespace(tables=[source], blocks=blocks)) == []


@pytest.mark.parametrize("forged", [False, True])
async def test_committer_checks_raw_negative_expense_before_duplicate(
    expense_table, monkeypatch, forged
):
    table, ref = expense_table
    table = await restore_table(table)
    candidate = next(
        c for c in extract_note_table(table).candidates if c.source_cell == (ref["row"], ref["col"])
    )
    evidence = table.inline_source_evidence
    doc_id = uuid.uuid4()
    metadata = build_table_row(table, table_id=uuid.uuid4(), doc_id=doc_id)["extract_quality"]
    raw = table.grid[ref["row"]][ref["col"]]
    assert parse_number(raw) == -candidate.value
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
    gaps = []

    def add_gap(**fields):
        gaps.append(fields)
        return True

    monkeypatch.setattr("app.facts.committer._gap_writer", AsyncMock(return_value=add_gap))
    existing = SimpleNamespace(
        currency=candidate.currency,
        period_type=candidate.period_type.value,
        period_start=candidate.period_start,
        value_num=candidate.value,
        source_authority="statement",
        source_format="html_table",
        extractor="rule",
    )
    session = SimpleNamespace(
        flush=AsyncMock(),
        get=AsyncMock(
            side_effect=[
                SimpleNamespace(file_hash=evidence.source_sha256),
                SimpleNamespace(cik=evidence.scope_context["cik"]),
            ]
        ),
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(all=lambda: [(table.ordinal, metadata)]),
                SimpleNamespace(scalar_one_or_none=lambda: existing),
            ]
        ),
    )
    if forged:
        candidate = replace(candidate, value=-candidate.value)
    report = await commit_facts(
        session, entity_id=uuid.uuid4(), document_id=doc_id, candidates=[candidate]
    )
    assert report.written == 0
    assert report.duplicates == (0 if forged else 1)
    assert report.gaps == (1 if forged else 0)
    assert session.execute.await_count == (1 if forged else 2)


@pytest.fixture
def oracle_negative_primary(originals):
    parsed = originals("backend/var/samples/p3-public-source-completion-v1/orcl-2024.htm")
    for table in parsed.tables:
        if table.statement_kind.value != "income_statement":
            continue
        for (row, col), bindings in table.inline_source_evidence.cells.items():
            if expense_source_sign_conflict(
                "interest_expense", parse_number(table.grid[row][col]), bindings
            ):
                return copy.deepcopy(table), row, col
    pytest.fail("真实主表负展示费用原格缺失")


def test_primary_display_deduction_cannot_block_qualified_note(originals):
    parsed = originals("backend/var/samples/p3-public-source-completion-v1/orcl-2024.htm")
    candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
    expenses = [c for c in candidates if c.metric_code == "interest_expense"]
    assert expenses and all(c.value > 0 for c in expenses)
    assert {c.value for c in expenses if c.source_authority == "note"} == {
        Decimal("3514"),
        Decimal("3505"),
        Decimal("2755"),
    }
    assert any("费用负展示值" in gap.reason for gap in gaps)


@pytest.mark.parametrize("change", ["signed", "hidden", "namespace", "multiple", "magnitude"])
def test_expense_sign_conflict_requires_original_positive_binding(oracle_negative_primary, change):
    table, row, col = oracle_negative_primary
    bindings = table.inline_source_evidence.cells[row, col]
    visible = parse_number(table.grid[row][col])
    assert expense_source_sign_conflict("interest_expense", visible, bindings)
    binding = bindings[0]
    if change == "signed":
        binding["attributes"].append(("sign", "-"))
    elif change == "hidden":
        binding["hidden"] = True
    elif change == "namespace":
        binding["namespaces"]["us-gaap"] = "https://example.test/unsupported"
    elif change == "multiple":
        bindings.append(copy.deepcopy(binding))
    else:
        binding["text"] = "1"
    assert not expense_source_sign_conflict("interest_expense", visible, bindings)
    assert not expense_source_sign_conflict("interest_income", visible, bindings)


@pytest.mark.parametrize("signed", [False, True])
async def test_existing_primary_is_invalid_only_with_positive_raw_expense(
    oracle_negative_primary, signed
):
    table, row, col = oracle_negative_primary
    if signed:
        table.inline_source_evidence.cells[row, col][0]["attributes"].append(("sign", "-"))
    metadata = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())["extract_quality"]
    cell = SimpleNamespace(row_idx=row, col_idx=col, norm_text=table.grid[row][col])
    record = SimpleNamespace(ordinal=table.ordinal, extract_quality=metadata)
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(first=lambda: (record, cell)))
    )
    existing = SimpleNamespace(
        source_cell_id=uuid.uuid4(),
        metric_code="interest_expense",
        value_num=parse_number(table.grid[row][col]),
    )
    reason = await _existing_source_rejection(session, existing, uuid.uuid4(), set())
    assert (reason is None) == signed


@pytest.mark.parametrize("forged_positive", [False, True])
async def test_committer_rejects_primary_display_sign_before_duplicate(
    originals, oracle_negative_primary, monkeypatch, forged_positive
):
    table, row, col = oracle_negative_primary
    ref = next(
        r for r in POSITIVES if r["metric_code"] == "interest_expense" and "orcl" in r["source"]
    )
    candidate = next(
        c
        for c in extract_note_table(source_table(originals, ref)).candidates
        if c.source_cell == (ref["row"], ref["col"])
    )
    raw_value = parse_number(table.grid[row][col])
    candidate = replace(
        candidate,
        source_table_ordinal=table.ordinal,
        source_cell=(row, col),
        source_authority="statement",
        value=-raw_value if forged_positive else raw_value,
    )
    metadata = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())["extract_quality"]
    cell = SimpleNamespace(
        cell_id=uuid.uuid4(), norm_text=table.grid[row][col], value_num=raw_value
    )
    monkeypatch.setattr(
        "app.facts.committer._load_sources",
        AsyncMock(return_value={(table.ordinal, row, col): (cell, uuid.uuid4())}),
    )
    monkeypatch.setattr("app.facts.committer._load_note_tables", AsyncMock(return_value={}))
    gaps = []
    monkeypatch.setattr(
        "app.facts.committer._gap_writer",
        AsyncMock(return_value=lambda **x: gaps.append(x) or True),
    )
    session = SimpleNamespace(
        flush=AsyncMock(),
        execute=AsyncMock(return_value=SimpleNamespace(all=lambda: [(table.ordinal, metadata)])),
    )
    report = await commit_facts(
        session, entity_id=uuid.uuid4(), document_id=uuid.uuid4(), candidates=[candidate]
    )
    assert report.written == report.duplicates == 0 and report.gaps == 1
    assert session.execute.await_count == 1
    assert "费用负展示值" in gaps[0]["reason"]

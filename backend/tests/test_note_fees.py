"""B5.2 手续费三口径：冻结原件、组成边界、括号支出与持久证明。"""

import copy
import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

import pytest

from app.diligence.note_values import freeze_note_value, qualified_note_value
from app.facts.extractor import extract_facts
from app.facts.note_fees import FEE_EXPENSE_METRIC, FEE_METRICS
from app.facts.note_semantics import qualify_note
from app.facts.source_semantics import metric_source_reason
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.models import Extractor, PageData, ParseResult, SourceKind
from app.ingest.parser import parse_html_filing

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-07-other-b5-evidence"
DEVELOPMENT = json.loads((BASE / "b52-fees-development-expected-v1.json").read_bytes())[
    "references"
]
for batch in (
    "b52-fees-independent-a",
    "b52-fees-independent-b",
    "b52-fees-independent-c",
    "b52-fees-independent-d",
    "b52-fees-independent-e-recovered",
    "b52-fees-independent-g",
    "b52-fees-independent-h",
    "b52-fees-independent-i",
    "b52-fees-independent-l",
    "b52-fees-independent-m",
    "b52-fees-independent-o",
    "b52-fees-independent-p",
    "b52-fees-independent-q",
    "b52-fees-independent-s",
    "b52-fees-independent-z",
):
    folder = BASE / batch
    moved = {
        cik
        for transition in folder.glob("role-transition-v*.json")
        for cik in json.loads(transition.read_bytes())["issuer_ciks"]
    }
    sources = {
        s["path"]
        for s in json.loads((folder / "registration.json").read_bytes())["independent_sources"]
        if s["cik"] in moved
    }
    expected_name = {
        "b52-fees-independent-b": "independent-expected-v2.json",
        "b52-fees-independent-z": "anchor-expected-v1.json",
    }.get(batch, "independent-expected.json")
    DEVELOPMENT += [
        ref
        for ref in json.loads((folder / expected_name).read_bytes())["references"]
        if ref["source"] in sources
    ]


@lru_cache(maxsize=3)
def original(path):
    return parse_html_filing((ROOT / path).read_bytes())


def source_table(ref):
    return next(t for t in original(ref["source"]).tables if t.ordinal == ref["table_ordinal"])


def reference(ticker, metric, *, year=2024):
    return next(
        ref
        for ref in DEVELOPMENT
        if ref["expected_qualified"]
        and ref["source"].endswith(f"/{ticker}-2024.htm")
        and ref["metric_code"] == metric
        and ref["period_end"] == f"{year}-12-31"
    )


@pytest.mark.parametrize("ref", DEVELOPMENT)
def test_frozen_original_fees(ref):
    value, reason = qualify_note(source_table(ref), ref["row"], ref["col"])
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


@pytest.mark.parametrize(
    ("original_text", "replacement"),
    [
        ("ended December 31, 2024", "ended November 30, 2024"),
        ("ended December 31, 2024", "ended December 31, 2025"),
        ("Total cost of revenue, sales and marketing", "Total sales and marketing"),
    ],
)
def test_nature_expense_requires_local_annual_and_cost_scope(original_text, replacement):
    ref = next(
        r
        for r in DEVELOPMENT
        if r["source"].endswith("/z-000162828025018568-1.htm")
        and r["expected_qualified"]
        and r["period_end"] == "2024-12-31"
    )
    table = copy.deepcopy(source_table(ref))
    blocks = table.inline_source_evidence.scope_context["blocks"]
    table_index = next(i for i, block in enumerate(blocks) if block["ordinal"] == table.ordinal)
    nearby = blocks[table_index - 1 : table_index + 2]
    block = next(block for block in nearby if original_text in (block["text"] or ""))
    block["text"] = block["text"].replace(original_text, replacement)
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_dated_fee_total_requires_matching_group_statement():
    ref = reference("aeg", "fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    scope = table.inline_source_evidence.scope_context
    scope["fee_primary_sources"] = []
    scope["annual_sources"] = []
    assert qualify_note(table, ref["row"], ref["col"]) == (None, "unsupported_type")


def test_net_expense_caption_requires_negative_original_binding():
    ref = reference("sek", "net_fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    binding = table.inline_source_evidence.cells[ref["row"], ref["col"]][0]
    binding["attributes"] = [
        (name, value) for name, value in binding["attributes"] if name != "sign"
    ]
    assert qualify_note(table, ref["row"], ref["col"]) == (None, "unsupported_type")


def test_total_with_currency_multiplier_requires_matching_group_statement():
    ref = reference("lbk-audited", "net_fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    scope = table.inline_source_evidence.scope_context
    scope["fee_primary_sources"] = []
    scope["annual_sources"] = []
    assert qualify_note(table, ref["row"], ref["col"]) == (None, "unsupported_type")


@pytest.mark.parametrize(
    "caption", ["Segment information for the year ended 30 December 2024 :", "Unrelated section"]
)
def test_segment_note_requires_its_original_annual_caption(caption):
    ref = reference("marex", "net_fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    scope = table.inline_source_evidence.scope_context
    block = next(
        block
        for block in scope["blocks"]
        if block["text"] == "Segment information for the year ended 31 December 2024 :"
    )
    block["text"] = caption
    assert qualify_note(table, ref["row"], ref["col"]) == (None, "period_conflict")


def test_rounded_selected_income_does_not_compete_with_original_fee_total():
    ref = reference("nu", "fee_commission_income")
    parsed = original(ref["source"])
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    amounts = {
        (candidate.source_authority, candidate.value, candidate.scale)
        for candidate in candidates
        if candidate.metric_code == ref["metric_code"]
        and candidate.period_end is not None
        and candidate.period_end.isoformat() == ref["period_end"]
    }
    assert amounts == {
        ("statement", Decimal(ref["value"]), ref["scale"]),
        ("note", Decimal(ref["value"]), ref["scale"]),
    }


def test_reported_net_is_independent_of_rounded_income_and_expense():
    values = {}
    for metric in FEE_METRICS:
        ref = reference("db", metric, year=2023)
        values[metric] = qualify_note(source_table(ref), ref["row"], ref["col"])[0].value
    assert values["fee_commission_income"] == Decimal(11657)
    assert values["fee_commission_expense"] == Decimal(2452)
    assert values["net_fee_commission_income"] == Decimal(9206)
    assert values["fee_commission_income"] - values["fee_commission_expense"] == Decimal(9205)


def test_parenthesized_expense_replays_without_parser_caches():
    ref = reference("db", FEE_EXPENSE_METRIC)
    table = copy.deepcopy(source_table(ref))
    table.cell_concepts.clear()
    table.cell_currencies.clear()
    table.cell_periods.clear()
    table.cell_context_refs.clear()
    table.cell_dimensions.clear()
    table.cell_unit_refs.clear()
    parsed = ParseResult(
        source_kind=SourceKind.HTML_FILING,
        extractor=Extractor.HTML_TABLE,
        pages=[PageData(page_no=0, tables=[table])],
    )
    restored = restore_source(*freeze_source(parsed)).tables[0]
    value, reason = qualify_note(restored, ref["row"], ref["col"])
    assert reason is None and value.value == Decimal(ref["value"])
    raw = restored.raw_text_at(ref["row"], ref["col"])
    assert raw.strip().startswith("(") and raw.strip().endswith(")")
    proof, digest = freeze_note_value(
        restored, ref["row"], ref["col"], raw, proof_version="p5-b52-fee-expense-v1"
    )
    args = (
        proof,
        digest,
        restored.inline_source_evidence.source_sha256,
        restored.ordinal,
        ref["row"],
        ref["col"],
        raw,
    )
    assert qualified_note_value(*args, proof_version="p5-b52-fee-expense-v1") == value
    for old in ("p5-b3-note-value-v2", "p5-b4-note-zero-v1"):
        with pytest.raises(ValueError):
            qualified_note_value(*args, proof_version=old)


@pytest.mark.parametrize(
    "change", ["component", "interim", "wrong_year", "missing_section", "wrong_issuer"]
)
def test_original_fee_evidence_cannot_be_replaced_by_a_claim(change):
    ref = reference("db", "fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    scope = table.inline_source_evidence.scope_context
    if change == "component":
        table.grid[ref["row"]][0] = "Fee and commission income in scope of IFRS 15"
    elif change == "interim":
        table.grid[0][2] = "Six months ended Dec 31,2024"
    elif change == "wrong_year":
        table.grid[0][2] = "Dec 31,2021"
    elif change == "missing_section":
        scope["blocks"] = [b for b in scope["blocks"] if b["ordinal"] != table.ordinal]
    else:
        scope["cik"] = "1"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_unnamed_final_total_requires_its_current_fee_note():
    ref = reference("san", "fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    scope = table.inline_source_evidence.scope_context
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    index = next(i for i, b in enumerate(scope["blocks"]) if b["ordinal"] == table.ordinal)
    scope["blocks"].insert(
        index, {"kind": "para", "order": -1, "ordinal": None, "text": "42. Other income"}
    )
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_unnamed_total_is_last_amount_in_its_original_region():
    ref = reference("kb", "fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    table.grid[ref["row"] + 1] = list(table.grid[ref["row"]])
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["year", "total_column"])
def test_later_original_year_header_controls_its_fee_total(change):
    ref = reference("itub", "fee_commission_income", year=2022)
    table = copy.deepcopy(source_table(ref))
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    if change == "year":
        table.grid[5][8] = "01/01 to 12/31/2021"
    else:
        table.grid[6][10] = "Abroad"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_segment_net_total_needs_independent_original_primary_amount():
    ref = next(
        r
        for r in DEVELOPMENT
        if r["expected_qualified"]
        and r["source"].endswith("shg-2024.htm")
        and r["table_ordinal"] == 1301
    )
    table = copy.deepcopy(source_table(ref))
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    table.inline_source_evidence.scope_context["fee_primary_sources"] = []
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_service_fee_revenue_does_not_become_net_fee_income():
    ref = reference("intr", "fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value.metric_code == "fee_commission_income"
    table.inline_source_evidence.scope_context["fee_primary_sources"] = []
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_caption_total_net_requires_independent_primary_original():
    ref = reference("kspi", "net_fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value.value == Decimal(ref["value"])
    scope = table.inline_source_evidence.scope_context
    scope["annual_sources"] = []
    scope["fee_primary_sources"] = []
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_service_fee_segment_column_cannot_become_group_total():
    ref = reference("supv", "fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    table.grid[1][ref["col"]] = "Insurance"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_bare_net_total_needs_complete_original_trio():
    ref = reference("blx", "net_fee_commission_income")
    table = copy.deepcopy(source_table(ref))
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value.value == Decimal(ref["value"])
    expense = reference("blx", "fee_commission_expense")
    table.grid[expense["row"]][0] = "Of which: distribution fees"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("code", FEE_METRICS)
def test_fee_metric_identities_are_not_interchangeable(code):
    for concept, label, correct in [
        ("FeeAndCommissionIncome", "Fee and commission income", "fee_commission_income"),
        ("FeeAndCommissionExpense", "Fee and commission expense", "fee_commission_expense"),
        (
            "FeeAndCommissionIncomeExpense",
            "Net fee and commission income",
            "net_fee_commission_income",
        ),
    ]:
        assert bool(metric_source_reason(code, label, concept)) == (code != correct)

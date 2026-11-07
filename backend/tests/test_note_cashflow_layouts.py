"""B4 追加真实来源：完整行名、金额列与年度行的持久回放。"""

import copy
import gzip
import json
from functools import lru_cache
from pathlib import Path

import pytest

from app.facts.note_semantics import qualify_note
from app.ingest.parser import parse_html_filing
from tests.test_note_cashflows import BASE, ROOT
from tests.test_note_durations import restore_table


def expected_references(batch):
    filename = {
        "independent-c": "independent-expected-v2.json.gz",
        "independent-u": "independent-expected-v2.json",
    }.get(batch, "independent-expected.json")
    raw = (BASE / batch / filename).read_bytes()
    return json.loads(gzip.decompress(raw) if filename.endswith(".gz") else raw)["references"]


REFERENCES = [
    r
    for batch in (
        "independent-c",
        "independent-d",
        "independent-f",
        "independent-g",
        "independent-h",
        "independent-j",
        "independent-k",
        "independent-l",
        "independent-m",
        "independent-o",
        "independent-p",
        "independent-q",
        "independent-s",
        "independent-u",
        "independent-w",
    )
    for r in expected_references(batch)
]
PAYMENT_CONCEPTS = {
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsOfDividends",
    "PaymentsForRepurchaseOfCommonStock",
}
INVENTORY = [
    r
    for batch in (
        "independent-c",
        "independent-d",
        "independent-f",
        "independent-g",
        "independent-h",
        "independent-j",
        "independent-k",
        "independent-l",
        "independent-m",
        "independent-o",
        "independent-p",
        "independent-q",
        "independent-s",
        "independent-u",
        "independent-w",
    )
    for r in json.loads(
        gzip.decompress((BASE / batch / "source-inventory-v1.json.gz").read_bytes())
    )["rows"]
]
PAYMENT_CELLS = {
    (r["source"], r["table_ordinal"], r["row"], r["col"])
    for r in INVENTORY
    if r["concept"] in PAYMENT_CONCEPTS
}
REFERENCES = [
    r for r in REFERENCES if (r["source"], r["table_ordinal"], r["row"], r["col"]) in PAYMENT_CELLS
]


@pytest.fixture(scope="module")
def originals():
    @lru_cache(maxsize=2)
    def load(path):
        return {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}

    return load


@pytest.mark.parametrize(
    "ref",
    REFERENCES,
    ids=lambda r: f"{Path(r['source']).stem}-{r['table_ordinal']}-{r['row']}-{r['col']}",
)
async def test_original_cashflow_layout_and_persisted_replay(originals, ref):
    table = originals(ref["source"])[ref["table_ordinal"]]
    value, reason = qualify_note(table, ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None
    assert (
        value.metric_code,
        str(value.value),
        value.period_start.isoformat(),
        value.period_end.isoformat(),
        value.unit,
        value.scale,
        value.currency,
    ) == tuple(
        ref[k]
        for k in (
            "metric_code",
            "value",
            "period_start",
            "period_end",
            "unit",
            "scale",
            "currency",
        )
    )
    restored = await restore_table(table)
    assert not restored.cell_concepts
    assert qualify_note(restored, ref["row"], ref["col"]) == (value, None)


@pytest.mark.parametrize(
    "declaration",
    [
        "for the years ended December 31, 2023, 2022 and 2021",
        "for the years ended June 30, 2024, 2023 and 2022",
        "for the three months ended December 31, 2024, 2023 and 2022",
    ],
)
def test_spanning_annual_payment_declaration_preserves_column_year_and_end_day(
    originals, declaration
):
    ref = next(
        r
        for r in REFERENCES
        if r["expected_qualified"] and "/prk-" in r["source"] and r["col"] == 6
    )
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[3][0] = declaration
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["missing", "quarterly"])
def test_year_only_payment_needs_original_full_group_annual_statement(originals, change):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/sptn-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    sources = table.inline_source_evidence.scope_context["annual_sources"]
    if change == "missing":
        sources.clear()
    else:
        for source in sources:
            source["title"] = "Consolidated quarterly statements of earnings"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("heading", ["Quantity", "Year"])
def test_payment_label_only_skips_original_note_reference_column(originals, heading):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/futu-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[2][2] = heading
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["missing_header", "extra_amount", "conflicting_year"])
def test_padded_cashflow_continuation_keeps_original_year_and_amount_columns(originals, change):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/nxpi-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    if change == "missing_header":
        table.inline_source_evidence.scope_context.pop("duration_header", None)
    elif change == "extra_amount":
        table.grid[ref["row"]][18] = "1"
    else:
        table.grid[2][ref["col"]] = "2023"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "label",
    [
        "Dividends declared to common shareholders",
        "Dividends payable to common shareholders",
        "Cash dividends paid on common stock",
        "Cash dividends paid on preferred stock",
    ],
)
def test_paid_dividend_total_cannot_be_declaration_payable_or_component(originals, label):
    ref = next(
        r
        for r in REFERENCES
        if r["expected_qualified"]
        and "/ebc-" in r["source"]
        and r["metric_code"] == "cash_dividends_paid"
    )
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[ref["row"]][0] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "declaration", ["", "For the Three Months Ended December 31", "For the Years Ended June 30"]
)
def test_cashflow_paragraph_requires_original_full_annual_month_day(originals, declaration):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/ava-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    for block in table.inline_source_evidence.scope_context["blocks"]:
        if block["text"] == "For the Years Ended December 31":
            block["text"] = declaration
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("title", ["Remaining capital expenditure commitments", "Noncash payments"])
def test_group_payment_concept_cannot_override_nonpayment_context(originals, title):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/imkta-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.title = title
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("year", ["2021", "2023 and 2024", "Three months ended 2024"])
@pytest.mark.parametrize("ticker", ["jnpr", "lea"])
def test_cash_column_cannot_borrow_year_from_its_binding(originals, year, ticker):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and f"/{ticker}-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    # 原表按行列举 Year，金额标签在列头；改动可见年份而不改 context。
    year_col = next(c for c, text in enumerate(table.grid[ref["row"]]) if text == "2024")
    table.grid[ref["row"]][year_col] = year
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "header",
    ["For the year ended June 30,", "For the three months ended December 31,"],
)
def test_year_row_cash_payment_preserves_original_period_declaration(originals, header):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/lea-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[1][0] = header
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "header", ["Aggregate Repurchases (1)", "Number of Shares", "Average Price per Share (1)"]
)
def test_repurchase_transaction_and_share_columns_cannot_be_cash_payment(originals, header):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/lea-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[1][9] = header
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("label", ["Segment Totals", "Injection molded plastic parts"])
def test_payment_metric_column_needs_explicit_group_total_row(originals, label):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/dswl-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[ref["row"]][0] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_recipient_wording_does_not_promote_common_stock_dividend_component(originals):
    ref = next(
        r
        for r in REFERENCES
        if r["expected_qualified"]
        and "/belfb-" in r["source"]
        and r["metric_code"] == "cash_dividends_paid"
    )
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    binding = table.inline_source_evidence.cells[(ref["row"], ref["col"])][0]
    binding["attributes"] = [
        (key, "us-gaap:PaymentsOfDividendsCommonStock" if key == "name" else value)
        for key, value in binding["attributes"]
    ]
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "section",
    ["", "Three months ended October 31, 2023:", "Year ended October 30, 2023:"],
)
def test_payment_section_requires_its_original_complete_annual_date(originals, section):
    ref = next(
        r
        for r in REFERENCES
        if r["expected_qualified"] and "/hei-" in r["source"] and r["period_end"] == "2023-10-31"
    )
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[10][0] = section
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_payment_section_cannot_override_conflicting_original_column_year(originals):
    ref = next(
        r
        for r in REFERENCES
        if r["expected_qualified"] and "/hei-" in r["source"] and r["period_end"] == "2023-10-31"
    )
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    table.grid[2][24] += " 2024"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize(
    "label", ["Dividends payable", "Dividends declared", "Dividends per share"]
)
def test_cash_column_needs_original_paid_dividend_topic(originals, label):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/jnpr-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    for line in table.grid[: table.header_rows]:
        for col, text in enumerate(line):
            if text == "Dividends":
                line[col] = label
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


@pytest.mark.parametrize("change", ["missing", "interim", "different_day"])
def test_cashflow_continuation_needs_its_original_annual_header(originals, change):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/intu-" in r["source"])
    table = copy.deepcopy(originals(ref["source"])[ref["table_ordinal"]])
    proof = table.inline_source_evidence.scope_context["duration_header"]
    if change == "missing":
        table.inline_source_evidence.scope_context["duration_header"] = None
    else:
        for line in proof["grid"]:
            for col, text in enumerate(line):
                if text and "Twelve Months Ended" in text:
                    line[col] = text.replace(
                        "Twelve Months" if change == "interim" else "July 31",
                        "Three Months" if change == "interim" else "June 30",
                    )
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_combined_filing_cashflow_table_cannot_bind_the_other_registrant(originals):
    ref = next(r for r in REFERENCES if r["expected_qualified"] and "/hun-" in r["source"])
    table = originals(ref["source"])[ref["table_ordinal"]]
    assert qualify_note(table, ref["row"], ref["col"], entity_cik="1307954")[0] is not None
    assert qualify_note(table, ref["row"], ref["col"], entity_cik="1089748")[1] == "entity_mismatch"


@pytest.mark.parametrize(
    "source,ordinal,kind",
    [
        ("backend/var/samples/other-b4/pep-2024.htm", 33, "cash_flow"),
        ("backend/var/samples/other-b4/mcd-2024.htm", 39, "income_statement"),
    ],
)
def test_original_financial_chapter_sequence_ends_mda(originals, source, ordinal, kind):
    table = originals(source)[ordinal]
    assert table.statement_kind.value == kind and table.source_authority == "statement"
    if source.endswith("mcd-2024.htm"):
        assert originals(source)[10].source_authority == "mda"

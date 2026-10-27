"""已曝光Chevron/Rubrik原件：实体维度准入与非公历PDF日期。"""

import copy
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.facts.source_snapshot import restore_source
from app.ingest.inline_xbrl import annotate_inline_context
from app.ingest.pdf_context import annotate_pdf_context


@pytest.fixture
def originals():
    data = json.loads(
        (Path(__file__).parent / "fixtures/p2/upload-scope-date-regression.json").read_bytes()
    )
    parsed = {}
    for ticker in ("CVX", "RBRK"):
        parsed[ticker] = restore_source(data[ticker]["payload"], data[ticker]["digest"])
    annotate_inline_context(parsed["CVX"].tables, data["CVX"]["html_context_excerpt"])
    for table in parsed["RBRK"].tables:
        annotate_pdf_context(table, data["RBRK"]["original_pages"][str(table.page_no)])
    return parsed


@pytest.mark.parametrize(
    "ordinal,metric", [(201, "income_before_tax"), (250, "long_term_debt"), (250, "other_assets")]
)
def test_entity_subset_never_becomes_group_fact(originals, ordinal, metric):
    table = next(t for t in originals["CVX"].tables if t.ordinal == ordinal)
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert not [c for c in result.candidates if c.metric_code == metric]
    assert any("集团" in gap.reason for gap in result.gaps)


def test_group_statement_retains_real_tax_income(originals):
    table = next(t for t in originals["CVX"].tables if t.ordinal == 152)
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    actual = {
        (c.period_end.year, c.value)
        for c in result.candidates
        if c.metric_code == "income_before_tax"
    }
    assert actual == {(2025, Decimal("19743")), (2024, Decimal("27506")), (2023, Decimal("29584"))}
    assert any(
        c.metric_code == "net_income" and c.value == Decimal("12485") for c in result.candidates
    )


@pytest.mark.parametrize(
    "member,allowed",
    [("us-gaap:ConsolidatedEntitiesMember", True), ("issuer:SubsidiaryMember", False)],
)
def test_mixed_entity_columns_are_checked_per_cell(originals, member, allowed):
    table = copy.deepcopy(next(t for t in originals["CVX"].tables if t.ordinal == 152))
    at = next(at for at, concept in table.cell_concepts.items() if concept == "ProfitLoss")
    table.cell_dimensions = {at: (("dei:LegalEntityAxis", member),)}
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert bool([c for c in result.candidates if c.source_cell == at]) is allowed
    assert any(c.metric_code == "total_revenue" for c in result.candidates)


def test_share_class_dimension_is_not_entity_subset(originals):
    table = copy.deepcopy(next(t for t in originals["CVX"].tables if t.ordinal == 152))
    at = next(at for at, concept in table.cell_concepts.items() if concept == "ProfitLoss")
    table.cell_dimensions = {at: (("us-gaap:StatementClassOfStockAxis", "issuer:ClassAMember"),)}
    assert any(
        c.source_cell == at for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
    )


@pytest.mark.parametrize(
    "metric,amount",
    [
        ("total_assets", "2766536"),
        ("cash_and_equivalents", "380196"),
        ("accounts_payable", "15329"),
    ],
)
def test_balance_shared_month_day_has_exact_january_dates(originals, metric, amount):
    table = next(t for t in originals["RBRK"].tables if t.ordinal == 103)
    candidates = [
        c
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if c.metric_code == metric
    ]
    assert len(candidates) == 2
    current = next(c for c in candidates if c.value == Decimal(amount))
    assert current.period_end == date(2026, 1, 31) and current.period_start is None
    assert all(c.period_precision.value == "exact" and c.period_end.month == 1 for c in candidates)


@pytest.mark.parametrize(
    "metric,amounts",
    [
        ("depreciation_amortization", ["37115", "28868", "24305"]),
        ("cfo_operating", ["282908", "48228", "-4518"]),
    ],
)
def test_cashflow_currency_and_numeric_slots_share_geometric_period(originals, metric, amounts):
    table = next(t for t in originals["RBRK"].tables if t.ordinal == 111)
    candidates = [
        c
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if c.metric_code == metric
    ]
    assert {(c.period_end.year, c.value) for c in candidates} == {
        (y, Decimal(v)) for y, v in zip((2026, 2025, 2024), amounts, strict=True)
    }
    assert all(
        c.period_start == date(c.period_end.year - 1, 2, 1)
        and c.period_end.day == 31
        and c.period_end.month == 1
        for c in candidates
    )


def test_alternate_text_view_never_writes_december_cashflow(originals):
    table = next(t for t in originals["RBRK"].tables if t.ordinal == 112)
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert result.candidates or result.gaps
    assert all(
        c.period_end.month == 1 and c.period_start == date(c.period_end.year - 1, 2, 1)
        for c in result.candidates
    )


@pytest.mark.parametrize(
    "context",
    [
        {"concept": "ProfitLoss", "dimensions": [["dei:LegalEntityAxis", "issuer:ChildMember"]]},
        {
            "concept": "Assets",
            "dimensions": [["us-gaap:BusinessAcquisitionAxis", "issuer:AcquireeMember"]],
        },
        {
            "concept": (
                "BusinessCombinationRecognizedLiabilityAssumed"
                "LongTermDebtAndFinanceLeasesNoncurrent"
            ),
            "dimensions": [],
        },
        {"concept": "ProfitLoss", "dimensions": [42]},
    ],
)
def test_stored_source_scope_rejects_subset_or_corrupt_metadata(context):
    from app.facts.source_scope import stored_context_scope_reason

    assert stored_context_scope_reason(context, Scope.CONSOLIDATED)


def test_l1_scope_metadata_is_json_stable_and_retains_source_evidence(originals):
    import uuid

    from app.ingest.store import build_table_row

    table = next(t for t in originals["CVX"].tables if t.ordinal == 201)
    row = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
    metadata = row["extract_quality"]["inline_scope_contexts"]
    assert json.loads(json.dumps(metadata)) == metadata
    assert any(record["dimensions"] for record in metadata.values())


def test_explicit_group_column_after_rejected_child_is_still_selected():
    from app.ingest.models import StatementKind, TableData

    table = TableData(
        grid=[["Year ended December 31, 2025", "2025", "2025"], ["Net income", "500", "1000"]],
        header_rows=1,
        statement_kind=StatementKind.INCOME_STATEMENT,
        unit="million",
        scale=1000000,
        currency="USD",
    )
    table.cell_dimensions = {
        (1, 1): (("dei:LegalEntityAxis", "issuer:ChildMember"),),
        (1, 2): (("dei:LegalEntityAxis", "us-gaap:ConsolidatedEntitiesMember"),),
    }
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert [(c.value, c.source_cell) for c in result.candidates] == [(Decimal("1000"), (1, 2))]
    assert any("子范围" in gap.reason for gap in result.gaps)


def test_pdf_period_metadata_is_stable_through_json_storage(originals):
    import uuid

    from app.ingest.store import build_table_row

    for table in originals["RBRK"].tables:
        quality = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())[
            "extract_quality"
        ]
        assert json.loads(json.dumps(quality)) == quality

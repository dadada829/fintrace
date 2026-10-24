"""真实 Rubrik 金额/百分比/MD&A 原页与两份百分比迁移案例。"""

from __future__ import annotations

import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.authority import table_authority
from app.facts.extractor import extract_table
from app.facts.llm_extractor import SuggestionBatch, ground_suggestions
from app.facts.models import Scope
from app.ingest.continuations import merge_continuations
from app.ingest.models import BBox, PageData, ParseResult, SourceKind, TableData
from app.ingest.normalize import detect_report_currencies, detect_report_currency
from app.ingest.pdf_context import annotate_pdf_authority
from tests.test_pdf_annual_header import restore


@pytest.fixture
def cases():
    return json.loads((Path(__file__).parent / "fixtures/p2/pdf-monetary-input.json").read_bytes())


def tables(case):
    result = [restore(raw, case["page_dict"]) for raw in case["tables"]]
    annotate_pdf_authority(result, case["page_dict"], case["initial_authority"])
    return result


@pytest.mark.parametrize("index", [1, 3, 4], ids=["RBRK", "S-transfer", "OKTA-transfer"])
def test_actual_percentage_tables_reject_rule_and_grounded_model_amounts(cases, index):
    case = cases[index]
    views = tables(case)
    rejected = [t for t in views if t.context_error and "百分比" in t.context_error]
    assert rejected
    assert not [
        c
        for t in views
        for c in extract_table(t).candidates
        if c.metric_code in {"total_revenue", "cost_of_revenue", "gross_profit"}
    ]
    for table in rejected:
        result = extract_table(table)
        assert not result.candidates
        assert any("百分比" in gap.reason for gap in result.gaps)
        candidates, gaps = ground_suggestions(
            table,
            SuggestionBatch.model_validate(
                {"suggestions": [{"metric_code": "gross_profit", "row": 3, "col": 1}]}
            ),
            scope=Scope.CONSOLIDATED,
        )
        assert candidates == []
        assert len(gaps) == 1 and "百分比" in gaps[0].reason


def test_real_primary_keeps_amounts_and_statement_authority(cases):
    primary = tables(cases[2])
    assert all(t.context_error is None for t in primary)
    assert all(table_authority(t) == "statement" for t in primary)
    current = [
        c for t in primary for c in extract_table(t).candidates if str(c.period_end) == "2026-01-31"
    ]
    for metric, value in (
        ("total_revenue", "1316191"),
        ("cost_of_revenue", "261877"),
        ("gross_profit", "1054314"),
    ):
        assert {c.value for c in current if c.metric_code == metric} == {Decimal(value)}


def test_real_management_summary_remains_lower_authority(cases):
    views = tables(cases[0])
    current = [
        c
        for t in views
        for c in extract_table(t).candidates
        if str(c.period_end) == "2026-01-31" and c.metric_code == "gross_profit"
    ]
    assert len(current) == 1
    assert current[0].value == Decimal("1054314")
    assert current[0].source_authority == "mda"


def test_real_reporting_currency_declaration_is_distinct_from_functional_currency(cases):
    assert detect_report_currency(cases[2]["report_currency_text"]) == "USD"
    assert detect_report_currency("Our sales contracts are denominated in U.S. dollars.") is None
    assert (
        detect_report_currency(
            "The functional currency of our foreign subsidiaries is the U.S. dollar."
        )
        is None
    )
    assert (
        detect_report_currency(
            "Our reporting currency and the functional currency of subsidiaries is the U.S. dollar."
        )
        is None
    )


def test_report_currency_conflicts_are_preserved_for_document_aggregation():
    text = (
        "Our reporting currency is the U.S. dollar. "
        "Financial figures in this report are expressed in HKD."
    )
    assert detect_report_currencies(text) == {"USD", "HKD"}
    assert detect_report_currency(text) is None


def test_gross_margin_definition_does_not_reclassify_a_monetary_statement(cases):
    case = deepcopy(cases[2])
    case["page_dict"]["blocks"].append(
        {
            "lines": [
                {
                    "spans": [
                        {
                            "text": "Gross margin is gross profit expressed "
                            "as a percentage of total revenue."
                        }
                    ],
                    "bbox": [30, 110, 500, 120],
                }
            ]
        }
    )
    assert all(t.context_error is None for t in tables(case))


def test_section_reset_only_applies_to_tables_after_the_heading():
    before = TableData(grid=[["Total revenue", "1"]], table_bbox=BBox(20, 30, 500, 80))
    after = TableData(grid=[["Total revenue", "1"]], table_bbox=BBox(20, 130, 500, 180))
    page = {
        "blocks": [
            {
                "lines": [
                    {
                        "spans": [{"text": "Item 8. Financial Statements and Supplementary Data"}],
                        "bbox": [20, 100, 500, 115],
                    }
                ]
            }
        ]
    }
    assert annotate_pdf_authority([before, after], page, "mda") == "unknown"
    assert before.source_authority == "mda"
    assert after.source_authority == "unknown"


def test_large_grid_enclosing_management_heading_does_not_get_primary_rank():
    table = TableData(grid=[["Total revenue", "1"]], table_bbox=BBox(20, 30, 500, 180))
    page = {
        "blocks": [
            {
                "lines": [
                    {
                        "spans": [{"text": "Item 7. Management’s Discussion and Analysis"}],
                        "bbox": [20, 60, 500, 75],
                    }
                ]
            }
        ]
    }
    annotate_pdf_authority([table], page, "unknown")
    assert table.source_authority == "mda"


@pytest.mark.parametrize("same_scope", [True, False])
def test_continuation_cannot_cross_the_management_source_boundary(cases, same_scope):
    left = tables(cases[2])[1]
    left.source_fragments = list(left.source_fragments)
    right = deepcopy(left)
    left.ordinal, right.ordinal = 0, 1
    left.pages, right.pages = [1], [2]
    left.table_bbox = BBox(20, 600, 590, 830)
    right.table_bbox = BBox(20, 10, 590, 200)
    left.source_authority = "mda"
    right.source_authority = "mda" if same_scope else "unknown"
    parsed = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=1, height=842, tables=[left]),
            PageData(page_no=2, height=842, tables=[right]),
        ],
    )
    merge_continuations(parsed)
    assert len(parsed.tables) == (1 if same_scope else 2)

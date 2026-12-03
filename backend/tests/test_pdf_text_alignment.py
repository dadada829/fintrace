"""真实 S/Okta/CrowdStrike 原页：更强列对齐、金额量级和独立收入行。"""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.facts.extractor import extract_facts
from app.facts.metric_dict import match_metric
from app.ingest.continuations import merge_continuations
from app.ingest.models import BBox, Extractor, PageData, ParseResult, SourceKind, TableData
from app.ingest.normalize import detect_unit_scale
from app.ingest.parser import _enrich_table
from app.ingest.pdf_context import annotate_pdf_context
from app.ingest.pdf_numbers import restore_split_cash_amount_column
from app.ingest.pdf_tables import (
    _annual_statement_word_grid,
    _extract_page_tables,
    _needs_aligned_text_fallback,
    _table_from_pymupdf,
)


def test_split_annual_cash_column_requires_complete_native_words():
    grid = [
        ["项目", "", "2024 年", "2023 年"],
        ["筹资活动使用的现金流量净额", "(1,", "250)", "(1,400)"],
        ["年末现金及现金等价物余额", "2,", "300", "2,400"],
        ["财务报表附注", "为", "本表组成部分", ""],
    ]
    edges = [50, 340, 370, 450, 550]
    bboxes = {
        (row, col): BBox(x0, 10 * row, x1, 10 * (row + 1))
        for row in range(len(grid))
        for col, (x0, x1) in enumerate(pairwise(edges))
    }
    table = TableData(
        grid=grid,
        cell_bboxes=bboxes,
        table_bbox=BBox(50, 0, 550, 40),
        title="合并现金流量表（续）",
        extractor=Extractor.PDF_TEXT,
        page_no=4,
        pages=[4],
        row_pages=[[4]] * len(grid),
    )
    words = [(350, 11, 421, 19, "(1,250)"), (352, 21, 420, 29, "2,300")]
    restored = restore_split_cash_amount_column(table, words, 9)
    assert restored is not None
    assert restored.grid == [
        ["项目", "2024 年", "2023 年"],
        ["筹资活动使用的现金流量净额", "(1,250)", "(1,400)"],
        ["年末现金及现金等价物余额", "2,300", "2,400"],
    ]
    assert restored.cell_bboxes[2, 1] == BBox(340, 20, 450, 30)
    assert table.grid[1][1:3] == ["(1,", "250)"]
    assert restore_split_cash_amount_column(table, words[:1], 9) is None
    assert restore_split_cash_amount_column(table, [*words, words[-1]], 9) is None
    table.title = "母公司现金流量表（续）"
    assert restore_split_cash_amount_column(table, words, 9) is None


@pytest.mark.parametrize(
    ("title", "expected"),
    [("合并资产负债表 (续)", True), ("详见合并资产负债表 (续)", False)],
)
def test_chinese_balance_alignment_requires_a_standalone_heading(title, expected):
    page = SimpleNamespace(
        get_text=lambda _: {
            "blocks": [{"lines": [{"bbox": (10, 10, 300, 30), "spans": [{"text": title}]}]}]
        }
    )
    fragmented = TableData(grid=[["科目", "金额", ""]], extractor=Extractor.PDF_TEXT)
    assert _needs_aligned_text_fallback(page, [fragmented]) is expected


def test_annual_native_grid_keeps_complete_label_and_same_line_dates():
    words = [
        (50, 142, 130, 153, "December 31,"),
        (390, 142, 410, 153, "2024"),
        (470, 142, 490, 153, "2023"),
    ]
    for index in range(6):
        y = 163 + 14 * index
        words.extend(
            [
                (50, y, 160, y + 10, "Total assets"),
                (160, y, 198, y + 10, "net"),
                (398, y, 423, y + 10, "100"),
                (478, y, 503, y + 10, "90"),
            ]
        )
    lines = [
        {
            "bbox": (50, 100, 250, 118),
            "spans": [{"text": "Consolidated Balance Sheets", "bbox": (50, 100, 250, 118)}],
        }
    ]
    page = SimpleNamespace(get_text=lambda _: {"blocks": [{"type": 0, "lines": lines}]})
    grid = _annual_statement_word_grid(page, 1, 0, words)
    assert grid is not None
    assert grid.grid[1] == ["Total assets net", "100", "90"]
    assert grid.period_labels == {1: "December 31, 2024", 2: "December 31, 2023"}
    assert grid.cell_bboxes[1, 1] == BBox(398, 163, 423, 173)


@pytest.fixture
def cases():
    return json.loads((Path(__file__).parent / "fixtures/p2/pdf-text-alignment.json").read_bytes())


def raw_table(raw):
    return SimpleNamespace(
        extract=lambda: deepcopy(raw["grid"]),
        rows=[SimpleNamespace(cells=r) for r in raw["rows"]],
        bbox=raw["bbox"],
    )


class CapturedPage:
    def __init__(self, case):
        self.case = case
        self.calls = []

    def get_text(self, kind):
        return self.case["words"] if kind == "words" else self.case["page_dict"]

    def find_tables(self, **parameters):
        self.calls.append(parameters)
        name = (
            "aligned_text" if parameters.get("min_words_vertical") == 5 else parameters["strategy"]
        )
        return SimpleNamespace(tables=[raw_table(r) for r in self.case["strategies"][name]])


def parse_captured(case):
    page = CapturedPage(case)
    tables, _ = _extract_page_tables(page, case["source"]["statement_page"], start_ordinal=0)
    for table in tables:
        annotate_pdf_context(table, case["page_dict"])
        _enrich_table(table)
    return tables, page


def aligned_table(case):
    table = _table_from_pymupdf(
        raw_table(case["strategies"]["aligned_text"][0]), 1, 0, Extractor.PDF_TEXT
    )
    annotate_pdf_context(table, case["page_dict"])
    return _enrich_table(table)


@pytest.mark.parametrize("index", [0, 1, 2], ids=["S", "OKTA", "CRWD"])
def test_three_real_statements_restore_all_periods_and_monetary_caliber(cases, index):
    case = cases[index]
    tables, page = parse_captured(case)
    facts, _ = extract_facts(tables, [])
    by_metric = {
        metric: sorted(
            (f for f in facts if f.metric_code == metric), key=lambda f: f.period_end, reverse=True
        )
        for metric in case["expected"]
    }
    for metric, expected in case["expected"].items():
        candidates = by_metric[metric]
        assert {f.value for f in candidates} == set(map(Decimal, expected["annual_columns"]))
        assert {f.period_end for f in candidates} == {date(y, 1, 31) for y in (2026, 2025, 2024)}
        for fact in candidates:
            assert fact.period_start == date(fact.period_end.year - 1, 2, 1)
            assert fact.period_precision == "exact"
            assert fact.scale == case["expected_scale"]
            assert fact.currency == "USD"
            assert fact.scope == "consolidated"
            assert fact.source_authority == "statement"
            assert fact.is_complete()
    assert {"strategy": "text", "min_words_vertical": 5} in page.calls
    assert [t.ordinal for t in tables] == list(range(len(tables)))
    assert any(
        t.quality.as_dict().get("extraction_parameters")
        == {"strategy": "text", "min_words_vertical": 5}
        for t in tables
    )


def test_real_mixed_money_and_share_units_use_explicit_monetary_scale(cases):
    text = next(c for c in cases if c["source"]["ticker"] == "OKTA")["page_text"]
    assert detect_unit_scale(text) == ("million", 1_000_000)


def test_revenue_is_not_added_as_an_unrestricted_dictionary_alias():
    assert match_metric("Revenue") is None
    assert match_metric("Revenue from third parties") is None


@pytest.mark.parametrize(
    "change", ["mda", "nonconsolidated", "extra_revenue", "revenue_component", "missing_gross"]
)
def test_bare_revenue_does_not_escape_primary_statement_structure(cases, change):
    table = aligned_table(cases[0])
    revenue_row = next(i for i, r in enumerate(table.grid) if r[0].startswith("Revenue"))
    if change == "mda":
        table.source_authority = "mda"
    elif change == "nonconsolidated":
        table.title = "Income Statement"
    elif change == "extra_revenue":
        table.grid.insert(revenue_row + 1, ["Product revenue", "1", "2", "3"])
    elif change == "revenue_component":
        table.grid[revenue_row][0] = "Revenue from third parties"
    else:
        row = next(r for r in table.grid if r[0] == "Gross profit")
        row[0] = "Other subtotal"
    facts, _ = extract_facts([table], [])
    assert not [f for f in facts if f.metric_code == "total_revenue"]


def test_fallback_does_not_run_on_pages_without_a_standalone_statement_title(cases):
    case = deepcopy(cases[1])
    for block in case["page_dict"]["blocks"]:
        for line in block.get("lines", []):
            if "CONSOLIDATED STATEMENTS OF OPERATIONS" in " ".join(
                s["text"] for s in line["spans"]
            ):
                line["spans"] = [
                    {"text": "See our consolidated statements of operations for details."}
                ]
    _, page = parse_captured(case)
    assert not any("min_words_vertical" in call for call in page.calls)


def test_original_two_views_keep_their_source_grid_and_coordinates(cases):
    case = cases[1]
    page = CapturedPage(case)
    tables, _ = _extract_page_tables(page, case["source"]["statement_page"], start_ordinal=4)
    original = [r for key in ("lines", "text") for r in case["strategies"][key]]
    for table, raw in zip(tables, original, strict=False):
        restored = _table_from_pymupdf(
            raw_table(raw), case["source"]["statement_page"], table.ordinal, table.extractor
        )
        assert table.grid == restored.grid
        assert table.cell_bboxes == restored.cell_bboxes
        assert table.table_bbox == BBox(*raw["bbox"])


def test_healthy_text_view_does_not_trigger_another_extraction(cases):
    case = deepcopy(cases[1])
    case["strategies"]["text"] = case["strategies"]["aligned_text"]
    _, page = parse_captured(case)
    assert not any("min_words_vertical" in call for call in page.calls)


def test_new_strategy_failure_keeps_both_original_views_and_logs(cases, caplog):
    page = CapturedPage(cases[1])
    find = page.find_tables

    def failing(**parameters):
        if "min_words_vertical" in parameters:
            raise RuntimeError("captured fallback failure")
        return find(**parameters)

    page.find_tables = failing
    tables, _ = _extract_page_tables(page, 153, start_ordinal=0)
    assert len(tables) == sum(len(cases[1]["strategies"][k]) for k in ("lines", "text"))
    assert "pdf_find_tables_failed" in caplog.text


def test_first_monetary_row_does_not_override_an_explicit_currency(cases):
    table = aligned_table(cases[1])
    table.currency = "HKD"
    _enrich_table(table)
    assert table.currency == "HKD"


def test_no_currency_symbol_means_no_invented_currency(cases):
    table = aligned_table(cases[1])
    table.currency = None
    table.grid = [
        [cell.replace("$", "").strip() if cell else cell for cell in row] for row in table.grid
    ]
    _enrich_table(table)
    assert table.currency is None


def test_conflicting_explicit_monetary_scales_remain_unknown():
    assert detect_unit_scale("dollars in millions; dollars in thousands") == (None, None)


def test_new_text_strategy_cannot_merge_okta_comprehensive_income_into_operations(cases):
    case = cases[1]
    tables, _ = parse_captured(case)
    following, _ = parse_captured(case["following_page"])
    assert all("COMPREHENSIVE INCOME" in (t.title or "") for t in following)
    for table in following:
        table.ordinal += len(tables)
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=153, height=case["page_dict"]["height"], tables=tables),
            PageData(
                page_no=154, height=case["following_page"]["page_dict"]["height"], tables=following
            ),
        ],
    )
    merge_continuations(result)
    assert not [t for t in result.tables if set(t.pages) == {153, 154}]
    assert not result.warnings

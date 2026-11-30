"""真实平安银行版面快照回归：附注号、当年列、续页来源。"""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest

from app.facts.calendar import detect_period_columns
from app.ingest.continuations import merge_continuations
from app.ingest.models import (
    BBox,
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.pdf_context import _DATE, STATEMENT_TITLE, _text_column_edges, annotate_pdf_context
from app.ingest.store import build_cell_rows, build_table_row


@pytest.fixture
def snapshots():
    path = Path(__file__).parent / "fixtures/p2/pingan-bank-coordinates.json"
    return json.loads(path.read_text(encoding="utf-8"))


def restore(raw):
    return TableData(
        grid=raw["grid"],
        title=raw["title"],
        pages=raw["pages"],
        page_no=raw["pages"][0],
        header_rows=raw["header_rows"],
        statement_kind=StatementKind(raw["statement_kind"]),
        label_column=raw["label_column"],
        row_pages=raw["row_pages"],
        row_origins=raw["row_origins"],
        extractor=Extractor.PDF_TEXT,
        cell_bboxes={
            tuple(map(int, key.split(","))): BBox(**box) for key, box in raw["cell_bboxes"].items()
        },
        table_bbox=BBox(**raw["table_bbox"]),
    )


@pytest.mark.parametrize(
    "title",
    ["合并及公司资产负债表", "2024年度合并及公司利润表", "合并及母公司现金流量表"],
)
def test_statement_context_recognizes_combined_and_company_titles(title: str) -> None:
    assert STATEMENT_TITLE.search(title) is not None


@pytest.mark.parametrize(("title_y", "crosses_boundary"), [(85, False), (145, True)])
def test_pdf_table_cannot_continue_through_an_embedded_statement(title_y, crosses_boundary):
    table = TableData(
        grid=[["负债总计", "10,000"], ["资产总计", "20,000"]],
        table_bbox=BBox(60, 70, 480, 230),
        cell_bboxes={(0, 1): BBox(350, 110, 450, 122), (1, 1): BBox(350, 190, 450, 202)},
    )
    page = {
        "blocks": [
            {
                "lines": [
                    {
                        "spans": [{"text": "母公司资产负债表"}],
                        "bbox": [210, title_y, 350, title_y + 10],
                    }
                ]
            }
        ]
    }
    annotate_pdf_context(table, page)
    assert bool(table.context_error) is crosses_boundary
    assert table.title == (None if crosses_boundary else "母公司资产负债表")


def test_chinese_statement_rejects_a_scope_change_between_small_values():
    table = TableData(
        grid=[["负债总计", "10"], ["资产总计", "20"]],
        table_bbox=BBox(60, 70, 480, 230),
        cell_bboxes={(0, 1): BBox(350, 110, 450, 122), (1, 1): BBox(350, 190, 450, 202)},
    )
    page = {
        "blocks": [
            {"lines": [{"spans": [{"text": "母公司资产负债表"}], "bbox": [210, 145, 350, 155]}]}
        ]
    }
    annotate_pdf_context(table, page)
    assert table.context_error


@pytest.mark.parametrize("local_currency", ["", "币种：人民币", "币种：人民币 单位：美元"])
def test_chinese_table_cannot_borrow_currency_before_its_title(local_currency):
    table = TableData(
        grid=[["项目", "期末余额"], ["资产总计", "2,000"]],
        table_bbox=BBox(60, 135, 480, 230),
        cell_bboxes={(1, 1): BBox(350, 190, 450, 202)},
    )
    page = {
        "blocks": [
            {
                "lines": [
                    {"spans": [{"text": text}], "bbox": [210, y, 350, y + 8]}
                    for y, text in [
                        (75, "单位：美元"),
                        (94, "合并资产负债表"),
                        (108, "单位：元"),
                        (119, local_currency),
                    ]
                ]
            }
        ]
    }
    annotate_pdf_context(table, page)
    assert table.title == "合并资产负债表"
    assert (table.currency is None) == (local_currency == "")
    assert bool(table.context_error) == ("美元" in local_currency)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("2、合并年初到报告期末利润表", StatementKind.INCOME_STATEMENT),
        ("3、合并年初到报告期末现金流量表", StatementKind.CASH_FLOW),
        ("合并年初至报告期末利润表", StatementKind.INCOME_STATEMENT),
    ],
)
def test_ytd_statement_titles_are_recognized_and_classified(
    title: str, expected: StatementKind
) -> None:
    from app.ingest.quality import match_anchors

    table = TableData(grid=[[title]], title=title)

    assert STATEMENT_TITLE.search(title) is not None
    assert match_anchors(table)[0] is expected


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Consolidated Income Statement", StatementKind.INCOME_STATEMENT),
        ("Consolidated Statement of Financial Position", StatementKind.BALANCE_SHEET),
        ("Consolidated Statement of Cash Flows", StatementKind.CASH_FLOW),
    ],
)
def test_statement_context_recognizes_english_titles(title: str, expected: StatementKind) -> None:
    from app.ingest.quality import match_anchors

    table = TableData(grid=[[title]], title=title)
    assert STATEMENT_TITLE.search(title) is not None
    assert match_anchors(table)[0] is expected


@pytest.mark.parametrize("index", [0, 1, 2])
def test_real_coordinates_keep_current_year_and_exclude_notes(snapshots, index):
    raw = snapshots[index]
    table = restore(raw)
    page = {
        "blocks": [
            {
                "lines": [
                    {"spans": [{"text": line["text"]}], "bbox": list(line["bbox"].values())}
                    for line in raw["lines"]
                ]
            }
        ]
    }
    annotate_pdf_context(table, page)
    periods = detect_period_columns(table)
    assert set(periods) == {2, 3}
    assert periods[2].period_end == date(2024, 12, 31)
    assert periods[3].period_end == date(2023, 12, 31)
    if table.statement_kind == StatementKind.INCOME_STATEMENT:
        assert periods[2].period_start == date(2024, 1, 1)
        assert periods[3].period_start == date(2023, 1, 1)
        assert periods[2].precision == periods[3].precision == "exact"


@pytest.mark.parametrize(
    ("second_amount", "expected"),
    [
        (BBox(45, 20, 59, 29), {1: 54.5}),
        (BBox(51, 20, 59, 29), {}),
        (BBox(45, 20, 77, 29), {}),
    ],
)
def test_amounts_sharing_one_grid_column_need_consistent_original_alignment(
    second_amount, expected
):
    table = TableData(
        grid=[["项目", "1,000"], ["其他", "(2,000)"]],
        cell_bboxes={(0, 1): BBox(10, 0, 100, 10), (1, 1): BBox(10, 20, 100, 30)},
    )
    lines = [("1,000", BBox(35, 0, 50, 9)), ("(2,000)", second_amount)]

    assert _text_column_edges(table, lines) == expected
    assert bool(table.context_error) == (not expected)


@pytest.mark.parametrize("has_accounting_year", [True, False])
def test_bare_comparison_year_requires_the_report_accounting_calendar(has_accounting_year):
    table = TableData(
        grid=[["项目", "2024年", "2023年"], ["营业收入", "1,000", "800"]],
        title="合并利润表",
        header_rows=1,
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.PDF_TEXT,
        period_labels={1: "2024年", 2: "2023年"},
    )
    table.quality.extraction_parameters.update(
        report_period_start="2024-01-01", report_period_end="2024-12-31"
    )
    if has_accounting_year:
        table.quality.extraction_parameters["accounting_year_text"] = (
            "本集团会计年度采用公历年度，即每年自1月1日起至12月31日止。"
        )

    periods = detect_period_columns(table)

    assert periods[1].period_start == date(2024, 1, 1)
    if has_accounting_year:
        assert periods[2].period_start == date(2023, 1, 1)
        assert periods[2].precision == "exact"
    else:
        assert periods[2].period_start is None
        assert periods[2].precision == "year"


def test_real_merged_row_sources_survive_storage(snapshots):
    table = restore(snapshots[1])
    cells = build_cell_rows(table, table_id=uuid.uuid4())
    continued = [cell for cell in cells if cell["page_no"] == 127]
    assert continued
    assert all(cell["bbox"] for cell in continued)
    stored = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
    sources = stored["source_pages"]["rows"]
    assert any(row["origin"]["table_ordinal"] == 2 for row in sources.values())


def test_pdf_period_hint_keeps_quarter_month_range() -> None:
    for text in ("2024 年1-3 月", "2023 年1-3 月"):
        match = _DATE.fullmatch(text)
        assert match is not None
        assert match.group(0) == text
    assert _DATE.fullmatch("2024") is not None


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("宁德时代新能源科技股份有限公司2024 年第一季度报告", date(2024, 3, 31)),
        ("宁德时代新能源科技股份有限公司2024 年第三季度报告", date(2024, 9, 30)),
    ],
)
def test_pdf_context_reads_unique_quarter_report_title(title: str, expected: date) -> None:
    table = TableData(grid=[["期末余额"]], table_bbox=BBox(20, 100, 500, 200))
    page = {
        "blocks": [
            {
                "lines": [
                    {"spans": [{"text": title}], "bbox": [20, 20, 500, 38]},
                ]
            }
        ]
    }

    annotate_pdf_context(table, page)

    assert table.filing_period_end == expected


def test_pdf_context_does_not_choose_between_conflicting_quarter_titles(caplog) -> None:
    table = TableData(grid=[["期末余额"]], table_bbox=BBox(20, 100, 500, 200))
    page = {
        "blocks": [
            {
                "lines": [
                    {
                        "spans": [{"text": "2024 年第一季度报告"}],
                        "bbox": [20, 20, 250, 38],
                    },
                    {
                        "spans": [{"text": "2024 年第三季度报告"}],
                        "bbox": [20, 40, 250, 58],
                    },
                ]
            }
        ]
    }

    with caplog.at_level("WARNING", logger="fintrace.ingest"):
        annotate_pdf_context(table, page)

    assert table.filing_period_end is None
    assert "pdf_quarter_report_period_ambiguous" in caplog.text


def test_english_statement_heading_sets_hkd_and_million_from_local_context() -> None:
    table = TableData(
        grid=[["", "2024", "$m"], ["Revenue", "", "1,234"]],
        table_bbox=BBox(0, 120, 500, 300),
        cell_bboxes={
            (0, 1): BBox(300, 80, 350, 95),
            (1, 2): BBox(300, 250, 350, 270),
        },
    )
    page = {
        "blocks": [
            {
                "lines": [
                    {
                        "spans": [{"text": "Financial figures are expressed in Hong Kong Dollar"}],
                        "bbox": [20, 40, 420, 55],
                    },
                    {"spans": [{"text": "2024"}], "bbox": [300, 80, 350, 95]},
                    {"spans": [{"text": "$m"}], "bbox": [300, 100, 350, 115]},
                    {"spans": [{"text": "1,234"}], "bbox": [300, 250, 350, 270]},
                ]
            }
        ]
    }

    annotate_pdf_context(table, page)

    assert table.currency == "HKD"
    assert table.unit == "million"
    assert table.scale == 1_000_000


def test_explicit_pdf_currency_context_survives_ambiguous_dollar_table_header() -> None:
    from app.ingest.parser import _enrich_table

    table = TableData(
        grid=[["Consolidated Income Statement"], ["2024 $m"], ["Revenue", "1,234"]],
        title="Consolidated Income Statement",
        currency="HKD",
    )

    _enrich_table(table)

    assert table.currency == "HKD"


def test_continuation_does_not_merge_parent_or_different_currency(snapshots):
    left = restore(snapshots[1])
    left.pages = [126]
    left.period_labels = {2: "2024年度", 3: "2023年度"}
    right = deepcopy(left)
    right.pages = [127]
    right.title = "银行利润表"
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=126, height=842, tables=[left]),
            PageData(page_no=127, height=842, tables=[right]),
        ],
    )
    merge_continuations(result)
    assert len(result.tables) == 2
    right.title = left.title
    left.currency, right.currency = "CNY", "USD"
    merge_continuations(result)
    assert len(result.tables) == 2


def test_continuation_uses_explicit_filing_period_when_date_labels_are_absent() -> None:
    left = TableData(
        grid=[
            ["", "项目", "", "", "本期发生额", "", "", "上期发生额", ""],
            ["", "营业收入", "", "100", "", "", "90", "", ""],
        ],
        title="合并利润表",
        page_no=1,
        pages=[1],
        header_rows=1,
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.PDF_LINES,
        filing_period_end=date(2024, 3, 31),
        numeric_column_edges={3: 120, 6: 260},
        cell_bboxes={
            (1, 3): BBox(100, 600, 120, 620),
            (1, 6): BBox(240, 600, 260, 620),
        },
        table_bbox=BBox(20, 500, 540, 800),
    )
    right = TableData(
        grid=[["", "营业成本", "", "60", "", "", "55", "", ""]],
        ordinal=1,
        page_no=2,
        pages=[2],
        statement_kind=StatementKind.OTHER,
        extractor=Extractor.PDF_LINES,
        numeric_column_edges={3: 120, 6: 260},
        cell_bboxes={
            (0, 3): BBox(100, 120, 120, 140),
            (0, 6): BBox(240, 120, 260, 140),
        },
        table_bbox=BBox(20, 100, 540, 300),
    )
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=1, height=842, tables=[left]),
            PageData(page_no=2, height=842, tables=[right]),
        ],
    )

    merge_continuations(result)

    assert len(result.tables) == 1
    assert result.tables[0].grid[-1][3] == "60"
    assert result.tables[0].grid[-1][6] == "55"
    periods = detect_period_columns(result.tables[0])
    assert periods[3].period_start == date(2024, 1, 1)
    assert periods[6].period_start == date(2023, 1, 1)

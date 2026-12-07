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
from app.ingest.pdf_context import (
    _DATE,
    STATEMENT_TITLE,
    _joined_year_end_columns,
    _text_column_edges,
    annotate_pdf_context,
    bind_cash_flow_header_stub,
    bind_detached_balance_heading,
    bind_detached_cash_flow_heading,
    detached_balance_heading,
    detached_cash_flow_heading,
)
from app.ingest.pdf_labels import restore_wrapped_income_labels, signed_income_label
from app.ingest.periods import annotate_annual_relative_columns, source_column_roles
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


def test_numbered_note_heading_does_not_mark_an_amount_column():
    table = TableData(
        grid=[["项目", "附注七", "2024 年", "2023 年"], ["营业成本", "44", "100", "90"]],
        header_rows=1,
        extractor=Extractor.PDF_TEXT,
    )
    assert source_column_roles(table) == {"1": "note_reference"}
    table.grid[0][1] = "附注七 2024 年"
    assert source_column_roles(table) == {}


def test_native_header_above_grid_binds_date_and_note_columns():
    table = TableData(
        grid=[["货币资金", "( 五) 1", "12,345.67", "10,345.67"]],
        table_bbox=BBox(50, 175, 543, 205),
        cell_bboxes={
            (0, 0): BBox(50, 180, 286, 201),
            (0, 1): BBox(287, 180, 341, 201),
            (0, 2): BBox(342, 180, 445, 201),
            (0, 3): BBox(446, 180, 538, 201),
        },
        extractor=Extractor.PDF_LINES,
    )
    peers = [
        ("项目", [146, 148, 166, 159]),
        ("附注 七", [300, 148, 322, 159]),
        ("2024 年12 月31 日", [366, 148, 442, 159]),
        ("2023 年12 月31 日", [460, 148, 535, 159]),
    ]
    page_dict = {
        "blocks": [{"lines": [{"spans": [{"text": text}], "bbox": box} for text, box in peers]}]
    }
    annotate_pdf_context(table, page_dict)
    assert table.period_labels == {2: "2024年12月31日", 3: "2023年12月31日"}
    assert source_column_roles(table) == {"1": "note_reference"}
    assert table.grid[0][1:] == ["( 五) 1", "12,345.67", "10,345.67"]


def test_detached_balance_heading_requires_matching_first_table_and_local_currency():
    lines = [
        ("合并资产负债表", BBox(260, 708, 350, 719)),
        ("2024 年12 月31 日", BBox(260, 727, 350, 740)),
        ("编制单位：某公司", BBox(90, 741, 230, 753)),
        ("单位：元", BBox(416, 756, 458, 767)),
        ("币种：人民币", BBox(468, 756, 531, 767)),
    ]
    heading = detached_balance_heading(lines, 790)
    assert heading is not None
    assert detached_balance_heading(lines[:-1], 790) is None
    assert detached_balance_heading([*lines, ("现金 100", BBox(90, 769, 230, 780))], 790) is None
    table = TableData(
        grid=[["项目", "附注七", "2024 年12 月31 日", "2023 年12 月31 日"]],
        table_bbox=BBox(85, 77, 536, 740),
        period_labels={2: "2024年12月31日", 3: "2023年12月31日"},
        extractor=Extractor.PDF_LINES,
        page_no=60,
    )
    wrong_year = deepcopy(table)
    wrong_year.period_labels = {2: "2022年12月31日", 3: "2021年12月31日"}
    parent = deepcopy(table)
    parent.title = "母公司资产负债表"
    bind_detached_balance_heading([table, wrong_year, parent], heading, 790)
    assert (table.title, table.unit, table.scale, table.currency) == (
        "合并资产负债表",
        "元",
        1,
        "CNY",
    )
    assert table.preceding_statement_page == 59
    assert wrong_year.title is None
    assert parent.title == "母公司资产负债表" and parent.currency is None


def test_detached_cash_flow_heading_requires_printed_period_and_currency_on_next_page():
    footer = [
        ("母公司利润表", BBox(260, 80, 350, 92)),
        ("合并现金流量表", BBox(260, 756, 350, 767)),
        ("97 / 219", BBox(296, 772, 328, 781)),
    ]
    title = detached_cash_flow_heading(footer, 842)
    assert title is not None and title.title == "合并现金流量表"
    assert (
        detached_cash_flow_heading([*footer, ("营业收入 100", BBox(90, 769, 230, 780))], 842)
        is None
    )
    preamble = [
        ("2023 年1-12 月", BBox(272, 77, 354, 88)),
        ("单位：元 币种：人民币", BBox(416, 91, 537, 102)),
    ]
    table = TableData(
        grid=[
            ["项目", "附注", "2023年度", "2022年度"],
            ["一、经营活动产生的现金流量：", None, None, None],
            ["经营活动产生的现金流量净额", None, "100", "50"],
        ],
        table_bbox=BBox(91, 104, 530, 746),
        page_no=98,
        period_labels={2: "2023年度", 3: "2022年度"},
        unit="元",
        scale=1,
        currency="CNY",
    )
    for lines in (
        [preamble[0], ("单位：元", preamble[1][1])],
        [("2022年1—12月", preamble[0][1]), preamble[1]],
        [*preamble, ("母公司现金流量表", BBox(260, 64, 350, 75))],
    ):
        bind_detached_cash_flow_heading([table], title, lines, 842)
        assert table.title is None and table.preceding_statement_page is None
    clipped = deepcopy(table)
    clipped.grid.pop(0)
    bind_detached_cash_flow_heading([table, clipped], title, preamble, 842)
    assert (table.title, table.preceding_statement_page) == ("合并现金流量表", 97)
    assert clipped.title is None


_CASH_FLOW_FOOTER = [
    ("合并现金流量表", BBox(260, 689, 350, 700)),
    ("2024 年1—12 月", BBox(260, 705, 350, 716)),
    ("单位：元 币种：人民币", BBox(415, 720, 530, 730)),
]


@pytest.mark.parametrize("conflict", [None, "foreign", "period", "scope", "partial_unit"])
def test_detached_cash_flow_uses_footer_caption_only_with_compatible_opening(conflict):
    heading = detached_cash_flow_heading(_CASH_FLOW_FOOTER, 842)
    assert heading is not None and heading.presentation == (2024, "元", 1)
    table = TableData(
        grid=[
            ["项目", "2024年度", "2023年度"],
            ["一、经营活动产生的现金流量：", None, None],
            ["经营活动产生的现金流量净额", "100", "50"],
        ],
        table_bbox=BBox(84, 103, 537, 760),
        page_no=77,
        period_labels={1: "2024年度", 2: "2023年度"},
    )
    preamble = []
    if conflict == "foreign":
        table.currency = "USD"
    elif conflict == "period":
        table.period_labels[1] = "2025年度"
    elif conflict == "scope":
        preamble = [("母公司现金流量表", BBox(260, 70, 350, 80))]
    elif conflict == "partial_unit":
        preamble = [("单位：万元", BBox(415, 81, 530, 91))]
    bind_detached_cash_flow_heading([table], heading, preamble, 842)
    if conflict is None:
        assert (table.title, table.preceding_statement_page) == ("合并现金流量表", 76)
        assert (table.unit, table.scale, table.currency, table.unit_source) == (
            "元",
            1,
            "CNY",
            "inherited",
        )
    else:
        assert table.title is None and table.preceding_statement_page is None


@pytest.mark.parametrize("change", [None, "shift", "scope", "missing_caption"])
def test_cash_flow_footer_grid_keeps_the_next_pages_original_amount_cell(change):
    left = TableData(
        grid=[["项目", "2024年度", "2023年度"], ["一、经营活动产生的现金流量：", None, None]],
        title="合并现金流量表",
        statement_kind=StatementKind.CASH_FLOW,
        extractor=Extractor.PDF_LINES,
        table_bbox=BBox(84, 731, 537, 760),
        cell_bboxes={(0, 1): BBox(280, 731, 429, 745), (0, 2): BBox(429, 731, 537, 745)},
        header_rows=1,
        pages=[90],
        page_no=90,
        currency="CNY",
        unit="元",
        scale=1,
    )
    bind_cash_flow_header_stub(
        left, _CASH_FLOW_FOOTER[1:] if change == "missing_caption" else _CASH_FLOW_FOOTER, 842
    )
    amount = BBox(290 if change == "shift" else 280, 76, 429, 102)
    right = TableData(
        ordinal=1,
        grid=[["销售商品、提供劳务收到的现 金", "100", "50"]],
        pages=[91],
        page_no=91,
        extractor=Extractor.PDF_LINES,
        title="母公司现金流量表" if change == "scope" else None,
        table_bbox=BBox(84, 76, 537, 750),
        cell_bboxes={(0, 1): amount, (0, 2): BBox(429, 76, 537, 102)},
    )
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=90, height=842, tables=[left]),
            PageData(page_no=91, height=842, tables=[right]),
        ],
    )
    merge_continuations(result)
    if change is not None:
        assert result.tables == [left, right]
        return
    assert result.tables == [left]
    assert left.period_labels == {1: "2024年度", 2: "2023年度"}
    assert left.grid[-1][1:] == ["100", "50"]
    assert left.row_pages[-1] == [91]
    assert left.cell_bboxes[2, 1] == amount
    assert left.row_origins[-1] == {
        "table_ordinal": 1,
        "row": 0,
        "columns": {"0": 0, "1": 1, "2": 2},
    }


@pytest.mark.parametrize("change", [None, "tail_amount", "parent_equity", "next_statement"])
def test_split_equity_total_completes_only_label_and_keeps_original_pages(change):
    label = (
        "归属于母公司的所有者权益（或股东权益）合"
        if change == "parent_equity"
        else "所有者权益（或股东权益）合"
    )
    dates = {1: "2025年12月31日", 2: "2024年12月31日"}
    amount = BBox(287, 751, 415, 765)
    left = TableData(
        grid=[["负债合计", "300", "200"], [label, "500", "400"]],
        title="合并资产负债表",
        page_no=78,
        pages=[78],
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.BALANCE_SHEET,
        period_labels=dates,
        numeric_column_edges={1: 410, 2: 530},
        table_bbox=BBox(84, 76, 536, 765),
        cell_bboxes={(1, 0): BBox(84, 751, 254, 765), (1, 1): amount},
        currency="CNY",
    )
    right = TableData(
        ordinal=1,
        grid=[
            ["项目", *dates.values()],
            ["计", "42" if change == "tail_amount" else "", ""],
            ["负债和所有者权益（或股东 权益）总计", "800", "600"],
        ],
        title="母公司资产负债表" if change == "next_statement" else None,
        page_no=79,
        pages=[79],
        extractor=Extractor.PDF_LINES,
        header_rows=2,
        period_labels=dates,
        numeric_column_edges=dict(left.numeric_column_edges),
        table_bbox=BBox(84, 76, 536, 133),
        cell_bboxes={(1, 0): BBox(84, 90, 254, 104)},
    )
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=78, height=842, tables=[left]),
            PageData(page_no=79, height=842, tables=[right]),
        ],
    )
    merge_continuations(result)
    if change is not None:
        assert left.grid[1][0] == label
        return
    assert left.grid[1] == [label + "计", "500", "400"]
    assert left.raw_overrides[1, 0] == label
    assert left.cell_bboxes[1, 1] == amount and left.row_pages[1] == [78]
    assert left.grid[2][0] == "计" and left.row_pages[2] == [79]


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


def test_joined_year_end_dates_require_both_native_column_boxes():
    words = [
        (330, 82, 353, 92, "2024"),
        (355, 82, 395, 92, "年12月31日"),
        (450, 82, 473, 92, "2023"),
        (475, 82, 515, 92, "年12月31日"),
    ]
    caption = "2024 年12月31日 2023 年12月31日"
    line = BBox(330, 82, 515, 92)
    assert _joined_year_end_columns(caption, line, words) == [
        ("2024年12月31日", BBox(330, 82, 395, 92)),
        ("2023年12月31日", BBox(450, 82, 515, 92)),
    ]
    assert _joined_year_end_columns(caption, line, words[:-1]) == []
    assert _joined_year_end_columns("截至 " + caption, line, words) == []


@pytest.mark.parametrize("change", [None, "year", "swap", "scope", "preceding_row"])
def test_short_balance_page_requires_an_exact_equity_continuation(change):
    left = TableData(
        grid=[["流动负债合计", "120", "100"], ["负债合计", "180", "160"]],
        title="合并资产负债表",
        page_no=1,
        pages=[1],
        extractor=Extractor.PDF_TEXT,
        statement_kind=StatementKind.BALANCE_SHEET,
        period_labels={1: "2024年12月31日", 2: "2023年12月31日"},
        numeric_column_edges={1: 240, 2: 340},
        table_bbox=BBox(20, 80, 360, 390),
        unit="千",
        scale=1000,
        currency="CNY",
    )
    right = TableData(
        ordinal=1,
        grid=[["股东权益", "", ""], ["负债和股东权益总计", "310", "280"]],
        page_no=2,
        pages=[2],
        extractor=Extractor.PDF_TEXT,
        period_labels=dict(left.period_labels),
        numeric_column_edges=dict(left.numeric_column_edges),
        table_bbox=BBox(20, 80, 360, 460),
        cell_bboxes={(1, 1): BBox(200, 300, 240, 315)},
        header_rows=1,
        unit=left.unit,
        scale=left.scale,
        currency=left.currency,
    )
    if change == "year":
        right.period_labels[2] = "2022年12月31日"
    elif change == "swap":
        right.period_labels = {1: "2023年12月31日", 2: "2024年12月31日"}
    elif change == "scope":
        right.title = "母公司资产负债表"
    elif change == "preceding_row":
        left.grid.pop()
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=1, height=840, tables=[left]),
            PageData(page_no=2, height=840, tables=[right]),
        ],
    )
    merge_continuations(result)

    if change is None:
        assert result.tables == [left]
        assert left.grid[-1][1:] == ["310", "280"]
        assert left.row_pages[-1] == [2]
        assert left.row_bboxes[-1][1] == right.cell_bboxes[1, 1]
    else:
        assert result.tables == [left, right]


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


def test_annual_balance_uses_geometry_for_relative_headers_and_continuation():
    first = TableData(
        grid=[
            ["项目", "", "期末余额", "", "期初余额"],
            ["货币资金", "100", "", "90", ""],
        ],
        title="合并资产负债表",
        statement_kind=StatementKind.BALANCE_SHEET,
        header_rows=1,
        pages=[1],
        extractor=Extractor.PDF_LINES,
        numeric_column_edges={1: 240, 3: 360},
        cell_bboxes={(0, 2): BBox(150, 100, 235, 110), (0, 4): BBox(260, 100, 355, 110)},
        table_bbox=BBox(20, 100, 400, 800),
    )
    first.quality.extraction_parameters.update(
        report_period_start="2024-01-01",
        report_period_end="2024-12-31",
        report_period_text="报告期 2024年1月1日至2024年12月31日",
    )
    tail = TableData(
        grid=[["资产总计", "230", "", "200", ""]],
        ordinal=1,
        pages=[2],
        extractor=Extractor.PDF_LINES,
        numeric_column_edges={1: 240, 3: 360},
        table_bbox=BBox(20, 100, 400, 300),
    )
    tail.quality.extraction_parameters.update(first.quality.extraction_parameters)
    pages = [
        PageData(page_no=1, height=842, tables=[first]),
        PageData(page_no=2, height=842, tables=[tail]),
    ]
    missing_report_period = deepcopy(first)
    del missing_report_period.quality.extraction_parameters["report_period_text"]
    annotate_annual_relative_columns(missing_report_period)
    assert missing_report_period.period_labels == {}

    annotate_annual_relative_columns(first)
    result = ParseResult(source_kind=SourceKind.NATIVE_PDF, pages=pages)
    merge_continuations(result)
    assert result.tables == [first]
    assert first.row_pages[-1] == [2]
    assert first.grid[-1][1:4] == ["230", "", "200"]
    assert {col: p.period_end for col, p in detect_period_columns(first).items()} == {
        1: date(2024, 12, 31),
        3: date(2023, 12, 31),
    }


@pytest.mark.parametrize(
    ("title", "kind", "headers", "period_start"),
    [
        ("合并资产负债表", StatementKind.BALANCE_SHEET, ["本年年末数", "上年年末数"], None),
        ("合并现金流量表", StatementKind.CASH_FLOW, ["本年金额", "上年金额"], date(2024, 1, 1)),
    ],
)
def test_relative_annual_short_continuation(title, kind, headers, period_start):
    def table(page, heading, label):
        result = TableData(
            grid=[["项目", "附注", *headers], [label, "七、20", "1000", "900"]],
            statement_kind=kind,
            extractor=Extractor.PDF_LINES,
            header_rows=1,
            pages=[page],
            page_no=page,
            ordinal=page,
            currency="CNY",
            unit="元",
            scale=1,
            table_bbox=BBox(50, 130, 550, 340),
            cell_bboxes={
                (0, 2): BBox(350, 131, 450, 145),
                (0, 3): BBox(450, 131, 550, 145),
                (1, 2): BBox(350, 151, 450, 165),
                (1, 3): BBox(450, 151, 550, 165),
            },
        )
        peers = [
            ("2024 年 12 月 31 日", [48, 72, 151, 84]),
            (heading, [240, 105, 350, 117]),
            ("1000", [414, 152, 445, 163]),
            ("900", [517, 152, 545, 163]),
        ]
        annotate_pdf_context(
            result,
            {
                "blocks": [
                    {"lines": [{"spans": [{"text": text}], "bbox": box} for text, box in peers]}
                ]
            },
        )
        without_calendar = deepcopy(result)
        annotate_annual_relative_columns(without_calendar)
        assert without_calendar.period_labels == {}
        result.quality.extraction_parameters["accounting_year_text"] = "会计年度为公历年度"
        conflicting_report = deepcopy(result)
        conflicting_report.quality.extraction_parameters.update(
            report_period_start="2025-01-01",
            report_period_end="2025-12-31",
            report_period_text="2025 年度",
        )
        annotate_annual_relative_columns(conflicting_report)
        assert conflicting_report.period_labels == {}
        annotate_annual_relative_columns(result)
        return result

    first = table(1, title, "资产总计" if period_start is None else "经营活动产生的现金流量净额")
    tail = table(
        2, f"{title} - 续", "权益合计" if period_start is None else "期末现金及现金等价物余额"
    )
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        pages=[
            PageData(page_no=1, height=842, tables=[first]),
            PageData(page_no=2, height=842, tables=[tail]),
        ],
    )
    merge_continuations(result)

    assert result.tables == [first]
    assert first.row_pages[-1] == [2]
    assert first.grid[-1][2:] == ["1000", "900"]
    periods = detect_period_columns(first)
    assert periods[2].period_end == date(2024, 12, 31) and periods[2].period_start == period_start
    assert periods[3].period_end == date(2023, 12, 31)
    assert periods[3].period_start == (date(2023, 1, 1) if period_start else None)


@pytest.mark.parametrize("breaks", [None, "another_page", "separate_amount", "outside_amount"])
def test_wrapped_sign_note_requires_the_same_physical_amount_row(breaks):
    amount_box = BBox(200, 100, 300, 120 if breaks != "outside_amount" else 110)
    tail_page = 2 if breaks == "another_page" else 1
    table = TableData(
        grid=[
            ['四、利润总额（亏损总额以"－"号填', "100"],
            ["列）", "10" if breaks == "separate_amount" else None],
        ],
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.PDF_LINES,
        row_pages=[[1], [tail_page]],
        cell_bboxes={
            (0, 0): BBox(20, 100, 180, 110),
            (0, 1): amount_box,
            (1, 0): BBox(20, 110, 180, 120),
        },
    )
    restore_wrapped_income_labels(table)
    assert table.cell_bboxes[0, 1] == amount_box
    assert table.grid[0][1] == "100"
    assert table.grid[1][0] == "列）"
    if breaks:
        assert table.raw_overrides == {}
        return
    assert signed_income_label(table.grid[0][0] or "") == "利润总额"
    assert table.cell_bboxes[0, 0] == BBox(20, 100, 180, 120)
    assert table.raw_overrides[0, 0].endswith("\n列）")
    assert signed_income_label("利润总额（不含持续经营损益）") is None

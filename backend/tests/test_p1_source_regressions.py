"""P1 验收发现的来源保真回归：真实 HTML 尾列、续表块与 Decimal 边界。"""

from __future__ import annotations

import json
from decimal import Decimal, localcontext
from pathlib import Path

import pytest

from app.chunking.tables import _fmt
from app.ingest.continuations import merge_continuations
from app.ingest.html_tables import extract_tables
from app.ingest.models import (
    BBox,
    BlockData,
    BlockKind,
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.normalize import parse_number


def test_real_jpm_trailing_rowspan_survives_every_inherited_row() -> None:
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/p1/jpm-rowspan-tail.json").read_text(encoding="utf-8")
    )
    table = extract_tables(fixture["html"])[0]
    assert table.grid[1][6] == "Regulatory Minimum ratios(a)"
    assert table.grid[2][6] == "Regulatory Minimum ratios(a)"
    assert table.spans[(1, 6)] == (2, 3)
    assert table.grid[2][7:9] == [None, None]


def test_new_rowspan_is_not_consumed_on_its_anchor_row() -> None:
    table = extract_tables(
        '<table><tr><td>A</td><td rowspan="3"> X&#160;Y </td></tr>'
        "<tr><td>B</td></tr><tr><td>C</td></tr><tr><td>D</td><td>4</td></tr></table>"
    )[0]
    assert table.grid == [["A", "X Y"], ["B", "X Y"], ["C", "X Y"], ["D", "4"]]
    assert table.raw_text_at(1, 1) == " X\u00a0Y "
    assert table.raw_text_at(2, 1) == " X\u00a0Y "
    assert not table.padded


def test_real_jpm_hidden_layout_gap_keeps_trailing_rowspan_columns() -> None:
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/p1/jpm-rowspan-364.json").read_text(encoding="utf-8")
    )
    table = extract_tables(fixture["html"])[0]
    assert table.grid[3][36] == "Fair value at Dec. 31, 2024"
    assert (
        table.grid[3][42] == "Change in unrealized gains/(losses) related to financial instruments "
        "held at Dec. 31, 2024"
    )
    assert table.grid[3][33:36] == ["", "", ""]
    assert table.padded


@pytest.mark.parametrize("explicit_row_pages", [True, False])
def test_merged_pdf_block_resolves_to_logical_table(explicit_row_pages: bool) -> None:
    # 与真实平安银行 126/127 页同构：页尾利润表与无标题续页。
    left = TableData(
        grid=[["项目", "2024", "2023"], ["营业收入", "100", "90"]],
        ordinal=10,
        page_no=126,
        pages=[126],
        header_rows=1,
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.PDF_TEXT,
        period_labels={1: "2024年度", 2: "2023年度"},
        numeric_column_edges={1: 200, 2: 300},
        row_pages=[[126], [126]] if explicit_row_pages else [],
        table_bbox=BBox(20, 500, 540, 800),
    )
    right = TableData(
        grid=[["营业成本", "60", "55"]],
        ordinal=11,
        page_no=127,
        pages=[127],
        extractor=Extractor.PDF_TEXT,
        row_pages=[[127]],
        numeric_column_edges={1: 200, 2: 300},
        table_bbox=BBox(20, 100, 540, 300),
    )
    blocks = [
        BlockData(BlockKind.TABLE, 0, page_no=126, source_table_ordinal=10),
        BlockData(BlockKind.TABLE, 1, page_no=127, source_table_ordinal=11),
    ]
    result = ParseResult(
        source_kind=SourceKind.NATIVE_PDF,
        blocks=blocks,
        pages=[
            PageData(126, height=842, tables=[left], blocks=blocks[:1]),
            PageData(127, height=842, tables=[right], blocks=blocks[1:]),
        ],
    )
    merge_continuations(result)
    assert len(result.tables) == 1
    assert [block.source_table_ordinal for block in result.blocks] == [10, 10]
    assert result.pages[1].blocks[0].source_table_ordinal == 10
    assert result.tables[0].row_origins[-1]["table_ordinal"] == 11
    assert result.tables[0].row_pages[-1] == [127]
    assert result.tables[0].row_pages == [[126], [126], [127]]
    assert len(result.tables[0].row_bboxes) == result.tables[0].n_rows


@pytest.mark.parametrize(
    "text", ["1234567890123456789012.12345678", "(1234567890123456789012.12345678)"]
)
def test_decimal_parsing_and_chunk_formatting_do_not_round_source(text: str) -> None:
    expected = Decimal("-1234567890123456789012.12345678" if text.startswith("(") else text)
    with localcontext() as context:
        context.prec = 12
        value = parse_number(text)
        assert value == expected
        assert _fmt(value) == str(expected)


@pytest.mark.parametrize(
    ("text", "expected"), [("1.2300", "1.23"), ("100.00", "100"), ("-0.00", "-0"), ("1E+2", "100")]
)
def test_decimal_format_keeps_existing_golden_style(text: str, expected: str) -> None:
    assert _fmt(Decimal(text)) == expected

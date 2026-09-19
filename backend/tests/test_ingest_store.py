"""落库映射的测试（纯函数，不连数据库）。

落库的真实 SQL 行为由 `tests/test_ingest_store_integration.py` 覆盖（标记
`integration`，默认不跑）。这里守的是**映射本身**：三态语义、`header_path` 的
分级形态、原文保真、跨度与 bbox 的落点 —— 这些错了不会报错，只会静默写进错的数据。
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.ingest import parse_html_filing
from app.ingest.models import BBox, Extractor, SourceKind, StatementKind, TableData
from app.ingest.store import build_cell_rows, build_table_row, content_hash

# 与真实申报同构：前导空行 + 期间行 + 科目行（含 colspan 合并与被覆盖格）
FILING = """
<html><body><table>
  <tr><td colspan="4"></td></tr>
  <tr><td></td><td>September 27, 2025</td><td>September 28, 2024</td><td></td></tr>
  <tr><td>ASSETS:</td><td></td><td></td><td></td></tr>
  <tr><td>Cash and cash equivalents</td><td>29,943</td><td>30,737</td><td></td></tr>
  <tr><td>Total assets</td><td>364,980</td><td>352,583</td><td></td></tr>
  <tr><td>Total liabilities and shareholders&rsquo; equity</td>
      <td>364,980</td><td>352,583</td><td></td></tr>
</table></body></html>
"""


def _enriched_table() -> TableData:
    result = parse_html_filing(FILING.encode("utf-8"), filename="bs.htm")
    assert len(result.tables) == 1
    return result.tables[0]


def _cell(rows: list[dict[str, object]], row_idx: int, col_idx: int) -> dict[str, object]:
    for row in rows:
        if row["row_idx"] == row_idx and row["col_idx"] == col_idx:
            return row
    raise AssertionError(f"({row_idx}, {col_idx}) 不在映射结果里")


class TestContentHash:
    def test_is_hex_sha256_and_content_addressed(self):
        digest = content_hash(b"abc")
        assert len(digest) == 64
        assert digest == content_hash(b"abc")
        assert digest != content_hash(b"abd")


class TestTableRow:
    def test_maps_quality_kind_and_column_range(self):
        table = _enriched_table()
        doc_id = uuid.uuid4()
        row = build_table_row(table, table_id=uuid.uuid4(), doc_id=doc_id)

        assert row["doc_id"] == doc_id
        assert row["statement_kind"] is StatementKind.BALANCE_SHEET
        assert row["extractor"] is Extractor.HTML_TABLE
        assert row["n_rows"] == table.n_rows
        assert row["header_rows"] == table.header_rows
        # 有效列范围与 quality 的 jsonb 形态（ADR-0012 的新增字段）
        assert (row["data_col_start"], row["data_col_end"]) == table.data_col_range()
        quality = row["extract_quality"]
        assert isinstance(quality, dict)
        assert {"is_rectangular", "numeric_ratio", "anchor_hits"} <= set(quality)
        # HTML 源没有页：page_no / spans_pages / source_pages 都为空
        assert row["page_no"] is None
        assert row["spans_pages"] == []
        assert row["source_pages"] is None

    def test_pdf_table_keeps_page_and_spans_pages(self):
        table = TableData(
            grid=[["a", "1"]],
            page_no=7,
            pages=[7],
            ordinal=3,
            extractor=Extractor.PDF_TEXT,
        )
        row = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
        assert row["page_no"] == 7
        assert row["spans_pages"] == [7]


class TestCellRows:
    def test_three_states_of_emptiness(self):
        """`None`（被合并覆盖）/ `""`（源表为空）/ 有内容 —— 三者必须分别落成 covered/empty/..."""
        table = TableData(grid=[["Total assets", "1,234", None], ["", "", ""]])
        rows = build_cell_rows(table, table_id=uuid.uuid4())

        assert _cell(rows, 0, 0)["value_type"] == "text"
        assert _cell(rows, 0, 1)["value_type"] == "number"
        assert _cell(rows, 0, 2)["value_type"] == "covered"
        assert _cell(rows, 1, 0)["value_type"] == "empty"
        assert _cell(rows, 0, 2)["norm_text"] is None
        assert _cell(rows, 0, 2)["raw_text"] is None

    def test_value_num_is_decimal_and_percent_keeps_number(self):
        table = TableData(grid=[["(1,234)", "12.5%", "—"]])
        rows = build_cell_rows(table, table_id=uuid.uuid4())
        assert _cell(rows, 0, 0)["value_num"] == Decimal("-1234")
        assert _cell(rows, 0, 1)["value_type"] == "percent"
        assert _cell(rows, 0, 1)["value_num"] == Decimal("12.5")
        # `—` 是"无"：value_type=empty，没有数值
        assert _cell(rows, 0, 2)["value_type"] == "empty"
        assert _cell(rows, 0, 2)["value_num"] is None

    def test_header_path_is_levels_not_joined_string(self):
        """库里是 `text[]`：分级存，不能把 `"A / B"` 塞进一个元素（会与含 " / " 的层级混淆）。"""
        table = _enriched_table()
        rows = build_cell_rows(table, table_id=uuid.uuid4())

        # 期间列拿到的是一级路径的列表，而不是拼接后的字符串
        period_cell = _cell(rows, 1, 1)
        assert period_cell["header_path"] == ["September 27, 2025"]

    def test_is_header_follows_header_rows(self):
        table = _enriched_table()
        rows = build_cell_rows(table, table_id=uuid.uuid4())
        assert table.header_rows > 0
        assert _cell(rows, 0, 0)["is_header"] is True
        assert _cell(rows, table.header_rows, 0)["is_header"] is False

    def test_covered_cell_inherits_anchor_bbox_and_span(self):
        """被覆盖格也要能反查到坐标（ADR-0012：任意单元格都能定位）。"""
        anchor_bbox = BBox(10.0, 20.0, 30.0, 40.0)
        table = TableData(
            grid=[["Merged title", None]],
            spans={(0, 0): (1, 2)},
            cell_bboxes={(0, 0): anchor_bbox},
        )
        rows = build_cell_rows(table, table_id=uuid.uuid4())

        assert _cell(rows, 0, 0)["col_span"] == 2
        assert _cell(rows, 0, 0)["bbox"] == [10.0, 20.0, 30.0, 40.0]
        covered = _cell(rows, 0, 1)
        assert covered["value_type"] == "covered"
        assert covered["bbox"] == [10.0, 20.0, 30.0, 40.0]

    def test_raw_text_keeps_original_when_normalization_rewrote_it(self):
        """`raw_text` 保真（ADR-0012）：归一化改写过就存原文。"""
        table = TableData(
            grid=[["Total liabilities and shareholders' equity"]],
            raw_overrides={(0, 0): "Total liabilities and shareholders\u2019 equity"},
        )
        rows = build_cell_rows(table, table_id=uuid.uuid4())

        assert _cell(rows, 0, 0)["norm_text"] == "Total liabilities and shareholders' equity"
        assert _cell(rows, 0, 0)["raw_text"] == "Total liabilities and shareholders\u2019 equity"

    def test_cell_count_equals_expanded_matrix(self):
        """展开后的矩阵：行数 × 列数必须逐格落库（不缺列、不重复）。"""
        table = _enriched_table()
        rows = build_cell_rows(table, table_id=uuid.uuid4())
        assert len(rows) == table.n_rows * table.n_cols
        assert len({(r["row_idx"], r["col_idx"]) for r in rows}) == len(rows)


class TestSourceKindMapping:
    def test_html_filing_is_recorded_as_source_kind(self):
        result = parse_html_filing(FILING.encode("utf-8"), filename="bs.htm")
        assert result.source_kind is SourceKind.HTML_FILING

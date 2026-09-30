"""落库映射的测试（纯函数，不连数据库）。

落库的真实 SQL 行为由 `tests/test_ingest_store_integration.py` 覆盖（标记
`integration`，默认不跑）。这里守的是**映射本身**：三态语义、`header_path` 的
分级形态、原文保真、跨度与 bbox 的落点 —— 这些错了不会报错，只会静默写进错的数据。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from app.ingest import parse_html_filing
from app.ingest.models import BBox, Extractor, SourceKind, StatementKind, TableData
from app.ingest.store import (
    build_block_rows,
    build_cell_rows,
    build_chunk_rows,
    build_table_row,
    build_text_chunk_rows,
    content_hash,
)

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
        assert row["source_pages"] == {"rows": {"0": {"pages": [7], "bboxes": [None, None]}}}

    def test_table_row_persists_pdf_filing_period_context(self):
        table = TableData(grid=[["期末余额"]], filing_period_end=date(2024, 3, 31))

        row = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())

        assert row["extract_quality"]["filing_period_end"] == "2024-03-31"

    def test_source_pages_preserves_cross_page_logical_rows_and_bboxes(self):
        table = TableData(
            grid=[["continued", "10"]],
            pages=[7, 8],
            row_pages=[[7, 8]],
            row_bboxes=[[BBox(1, 2, 3, 4), BBox(5, 6, 7, 8)]],
            extractor=Extractor.PDF_TEXT,
        )
        row = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
        assert row["source_pages"] == {
            "rows": {
                "0": {
                    "pages": [7, 8],
                    "bboxes": [[1, 2, 3, 4], [5, 6, 7, 8]],
                }
            }
        }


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

    def test_covered_cell_without_bboxes_never_scans_spans(self):
        """HTML 路径（没有坐标）下，覆盖格不该去遍历 spans。

        2026-09-21 优化审查 O-02：HTML 路径的 `cell_bboxes` 恒为空，而
        `_anchor_bbox_of` 仍对每个覆盖格线性扫一遍 spans —— 实测一份真实年报
        （493 表 / 68,532 格）触发 32,869 次注定返回 `None` 的扫描。
        这里用计数 dict 把"不再扫"这件事钉住：短路被顺手去掉时测试会红。
        """

        class _CountingSpans(dict[tuple[int, int], tuple[int, int]]):
            def __init__(self, *args: object, **kwargs: object) -> None:
                super().__init__(*args, **kwargs)
                self.items_calls = 0

            def items(self):
                self.items_calls += 1
                return super().items()

        spans = _CountingSpans({(0, 0): (1, 2)})
        table = TableData(grid=[["Merged title", None]], spans=spans)  # cell_bboxes 为空

        rows = build_cell_rows(table, table_id=uuid.uuid4())

        assert spans.items_calls == 0
        assert _cell(rows, 0, 1)["value_type"] == "covered"
        assert _cell(rows, 0, 1)["bbox"] is None

    def test_iter_cells_reads_n_cols_once_per_table(self):
        """`n_cols` 是 `max(行长)`：取一次即可，写在行循环里会变成 O(行数²)。"""

        class _CountingCols(TableData):
            def __init__(self, *args: object, **kwargs: object) -> None:
                super().__init__(*args, **kwargs)  # type: ignore[arg-type]
                self.n_cols_reads = 0

            @property
            def n_cols(self) -> int:
                self.n_cols_reads += 1
                return super().n_cols

        table = _CountingCols(grid=[["a", "b"], ["c", "d"], ["e", "f"]])

        cells = list(table.iter_cells())

        assert table.n_cols_reads == 1
        assert len(cells) == 6  # 语义没变：仍是 3 行 × 2 列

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


class TestBlockRows:
    """版面块落库映射：parent_block_id 标题树由 heading_level 栈推导。"""

    def _blocks(self) -> list:
        from app.ingest.models import BlockData, BlockKind

        return [
            BlockData(BlockKind.TITLE, 0, text="Chapter", heading_level=1),
            BlockData(BlockKind.PARA, 1, text="para1"),
            BlockData(BlockKind.TITLE, 2, text="Section", heading_level=2),
            BlockData(BlockKind.PARA, 3, text="para2"),
            BlockData(BlockKind.TITLE, 4, text="Next chapter", heading_level=1),
        ]

    def test_title_tree_parents(self):
        rows = build_block_rows(self._blocks(), doc_id=uuid.uuid4())
        parents = [r["parent_block_id"] for r in rows]
        # h1 无父；para1 挂 h1；h2 挂 h1（弹出同级的空栈项后）；para2 挂 h2；
        # 第二个 h1 弹出 h2/h1 → 无父
        assert parents[0] is None
        assert parents[1] == rows[0]["block_id"]
        assert parents[2] == rows[0]["block_id"]
        assert parents[3] == rows[2]["block_id"]
        assert parents[4] is None

    def test_order_index_and_text(self):
        rows = build_block_rows(self._blocks(), doc_id=uuid.uuid4())
        assert [r["order_index"] for r in rows] == [0, 1, 2, 3, 4]
        assert rows[0]["text"] == "Chapter"
        assert all(r["doc_id"] == rows[0]["doc_id"] for r in rows)

    def test_blocks_without_headings_have_no_parent(self):
        """实测结论的钉子：AAPL/MSFT 申报没有 heading 标签——标题树为空是设计行为。"""
        from app.ingest.models import BlockData, BlockKind

        blocks = [
            BlockData(BlockKind.PARA, 0, text="正文"),
            BlockData(BlockKind.TABLE, 1, text=""),
        ]
        rows = build_block_rows(blocks, doc_id=uuid.uuid4())
        assert all(r["parent_block_id"] is None for r in rows)


class TestChunkRows:
    """切片落库映射（ADR-0017 row_qi 配方）：FILING 表 → 3 行片 + 1 intro 片。"""

    def test_filing_produces_row_and_intro_chunks(self):
        from app.chunking import ChunkType
        from app.ingest import parse_document

        result = parse_document(FILING.encode("utf-8"), filename="bs.htm")
        table = result.tables[0]
        doc_id, table_id = uuid.uuid4(), uuid.uuid4()

        rows = build_chunk_rows(table, table_id=table_id, doc_id=doc_id)

        assert len(rows) == 4
        kinds = [r["chunk_type"] for r in rows]
        assert kinds == [ChunkType.ROW, ChunkType.ROW, ChunkType.ROW, ChunkType.INTRO]
        assert all(r["doc_id"] == doc_id and r["table_id"] == table_id for r in rows)
        assert all(r["has_header_path"] for r in rows)
        # row 片的 row_idx 指向 grid 数据行；intro 片为 None
        # （FILING 的 header_rows=3：空行 + 期间行 + ASSETS: 行）
        assert [r["row_idx"] for r in rows if r["chunk_type"] is ChunkType.ROW] == [3, 4, 5]
        assert rows[-1]["row_idx"] is None

    def test_row_chunk_text_is_self_contained(self):
        from app.ingest import parse_document

        result = parse_document(FILING.encode("utf-8"), filename="bs.htm")
        rows = build_chunk_rows(result.tables[0], table_id=uuid.uuid4(), doc_id=uuid.uuid4())
        total_assets = next(r for r in rows if "Total assets" in str(r["text"]))
        assert total_assets["text"] == (
            "资产负债表。ASSETS: 下，Total assets："
            "September 27, 2025 为 364980；September 28, 2024 为 352583。"
            " 常见问法：Total assets 是多少？"
            "Total assets 在 September 27, 2025 是多少？"
        )

    def test_degenerate_table_has_no_header_path_flag(self):
        from app.ingest.models import TableData

        table = TableData(grid=[["Note 1", "5"]])
        rows = build_chunk_rows(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
        assert len(rows) == 2  # 1 行片 + 1 intro 片
        assert rows[0]["has_header_path"] is False
        assert rows[0]["row_idx"] == 0


class TestTextChunkRows:
    """text 片的块跨度必须落库（2026-09-21 审查 R-15）。

    chunking 层产出 first_block/last_block 的用途（small-to-big）写在
    docstring 里，但落库时一度把它们丢在函数返回即释放的栈上 —— 库里查不到，
    P3/P4 只能重跑解析。这里把"跨度进了 chunks 行"钉死。
    """

    @staticmethod
    def _blocks() -> list:
        from app.ingest.models import BlockData, BlockKind

        return [
            BlockData(BlockKind.TITLE, 0, text="Chapter", heading_level=1),
            BlockData(BlockKind.PARA, 1, text="第一段"),
            BlockData(BlockKind.PARA, 2, text="第二段"),
            BlockData(BlockKind.TITLE, 3, text="Section", heading_level=2),
            BlockData(BlockKind.PARA, 4, text="第三段"),
        ]

    def test_block_span_is_persisted(self):
        from app.chunking.text import text_chunks

        chunks = text_chunks(self._blocks())
        rows = build_text_chunk_rows(chunks, doc_id=uuid.uuid4())

        # Chapter 下两段 → 1 片；Section 下第三段 → 1 片
        assert len(rows) == 2
        assert rows[0]["min_block_order"] == chunks[0].first_block == 1
        assert rows[0]["max_block_order"] == chunks[0].last_block == 2
        assert rows[1]["min_block_order"] == 4
        assert rows[1]["max_block_order"] == 4

    def test_block_id_stays_none_span_columns_carry_the_range(self):
        """单值 FK 表达不了跨块范围：block_id 恒 NULL 是设计，范围走两个整数列。"""
        from app.chunking.text import text_chunks

        rows = build_text_chunk_rows(text_chunks(self._blocks()), doc_id=uuid.uuid4())
        assert all(r["block_id"] is None and r["table_id"] is None for r in rows)
        assert all(r["min_block_order"] is not None for r in rows)

    def test_heading_boundary_splits_the_span(self):
        """标题开新片：两片的块范围不重叠，顺序与 order_index 一致。"""
        from app.chunking.text import text_chunks

        rows = build_text_chunk_rows(text_chunks(self._blocks()), doc_id=uuid.uuid4())
        first, second = rows
        assert first["max_block_order"] < second["min_block_order"]

    def test_empty_blocks_produce_no_rows(self):
        assert build_text_chunk_rows([], doc_id=uuid.uuid4()) == []

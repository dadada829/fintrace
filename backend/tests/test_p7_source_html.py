"""F1b/F1c 来源安全阅读表示的纯函数回归：合并格、Unicode、PDF 页面几何。"""

from types import SimpleNamespace
from uuid import uuid4

import pymupdf

from app.api.schemas.read_models import SourcePdfPageView
from app.diligence.source_reader import (
    _column_header,
    _paragraph_views,
    _pdf_page_view,
    _pdf_target,
    _row_label,
    _table_view,
    _utf16_length,
    _validate_bbox,
)
from app.errors import ValidationError
from app.ingest.models import BlockKind, CellKind


def _cell(
    row: int, col: int, text: str, *, row_span: int = 1, col_span: int = 1, kind=CellKind.TEXT
):
    return SimpleNamespace(
        cell_id=uuid4(),
        row_idx=row,
        col_idx=col,
        row_span=row_span,
        col_span=col_span,
        raw_text=text,
        header_path=[],
        is_header=row == 0,
        value_type=kind,
    )


def test_merged_cell_spans_are_preserved_and_covered_cells_are_not_rendered():
    covered = _cell(1, 1, "", kind=CellKind.COVERED)
    anchor = _cell(0, 0, "合并标题", row_span=2, col_span=2)
    table = SimpleNamespace(
        table_id=uuid4(),
        ordinal=4,
        title="合并表",
        n_rows=2,
        n_cols=3,
        header_rows=1,
        unit="million",
        scale=1000000,
        currency="USD",
        period_hint=None,
        statement_kind="other",
    )
    view = _table_view(table, [anchor, covered, _cell(0, 2, "金额")])
    assert len(view.cells) == 2
    assert view.cells[0].row_span == 2
    assert view.cells[0].col_span == 2
    assert all(cell.text != "" for cell in view.cells)


def test_utf16_offsets_keep_unicode_code_points_stable():
    text = "😀 收入"
    assert _utf16_length(text) == len(text.encode("utf-16-le")) // 2
    assert _utf16_length("😀") == 2
    assert _utf16_length("收入") == 2


def test_paragraph_highlight_uses_frozen_character_range_not_text_search():
    first, second = uuid4(), uuid4()
    blocks = [
        SimpleNamespace(
            block_id=first,
            order_index=0,
            page_no=None,
            block_type=BlockKind.PARA,
            source_anchor="html/body[1]/p[1]",
            text="重复文本",
        ),
        SimpleNamespace(
            block_id=second,
            order_index=1,
            page_no=None,
            block_type=BlockKind.PARA,
            source_anchor="html/body[1]/p[2]",
            text="😀 收入增长",
        ),
    ]
    paragraphs = _paragraph_views(blocks, {second}, start=0, end=len("😀 收入增长"))
    target = next(item for item in paragraphs if item.is_target)
    assert target.block_id == second
    assert target.highlight_start_utf16 == 0
    assert target.highlight_end_utf16 == _utf16_length("😀 收入增长")
    assert paragraphs[0].is_target is False


def test_target_context_uses_same_row_label_and_most_specific_column_header():
    header_group = _cell(0, 0, "ASSETS:", col_span=18)
    header_group.is_header = True
    header_period = _cell(1, 3, "September 27, 2025", col_span=3)
    header_period.is_header = True
    row_label = _cell(32, 0, "Total liabilities", col_span=3)
    target = _cell(32, 3, "285,508", col_span=2)
    unrelated = _cell(31, 0, "Total non-current liabilities", col_span=3)
    assert _row_label([header_group, header_period, row_label, target, unrelated], target) == (
        "Total liabilities"
    )
    assert _column_header([header_group, header_period, row_label, target], target) == (
        "September 27, 2025"
    )
    assert _row_label([header_group, header_period, target], target) is None


def test_pdf_page_geometry_keeps_unrotated_cropbox_for_rotated_and_cropped_pages():
    doc = pymupdf.open()
    try:
        page = doc.new_page(width=300, height=200)
        page.insert_text((50, 100), "TARGET 12345", fontsize=14)
        page.set_cropbox(pymupdf.Rect(20, 30, 280, 180))
        page.set_rotation(90)
        view = _pdf_page_view(page, 1)
        assert view.width == 260
        assert view.height == 150
        assert view.rotation == 90
        assert view.cropbox == [20, 30, 280, 180]
        assert _validate_bbox([0, 0, 260, 150], view) == [0, 0, 260, 150]
        assert _validate_bbox([259, 149, 260, 150], view) == [259, 149, 260, 150]
    finally:
        doc.close()


def test_pdf_page_bbox_out_of_bounds_is_rejected():
    page = SourcePdfPageView(
        page_no=1,
        width=100,
        height=100,
        rotation=0,
        cropbox=[0, 0, 100, 100],
        mediabox=[0, 0, 100, 100],
    )
    try:
        _validate_bbox([0, 0, 101, 20], page)
    except ValidationError as error:
        assert "超出" in str(error)
    else:
        raise AssertionError("out-of-bounds bbox must fail")


def test_pdf_table_cell_without_bbox_falls_back_to_page_precision():
    import asyncio

    page = SourcePdfPageView(
        page_no=85,
        width=594,
        height=774,
        rotation=0,
        cropbox=[0, 0, 594, 774],
        mediabox=[0, 0, 594, 774],
    )
    target = asyncio.run(
        _pdf_target(
            None,  # type: ignore[arg-type]
            {"kind": "table_cell", "bbox": None, "raw_text": "3,953,624"},
            uuid4(),
            page,
        )
    )
    assert target.precision == "page"
    assert target.bbox is None
    assert target.bbox_source == "none"

"""ADR-0059：边界、区域配对、续表保护和真实原页内容守恒。"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from app.chunking.text import text_chunks
from app.ingest.continuations import merge_continuations
from app.ingest.layout import pdf_page_blocks
from app.ingest.models import (
    BBox,
    BlockKind,
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    TableData,
)
from app.ingest.parser import parse_html_filing, parse_pdf
from app.ingest.pdf_demote import restore_pdf_text
from app.ingest.quality import compute_quality

FIXTURE = Path(__file__).parent / "fixtures/p3/complete-source-v1"


def paragraph(text, y=100):
    return {
        "type": 0,
        "bbox": [10, y, 300, y + 15],
        "lines": [
            {"spans": [{"text": text, "size": 10, "flags": 0, "bbox": [10, y, 300, y + 15]}]}
        ],
    }


def result_with(tables, layouts):
    pages = []
    for index, layout in enumerate(layouts, 1):
        local = [t for t in tables if t.page_no == index]
        regions = [t for t in local if t.table_bbox is not None]
        blocks = pdf_page_blocks(
            layout,
            [t.table_bbox for t in regions],
            page_no=index,
            page_height=800,
            table_ordinals=[t.ordinal for t in regions],
        )
        pages.append(PageData(page_no=index, height=800, tables=local, blocks=blocks))
    return ParseResult(
        source_kind=SourceKind.NATIVE_PDF, pages=pages, blocks=[b for p in pages for b in p.blocks]
    )


def mock_document(monkeypatch, layouts):
    class Document:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __getitem__(self, index):
            return SimpleNamespace(get_text=lambda mode: layouts[index])

    monkeypatch.setattr(
        "app.ingest.pdf_demote._import_pymupdf",
        lambda: SimpleNamespace(open=lambda **kwargs: Document()),
    )


@pytest.mark.parametrize(
    "grid,expected",
    [
        ([["label", "words"]], True),
        ([["label", "100"], ["unequal"]], True),
        ([["1", "2", "3", *["word"] * 17]], False),  # 密度恰等于 0.15
        ([["label", "100"]], False),
    ],
)
def test_quality_boundary_and_reasons(monkeypatch, grid, expected, caplog):
    table = TableData(
        grid=grid,
        page_no=1,
        pages=[1],
        ordinal=7,
        extractor=Extractor.PDF_TEXT,
        table_bbox=BBox(0, 80, 400, 200),
    )
    layouts = [{"blocks": [paragraph("original paragraph")]}]
    parsed = result_with([table], layouts)
    mock_document(monkeypatch, layouts)
    with caplog.at_level("INFO", logger="fintrace.ingest"):
        restore_pdf_text(parsed, b"fixture")
    assert (not parsed.tables) is expected
    if expected:
        assert "original paragraph" in " ".join(c.text for c in text_chunks(parsed.blocks))
        assert "pdf_table_demoted_to_text" in caplog.text
        assert "表7" in parsed.warnings[0] and "pdf_text" in parsed.warnings[0]
        assert all(
            reason in parsed.warnings[0] for reason in compute_quality(table).rejection_reasons
        )
    else:
        assert parsed.tables == [table] and not parsed.warnings


def test_overlap_and_missing_bbox_do_not_suppress_or_duplicate_text(monkeypatch):
    low = TableData(
        grid=[["narrative"]], ordinal=0, page_no=1, pages=[1], table_bbox=BBox(0, 80, 400, 300)
    )
    high = TableData(
        grid=[["Cash", "100"]], ordinal=1, page_no=1, pages=[1], table_bbox=BBox(0, 80, 400, 150)
    )
    missing = TableData(grid=[["narrative"]], ordinal=2, page_no=1, pages=[1])
    # 同一原生 block 同时含表中金额和表外正文，不能按整块中心裁决。
    block = paragraph("Cash 100")
    block["lines"] += paragraph("outside narrative", 200)["lines"]
    block["bbox"] = [10, 100, 300, 215]
    layouts = [{"blocks": [block]}]
    parsed = result_with([low, high, missing], layouts)
    mock_document(monkeypatch, layouts)
    restore_pdf_text(parsed, b"fixture")
    assert parsed.tables == [high]
    assert [b.text for b in parsed.blocks if b.block_type is BlockKind.PARA] == [
        "outside narrative"
    ]
    assert [b.source_table_ordinal for b in parsed.blocks if b.block_type is BlockKind.TABLE] == [1]


def test_demote_after_merge_preserves_recoverable_low_density_continuation(monkeypatch):
    from app.ingest.models import StatementKind

    left = TableData(
        grid=[["2024", "2023"], ["100", "90"]],
        page_no=1,
        pages=[1],
        ordinal=3,
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.INCOME_STATEMENT,
        period_labels={0: "2024年度", 1: "2023年度"},
        label_column=0,
        numeric_column_edges={0: 100, 1: 200},
        table_bbox=BBox(0, 500, 400, 790),
    )
    right = TableData(
        grid=[["continued", "word"]] * 8 + [["60", "55"]],
        page_no=2,
        pages=[2],
        ordinal=4,
        extractor=Extractor.PDF_LINES,
        label_column=0,
        numeric_column_edges={0: 100, 1: 200},
        table_bbox=BBox(0, 80, 400, 250),
    )
    # 用真实续表回归已覆盖的几何匹配协议；此处专测合并前低密度不可提前丢弃。
    assert compute_quality(right).is_low_quality
    layouts = [{"blocks": []}, {"blocks": []}]
    parsed = result_with([left, right], layouts)
    monkeypatch.setattr(
        "app.ingest.continuations._column_mapping", lambda left, right: {0: 0, 1: 1}
    )
    merge_continuations(parsed)
    assert len(parsed.tables) == 1 and not compute_quality(left).is_low_quality
    before = deepcopy(parsed)
    restore_pdf_text(parsed, b"not opened when no tables demoted")
    assert parsed == before
    assert left.pages == [1, 2] and left.row_origins[-1]["table_ordinal"] == 4
    assert parsed.pages[1].blocks[0].source_table_ordinal == 3


@pytest.mark.parametrize("stem", ["ashare-000333-2024-page58", "ashare-002594-2024-page28"])
def test_real_pages_restore_native_paragraphs_once_in_reading_order(stem):
    raw = (FIXTURE / (stem + ".pdf")).read_bytes()
    parsed = parse_pdf(raw)
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        expected = pdf_page_blocks(
            doc[0].get_text("dict"), [], page_no=1, page_height=doc[0].rect.height
        )
    actual = parsed.blocks
    assert Counter(b.text for b in actual) == Counter(b.text for b in expected)
    assert [(b.block_type, b.text, b.bbox) for b in actual] == [
        (b.block_type, b.text, b.bbox) for b in expected
    ]
    assert [b.order_index for b in actual] == list(range(len(actual)))
    assert not parsed.tables


def test_html_low_density_structure_is_unchanged():
    parsed = parse_html_filing(
        b"<table><tr><td>narrative</td><td>text</td></tr>"
        b"<tr><td>other narrative</td><td>more text</td></tr></table>"
    )
    assert len(parsed.tables) == 1
    assert not any("转正文" in w for w in parsed.warnings)

"""真实原页复现：排版表正文切片与分行年/月日列头。"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import pymupdf
import pytest

from app.chunking.tables import chunk_table
from app.chunking.text import text_chunks
from app.ingest.normalize import normalize_text
from app.ingest.parser import parse_pdf
from app.ingest.pdf_context import annotate_pdf_context
from app.ingest.periods import detect_period_columns

FIXTURE = Path(__file__).parent / "fixtures/p3/complete-source-v1"


def actual_page(stem):
    raw = (FIXTURE / (stem + ".pdf")).read_bytes()
    meta = json.loads((FIXTURE / (stem + ".json")).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == meta["fixture_sha256"]
    return raw, parse_pdf(raw)


@pytest.mark.parametrize(
    "stem,columns",
    [
        ("ashare-000333-2024-page156", {2: 2024, 3: 2023, 4: 2024, 5: 2023}),
        ("ashare-600036-2024-page134", {2: 2024, 3: 2023}),
    ],
)
def test_actual_split_header_uses_original_month_day(stem, columns):
    _, parsed = actual_page(stem)
    table = parsed.tables[0]
    periods = detect_period_columns(table)
    for col, year in columns.items():
        assert table.period_labels[col] == f"{year}年12月31日"
        assert periods[col].precision == "exact"
        assert periods[col].period_end.isoformat() == f"{year}-12-31"


@pytest.mark.parametrize("stem", ["ashare-000333-2024-page156", "ashare-600036-2024-page134"])
def test_missing_column_month_day_cannot_borrow_statement_date(stem):
    raw, parsed = actual_page(stem)
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        page_dict = pdf[0].get_text("dict")
    for block in page_dict["blocks"]:
        if "lines" in block:
            block["lines"] = [
                line
                for line in block["lines"]
                if "".join(s["text"] for s in line["spans"]).replace(" ", "") != "12月31日"
            ]
    table = parsed.tables[0]
    annotate_pdf_context(table, page_dict)
    assert all("12月31日" not in label for label in table.period_labels.values())
    assert all(p.precision == "year" for p in detect_period_columns(table).values())


@pytest.mark.parametrize(
    "stem,needle",
    [
        ("ashare-000333-2024-page58", "控制措施"),
        ("ashare-002594-2024-page28", "CTB 技术"),
        ("ashare-002594-2024-page28", "极端工况"),
        ("ashare-600519-2024-page7", "公司主要业务"),
    ],
)
def test_actual_layout_paragraphs_keep_all_text_cells(stem, needle):
    raw, parsed = actual_page(stem)
    chunks = text_chunks(parsed.blocks)
    assert any(needle in c.text for c in chunks)
    assert not any(needle in c.text for t in parsed.tables for c in chunk_table(t))
    # 逐字符核对原页 span，保住所有正文。旧抽表本身会把 GB_T 的下划线
    # 错放到“标_准”中，故不能把该旧错位串当作正常正文的逐字金标。
    meta = json.loads((FIXTURE / (stem + ".json")).read_bytes())
    from app.ingest.models import BlockKind

    boxes = [b.bbox for b in parsed.blocks if b.block_type is BlockKind.TABLE and b.bbox]
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        spans = [
            s
            for b in pdf[0].get_text("dict")["blocks"]
            for line in b.get("lines", [])
            for s in line["spans"]
        ]
    expected = ""
    for span in spans:
        x0, y0, x1, y1 = span["bbox"]
        if not any(b.x0 <= (x0 + x1) / 2 <= b.x1 and b.y0 <= (y0 + y1) / 2 <= b.y1 for b in boxes):
            expected += span["text"]
    actual = "".join(b.text for b in parsed.blocks)
    assert Counter("".join(actual.split())) == Counter("".join(normalize_text(expected).split()))
    assert hashlib.sha256(raw).hexdigest() == meta["fixture_sha256"]

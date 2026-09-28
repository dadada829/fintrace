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
from app.ingest.pdf_context import annotate_pdf_context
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


def test_real_merged_row_sources_survive_storage(snapshots):
    table = restore(snapshots[1])
    cells = build_cell_rows(table, table_id=uuid.uuid4())
    continued = [cell for cell in cells if cell["page_no"] == 127]
    assert continued
    assert all(cell["bbox"] for cell in continued)
    stored = build_table_row(table, table_id=uuid.uuid4(), doc_id=uuid.uuid4())
    sources = stored["source_pages"]["rows"]
    assert any(row["origin"]["table_ordinal"] == 2 for row in sources.values())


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

"""Recover sign notes that the native PDF table grid splits into a label-only row."""

from __future__ import annotations

import re

from app.ingest.models import BBox, Extractor, StatementKind, TableData
from app.ingest.normalize import parse_number

_SIGNED_INCOME_LABEL = re.compile(
    r"(?:[一二三四五六七八九十\d]+[.、．])?"
    r"(营业利润|利润总额|净利润|归属于母公司股东的净利润)"
    r'[（(](?:净亏损|亏损总额|亏损)以["“‘\']?[-－−]["”’\']?号填列[）)]'
)
_EQUITY_TOTAL_STARTS = {"所有者权益(或股东权益)合", "股东权益(或所有者权益)合"}
_BALANCE_CLOSINGS = {"负债和所有者权益(或股东权益)总计", "负债和股东权益(或所有者权益)总计"}


def _compact_label(text: str) -> str:
    return "".join(text.split()).replace("（", "(").replace("）", ")")


def is_split_equity_total_start(label: str) -> bool:
    return _compact_label(label) in _EQUITY_TOTAL_STARTS


def split_equity_total_label(first: str, tail: str, closing: str) -> str | None:
    """Join the exact split label once the caller has proved the page and column layout."""
    if (
        is_split_equity_total_start(first)
        and tail == "计"
        and _compact_label(closing) in _BALANCE_CLOSINGS
    ):
        return first + tail
    return None


def signed_income_label(text: str) -> str | None:
    match = _SIGNED_INCOME_LABEL.fullmatch("".join(text.split()))
    return match[1] if match else None


def restore_wrapped_income_labels(table: TableData) -> None:
    """Join the printed sign note only when it is inside the same amount row."""
    if (
        table.extractor not in {Extractor.PDF_LINES, Extractor.PDF_TEXT}
        or table.statement_kind is not StatementKind.INCOME_STATEMENT
        or table.context_error
        or table.source_authority == "mda"
        or len(table.row_pages) != table.n_rows
    ):
        return
    col = table.label_column
    for row in range(table.header_rows, table.n_rows - 1):
        cells, tail = table.grid[row : row + 2]
        if col >= min(len(cells), len(tail)):
            continue
        first, last = cells[col], tail[col]
        if (
            not first
            or not last
            or signed_income_label(first)
            or not signed_income_label(first + last)
            or any(value and value.strip() for i, value in enumerate(tail) if i != col)
            or len(table.row_pages[row]) != 1
            or table.row_pages[row] != table.row_pages[row + 1]
        ):
            continue
        first_box = table.cell_bboxes.get((row, col))
        last_box = table.cell_bboxes.get((row + 1, col))
        if (
            first_box is None
            or last_box is None
            or abs(first_box.x0 - last_box.x0) > 4
            or not -1 <= last_box.y0 - first_box.y1 <= 4
        ):
            continue
        amount_boxes = [
            box
            for index, cell in enumerate(cells)
            if index > col
            and parse_number(cell) is not None
            and (box := table.cell_bboxes.get((row, index))) is not None
        ]
        if not amount_boxes or any(
            box.y0 > first_box.y0 + 1 or box.y1 < last_box.y1 - 1 for box in amount_boxes
        ):
            continue
        joined = BBox(
            min(first_box.x0, last_box.x0),
            first_box.y0,
            max(first_box.x1, last_box.x1),
            last_box.y1,
        )
        table.raw_overrides[row, col] = (
            table.raw_overrides.get((row, col), first)
            + "\n"
            + table.raw_overrides.get((row + 1, col), last)
        )
        cells[col] = first + " " + last
        table.cell_bboxes[row, col] = joined
        if row < len(table.row_bboxes) and col < len(table.row_bboxes[row]):
            table.row_bboxes[row][col] = joined

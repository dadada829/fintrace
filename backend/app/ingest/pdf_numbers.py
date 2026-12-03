"""按原页完整金额词元恢复跨表格边界的负数括号，不猜符号或改变源格坐标。"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from app.ingest.models import BBox, Extractor, TableData
from app.ingest.normalize import parse_number
from app.ingest.statements import chinese_scoped_statement_title

_GRID_NUMBER_FRAGMENT = re.compile(r"^[\d\s,.()\-]+$")
_COMPLETE_NEGATIVE = re.compile(r"^\(-?\d[\d,.]*\)$")
_YEAR_COLUMN = re.compile(r"(?:19|20)\d{2}\s*年(?:度)?")


def restore_split_cash_amount_column(
    table: TableData, words: Sequence[tuple[Any, ...]], ordinal: int
) -> TableData | None:
    """Restore a text-grid boundary only where original words prove one annual column."""
    if (
        table.extractor is not Extractor.PDF_TEXT
        or chinese_scoped_statement_title(table.title or "") != "合并现金流量表"
        or table.context_error
        or table.spans
        or table.table_bbox is None
        or table.n_cols < 4
        or any(len(row) != table.n_cols for row in table.grid)
    ):
        return None
    left = table.n_cols - 3
    right = left + 1
    headings = [
        row
        for row, cells in enumerate(table.grid[:4])
        if not cells[left]
        and _YEAR_COLUMN.fullmatch(cells[right] or "")
        and _YEAR_COLUMN.fullmatch(cells[-1] or "")
        and int((cells[right] or "")[:4]) == int((cells[-1] or "")[:4]) + 1
    ]
    if len(headings) != 1:
        return None
    header = headings[0]
    last_amount_row = max(
        (row for row, cells in enumerate(table.grid) if parse_number(cells[-1]) is not None),
        default=header,
    )
    restored = {}
    for row in range(last_amount_row + 1):
        cells = table.grid[row]
        if not cells[left]:
            continue
        left_box = table.cell_bboxes.get((row, left))
        right_box = table.cell_bboxes.get((row, right))
        merged = (cells[left] or "") + (cells[right] or "")
        if (
            row <= header
            or left_box is None
            or right_box is None
            or left_box.x1 != right_box.x0
            or not cells[right]
            or parse_number(cells[-1]) is None
            or parse_number(merged) is None
        ):
            return None
        matches = [
            word
            for word in words
            if word[4] == merged
            and left_box.x0 - 1 <= word[0] < left_box.x1 < word[2] <= right_box.x1 + 1
            and right_box.y0 <= (word[1] + word[3]) / 2 < right_box.y1
        ]
        if len(matches) != 1:
            return None
        restored[row] = BBox(left_box.x0, right_box.y0, right_box.x1, right_box.y1)
    if len(restored) < 2:
        return None

    grid = [cells[:left] + cells[right:] for cells in table.grid[: last_amount_row + 1]]
    bboxes = {
        (row, col - (col > left)): box
        for (row, col), box in table.cell_bboxes.items()
        if row <= last_amount_row and col != left
    }
    raw_overrides = {
        (row, col - (col > left)): value
        for (row, col), value in table.raw_overrides.items()
        if row <= last_amount_row and col != left and (row not in restored or col != right)
    }
    for row, bbox in restored.items():
        grid[row][left] = (table.grid[row][left] or "") + (table.grid[row][right] or "")
        bboxes[row, left] = bbox
    recovered = TableData(
        grid=grid,
        cell_bboxes=bboxes,
        raw_overrides=raw_overrides,
        page_no=table.page_no,
        pages=table.pages.copy(),
        row_pages=table.row_pages[: len(grid)],
        row_bboxes=[
            [bboxes.get((row, col)) for col in range(len(cells))] for row, cells in enumerate(grid)
        ],
        ordinal=ordinal,
        extractor=table.extractor,
        table_bbox=BBox(
            table.table_bbox.x0,
            table.table_bbox.y0,
            table.table_bbox.x1,
            max(box.y1 for box in bboxes.values()),
        ),
    )
    recovered.quality.extraction_parameters = {"strategy": "native_split_annual_amount"}
    return recovered


def repair_pdf_numeric_cells(table: TableData, words: Sequence[tuple[Any, ...]]) -> None:
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
    for (row, col), box in table.cell_bboxes.items():
        # ragged grid 防御：`cell_bboxes` 的坐标来自版面识别，与 `grid` 的行/列数
        # 不保证一致（跨页合并、隐藏排版空列都会造成错位）。越界坐标跳过即可——
        # 这本就是"恢复不了"的一种，不该让整个摄取任务 IndexError 崩掉。
        # **负坐标也必须挡**：`grid[-1]` 在 Python 里是合法的（最后一行），
        # 放过它会走到下面的 `table.grid[row][col] = complete`，把别处的数值
        # 写进最后一行并记错 `raw_overrides` 的键——一次静默的数据污染。
        if (
            not isinstance(row, int)
            or not isinstance(col, int)
            or row < 0
            or col < 0
            or row >= len(table.grid)
            or col >= len(table.grid[row])
        ):
            continue
        raw = table.grid[row][col]
        if not raw or _GRID_NUMBER_FRAGMENT.fullmatch(raw) is None:
            continue
        matches = [
            word
            for word in originals
            if box.x0 <= (word[0] + word[2]) / 2 < box.x1
            and box.y0 <= (word[1] + word[3]) / 2 < box.y1
        ]
        if len(matches) != 1:
            continue
        word = matches[0]
        complete = str(word[4])
        original_value = parse_number(complete)
        # 不允许把格内另一数值换掉；碎括号格也必须只有同一个数字主体。
        fragment_value = parse_number(raw.replace("(", "").replace(")", "").strip())
        if original_value is None or fragment_value is None:
            continue
        if original_value.copy_abs() != fragment_value.copy_abs() or raw == complete:
            continue
        table.raw_overrides.setdefault((row, col), raw)
        table.grid[row][col] = complete
        table.numeric_cell_repairs.append(
            {
                "row": row,
                "col": col,
                "raw_fragment": raw,
                "original_word": complete,
                "original_word_bbox": list(word[:4]),
                "rule": "同原格范围内唯一完整括号词元，数字主体相同；保留原格 bbox",
            }
        )

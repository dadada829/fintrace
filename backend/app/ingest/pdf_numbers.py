"""按原页完整金额词元恢复跨表格边界的负数括号，不猜符号或改变源格坐标。"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from app.ingest.models import TableData
from app.ingest.normalize import parse_number

_GRID_NUMBER_FRAGMENT = re.compile(r"^[\d\s,.()\-]+$")
_COMPLETE_NEGATIVE = re.compile(r"^\(-?\d[\d,.]*\)$")


def repair_pdf_numeric_cells(table: TableData, words: Sequence[tuple[Any, ...]]) -> None:
    originals = [word for word in words if _COMPLETE_NEGATIVE.fullmatch(str(word[4])) is not None]
    for (row, col), box in table.cell_bboxes.items():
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

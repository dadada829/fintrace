"""原页词与单元格坐标核对；标记切词，不改写或拼接任何源值。"""

from __future__ import annotations

from typing import Any

from app.ingest.models import TableData
from app.ingest.normalize import normalize_text


def _compact(text: str) -> str:
    return "".join(normalize_text(text).split()).casefold()


def source_word_fragments(table: TableData, words: list[Any]) -> list[dict[str, Any]]:
    """单元格范围内的原词未完整保存在任一相交格时，保留可定位的证据。

    这是来源一致性检查，不用科目词典、列数上限或标签独行率猜测完整性。
    只认 word 中心在源单元格内的词；边界之外的前缀不推断为表内缺失。
    """
    cells = [
        (row, col, bbox, _compact(table.grid[row][col] or ""))
        for (row, col), bbox in table.cell_bboxes.items()
        if table.grid[row][col] is not None
    ]
    if not cells:
        return []
    left = min(cell[2].x0 for cell in cells)
    top = min(cell[2].y0 for cell in cells)
    right = max(cell[2].x1 for cell in cells)
    bottom = max(cell[2].y1 for cell in cells)
    evidence = []
    for x0, y0, x1, y1, text, *_ in words:
        word = _compact(text)
        if len(word) < 2:
            continue
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if not (left <= x <= right and top <= y <= bottom):
            continue
        if not any(bbox.x0 <= x <= bbox.x1 and bbox.y0 <= y <= bbox.y1 for _, _, bbox, _ in cells):
            continue
        neighboring = [
            cell
            for cell in cells
            if cell[2].x0 < x1 and cell[2].x1 > x0 and cell[2].y0 < y1 and cell[2].y1 > y0
        ]
        if any(word in cell[3] for cell in neighboring):
            continue
        evidence.append(
            {
                "reason": "source_word_fragment",
                "page": table.page_no,
                "word": text,
                "bbox": [x0, y0, x1, y1],
                "cells": [[row, col] for row, col, _, _ in neighboring],
            }
        )
        if len(evidence) == 3:
            # 一处反例已能证明需复核；限制每张表证据量，不声称这是碎片总数。
            break
    return evidence

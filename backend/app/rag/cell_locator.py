"""Stable identifiers for indexed cells and digest-bound native PDF cells."""

import math
from collections.abc import Sequence


def pdf_cell_key(page_no: int | None, bbox: Sequence[float] | None) -> str | None:
    if not page_no or page_no < 1 or bbox is None or len(bbox) != 4:
        return None
    x0, y0, x1, y1 = bbox
    if not all(map(math.isfinite, bbox)) or x0 >= x1 or y0 >= y1:
        return None
    return f"pdf:p{page_no}@{','.join(str(value) for value in bbox)}"


def table_cell_key(
    table_ordinal: int | None,
    row_idx: int | None,
    col_idx: int | None,
    page_no: int | None,
    bbox: Sequence[float] | None,
) -> str | None:
    if table_ordinal is not None and row_idx is not None and col_idx is not None:
        return f"table#{table_ordinal}@r{row_idx}c{col_idx}"
    if table_ordinal is None and row_idx is None and col_idx is None:
        return pdf_cell_key(page_no, bbox)
    return None

"""保守合并 PDF 续表：页连续、同来源、位置/期间/列对齐均满足才合并。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

from app.ingest.models import BBox, BlockKind, Extractor, ParseResult, StatementKind, TableData
from app.ingest.normalize import parse_number
from app.ingest.pdf_context import column_edges
from app.ingest.pdf_labels import split_equity_total_label
from app.ingest.periods import detect_period_columns
from app.ingest.quality import compute_quality


def _cash_flow_stub_mapping(left: TableData, right: TableData) -> dict[int, int] | None:
    """With no amounts above the page break, compare the ruled grid rather than word edges."""
    if (
        left.statement_kind is not StatementKind.CASH_FLOW
        or left.extractor is not Extractor.PDF_LINES
        or left.n_rows != 2
        or len(left.period_labels) != 2
        or left.currency != "CNY"
        or right.title is not None
        or right.n_cols != left.n_cols
        or right.label_column != left.label_column
        or right.period_labels
        or not right.grid
        or "".join((right.grid[0][right.label_column] or "").split())
        != "销售商品、提供劳务收到的现金"
    ):
        return None
    for col in left.period_labels:
        header = left.cell_bboxes.get((0, col))
        amounts = [
            right.cell_bboxes.get((row, col))
            for row, cells in enumerate(right.grid)
            if col < len(cells) and parse_number(cells[col]) is not None
        ]
        if (
            header is None
            or not amounts
            or any(
                box is None or abs(header.x0 - box.x0) > 3 or abs(header.x1 - box.x1) > 3
                for box in amounts
            )
        ):
            return None
    return {col: col for col in range(right.n_cols)}


def _column_mapping(left: TableData, right: TableData) -> dict[int, int] | None:
    if left.n_rows == 2 and left.quality.extraction_parameters.get("cash_flow_header_stub") == 1:
        return _cash_flow_stub_mapping(left, right)
    left_periods = detect_period_columns(left)
    right_periods = detect_period_columns(
        replace(right, statement_kind=left.statement_kind)
        if right.statement_kind is StatementKind.OTHER and right.title is None
        else right
    )
    left_numeric_counts = left.numeric_column_counts()
    left_period_columns = (
        set(left.period_labels)
        if left.period_labels
        else {
            col
            for col in left_periods
            if col < len(left_numeric_counts) and left_numeric_counts[col] > 0
        }
    )
    if not left_period_columns:
        return None
    mapping = {right.label_column: left.label_column}
    left_edges, right_edges = column_edges(left), column_edges(right)
    # 期间必须逐列一致；无期间的续页只能靠数值列几何位置继承。
    for col, edge in right_edges.items():
        if col <= right.label_column:
            continue
        choices = [
            target
            for target in left_period_columns
            if target in left_edges and abs(left_edges[target] - edge) <= 12
        ]
        if len(choices) != 1:
            continue  # 附注列另行处理
        target = choices[0]
        if target in mapping.values():
            return None
        if (
            col in right.period_labels
            and target in left.period_labels
            and right.period_labels[col] != left.period_labels[target]
        ):
            return None
        if (
            col in right_periods
            and target in left_periods
            and right_periods[col] != left_periods[target]
        ):
            return None
        mapping[col] = target
    if not left_period_columns.issubset(mapping.values()):
        return None
    # 剩余列仅允许映射到对应的附注/排版列；不能丢掉内容。
    for col in range(right.n_cols):
        if col in mapping:
            continue
        target = col + left.label_column - right.label_column
        if 0 <= target < left.n_cols and target not in mapping.values():
            mapping[col] = target
        elif any(row[col] for row in right.grid if col < len(row)):
            return None
    return mapping


def _origin(table: TableData, row: int, cols: dict[int, int] | None = None) -> dict[str, object]:
    return {
        "table_ordinal": table.ordinal,
        "row": row,
        "columns": {
            str(target): source
            for source, target in (cols or {i: i for i in range(table.n_cols)}).items()
        },
    }


def _continues_balance_sheet_equity(left: TableData, right: TableData) -> bool:
    """A short liabilities page can end before the next page's equity section."""
    if (
        left.title != "合并资产负债表"
        or right.title not in {None, left.title}
        or left.currency != "CNY"
        or right.currency != left.currency
        or left.scale is None
        or (right.unit, right.scale) != (left.unit, left.scale)
        or not right.grid
        or right.label_column >= len(right.grid[0])
        or right.grid[0][right.label_column] not in {"股东权益", "所有者权益"}
    ):
        return False
    periods = set(left.period_labels.values())
    if (
        len(periods) != 2
        or len(left.period_labels) != 2
        or len(right.period_labels) != 2
        or set(right.period_labels.values()) != periods
        or not all(label.endswith("年12月31日") for label in periods)
    ):
        return False
    # The last printed amount row must close the liabilities section on the
    # immediately preceding page, before the equity columns can continue it.
    for idx in range(left.n_rows - 1, -1, -1):
        if left.row_pages and left.row_pages[idx] != [left.pages[-1]]:
            break
        row = left.grid[idx]
        if all(col < len(row) and parse_number(row[col]) is not None for col in left.period_labels):
            return row[left.label_column] in {"负债合计", "负债总计"}
    return False


def _explicit_annual_continuation(left: TableData, right: TableData) -> bool:
    return (
        right.quality.extraction_parameters.get("statement_continuation") == 1
        and right.title == left.title
        and left.currency == right.currency == "CNY"
        and left.scale is not None
        and (left.unit, left.scale) == (right.unit, right.scale)
        and len(left.period_labels) == len(right.period_labels) == 2
        and set(left.period_labels.values()) == set(right.period_labels.values())
    )


def _split_equity_total(
    left: TableData, right: TableData, mapping: dict[int, int]
) -> tuple[int, str] | None:
    """Verify the label tail of the last amount row against the next page's closing total."""
    if (
        left.statement_kind is not StatementKind.BALANCE_SHEET
        or right.title is not None
        or left.extractor is not Extractor.PDF_LINES
        or left.currency != "CNY"
        or len(left.period_labels) != 2
        or len(right.grid) < 3
        or any(
            left.period_labels.get(mapping.get(col, -1)) != label
            for col, label in right.period_labels.items()
        )
        or len(right.period_labels) != 2
    ):
        return None
    col, right_col = left.label_column, right.label_column
    header, tail, closing = right.grid[:3]
    amount_row = left.grid[-1]
    label = split_equity_total_label(
        amount_row[col] or "", tail[right_col] or "", closing[right_col] or ""
    )
    if (
        header[right_col] != "项目"
        or label is None
        or any(value for index, value in enumerate(tail) if index != right_col)
        or any(parse_number(amount_row[index]) is None for index in left.period_labels)
        or any(parse_number(closing[index]) is None for index in right.period_labels)
        or (left.row_pages and left.row_pages[-1] != [left.pages[-1]])
    ):
        return None
    label_box = left.cell_bboxes.get((left.n_rows - 1, col))
    tail_box = right.cell_bboxes.get((1, right_col))
    if label_box is None or tail_box is None or abs(label_box.x0 - tail_box.x0) > 3:
        return None
    return 1, label


def _append(left: TableData, right: TableData, mapping: dict[int, int]) -> None:
    if not left.row_origins:
        left.row_origins = [_origin(left, row) for row in range(left.n_rows)]
    # 兼容尚未填行映射的单页 TableData；必须先补原有行，续页才能按逻辑行追加。
    if not left.row_pages:
        left.row_pages = [[left.pages[0]] for _ in left.grid]
    if not left.row_bboxes:
        left.row_bboxes = [
            [left.cell_bboxes.get((row, col)) for col in range(left.n_cols)]
            for row in range(left.n_rows)
        ]
    start = right.header_rows
    if split := _split_equity_total(left, right, mapping):
        tail_row, joined = split
        # Only join the semantic label. The two physical text cells and every
        # amount retain their original raw text, page and bbox.
        label_cell = (left.n_rows - 1, left.label_column)
        left.raw_overrides.setdefault(label_cell, left.grid[-1][left.label_column] or "")
        left.grid[-1][left.label_column] = joined
        start = min(start, tail_row)
    numeric_counts = left.numeric_column_counts()
    period_columns = set(left.period_labels) or {
        col
        for col in detect_period_columns(left)
        if col < len(numeric_counts) and numeric_counts[col] > 0
    }
    # 不依据表头深度删数据：只有含期间/项目等列头且没有金额的行才跳过。
    for row_idx in range(start):
        row = right.grid[row_idx]
        if any(
            right.cell_bboxes.get((row_idx, col)) is not None
            and col in mapping
            and mapping[col] in period_columns
            and row[col]
            and not any(word in (row[col] or "") for word in ("年", "月", "日"))
            for col in range(len(row))
        ):
            start = row_idx
            break
    for row_idx, row in enumerate(right.grid[start:], start=start):
        target_row = left.n_rows
        projected: list[str | None] = [""] * left.n_cols
        boxes: list[BBox | None] = [None] * left.n_cols
        for col, target_col in mapping.items():
            projected[target_col] = row[col] if col < len(row) else ""
            if (row_idx, col) in right.cell_bboxes:
                bbox = right.cell_bboxes[(row_idx, col)]
                left.cell_bboxes[(target_row, target_col)] = bbox
                boxes[target_col] = bbox
            if (row_idx, col) in right.raw_overrides:
                left.raw_overrides[(target_row, target_col)] = right.raw_overrides[(row_idx, col)]
            if (row_idx, col) in right.spans:
                row_span, col_span = right.spans[(row_idx, col)]
                covered = [mapping.get(c) for c in range(col, col + col_span)]
                if covered == list(range(target_col, target_col + col_span)):
                    left.spans[(target_row, target_col)] = row_span, col_span
        left.grid.append(projected)
        if row_idx in right.clipped_label_rows:
            left.clipped_label_rows.add(target_row)
        # 原词修复证据必须和金额、原格一起映射到逻辑表；否则续页修复无法追溯。
        for proof in right.numeric_cell_repairs:
            if proof["row"] == row_idx and proof["col"] in mapping:
                projected_proof = deepcopy(proof)
                projected_proof.update(row=target_row, col=mapping[proof["col"]])
                left.numeric_cell_repairs.append(projected_proof)
        left.row_pages.append(right.row_pages[row_idx] if right.row_pages else list(right.pages))
        left.row_bboxes.append(boxes)
        left.row_origins.append(_origin(right, row_idx, mapping))
    left.pages = list(dict.fromkeys([*left.pages, *right.pages]))
    left.source_fragments.extend(right.source_fragments)
    left.quality = compute_quality(left, anchor_hits=left.quality.anchor_hits)


def merge_continuations(result: ParseResult) -> None:
    page_heights = {page.page_no: page.height for page in result.pages}
    label_views = {
        original: table
        for table in result.tables
        if isinstance(
            original := table.quality.extraction_parameters.get("label_boundary_original_ordinal"),
            int,
        )
    }
    previous: dict[tuple[str, tuple[tuple[str, str | int], ...]], TableData] = {}
    removed: set[int] = set()
    merged_into: dict[int, int] = {}
    for table in result.tables:
        if table.ordinal in removed:
            continue
        # 同为 pdf_text 但参数不同的是并行视图，不能互相续接。
        # 分别保存各策略的尾表，也保留原策略自己的续表链路。
        parameters = table.quality.extraction_parameters
        key = (
            table.extractor.value,
            tuple(
                sorted(
                    (name, value)
                    for name, value in parameters.items()
                    if name
                    not in {
                        "statement_period_end",
                        "statement_period_text",
                        "statement_continuation",
                        "cash_flow_header_stub",
                    }
                )
            ),
        )
        left = previous.get(key)
        previous[key] = table
        if (
            left is None
            or left.statement_kind is StatementKind.OTHER
            or not left.pages
            or not table.pages
        ):
            continue
        if table.pages[0] != left.pages[-1] + 1 or (table.title and table.title != left.title):
            continue
        if table.context_error or left.context_error:
            continue
        local_end = parameters.get("statement_period_end")
        prior_local_end = left.quality.extraction_parameters.get("statement_period_end")
        if local_end and prior_local_end and local_end != prior_local_end:
            continue
        if table.source_authority != left.source_authority:
            # 来源章节变化不是续表；不能把 MD&A 的低优先级传播到主表，或反向升级。
            continue
        if table.unit and left.unit and (table.unit, table.scale) != (left.unit, left.scale):
            continue
        if table.currency and left.currency and table.currency != left.currency:
            continue
        if left.table_bbox is None or table.table_bbox is None:
            continue
        if (
            left.table_bbox.y1 < page_heights.get(left.pages[-1], 0) * 0.6
            and not _explicit_annual_continuation(left, table)
            and not _continues_balance_sheet_equity(left, table)
        ):
            continue
        if table.table_bbox.y0 > page_heights.get(table.pages[0], 0) * 0.4:
            continue
        mapping = _column_mapping(left, table)
        if mapping is None:
            continue
        # Reuse a replay of this exact continuation whose amount grid was
        # proven unchanged. The original view establishes the continuation.
        label_view = label_views.get(table.ordinal)
        if (
            label_view is not None
            and label_view.pages == table.pages
            and label_view.label_column == table.label_column == 0
            and label_view.title == table.title
            and label_view.source_authority == table.source_authority
            and (label_view.unit, label_view.scale, label_view.currency)
            == (table.unit, table.scale, table.currency)
            and not label_view.context_error
            and not label_view.quality.is_low_quality
            and label_view.n_rows == table.n_rows
            and all(
                repaired[1:] == original[1:]
                for repaired, original in zip(label_view.grid, table.grid, strict=True)
            )
            and _column_mapping(left, label_view) == mapping
        ):
            _append(left, label_view, mapping)
            removed.add(label_view.ordinal)
            merged_into[label_view.ordinal] = left.ordinal
        else:
            _append(left, table, mapping)
        # 下一次仍从合并后的尾页继续，bbox 采用尾页，来源行坐标仍各自保真。
        left.table_bbox = deepcopy(table.table_bbox)
        previous[key] = left
        removed.add(table.ordinal)
        merged_into[table.ordinal] = left.ordinal
        result.warnings.append(
            f"跨页续表合并：表{table.ordinal} → 表{left.ordinal}，页{table.pages}"
        )
    for page in result.pages:
        page.tables = [table for table in page.tables if table.ordinal not in removed]
    # 版面块必须指向仍存在的逻辑表。原始表序号/行列仍保留在 row_origins，
    # 不改块的页码、bbox 和阅读顺序，也不删除续页高亮区域。
    for block in [*result.blocks, *(block for page in result.pages for block in page.blocks)]:
        ordinal = block.source_table_ordinal
        if block.block_type is BlockKind.TABLE and ordinal is not None and ordinal in merged_into:
            block.source_table_ordinal = merged_into[ordinal]

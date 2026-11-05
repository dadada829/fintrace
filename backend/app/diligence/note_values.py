"""P5 的 B3 原格归一证明：只重放固定来源快照，不接受调用者自报正费用。"""

from __future__ import annotations

import copy
import json
from functools import lru_cache

from app.facts.note_durations import DURATION_METRICS, EXPENSE_METRICS
from app.facts.note_semantics import NoteValue, qualify_note
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.models import Extractor, PageData, ParseResult, SourceKind, StatementKind, TableData
from app.ingest.normalize import parse_number

MAX_PROOF_BYTES = 2 * 1024 * 1024


def freeze_note_value(table: TableData, row: int, col: int, raw_text: str) -> tuple[str, str]:
    """封存持久原表；原格 raw/norm 差异保留，不能改写原金额或绑定。"""
    original = copy.deepcopy(table)
    if parse_number(raw_text) != parse_number(original.grid[row][col]):
        raise ValueError("原格文本与持久表数值不一致")
    original.raw_overrides[row, col] = raw_text
    payload, digest = freeze_source(
        ParseResult(
            source_kind=SourceKind.HTML_FILING,
            extractor=Extractor.HTML_TABLE,
            pages=[PageData(page_no=1, tables=[original])],
        )
    )
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(encoded.encode()) > MAX_PROOF_BYTES:
        raise ValueError("附注归一证明超过上限")
    return encoded, digest


@lru_cache(maxsize=32)
def qualified_note_value(
    payload_json: str,
    payload_sha256: str,
    file_sha256: str,
    table_ordinal: int,
    row: int,
    col: int,
    raw_text: str,
) -> NoteValue:
    if len(payload_json.encode()) > MAX_PROOF_BYTES:
        raise ValueError("附注归一证明超过上限")
    try:
        parsed = restore_source(json.loads(payload_json), payload_sha256)
        if (
            parsed.source_kind is not SourceKind.HTML_FILING
            or parsed.extractor is not Extractor.HTML_TABLE
            or len(parsed.pages) != 1
            or len(parsed.tables) != 1
            or parsed.blocks
        ):
            raise ValueError("附注归一证明必须是单张原表")
        table = parsed.tables[0]
        if (
            table.statement_kind is not StatementKind.OTHER
            or table.ordinal != table_ordinal
            or not (0 <= row < table.n_rows and 0 <= col < table.n_cols)
            or table.raw_text_at(row, col) != raw_text
        ):
            raise ValueError("附注归一证明与原格身份不一致")
        value, reason = qualify_note(table, row, col, source_hash=file_sha256)
        if value is None or value.metric_code not in DURATION_METRICS:
            raise ValueError("附注归一证明未通过 B3 原始资格：" + str(reason))
        visible = parse_number(raw_text)
        expense = (
            value.metric_code in EXPENSE_METRICS
            and visible is not None
            and visible < 0
            and value.value == -visible
        )
        if not expense:
            raise ValueError("附注归一证明不属于已登记的费用减项")
        return value
    except (KeyError, IndexError, TypeError, AttributeError, OverflowError) as error:
        raise ValueError("附注归一证明格式无效") from error

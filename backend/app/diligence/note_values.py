"""P5 原格证明：B3 费用减项与 B4 标准零值分别重放原始资格。"""

from __future__ import annotations

import base64
import binascii
import copy
import json
import zlib
from functools import lru_cache
from typing import Literal

from app.facts.note_cashflows import CASH_FLOW_METRICS
from app.facts.note_durations import DURATION_METRICS, EXPENSE_METRICS
from app.facts.note_fees import FEE_EXPENSE_METRIC, FEE_METRICS
from app.facts.note_fees_esef_layout import swedish_amount
from app.facts.note_fees_esef_text import TEXT_PROOF, TEXT_SCHEMA, text_source_anchor
from app.facts.note_semantics import NoteValue, qualify_note
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.models import Extractor, PageData, ParseResult, SourceKind, StatementKind, TableData
from app.ingest.normalize import parse_number

MAX_PROOF_BYTES = 2 * 1024 * 1024
MAX_FEE_DECODED_BYTES = 8 * 1024 * 1024
ProofVersion = Literal[
    "p5-b3-note-value-v1",
    "p5-b3-note-value-v2",
    "p5-b4-note-zero-v1",
    "p5-b52-fee-expense-v1",
    "p5-b52-esef-fee-expense-v1",
    "p5-b52-esef-text-fee-v1",
]
_FEE_PROOFS = {"p5-b52-fee-expense-v1", "p5-b52-esef-fee-expense-v1", TEXT_PROOF}
_ARCHIVED = {"p5-b3-note-value-v2", "p5-b4-note-zero-v1", *_FEE_PROOFS}


def archive_note_payload(payload_json: str, *, max_decoded_bytes: int = MAX_PROOF_BYTES) -> str:
    """无损封存完整来源；摘要仍绑定解包后的原始来源，不改变财务资格。"""
    raw = payload_json.encode()
    if len(raw) > max_decoded_bytes:
        raise ValueError("附注归一证明超过上限")
    return json.dumps(
        {
            "version": "p5-note-archive-v1",
            "decoded_bytes": len(raw),
            "zlib_base64": base64.b64encode(zlib.compress(raw, level=9)).decode("ascii"),
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _restore_note_archive(payload_json: str, *, max_decoded_bytes: int = MAX_PROOF_BYTES) -> str:
    archive = json.loads(payload_json)
    if (
        not isinstance(archive, dict)
        or set(archive) != {"version", "decoded_bytes", "zlib_base64"}
        or archive["version"] != "p5-note-archive-v1"
        or type(archive["decoded_bytes"]) is not int
        or not 0 < archive["decoded_bytes"] <= max_decoded_bytes
        or not isinstance(archive["zlib_base64"], str)
    ):
        raise ValueError("附注证明包版本或字节合同无效")
    try:
        encoded = base64.b64decode(archive["zlib_base64"], validate=True)
        decoder = zlib.decompressobj()
        raw = decoder.decompress(encoded, archive["decoded_bytes"] + 1)
        if (
            len(raw) != archive["decoded_bytes"]
            or not decoder.eof
            or decoder.unused_data
            or decoder.unconsumed_tail
        ):
            raise ValueError("附注证明包长度或完整性不符")
        return raw.decode("utf-8")
    except (binascii.Error, zlib.error, UnicodeDecodeError) as error:
        raise ValueError("附注证明包无法无损还原") from error


def freeze_note_value(
    table: TableData,
    row: int,
    col: int,
    raw_text: str,
    *,
    proof_version: ProofVersion = "p5-b3-note-value-v1",
) -> tuple[str, str]:
    """封存持久原表；原格 raw/norm 差异保留，不能改写原金额或绑定。"""
    original = copy.deepcopy(table)
    visible = swedish_amount(raw_text) if proof_version == TEXT_PROOF else parse_number(raw_text)
    if visible != parse_number(original.grid[row][col]):
        raise ValueError("原格文本与持久表数值不一致")
    original.raw_overrides[row, col] = raw_text
    payload, digest = freeze_source(
        ParseResult(
            source_kind=SourceKind.HTML_FILING,
            extractor=original.extractor,
            pages=[PageData(page_no=1, tables=[original])],
        )
    )
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    max_decoded = MAX_FEE_DECODED_BYTES if proof_version in _FEE_PROOFS else MAX_PROOF_BYTES
    if len(encoded.encode()) > max_decoded:
        raise ValueError("附注归一证明超过上限")
    if proof_version in _ARCHIVED:
        encoded = archive_note_payload(encoded, max_decoded_bytes=max_decoded)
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
    proof_version: ProofVersion = "p5-b3-note-value-v1",
) -> NoteValue:
    if len(payload_json.encode()) > MAX_PROOF_BYTES:
        raise ValueError("附注归一证明超过上限")
    try:
        if proof_version in _ARCHIVED:
            payload_json = _restore_note_archive(
                payload_json,
                max_decoded_bytes=(
                    MAX_FEE_DECODED_BYTES if proof_version in _FEE_PROOFS else MAX_PROOF_BYTES
                ),
            )
        parsed = restore_source(json.loads(payload_json), payload_sha256)
        if (
            parsed.source_kind is not SourceKind.HTML_FILING
            or parsed.extractor
            is not (Extractor.HTML_TEXT if proof_version == TEXT_PROOF else Extractor.HTML_TABLE)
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
        from app.facts.note_fees_esef import SCHEMA

        esef = bool(
            table.inline_source_evidence and table.inline_source_evidence.schema_version == SCHEMA
        )
        text = bool(
            table.inline_source_evidence
            and table.inline_source_evidence.schema_version == TEXT_SCHEMA
        )
        if esef != (proof_version == "p5-b52-esef-fee-expense-v1") or text != (
            proof_version == TEXT_PROOF
        ):
            raise ValueError("附注证明版本与 ESEF 来源格式不匹配")
        value, reason = qualify_note(table, row, col, source_hash=file_sha256)
        if proof_version == TEXT_PROOF:
            if value is None or value.metric_code not in FEE_METRICS:
                raise ValueError("ESEF 定位文本金额未通过原始资格：" + str(reason))
            return value
        if proof_version == "p5-b4-note-zero-v1":
            if value is None or value.metric_code not in CASH_FLOW_METRICS or value.value != 0:
                raise ValueError("附注零值证明未通过 B4 原始资格：" + str(reason))
            return value
        if proof_version in _FEE_PROOFS:
            visible = parse_number(raw_text)
            if (
                value is None
                or value.metric_code != FEE_EXPENSE_METRIC
                or visible is None
                or visible >= 0
                or value.value != -visible
            ):
                raise ValueError("手续费支出证明未通过原始正借方绑定复查")
            return value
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


@lru_cache(maxsize=32)
def qualified_text_anchor(
    payload_json: str, payload_sha256: str, row: int, col: int
) -> dict[str, str | int]:
    """由已通过财务资格的证明取得原始 DOM 定位，不从逻辑坐标推造。"""
    payload = _restore_note_archive(payload_json, max_decoded_bytes=MAX_FEE_DECODED_BYTES)
    table = restore_source(json.loads(payload), payload_sha256).tables[0]
    return text_source_anchor(table, row, col)

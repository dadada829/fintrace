"""事实作业的版本化解析输入；恢复时重放原结果，不用新解析器重解释旧来源。

只解码固定白名单的数据类／枚举，不加载任意 Python 对象。tuple 键、集合、日期
及 Decimal 使用显式标签，保证表格源格身份和期间限定无损；禁止 pickle。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import fields, is_dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any

from app.ingest.models import (
    BBox,
    BlockData,
    BlockKind,
    CellKind,
    Extractor,
    ExtractQuality,
    InlineSourceEvidence,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)

VERSION = "facts-source-v3"
_CLASSES = {
    c.__name__: c
    for c in (
        BBox,
        BlockData,
        ExtractQuality,
        PageData,
        ParseResult,
        TableData,
        InlineSourceEvidence,
    )
}
_ENUMS = {c.__name__: c for c in (BlockKind, CellKind, Extractor, SourceKind, StatementKind)}


def _encode(value: Any) -> Any:
    if isinstance(value, Enum):
        return {"enum": type(value).__name__, "value": value.value}
    if is_dataclass(value) and not isinstance(value, type):
        return {
            "class": type(value).__name__,
            "fields": {f.name: _encode(getattr(value, f.name)) for f in fields(value)},
        }
    if isinstance(value, dict):
        pairs = [[_encode(k), _encode(v)] for k, v in value.items()]
        return {"map": sorted(pairs, key=lambda pair: json.dumps(pair[0], sort_keys=True))}
    if isinstance(value, (set, tuple)):
        items = [_encode(v) for v in value]
        if isinstance(value, set):
            items.sort(key=lambda item: json.dumps(item, sort_keys=True))
        return {"set" if isinstance(value, set) else "tuple": items}
    if isinstance(value, list):
        return [_encode(v) for v in value]
    if isinstance(value, Decimal):
        return {"decimal": str(value)}
    if isinstance(value, date):
        return {"date": value.isoformat()}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("解析快照包含不支持的数据类型")


def _decode(value: Any, *, version: str = VERSION) -> Any:
    if isinstance(value, list):
        return [_decode(v, version=version) for v in value]
    if not isinstance(value, dict):
        return value
    if set(value) == {"class", "fields"}:
        cls = _CLASSES.get(value["class"])
        expected = {f.name for f in fields(cls)} if cls is not None else set()
        actual = set(value["fields"])
        historical = expected - {"inline_source_evidence"}
        legacy_table = cls is TableData and (
            (version == "facts-source-v2" and actual == historical)
            or (
                version == "facts-source-v1"
                and actual in (historical, historical - {"cell_dimensions"})
            )
        )
        if cls is InlineSourceEvidence and version != VERSION:
            raise ValueError("旧快照版本不接受新版来源证据")
        if cls is None or (actual != expected and not legacy_table):
            raise ValueError("解析快照数据类版本不匹配")
        return cls(**{k: _decode(v, version=version) for k, v in value["fields"].items()})
    if set(value) == {"enum", "value"}:
        enum = _ENUMS.get(value["enum"])
        if enum is not None:
            return enum(value["value"])
    if set(value) == {"map"}:
        return {_decode(k, version=version): _decode(v, version=version) for k, v in value["map"]}
    if set(value) == {"tuple"}:
        return tuple(_decode(v, version=version) for v in value["tuple"])
    if set(value) == {"set"}:
        return {_decode(v, version=version) for v in value["set"]}
    if set(value) == {"date"}:
        return date.fromisoformat(value["date"])
    if set(value) == {"decimal"}:
        return Decimal(value["decimal"])
    raise ValueError("解析快照标签无效")


def snapshot_digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def freeze_source(parsed: ParseResult) -> tuple[dict[str, Any], str]:
    payload = {"version": VERSION, "parsed": _encode(parsed)}
    return payload, snapshot_digest(payload)


def restore_source(payload: dict[str, Any], digest: str) -> ParseResult:
    if (
        payload.get("version") not in {"facts-source-v1", "facts-source-v2", VERSION}
        or snapshot_digest(payload) != digest
    ):
        raise ValueError("解析快照版本或摘要不符")
    result = _decode(payload["parsed"], version=payload["version"])
    if not isinstance(result, ParseResult):
        raise ValueError("快照不是完整解析输入")
    return result

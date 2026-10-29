"""运行列表的稳定游标。

设计约束（与 P7 总方案 §4 一致）：

- 游标绑定过滤条件、排序方向和 schema 版本；换了过滤条件必须重新查询，
  不能拿旧游标继续翻页（否则会得到语义不同的“下一页”）。
- 游标只表达读取位置，不是权限凭据：每次查询仍然重新做资源授权。
- 使用 `(created_at, run_id)` 键集分页，不用 OFFSET；新 run 插入不会造成跳行。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.runs.canonical import canonical_json

CURSOR_SCHEMA = "p7-runs-cursor-v1"
MAX_CURSOR_LENGTH = 512


class CursorError(ValueError):
    """游标不可解析、已过期或与当前过滤条件不匹配。"""


@dataclass(frozen=True)
class RunCursor:
    created_at: datetime
    run_id: UUID


def filter_sha256(*, kind: str | None, status: str | None, report_available: bool | None) -> str:
    """过滤条件摘要；None 与空串不等价，不能互相替代。"""
    payload = {
        "v": CURSOR_SCHEMA,
        "kind": kind,
        "status": status,
        "report_available": report_available,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def encode_run_cursor(*, created_at: datetime, run_id: UUID, filters_sha256: str) -> str:
    if created_at.tzinfo is None:
        raise CursorError("游标时间必须带时区")
    stamp = created_at.astimezone(UTC).isoformat(timespec="microseconds")
    payload = {
        "v": CURSOR_SCHEMA,
        "created_at": stamp,
        "run_id": str(run_id),
        "filters_sha256": filters_sha256,
    }
    raw = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_run_cursor(cursor: str, *, expected_filters_sha256: str) -> RunCursor:
    if not isinstance(cursor, str) or not cursor or len(cursor) > MAX_CURSOR_LENGTH:
        raise CursorError("游标格式非法")
    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        payload = json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeError, json.JSONDecodeError) as exc:
        raise CursorError("游标格式非法") from exc
    if not isinstance(payload, dict) or set(payload) != {
        "v",
        "created_at",
        "run_id",
        "filters_sha256",
    }:
        raise CursorError("游标字段非法")
    if payload["v"] != CURSOR_SCHEMA:
        raise CursorError("游标版本不兼容")
    if payload["filters_sha256"] != expected_filters_sha256:
        raise CursorError("游标与当前过滤条件不匹配，请重新查询")
    stamp = payload["created_at"]
    if not isinstance(stamp, str):
        raise CursorError("游标时间非法")
    try:
        created_at = datetime.fromisoformat(stamp)
    except ValueError as exc:
        raise CursorError("游标时间非法") from exc
    if created_at.tzinfo is None:
        raise CursorError("游标时间必须带时区")
    try:
        run_id = UUID(str(payload["run_id"]))
    except (ValueError, TypeError) as exc:
        raise CursorError("游标任务身份非法") from exc
    return RunCursor(created_at=created_at, run_id=run_id)


__all__ = [
    "CURSOR_SCHEMA",
    "CursorError",
    "RunCursor",
    "decode_run_cursor",
    "encode_run_cursor",
    "filter_sha256",
]

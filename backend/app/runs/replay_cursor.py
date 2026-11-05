"""冻结水位回放的事件游标。

约束（与 P7 总方案 §6.5 一致）：

- 游标绑定 run、冻结水位、过滤条件与 schema；换 run/过滤/水位必须重新查询；
- 只表达读取位置，不是权限凭据；每次请求仍重新做 run 授权；
- 事件按 `(run_id, event_id)` 顺序前进；`event_id <= watermark` 保证后续追加
  事件不会改变已请求的历史页，也不会造成重复或漏项。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from app.runs.canonical import canonical_json

REPLAY_CURSOR_SCHEMA = "p7-replay-cursor-v1"
MAX_CURSOR_LENGTH = 1024


class ReplayCursorError(ValueError):
    """游标不可解析、与当前 run/过滤/水位不匹配。"""


@dataclass(frozen=True)
class ReplayCursor:
    run_id: UUID
    watermark: int
    after: int


def filter_sha256(*, type_: str | None, step_id: UUID | None, watermark: int) -> str:
    """过滤摘要；页大小不参与绑定，游标可在同一历史范围内继续翻页。"""
    payload = {
        "v": REPLAY_CURSOR_SCHEMA,
        "type": type_,
        "step_id": str(step_id) if step_id is not None else None,
        "watermark": watermark,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def encode_replay_cursor(
    *,
    run_id: UUID,
    watermark: int,
    after: int,
    filters_sha256: str,
) -> str:
    payload = {
        "v": REPLAY_CURSOR_SCHEMA,
        "run_id": str(run_id),
        "watermark": watermark,
        "after": after,
        "filters_sha256": filters_sha256,
    }
    raw = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_replay_cursor(
    cursor: str,
    *,
    run_id: UUID,
    expected_filters_sha256: str,
) -> ReplayCursor:
    if not isinstance(cursor, str) or not cursor or len(cursor) > MAX_CURSOR_LENGTH:
        raise ReplayCursorError("回放游标格式非法")
    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        payload = json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeError, json.JSONDecodeError) as exc:
        raise ReplayCursorError("回放游标格式非法") from exc
    if not isinstance(payload, dict) or set(payload) != {
        "v",
        "run_id",
        "watermark",
        "after",
        "filters_sha256",
    }:
        raise ReplayCursorError("回放游标字段非法")
    if payload["v"] != REPLAY_CURSOR_SCHEMA:
        raise ReplayCursorError("回放游标版本不兼容")
    if payload["filters_sha256"] != expected_filters_sha256:
        raise ReplayCursorError("回放游标与当前过滤条件或水位不匹配，请重新查询")
    try:
        cursor_run_id = UUID(str(payload["run_id"]))
    except (ValueError, TypeError) as exc:
        raise ReplayCursorError("回放游标任务身份非法") from exc
    if cursor_run_id != run_id:
        raise ReplayCursorError("回放游标不属于当前任务")
    watermark = payload["watermark"]
    after = payload["after"]
    if type(watermark) is not int or watermark < 0:
        raise ReplayCursorError("回放游标水位非法")
    if type(after) is not int or after < 0 or after > watermark:
        raise ReplayCursorError("回放游标位置非法")
    return ReplayCursor(run_id=run_id, watermark=watermark, after=after)


def peek_replay_cursor(cursor: str) -> ReplayCursor:
    """只解析并校验游标自身，不校验当前过滤摘要。

    用于从游标恢复冻结水位；随后仍必须用 `decode_replay_cursor` 对 run/过滤/水位
    做完整校验，不能把 peek 当作授权或匹配证明。
    """
    if not isinstance(cursor, str) or not cursor or len(cursor) > MAX_CURSOR_LENGTH:
        raise ReplayCursorError("回放游标格式非法")
    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        payload = json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeError, json.JSONDecodeError) as exc:
        raise ReplayCursorError("回放游标格式非法") from exc
    if not isinstance(payload, dict) or set(payload) != {
        "v",
        "run_id",
        "watermark",
        "after",
        "filters_sha256",
    }:
        raise ReplayCursorError("回放游标字段非法")
    if payload["v"] != REPLAY_CURSOR_SCHEMA:
        raise ReplayCursorError("回放游标版本不兼容")
    watermark = payload["watermark"]
    after = payload["after"]
    if type(watermark) is not int or watermark < 0:
        raise ReplayCursorError("回放游标水位非法")
    if type(after) is not int or after < 0 or after > watermark:
        raise ReplayCursorError("回放游标位置非法")
    try:
        cursor_run_id = UUID(str(payload["run_id"]))
    except (ValueError, TypeError) as exc:
        raise ReplayCursorError("回放游标任务身份非法") from exc
    return ReplayCursor(run_id=cursor_run_id, watermark=watermark, after=after)


__all__ = [
    "MAX_CURSOR_LENGTH",
    "REPLAY_CURSOR_SCHEMA",
    "ReplayCursor",
    "ReplayCursorError",
    "decode_replay_cursor",
    "encode_replay_cursor",
    "filter_sha256",
    "peek_replay_cursor",
]

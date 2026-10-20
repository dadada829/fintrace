"""P6 外部结果的脱敏、最小回执与受管产物；不改变动作参数身份协议。"""

from __future__ import annotations

import hashlib
import re
import uuid
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import unquote_plus

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.diligence import DiligenceArtifact
from app.errors import RunStateConflictError
from app.observability.redaction import REDACTED, is_sensitive_key, redact_text
from app.runs.usage import receipt_json

INLINE_BYTES = 8192
MAX_RESULT_BYTES = 524288
_REFERENCE = "p6_result_artifact"
_USERINFO = re.compile(r"(?i)(https?://[^:/?#\s]+):[^@/\s]+@")
_QUERY = re.compile(r"([?&#])([^=\s?&#]+)=([^&#\s]*)")


def _text(value: str) -> str:
    value = redact_text(value)
    value = _USERINFO.sub(rf"\1:{REDACTED}@", value)
    return _QUERY.sub(
        lambda match: (
            f"{match[1]}{match[2]}={REDACTED}"
            if is_sensitive_key(unquote_plus(match[2]))
            else match[0]
        ),
        value,
    )


def safe_value(value: Any, *, _sensitive: bool = False, _depth: int = 0) -> Any:
    """凭据命名空间的敏感性向叶子继承；保留非秘密业务树与计量字段。"""
    if _depth >= 32:
        raise RunStateConflictError("工具结果嵌套超过 32 层，拒绝裁掉业务内容后假成功")
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            safe_key = _text(key)
            if safe_key != key:
                # 不把两个不同的敏感键坍缩成同一键，业务定位仍然稳定。
                safe_key = f"{safe_key}:{hashlib.sha256(key.encode()).hexdigest()}"
            result[safe_key] = safe_value(
                item, _sensitive=_sensitive or is_sensitive_key(key), _depth=_depth + 1
            )
        return result
    if isinstance(value, list):
        return [safe_value(item, _sensitive=_sensitive, _depth=_depth + 1) for item in value]
    if _sensitive:
        return REDACTED
    return _text(value) if isinstance(value, str) else value


def minimal_receipt(value: dict[str, Any]) -> dict[str, Any]:
    """只保留已验证的绑定身份和合法时间；供应商扩展字段不能成为旁路。"""
    result: dict[str, Any] = {
        key: value[key] for key in ("call_id", "request_fingerprint") if key in value
    }
    sent_at = value.get("sent_at")
    if isinstance(sent_at, str) and len(sent_at) <= 64:
        with suppress(ValueError):
            result["sent_at"] = datetime.fromisoformat(sent_at).isoformat()
    return result


def result_digest(value: Any) -> str:
    # 响应允许有限 float；动作参数依然沿用 canonical_json 的禁止 float 协议。
    return hashlib.sha256(receipt_json(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PreparedResult:
    projection: dict[str, Any]
    artifact: DiligenceArtifact | None


def prepare_result(run_id: uuid.UUID, step_id: uuid.UUID, value: dict[str, Any]) -> PreparedResult:
    safe = safe_value(value)
    raw = receipt_json(safe).encode("utf-8")
    if len(raw) > MAX_RESULT_BYTES:
        raise RunStateConflictError("脱敏工具结果超过受管产物字节上限")
    if len(raw) <= INLINE_BYTES:
        return PreparedResult(safe, None)
    sha = hashlib.sha256(raw).hexdigest()
    key = f"p6-tool-result/{step_id}/{sha}"
    aid = uuid.uuid5(run_id, key)
    projection = {
        _REFERENCE: {
            "run_id": str(run_id),
            "step_id": str(step_id),
            "artifact_id": str(aid),
            "sha256": sha,
            "bytes": len(raw),
        }
    }
    return PreparedResult(
        projection,
        DiligenceArtifact(
            run_id=run_id,
            step_id=step_id,
            artifact_id=aid,
            business_key=key,
            kind="p6-tool-result",
            payload=safe,
            sha256=sha,
            byte_size=len(raw),
        ),
    )


async def save_prepared(session: AsyncSession, prepared: PreparedResult) -> None:
    row = prepared.artifact
    if row is None:
        return
    existing = await session.get(
        DiligenceArtifact, {"run_id": row.run_id, "artifact_id": row.artifact_id}
    )
    if existing is None:
        session.add(row)
    elif (
        existing.payload != row.payload
        or existing.sha256 != row.sha256
        or existing.byte_size != row.byte_size
        or existing.step_id != row.step_id
        or existing.business_key != row.business_key
        or existing.kind != row.kind
    ):
        raise RunStateConflictError("受管工具结果与不可变产物冲突")


async def load_result(
    session: AsyncSession, run_id: uuid.UUID, step_id: uuid.UUID, value: dict[str, Any]
) -> dict[str, Any]:
    """只解析本 run/step 的受管引用；不解析供应商路径或 URI。"""
    if set(value) != {_REFERENCE}:
        return value
    ref = value[_REFERENCE]
    if (
        not isinstance(ref, dict)
        or ref.get("run_id") != str(run_id)
        or ref.get("step_id") != str(step_id)
    ):
        raise RunStateConflictError("受管工具结果归属不一致")
    key = f"p6-tool-result/{step_id}/{ref.get('sha256')}"
    aid = uuid.uuid5(run_id, key)
    if ref.get("artifact_id") != str(aid):
        raise RunStateConflictError("受管工具结果身份不一致")
    row = await session.get(DiligenceArtifact, {"run_id": run_id, "artifact_id": aid})
    if (
        row is None
        or row.step_id != step_id
        or row.kind != "p6-tool-result"
        or row.business_key != key
    ):
        raise RunStateConflictError("受管工具结果缺失或归属不一致")
    raw = receipt_json(row.payload).encode("utf-8")
    if (
        row.sha256 != ref.get("sha256")
        or row.sha256 != hashlib.sha256(raw).hexdigest()
        or row.byte_size != ref.get("bytes")
        or row.byte_size != len(raw)
    ):
        raise RunStateConflictError("受管工具结果内容/hash/字节数不一致")
    return row.payload

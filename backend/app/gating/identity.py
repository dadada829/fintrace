"""P6 操作者身份与权限（ADR-0057 D4）。

首版是**单用户本地**身份，但不是“请求体里写 approved=true”：

- 操作者持有不可猜测的独立令牌；服务端只保存 SHA-256 摘要；
- 每次请求按摘要从数据库读取当前主体政策，不依赖 API/worker 各自的启动缓存；
- 权限、启用状态与 `authorization_version` 是同一份受信任政策；
- worker/MCP 服务不持有操作者明文令牌，也没有审批权限；
- 拒绝/批准者不能由请求正文的 `actor`、模型文本或 `approved` 字段推导。
"""

from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import GovernancePrincipal
from app.errors import ForbiddenError, UnauthorizedError, ValidationError

#: 操作者令牌长度下限。首版由 CLI 生成随机令牌，不接受短口令。
MIN_TOKEN_LENGTH = 32
MAX_TOKEN_LENGTH = 512
_DUMMY_DIGEST = hashlib.sha256(b"fintrace-p6-dummy-token").hexdigest()
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-\.=+/]+$")


class Permission(StrEnum):
    VIEW_REPORT_CONTENT = "view_report_content"
    SIGN_REPORT_CONTENT = "sign_report_content"
    VIEW = "view"
    SUBMIT_INTENT = "submit_intent"
    DECIDE_APPROVAL = "decide_approval"
    APPROVE_DESTRUCTIVE = "approve_destructive"
    VERIFY_AUDIT = "verify_audit"
    RECONCILE_DECIDE = "reconcile_decide"
    # P7 只读产品面：运行查看与运行操作是两组独立能力。
    # `view_all_runs` / `operate_all_runs` 是受信任运维登记的全量范围，
    # 不由报告授权、trace_id 或知道 UUID 推导。
    VIEW_RUN = "view_run"
    VIEW_ALL_RUNS = "view_all_runs"
    OPERATE_RUN = "operate_run"
    OPERATE_ALL_RUNS = "operate_all_runs"
    CREATE_RUN = "create_run"
    READ_SOURCE = "read_source"


@dataclass(frozen=True)
class Principal:
    principal_id: str
    display_name: str
    enabled: bool
    permissions: frozenset[str]
    credential_version: int
    authorization_version: int
    token_sha256: str

    def has(self, permission: Permission | str) -> bool:
        return str(permission) in self.permissions

    def require(self, *permissions: Permission | str) -> None:
        missing = [str(permission) for permission in permissions if not self.has(permission)]
        if missing:
            raise ForbiddenError(
                "当前主体缺少所需权限",
                details={"missing_permissions": missing},
            )

    def public_view(self) -> dict[str, Any]:
        return {
            "principal_id": self.principal_id,
            "display_name": self.display_name,
            "enabled": self.enabled,
            "permissions": sorted(self.permissions),
            "authorization_version": self.authorization_version,
        }


def token_digest(token: str) -> str:
    """令牌摘要；明文不落库、不进日志、不进 URL/SSE。"""
    if not isinstance(token, str) or len(token) < MIN_TOKEN_LENGTH:
        raise UnauthorizedError("操作者令牌格式非法")
    if len(token) > MAX_TOKEN_LENGTH or not _TOKEN_RE.fullmatch(token):
        raise UnauthorizedError("操作者令牌格式非法")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    import secrets

    return secrets.token_urlsafe(48)


def _to_principal(row: GovernancePrincipal) -> Principal:
    return Principal(
        principal_id=row.principal_id,
        display_name=row.display_name,
        enabled=bool(row.enabled),
        permissions=frozenset(str(value) for value in (row.permissions or [])),
        credential_version=int(row.credential_version),
        authorization_version=int(row.authorization_version),
        token_sha256=row.token_sha256,
    )


def validate_permissions(values: Iterable[str]) -> list[str]:
    allowed = {str(permission) for permission in Permission}
    parsed = sorted({str(value) for value in values})
    unknown = [value for value in parsed if value not in allowed]
    if unknown:
        raise ValidationError("未知权限", details={"unknown": unknown, "allowed": sorted(allowed)})
    return parsed


async def load_principal_by_token(session: AsyncSession, token: str) -> Principal:
    digest = token_digest(token)
    row = await session.scalar(
        select(GovernancePrincipal).where(GovernancePrincipal.token_sha256 == digest)
    )
    # 恒时比较：即便查询按索引命中，仍不在代码里用字符串相等做最终判定。
    # 查不到时也对 dummy 摘要比较一次，避免“快 1 微秒”成为存在性侧信道。
    matched = hmac.compare_digest(digest, row.token_sha256 if row is not None else _DUMMY_DIGEST)
    if row is None or not matched or not row.enabled:
        raise UnauthorizedError("未认证或凭证无效")
    return _to_principal(row)


async def load_principal(session: AsyncSession, principal_id: str) -> Principal | None:
    row = await session.get(GovernancePrincipal, principal_id)
    return _to_principal(row) if row is not None else None


async def load_current_principal(
    session: AsyncSession,
    principal_id: str,
    *,
    required_authorization_version: int | None = None,
    required_permissions: tuple[Permission, ...] = (),
) -> Principal:
    """发送/决策事务内重新读取当前政策；不可读或版本不匹配即停止。"""
    row = await session.get(
        GovernancePrincipal, principal_id, with_for_update=True, populate_existing=True
    )
    if row is None or not row.enabled:
        raise UnauthorizedError("主体已禁用或不存在")
    principal = _to_principal(row)
    principal.require(*required_permissions)
    if (
        required_authorization_version is not None
        and principal.authorization_version != required_authorization_version
    ):
        raise ForbiddenError(
            "主体授权版本已变化，停止新的发送/决策",
            details={
                "expected": required_authorization_version,
                "actual": principal.authorization_version,
            },
        )
    return principal


async def upsert_principal(
    session: AsyncSession,
    *,
    principal_id: str,
    display_name: str,
    token: str,
    permissions: Iterable[str],
    enabled: bool = True,
) -> Principal:
    """仅供受信任部署/运维 CLI 使用；模型与审批 API 不能调用。"""
    if not principal_id.strip() or len(principal_id) > 200:
        raise ValidationError("principal_id 不能为空且不得超过 200 字符")
    parsed = validate_permissions(permissions)
    digest = token_digest(token)
    row = await session.get(GovernancePrincipal, principal_id)
    if row is None:
        row = GovernancePrincipal(
            principal_id=principal_id,
            display_name=display_name or principal_id,
            enabled=enabled,
            permissions=parsed,
            token_sha256=digest,
            credential_version=1,
            authorization_version=1,
        )
        session.add(row)
    else:
        if row.token_sha256 != digest:
            row.credential_version += 1
        # 权限集合或启用状态变化才提升授权版本；单纯换令牌不自动扩大权限。
        if sorted(row.permissions or []) != parsed or bool(row.enabled) != bool(enabled):
            row.authorization_version += 1
        row.display_name = display_name or row.display_name
        row.enabled = enabled
        row.permissions = parsed
        row.token_sha256 = digest
    await session.flush()
    return _to_principal(row)


__all__ = [
    "MIN_TOKEN_LENGTH",
    "Permission",
    "Principal",
    "load_current_principal",
    "load_principal",
    "load_principal_by_token",
    "new_token",
    "token_digest",
    "upsert_principal",
    "validate_permissions",
]

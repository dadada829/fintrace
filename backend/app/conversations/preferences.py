"""Owner-scoped settings and explicitly confirmed, typed conversation preferences."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.expression import TextClause

from app.errors import ForbiddenError, RunStateConflictError
from app.facts.models import Scope

Revision = Annotated[int, Field(strict=True, ge=0)]


class PreferenceView(BaseModel):
    enabled: bool = False
    settings_revision: int = 0
    preferred_scope: Scope | None = None
    scope_active: bool = False
    scope_revision: int = 0


class ChangePreferenceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool
    settings_revision: Revision


class ConfirmPreferredScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: Scope
    active: StrictBool = True
    confirmed: StrictBool
    scope_revision: Revision
    settings_revision: Revision

    @field_validator("confirmed")
    @classmethod
    def require_confirmation(cls, value: bool) -> bool:
        if not value:
            raise ValueError("必须显式确认这项长期偏好")
        return value


@dataclass(frozen=True)
class ScopePreference:
    value: Scope
    settings_revision: int
    scope_revision: int


_SELECT = """
    SELECT enabled, settings_revision, preferred_scope, scope_active, scope_revision
    FROM user_memories WHERE principal_id=:principal
"""
_READ = text(_SELECT)
_MANAGE = text(_SELECT + " FOR UPDATE")
_SHARE = text(_SELECT + " FOR SHARE")
_INITIALIZE = text("""
    INSERT INTO user_memories (principal_id) VALUES (:principal)
    ON CONFLICT (principal_id) DO NOTHING
""")
_SET_ENABLED = text("""
    UPDATE user_memories SET enabled=:enabled, settings_revision=settings_revision+1
    WHERE principal_id=:principal
""")
_SET_SCOPE = text("""
    UPDATE user_memories SET preferred_scope=:scope, scope_active=:active,
        scope_revision=scope_revision+1, scope_confirmed_at=now()
    WHERE principal_id=:principal
""")
_CLEAR_SCOPE = text("""
    UPDATE user_memories SET preferred_scope=NULL, scope_active=false,
        scope_revision=scope_revision+1, scope_confirmed_at=NULL
    WHERE principal_id=:principal
""")


class PreferenceStore:
    """One current record per principal. The caller owns the transaction."""

    def __init__(self, db: AsyncSession, principal: str) -> None:
        self.db = db
        self._owner = {"principal": principal}

    async def view(self) -> PreferenceView:
        return await self._view(_READ)

    async def _view(self, query: TextClause) -> PreferenceView:
        row = (await self.db.execute(query, self._owner)).mappings().one_or_none()
        return PreferenceView.model_validate(dict(row)) if row is not None else PreferenceView()

    async def _manage(self) -> PreferenceView:
        await self.db.execute(_INITIALIZE, self._owner)
        return await self._view(_MANAGE)

    async def set_enabled(self, command: ChangePreferenceSettings) -> PreferenceView:
        current = await self._manage()
        if current.settings_revision != command.settings_revision:
            raise RunStateConflictError("记忆开关已变化，请刷新后重试")
        if current.enabled != command.enabled:
            await self.db.execute(_SET_ENABLED, {**self._owner, "enabled": command.enabled})
        return await self.view()

    async def set_scope(self, command: ConfirmPreferredScope) -> PreferenceView:
        current = await self._manage()
        if (current.settings_revision, current.scope_revision) != (
            command.settings_revision,
            command.scope_revision,
        ):
            raise RunStateConflictError("长期偏好已变化，请刷新后重试")
        if not current.enabled and current.preferred_scope is None:
            raise ForbiddenError("请先显式启用跨会话记忆")
        if (current.preferred_scope, current.scope_active) != (command.value, command.active):
            await self.db.execute(
                _SET_SCOPE,
                {**self._owner, "scope": command.value.value, "active": command.active},
            )
        return await self.view()

    async def delete_scope(self, revision: int) -> PreferenceView:
        current = await self._manage()
        if current.scope_revision != revision:
            raise RunStateConflictError("长期偏好已变化，请刷新后重试")
        if current.preferred_scope is not None:
            await self.db.execute(_CLEAR_SCOPE, self._owner)
        return await self.view()

    async def active_scope(self, *, lock: bool = False) -> ScopePreference | None:
        current = await self._view(_SHARE if lock else _READ)
        if not current.enabled or not current.scope_active or current.preferred_scope is None:
            return None
        return ScopePreference(
            current.preferred_scope, current.settings_revision, current.scope_revision
        )

    async def require_scope(self, used: ScopePreference, *, lock: bool = False) -> None:
        if await self.active_scope(lock=lock) != used:
            raise ForbiddenError("本轮使用的长期偏好已失效")

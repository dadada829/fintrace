"""Isolated L1 fixture uses the same DDL as the application migration."""

from dataclasses import dataclass
from importlib import import_module
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.conversations.repository import ConversationRepository
from app.errors import RunStateConflictError

_migration = import_module("migrations.versions.20261202_1900_memory_focus")
upgrade = _migration.upgrade
downgrade = _migration.downgrade


@dataclass(frozen=True)
class PausedWriter:
    session_id: UUID
    principal: str
    epoch: int
    context_version: int
    scope_revision: int
    last_admitted_seq: int


async def pause_checkpoint(db: AsyncSession, *, session_id: UUID, principal: str) -> PausedWriter:
    """Read the cutover checkpoint while admission is paused and the session is locked."""
    session = await ConversationRepository(db, principal).get(session_id, lock=True)
    if session.active_turn_id is not None:
        raise RunStateConflictError("存在在途轮次，无法切换会话写者")
    epoch = await db.scalar(
        sa.text("SELECT memory_epoch FROM conversation_sessions WHERE session_id=:session"),
        {"session": session_id},
    )
    if epoch is None:
        raise RunStateConflictError("会话尚无已启用的记忆代次")
    return PausedWriter(
        session_id,
        principal,
        epoch,
        session.context_version,
        session.scope_revision,
        session.last_admitted_turn_seq,
    )


async def resume_writer(db: AsyncSession, paused: PausedWriter) -> int:
    current = await pause_checkpoint(db, session_id=paused.session_id, principal=paused.principal)
    if current.epoch != paused.epoch:
        raise RunStateConflictError("记忆代次已变化，请刷新切换检查点")
    if current == paused:
        return current.epoch
    next_epoch = current.epoch + 1
    await db.execute(
        sa.text("""
            UPDATE conversation_sessions SET memory_epoch=:epoch, active_focus_id=NULL,
                context_version=context_version+1, updated_at=now()
            WHERE session_id=:session
        """),
        {"epoch": next_epoch, "session": paused.session_id},
    )
    return next_epoch

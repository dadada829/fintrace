"""PostgreSQL migration candidate for isolated ADR-0079 M1 verification."""

from dataclasses import dataclass
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from app.conversations.repository import ConversationRepository
from app.errors import RunStateConflictError

SESSIONS = "conversation_sessions"
TURNS = "conversation_turns"
FOCUSES = "conversation_focuses"
_ACTIVE_FOCUS_FK = "fk_conversation_sessions_active_focus"
_TURN_EPOCH_KEY = "uq_conversation_turns_session_epoch_seq"


def upgrade() -> None:
    op.add_column(SESSIONS, sa.Column("memory_epoch", sa.Integer()))
    op.add_column(SESSIONS, sa.Column("active_focus_id", sa.Uuid()))
    op.create_check_constraint(
        "ck_conversation_sessions_memory_epoch",
        SESSIONS,
        "memory_epoch > 0 AND memory_epoch IS NOT NULL OR "
        "memory_epoch IS NULL AND active_focus_id IS NULL",
    )
    op.add_column(TURNS, sa.Column("memory_epoch", sa.Integer()))
    op.add_column(TURNS, sa.Column("memory_focus", JSONB(none_as_null=True)))
    op.create_check_constraint(
        "ck_conversation_turns_memory_epoch",
        TURNS,
        "memory_epoch IS NULL OR memory_epoch > 0",
    )
    op.create_check_constraint(
        "ck_conversation_turns_memory_focus",
        TURNS,
        "memory_focus IS NULL OR (memory_epoch IS NOT NULL AND execution_status = 'completed' "
        "AND resolution_status IS NOT DISTINCT FROM 'resolved' "
        "AND jsonb_typeof(memory_focus) = 'object')",
    )
    op.create_unique_constraint(_TURN_EPOCH_KEY, TURNS, ["session_id", "memory_epoch", "seq"])
    op.create_table(
        FOCUSES,
        sa.Column("focus_id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("memory_epoch", sa.Integer(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("theme_sha256", sa.String(64), nullable=False),
        sa.Column("focus", JSONB(), nullable=False),
        sa.Column("dependencies", JSONB(), nullable=False),
        sa.Column("first_seq", sa.Integer(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="valid"),
        sa.CheckConstraint(
            "memory_epoch > 0 AND first_seq > 0 AND last_seq >= first_seq", name="memory_position"
        ),
        sa.CheckConstraint("status IN ('valid', 'invalidated')", name="memory_status"),
        sa.CheckConstraint("theme_sha256 ~ '^[0-9a-f]{64}$'", name="memory_theme_digest"),
        sa.CheckConstraint(
            "(focus #>> '{entity,value}') IS NOT DISTINCT FROM entity_id::text",
            name="memory_focus_entity",
        ),
        sa.CheckConstraint(
            "CASE WHEN jsonb_typeof(dependencies) = 'array' "
            "THEN jsonb_array_length(dependencies) > 0 ELSE false END",
            name="memory_dependencies",
        ),
        sa.ForeignKeyConstraint(["session_id"], [f"{SESSIONS}.session_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["session_id", "memory_epoch", "first_seq"],
            [f"{TURNS}.session_id", f"{TURNS}.memory_epoch", f"{TURNS}.seq"],
            name="fk_conversation_focuses_first_turn",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "memory_epoch", "last_seq"],
            [f"{TURNS}.session_id", f"{TURNS}.memory_epoch", f"{TURNS}.seq"],
            name="fk_conversation_focuses_last_turn",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("session_id", "memory_epoch", "focus_id", name="uq_focus_epoch_id"),
        sa.UniqueConstraint(
            "session_id", "memory_epoch", "theme_sha256", name="uq_focus_epoch_theme"
        ),
    )
    op.create_index(
        "ix_focus_subject_first", FOCUSES, ["session_id", "memory_epoch", "entity_id", "first_seq"]
    )
    op.create_index("ix_focus_subject_recent", FOCUSES, ["session_id", "memory_epoch", "last_seq"])
    op.create_foreign_key(
        _ACTIVE_FOCUS_FK,
        SESSIONS,
        FOCUSES,
        ["session_id", "memory_epoch", "active_focus_id"],
        ["session_id", "memory_epoch", "focus_id"],
    )


def downgrade() -> None:
    op.drop_constraint(_ACTIVE_FOCUS_FK, SESSIONS, type_="foreignkey")
    op.drop_table(FOCUSES)
    op.drop_constraint(_TURN_EPOCH_KEY, TURNS, type_="unique")
    op.drop_constraint("ck_conversation_turns_memory_focus", TURNS, type_="check")
    op.drop_constraint("ck_conversation_turns_memory_epoch", TURNS, type_="check")
    op.drop_column(TURNS, "memory_focus")
    op.drop_column(TURNS, "memory_epoch")
    op.drop_constraint("ck_conversation_sessions_memory_epoch", SESSIONS, type_="check")
    op.drop_column(SESSIONS, "active_focus_id")
    op.drop_column(SESSIONS, "memory_epoch")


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

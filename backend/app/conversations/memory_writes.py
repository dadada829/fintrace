"""Atomic opt-in L1/L2 writes and the V1-to-V2 writer boundary."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.conversations.episode_store import EpisodeStore
from app.conversations.episodes import episode_from_publication
from app.conversations.history import FocusKey, record_focus
from app.conversations.schemas import ConversationContext, SourceIdentity
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.embed.jobs import Factory, digest
from app.errors import ConfigError, RunStateConflictError

if TYPE_CHECKING:
    from app.conversations.turns import TurnMemoryWrites

_SCHEMA_CHECK = text("""
    SELECT s.memory_epoch, s.active_focus_id, t.memory_epoch, t.memory_focus,
           f.focus_id, f.session_id, f.memory_epoch, f.entity_id, f.theme_sha256,
           f.focus, f.dependencies, f.first_seq, f.last_seq, f.status,
           e.episode_id, e.session_id, e.memory_epoch, e.source_seq, e.entity_id,
           e.topic, e.metric_code, e.intent, e.period, e.evidence_refs, e.dependencies,
           e.terms, e.status, e.revision, e.pending_index_revision
    FROM conversation_sessions s, conversation_turns t, conversation_focuses f, memory_episodes e
    WHERE false
""")


async def require_memory_schema(factory: Factory) -> None:
    """Resolve the actual relations and columns through the runtime's database scope."""
    try:
        async with asyncio.timeout(5), factory() as db:
            await db.execute(_SCHEMA_CHECK)
    except (SQLAlchemyError, TimeoutError, OSError) as exc:
        raise ConfigError(
            "会话记忆 V2 数据库未就绪；请检查连接和表权限，"
            "并先应用 20261202_1910_memory_episode 迁移"
        ) from exc


_SOURCES = TypeAdapter(list[SourceIdentity])
_THEME = TypeAdapter(FocusKey)
_ADVANCE_EPOCH = text("""
    UPDATE conversation_sessions
    SET memory_epoch=COALESCE(memory_epoch, 0)+1, active_focus_id=NULL
    WHERE session_id=:session
""")

# Admission already holds the session row lock and has no earlier active turn.
# A closed turn advances the context once (including failure/recovery). Extra
# increments without a new epoch mean a reset or scope change took place under V1.
# If the preceding turn is a V1 turn, roll only a populated epoch: an explicit
# V2 reset may already have created an empty one after that turn.
_BIND_EPOCH = text("""
    WITH rotated AS (
        UPDATE conversation_sessions AS s
        SET memory_epoch=COALESCE(s.memory_epoch, 0)+1, active_focus_id=NULL
        WHERE s.session_id=:session AND (
            s.memory_epoch IS NULL OR EXISTS (
                SELECT 1 FROM conversation_turns AS previous
                WHERE previous.session_id=s.session_id AND previous.seq=:previous_seq
                  AND (
                    (previous.memory_epoch=s.memory_epoch AND (
                        previous.context_version_used+1<>s.context_version
                        OR previous.scope_revision_used<>s.scope_revision
                    )) OR (
                        previous.memory_epoch IS NULL AND EXISTS (
                            SELECT 1 FROM conversation_turns AS prior_v2
                            WHERE prior_v2.session_id=s.session_id
                              AND prior_v2.memory_epoch=s.memory_epoch
                              AND prior_v2.seq<=:previous_seq
                        )
                    )
                  )
            )
        ) RETURNING memory_epoch
    )
    UPDATE conversation_turns AS t
    SET memory_epoch=COALESCE(
        (SELECT memory_epoch FROM rotated),
        (SELECT memory_epoch FROM conversation_sessions WHERE session_id=:session)
    )
    WHERE t.session_id=:session AND t.turn_id=:turn
""")
_PUBLICATION_EPOCH = text("""
    SELECT s.memory_epoch
    FROM conversation_sessions AS s
    JOIN conversation_turns AS t USING (session_id, memory_epoch)
    WHERE s.session_id=:session AND t.turn_id=:turn
""")
_SET_TURN_FOCUS = text("""
    UPDATE conversation_turns SET memory_focus=CAST(:focus AS jsonb) WHERE turn_id=:turn
""")
_UPSERT_FOCUS = text("""
    INSERT INTO conversation_focuses AS f
        (focus_id, session_id, memory_epoch, entity_id, theme_sha256,
         focus, dependencies, first_seq, last_seq)
    VALUES (:turn, :session, :epoch, :entity, :theme,
            CAST(:focus AS jsonb), CAST(:dependencies AS jsonb), :seq, :seq)
    ON CONFLICT (session_id, memory_epoch, theme_sha256) DO UPDATE
    SET last_seq=EXCLUDED.last_seq, dependencies=EXCLUDED.dependencies, focus=EXCLUDED.focus
    WHERE f.status='valid'
    RETURNING focus_id
""")
_SET_ACTIVE_FOCUS = text("""
    UPDATE conversation_sessions SET active_focus_id=:focus_id WHERE session_id=:session
""")


async def advance_memory_epoch(db: AsyncSession, session_id: UUID) -> None:
    """Start fresh history from inside the authorized session lifecycle transaction."""
    await db.execute(_ADVANCE_EPOCH, {"session": session_id})


@dataclass(frozen=True)
class ConversationMemoryWrites:
    """Apply epoch fencing and stage memory in the caller's answer transaction."""

    adapter: TurnMemoryWrites | None = None

    async def admit(
        self, db: AsyncSession, session: ConversationSession, turn: ConversationTurn
    ) -> None:
        await db.execute(
            _BIND_EPOCH,
            {"session": session.session_id, "turn": turn.turn_id, "previous_seq": turn.seq - 1},
        )
        if self.adapter is not None:
            await self.adapter.admit(db, session, turn)

    async def publish(
        self,
        db: AsyncSession,
        session: ConversationSession,
        turn: ConversationTurn,
        context: ConversationContext,
    ) -> None:
        if self.adapter is not None:
            await self.adapter.publish(db, session, turn, context)
            return
        if turn.resolution_status != "resolved" or turn.sufficiency != "sufficient":
            return

        params = {"session": session.session_id, "turn": turn.turn_id}
        epoch = await db.scalar(_PUBLICATION_EPOCH, params)
        if epoch is None:
            raise RunStateConflictError("轮次记忆代次已失效")
        dependencies = _SOURCES.validate_python(turn.source_dependencies or [])
        record = record_focus(
            context, epoch=epoch, seq=turn.seq, dependencies=frozenset(dependencies)
        )
        if record is not None:
            await db.flush()  # The published state must satisfy the memory_focus constraint.
            focus = record.focus.model_dump_json()
            await db.execute(_SET_TURN_FOCUS, {**params, "focus": focus})
            focus_id = await db.scalar(
                _UPSERT_FOCUS,
                {
                    **params,
                    "epoch": epoch,
                    "entity": record.key.entity,
                    "theme": digest(_THEME.dump_python(record.key, mode="json")),
                    "focus": focus,
                    "dependencies": _SOURCES.dump_json(dependencies).decode(),
                    "seq": record.last_seq,
                },
            )
            await db.execute(
                _SET_ACTIVE_FOCUS, {"session": session.session_id, "focus_id": focus_id}
            )

        draft = episode_from_publication(turn, context)
        if draft is not None:
            written = await EpisodeStore(db, session.principal_id, session.session_id).publish(
                turn.turn_id, draft
            )
            if written != turn.turn_id:
                raise RunStateConflictError("已验证的历史情景未能保存")

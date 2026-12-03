"""Read and pin L1 history using the opt-in PostgreSQL memory schema."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.product_budget import DispatchGuard
from app.conversations.history import (
    FocusRecord,
    HistoryReference,
    HistorySnapshot,
    TurnMemory,
    record_focus,
)
from app.conversations.resolver import Resolution, ResolvedQuestion, resolve_with_history
from app.conversations.schemas import ConversationContext, Focus, SourceIdentity, SubmitTurn
from app.conversations.turns import Admission, ConversationTurns, Executor
from app.errors import ForbiddenError

_SOURCES = TypeAdapter(list[SourceIdentity])
_EPOCH = text("""
    SELECT s.memory_epoch
    FROM conversation_sessions AS s
    JOIN conversation_turns AS t USING (session_id, memory_epoch)
    WHERE s.session_id=:session AND s.principal_id=:principal
      AND s.active_turn_id=:turn AND t.turn_id=:turn
      AND s.status='active' AND (s.expires_at IS NULL OR s.expires_at > now())
""")
_FOCUSES = """
    SELECT f.focus_id, f.focus, f.dependencies, f.first_seq, f.last_seq, f.status
    FROM conversation_focuses AS f
    WHERE f.session_id=:session AND f.memory_epoch=:epoch
    ORDER BY f.focus_id
"""
_SOURCE_TURN = """
    SELECT t.turn_id, t.seq, t.memory_focus, t.source_dependencies
    FROM conversation_turns AS t
    WHERE t.session_id=:session AND t.memory_epoch=:epoch AND t.seq=:seq
      AND t.execution_status='completed' AND t.resolution_status='resolved'
      AND t.sufficiency='sufficient' AND t.memory_focus IS NOT NULL
"""


@dataclass(frozen=True)
class _HistoryRead:
    epoch: int | None
    focuses: tuple[tuple[UUID, FocusRecord], ...] = ()
    turn: tuple[UUID, TurnMemory] | None = None

    def snapshot(self, admitted: Admission) -> HistorySnapshot:
        return HistorySnapshot(
            epoch=self.epoch or 0,
            order_known=self.epoch is not None,
            focuses=tuple(focus for _, focus in self.focuses),
            documents=admitted.documents,
        )

    def at_turn(self, seq: int) -> TurnMemory | None:
        return self.turn[1] if self.turn is not None and self.turn[1].seq == seq else None


class FocusHistoryTurn:
    """Resolve a recognized ordinal reference and hold its original history through publication."""

    def __init__(
        self,
        flow: ConversationTurns,
        session_id: UUID,
        body: SubmitTurn,
        reference: HistoryReference,
    ) -> None:
        self.flow = flow
        self.session_id = session_id
        self.body = body
        self.reference = reference
        self._used: tuple[UUID, _HistoryRead] | None = None

    async def _read(self, db: AsyncSession, turn_id: UUID, *, lock: bool = False) -> _HistoryRead:
        # The caller holds the active session row lock, including at publication.
        params = {"session": self.session_id, "principal": self.flow.principal, "turn": turn_id}
        epoch = await db.scalar(_EPOCH, params)
        if epoch is None:
            return _HistoryRead(None)
        params["epoch"] = epoch
        if self.reference.kind == "turn":
            row = (
                await db.execute(
                    text(_SOURCE_TURN + (" FOR SHARE OF t" if lock else "")),
                    {**params, "seq": self.reference.ordinal},
                )
            ).one_or_none()
            if row is None:
                return _HistoryRead(epoch)
            turn = TurnMemory(
                row.seq,
                epoch,
                Focus.model_validate(row.memory_focus),
                frozenset(_SOURCES.validate_python(row.source_dependencies)),
            )
            return _HistoryRead(epoch, turn=(row.turn_id, turn))

        rows = await db.execute(text(_FOCUSES + (" FOR SHARE OF f" if lock else "")), params)
        records = []
        for row in rows:
            record = record_focus(
                ConversationContext(focus=Focus.model_validate(row.focus)),
                epoch=epoch,
                seq=row.last_seq,
                dependencies=frozenset(_SOURCES.validate_python(row.dependencies)),
            )
            if record is None:
                raise ForbiddenError("历史焦点已失效")
            # Invalidated records keep their chronological positions; authorization is checked
            # by HistorySnapshot only after the ordinal has selected its original subject.
            records.append(
                (
                    row.focus_id,
                    replace(record, first_seq=row.first_seq, valid=row.status == "valid"),
                )
            )
        return _HistoryRead(epoch, focuses=tuple(records))

    async def prepare(self, admitted: Admission, guard: DispatchGuard) -> Resolution:
        async with self.flow.factory.begin() as db:
            read: _HistoryRead | None = None

            async def load_history() -> HistorySnapshot:
                nonlocal read
                await guard(db, "focus_history_read")
                read = await self._read(db, admitted.turn_id)
                return read.snapshot(admitted)

            async def load_turn(seq: int) -> TurnMemory | None:
                return read.at_turn(seq) if read is not None else None

            result = await resolve_with_history(
                self.body.question,
                turn_id=admitted.turn_id,
                context=admitted.context,
                documents=admitted.documents,
                scope_revision=admitted.scope_revision,
                load_history=load_history,
                load_turn=load_turn,
            )
            if isinstance(result, ResolvedQuestion) and read is not None:
                self._used = (admitted.turn_id, read)
            return result

    async def _require_current(self, db: AsyncSession, *, lock: bool = False) -> None:
        if self._used is not None:
            turn_id, read = self._used
            if await self._read(db, turn_id, lock=lock) != read:
                raise ForbiddenError("历史焦点或来源轮次已变化")

    def wrap_executor(self, execute: Executor) -> Executor:
        async def guarded_execute(
            resolution: ResolvedQuestion, question_id: UUID, deadline: float, guard: DispatchGuard
        ) -> dict[str, Any]:
            async def guarded(db: AsyncSession, step: str) -> tuple[UUID, str] | None:
                identity = await guard(db, step)
                await self._require_current(db)
                return identity

            async with self.flow.factory.begin() as db:
                await guarded(db, "focus_history_consume")
            return await execute(resolution, question_id, deadline, guarded)

        return guarded_execute

    async def check_publication(self, db: AsyncSession, turn_id: UUID) -> None:
        if self._used is not None and self._used[0] == turn_id:
            await self._require_current(db, lock=True)

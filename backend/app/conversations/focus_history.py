"""Read and pin L1 history using the opt-in PostgreSQL memory schema."""

from __future__ import annotations

import re
from collections.abc import Callable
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
    UnansweredTopic,
    history_reference,
    record_focus,
)
from app.conversations.resolver import (
    AmbiguousQuestion,
    Resolution,
    ResolvedQuestion,
    UnsupportedQuestion,
    resolve_with_history,
)
from app.conversations.schemas import (
    Clarification,
    ConversationContext,
    Focus,
    SourceIdentity,
    SubmitTurn,
)
from app.conversations.turns import Admission, ConversationTurns, Executor
from app.errors import ForbiddenError
from app.facts.metric_dict import by_code
from app.facts.models import Scope
from app.rag.models import ComparisonKind, ParsedQuery

_SOURCES = TypeAdapter(list[SourceIdentity])
_PARSED = TypeAdapter(ParsedQuery)
_TOPIC_SEQ = re.compile(r" · 第([1-9]\d*)轮$")
_TOPIC_SCOPE = {Scope.CONSOLIDATED: "合并口径", Scope.PARENT: "母公司口径"}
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
_UNANSWERED = """
    SELECT t.seq, t.parsed_question, t.source_dependencies
    FROM conversation_turns AS t
    WHERE t.session_id=:session AND t.memory_epoch=:epoch
      AND t.execution_status='completed' AND t.resolution_status='resolved'
      AND t.sufficiency='insufficient'
    ORDER BY t.seq
"""
_TOPIC_FOCUS = """
    AND EXISTS (
        SELECT 1 FROM conversation_focuses AS f
        WHERE f.session_id=t.session_id AND f.memory_epoch=t.memory_epoch
          AND f.last_seq=t.seq AND f.status='valid'
          AND f.focus=t.memory_focus AND f.dependencies=t.source_dependencies
"""


@dataclass(frozen=True)
class _HistoryRead:
    epoch: int | None
    focuses: tuple[tuple[UUID, FocusRecord], ...] = ()
    turn: tuple[UUID, TurnMemory] | None = None
    unanswered: tuple[UnansweredTopic, ...] = ()

    def snapshot(self, admitted: Admission) -> HistorySnapshot:
        return HistorySnapshot(
            epoch=self.epoch or 0,
            order_known=self.epoch is not None,
            focuses=tuple(focus for _, focus in self.focuses),
            documents=admitted.documents,
            unanswered=self.unanswered,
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
        *,
        candidate_policy: Callable[[ResolvedQuestion], ResolvedQuestion | None],
    ) -> None:
        self.flow = flow
        self.session_id = session_id
        self.body = body
        self.reference = reference
        self.candidate_policy = candidate_policy
        self._topic_seq: int | None = None
        self._used: tuple[UUID, _HistoryRead] | None = None

    @staticmethod
    def reference_for(body: SubmitTurn, context: ConversationContext) -> HistoryReference | None:
        if body.clarification is None:
            return history_reference(body.question)
        pending = context.pending
        if (
            pending is not None
            and pending.gap.reason == "choose_history_topic"
            and pending.gap.field is None
            and pending.gap.answer_options
        ):
            return history_reference(pending.question)
        return None

    def _offer_topics(
        self, candidates: tuple[tuple[int, ResolvedQuestion], ...]
    ) -> AmbiguousQuestion:
        options = []
        for seq, candidate in sorted(candidates, key=lambda item: item[0], reverse=True):
            eligible = self.candidate_policy(candidate)
            if eligible is None:
                continue
            constraints = eligible.parsed.constraints
            period = constraints.period
            metric = by_code(constraints.metric_code) if constraints.metric_code else None
            if period is None or metric is None or constraints.scope is None:
                continue
            start, end = period.period_start, period.period_end
            if start is None:
                dates = f"截至 {end}"
            elif (start.year, start.month, start.day, end.month, end.day) == (
                end.year,
                1,
                1,
                12,
                31,
            ):
                dates = f"{end.year}年"
            else:
                dates = f"{start} 至 {end}"
            comparison = eligible.parsed.comparison
            if comparison is None:
                operation = "（单期）"
            else:
                kind = "同比" if comparison.kind == ComparisonKind.YOY else "环比"
                operation = kind + ("增长额" if comparison.output == "delta" else "增长率")
            scope = _TOPIC_SCOPE[constraints.scope]
            currency = f" · {constraints.currency}" if constraints.currency else ""
            options.append(f"{dates} · {metric.name_cn}{operation} · {scope}{currency} · 第{seq}轮")
        return AmbiguousQuestion(
            self.body.question,
            Clarification(reason="choose_history_topic", answer_options=tuple(options)),
        )

    async def _read(self, db: AsyncSession, turn_id: UUID, *, lock: bool = False) -> _HistoryRead:
        # The caller holds the active session row lock, including at publication.
        params = {"session": self.session_id, "principal": self.flow.principal, "turn": turn_id}
        epoch = await db.scalar(_EPOCH, params)
        if epoch is None:
            return _HistoryRead(None)
        params["epoch"] = epoch
        if self._topic_seq is not None or self.reference.kind == "turn":
            query = _SOURCE_TURN
            if self._topic_seq is not None:
                query += _TOPIC_FOCUS + (" FOR SHARE OF f" if lock else "") + ")"
            row = (
                await db.execute(
                    text(query + (" FOR SHARE OF t" if lock else "")),
                    {**params, "seq": self._topic_seq or self.reference.ordinal},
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
        attempts = await db.execute(text(_UNANSWERED + (" FOR SHARE OF t" if lock else "")), params)
        unanswered = []
        for attempt in attempts:
            parsed = attempt.parsed_question or {}
            if not parsed.get("query") or parsed.get("temporary_preference_used"):
                continue
            parsed_query = _PARSED.validate_python(parsed["query"])
            entity = parsed_query.constraints.entity_id
            if entity is not None:
                unanswered.append(
                    UnansweredTopic(
                        attempt.seq,
                        entity,
                        parsed_query,
                        frozenset(_SOURCES.validate_python(attempt.source_dependencies or [])),
                    )
                )
        return _HistoryRead(epoch, focuses=tuple(records), unanswered=tuple(unanswered))

    async def prepare(self, admitted: Admission, guard: DispatchGuard) -> Resolution:
        question, context = self.body.question, admitted.context
        reply = self.body.clarification
        if reply is not None:
            pending = context.pending
            if pending is None or reply.answer not in pending.gap.answer_options:
                return UnsupportedQuestion("invalid_history_topic_choice")
            match = _TOPIC_SEQ.search(reply.answer)
            if match is None:
                return UnsupportedQuestion("invalid_history_topic_choice")
            self._topic_seq = int(match[1])
            question = f"第{self._topic_seq}个问题"
            context = context.model_copy(update={"pending": None})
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
                question,
                turn_id=admitted.turn_id,
                context=context,
                documents=admitted.documents,
                scope_revision=admitted.scope_revision,
                load_history=load_history,
                load_turn=load_turn,
                offer_topics=self._offer_topics,
            )
            if read is not None and (
                isinstance(result, ResolvedQuestion)
                or (isinstance(result, AmbiguousQuestion) and result.gap.answer_options)
            ):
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

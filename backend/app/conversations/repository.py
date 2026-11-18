"""Owner-scoped access to persisted conversation sessions."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.index_jobs import ProductModelCall
from app.errors import NotFoundError


class ConversationRepository:
    def __init__(self, db: AsyncSession, principal: str):
        self.db = db
        self.principal = principal

    def _owned(self) -> Select[tuple[ConversationSession]]:
        return select(ConversationSession).where(
            ConversationSession.principal_id == self.principal,
            ConversationSession.status == "active",
            or_(
                ConversationSession.expires_at.is_(None),
                ConversationSession.expires_at > func.now(),
            ),
        )

    async def get(self, session_id: UUID, *, lock: bool = False) -> ConversationSession:
        stmt = self._owned().where(ConversationSession.session_id == session_id)
        row = await self.db.scalar(
            stmt.with_for_update().execution_options(populate_existing=True) if lock else stmt
        )
        if row is None:
            raise NotFoundError("会话不存在")
        return row

    async def page(self, *, after: UUID | None, limit: int) -> list[ConversationSession]:
        stmt = self._owned()
        if after is not None:
            stmt = stmt.where(ConversationSession.session_id > after)
        return list(
            await self.db.scalars(stmt.order_by(ConversationSession.session_id).limit(limit))
        )

    async def by_request(self, session_id: UUID, request_id: UUID) -> ConversationTurn | None:
        turn: ConversationTurn | None = await self.db.scalar(
            select(ConversationTurn).where(
                ConversationTurn.session_id == session_id,
                ConversationTurn.client_request_id == request_id,
            )
        )
        return turn

    async def count(self) -> int:
        return await self.db.scalar(select(func.count()).select_from(self._owned().subquery())) or 0

    async def turn(self, session_id: UUID, turn_id: UUID) -> ConversationTurn:
        turn = await self.db.scalar(
            select(ConversationTurn)
            .where(
                ConversationTurn.session_id == session_id,
                ConversationTurn.turn_id == turn_id,
            )
            .execution_options(populate_existing=True)
        )
        if turn is None:
            raise NotFoundError("会话轮次不存在")
        return turn

    async def turns(self, session_id: UUID, *, after: int, limit: int) -> list[ConversationTurn]:
        return list(
            await self.db.scalars(
                select(ConversationTurn)
                .where(
                    ConversationTurn.session_id == session_id,
                    ConversationTurn.seq > after,
                )
                .order_by(ConversationTurn.seq)
                .limit(limit)
            )
        )

    async def current_turn(self, row: ConversationSession) -> ConversationTurn | None:
        if row.active_turn_id is None:
            return None
        return await self.turn(row.session_id, row.active_turn_id)

    async def has_dispatch(self, turn_id: UUID, step: str | None = None) -> bool:
        calls = select(ProductModelCall.call_id).where(
            ProductModelCall.conversation_turn_id == turn_id
        )
        if step is not None:
            calls = calls.where(ProductModelCall.conversation_step == step)
        return bool(await self.db.scalar(select(calls.exists())))

    async def expire_active_turn(self, row: ConversationSession, *, now: datetime) -> bool:
        turn = await self.current_turn(row)
        if turn is None or turn.deadline + timedelta(seconds=2) > now:
            return False
        await self.interrupt_active_turn(row, now=now, reason="interrupted")
        await self.db.flush()
        return True

    async def interrupt_active_turn(
        self,
        row: ConversationSession,
        *,
        now: datetime,
        reason: str = "conversation_deleted",
    ) -> None:
        """Close the pinned turn while the caller holds the session lock."""
        turn = await self.current_turn(row)
        if turn is not None and turn.execution_status in {"pending", "running"}:
            turn.execution_status = "unknown" if await self.has_dispatch(turn.turn_id) else "failed"
            turn.error_code = reason
            turn.finished_at = now
            row.context = {
                **row.context,
                "pending": None,
                "blocked_reason": "revoked" if reason == "scope_revoked" else turn.execution_status,
            }
            row.context_version += 1
            row.updated_at = now
        row.active_turn_id = None

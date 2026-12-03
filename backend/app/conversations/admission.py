"""Shared admission state for draining synchronous turns before a writer change."""

from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversations import ConversationTurn
from app.db.models.dynamic_config import CONVERSATION_ADMISSIONS_PAUSED, DynamicConfig
from app.embed.jobs import Factory
from app.errors import RunStateConflictError

_LOCK_KEY = 730271004
_PAUSE_VALUE = select(DynamicConfig.value).where(
    DynamicConfig.key == CONVERSATION_ADMISSIONS_PAUSED,
    DynamicConfig.is_active.is_(True),
)


@dataclass(frozen=True)
class DrainStatus:
    paused: bool
    pending: int
    running: int
    past_deadline: int

    @property
    def drained(self) -> bool:
        return self.paused and self.pending == 0 and self.running == 0


async def check_admission(db: AsyncSession) -> None:
    # The shared lock survives until the turn and its question ledger commit together.
    await db.execute(select(func.pg_advisory_xact_lock_shared(_LOCK_KEY)))
    if await db.scalar(_PAUSE_VALUE) is True:
        raise RunStateConflictError("会话新轮次受理已暂停", details={"reason": "admissions_paused"})


async def drain_status(factory: Factory, *, pause: bool | None = None) -> DrainStatus:
    """Optionally change admission state, then report the remaining in-flight turns."""
    async with factory() as db, db.begin():
        await db.execute(text("SET LOCAL lock_timeout = '5s'"))
        # After the lock wait, READ COMMITTED sees every admission that preceded this barrier.
        await db.execute(select(func.pg_advisory_xact_lock(_LOCK_KEY)))
        if pause is not None:
            await db.execute(
                insert(DynamicConfig)
                .values(key=CONVERSATION_ADMISSIONS_PAUSED, value=pause)
                .on_conflict_do_update(
                    index_elements=[DynamicConfig.key],
                    set_={
                        "value": pause,
                        "is_active": True,
                        "version": DynamicConfig.version + 1,
                        "updated_at": func.now(),
                    },
                )
            )
        paused = await db.scalar(_PAUSE_VALUE) is True
        status = ConversationTurn.execution_status
        pending, running, past_deadline = (
            await db.execute(
                select(
                    func.count().filter(status == "pending"),
                    func.count().filter(status == "running"),
                    func.count().filter(ConversationTurn.deadline <= func.statement_timestamp()),
                ).where(status.in_(("pending", "running")))
            )
        ).one()
        return DrainStatus(paused, pending, running, past_deadline)

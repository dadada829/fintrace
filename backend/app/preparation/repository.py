"""所有状态提交都锁任务并核对租约代次；修订和事件只追加。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models.preparation import (
    Preparation,
    PreparationEvent,
    PreparationLaunch,
    PreparationRevision,
)
from app.errors import NotFoundError, RunStateConflictError
from app.preparation.contracts import PreparationRequest
from app.runs.canonical import canonical_args_sha256
from app.runs.repository import Factory


async def current(
    session: Any, preparation_id: UUID, owner: str, *, lock: bool = False
) -> Preparation:
    query = select(Preparation).where(
        Preparation.preparation_id == preparation_id, Preparation.owner == owner
    )
    if lock:
        query = query.with_for_update()
    task = await session.scalar(query)
    if task is None:
        raise NotFoundError("准备任务不存在或不可见")
    return task


async def payload(session: Any, task: Preparation) -> dict:
    row = await session.get(PreparationRevision, (task.preparation_id, task.revision))
    if row is None or row.sha256 != canonical_args_sha256(row.payload):
        raise RunStateConflictError("准备修订缺失或摘要不符")
    return row.payload


async def event(session: Any, task: Preparation, kind: str, *, actor: str = "system") -> None:
    seq = await session.scalar(
        select(func.coalesce(func.max(PreparationEvent.sequence), 0)).where(
            PreparationEvent.preparation_id == task.preparation_id
        )
    )
    session.add(
        PreparationEvent(
            preparation_id=task.preparation_id,
            sequence=seq + 1,
            payload={
                "kind": kind,
                "actor": actor,
                "status": task.status,
                "revision": task.revision,
                "generation": task.generation,
                "checkpoint": task.checkpoint,
            },
        )
    )


def revision(session: Any, task: Preparation, value: dict) -> None:
    session.add(
        PreparationRevision(
            preparation_id=task.preparation_id,
            revision=task.revision,
            payload=value,
            sha256=canonical_args_sha256(value),
        )
    )


async def create(
    factory: Factory,
    *,
    owner: str,
    product: str,
    request: PreparationRequest,
    frozen: dict,
    timeout_s: int,
) -> tuple[Preparation, bool]:
    intent = request.user_intent()
    digest = canonical_args_sha256(intent)
    now = datetime.now(UTC)
    async with factory() as session, session.begin():
        inserted = await session.scalar(
            insert(Preparation)
            .values(
                preparation_id=uuid4(),
                owner=owner,
                product_principal=product,
                request_id=request.request_id,
                intent_sha256=digest,
                intent=intent,
                frozen={**frozen, "as_of": (request.as_of or now).isoformat()},
                status="pending",
                revision=1,
                generation=0,
                checkpoint="accepted",
                attempts=0,
                deadline=now + timedelta(seconds=timeout_s),
            )
            .on_conflict_do_nothing(index_elements=[Preparation.owner, Preparation.request_id])
            .returning(Preparation.preparation_id)
        )
        task = await session.scalar(
            select(Preparation)
            .where(Preparation.owner == owner, Preparation.request_id == request.request_id)
            .with_for_update()
        )
        if task is None:
            raise RunStateConflictError("准备任务并发创建后无法回读")
        if task.intent_sha256 != digest or task.product_principal != product:
            raise RunStateConflictError("同一 request_id 已绑定不同准备意图或身份映射")
        if inserted is not None:
            revision(
                session,
                task,
                {
                    "gaps": [],
                    "coverage": None,
                    "candidates": [],
                    "sources": [],
                    "input_sha256": None,
                },
            )
            await event(session, task, "accepted", actor=owner)
        return task, inserted is not None


async def claim(factory: Factory, ttl_s: int, max_attempts: int) -> Preparation | None:
    async with factory() as session, session.begin():
        now = await session.scalar(select(func.clock_timestamp()))
        if now is None:
            raise RunStateConflictError("数据库未返回准备租约时钟")
        task = await session.scalar(
            select(Preparation)
            .where(
                or_(
                    and_(
                        Preparation.status.in_(
                            ("pending", "running", "waiting_dependency", "waiting_review")
                        ),
                        Preparation.deadline <= now,
                    ),
                    and_(
                        or_(
                            Preparation.status.in_(("pending", "waiting_dependency")),
                            and_(
                                Preparation.status == "waiting_review",
                                Preparation.checkpoint.in_(
                                    (
                                        "registered",
                                        "acquisition_wait",
                                        "fact_wait",
                                        "handoff_wait",
                                    )
                                ),
                            ),
                        ),
                        Preparation.next_attempt_at <= now,
                    ),
                    and_(Preparation.status == "running", Preparation.lease_until < now),
                ),
            )
            .order_by(Preparation.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if task is None:
            return None
        if task.deadline <= now or task.attempts >= max_attempts:
            value = await payload(session, task)
            task.status, task.revision = "failed", task.revision + 1
            task.lease_until = None
            revision(
                session,
                task,
                {
                    **value,
                    "gaps": [
                        *value["gaps"],
                        {
                            "code": "preparation_deadline",
                            "blocking": True,
                            "next_action": "使用新请求重新准备",
                            "responsibility": "operator",
                        },
                    ],
                },
            )
            await event(session, task, "exhausted")
            return None
        if task.status == "running":
            task.attempts += 1
        task.status, task.generation = "running", task.generation + 1
        task.lease_until = now + timedelta(seconds=ttl_s)
        await event(session, task, "claimed")
        return task


def check_fence(task: Preparation, claimed: Preparation, now: datetime) -> None:
    if (
        task.status != "running"
        or task.generation != claimed.generation
        or task.revision != claimed.revision
        or task.lease_until is None
        or task.lease_until <= now
    ):
        raise RunStateConflictError("准备租约或修订已失效")


async def fenced(session: Any, claimed: Preparation) -> Preparation:
    task = await current(session, claimed.preparation_id, claimed.owner, lock=True)
    check_fence(task, claimed, await session.scalar(select(func.clock_timestamp())))
    return task


async def publish(
    session: Any,
    task: Preparation,
    *,
    status: str,
    checkpoint: str,
    value: dict,
    retry_s: float = 5,
    actor: str = "system",
) -> None:
    task.status, task.checkpoint, task.revision = status, checkpoint, task.revision + 1
    if status != "running":
        task.lease_until = None
    task.next_attempt_at = datetime.now(UTC) + timedelta(seconds=retry_s)
    revision(session, task, value)
    await event(session, task, "checkpoint", actor=actor)


async def bind_launch(
    session: Any,
    task: Preparation,
    *,
    budget: dict,
    input_sha256: str,
    actor: str,
) -> PreparationLaunch:
    digest = canonical_args_sha256(budget)
    launch = await session.get(PreparationLaunch, (task.preparation_id, task.revision))
    if launch is not None:
        if (launch.budget_sha256, launch.input_sha256) != (digest, input_sha256):
            raise RunStateConflictError("就绪修订已绑定不同启动预算；请先对账")
        return launch
    launch = PreparationLaunch(
        preparation_id=task.preparation_id,
        revision=task.revision,
        request_id=uuid5(task.preparation_id, f"start/{task.revision}"),
        budget_sha256=digest,
        budget=budget,
        input_sha256=input_sha256,
    )
    session.add(launch)
    await session.flush()
    await event(session, task, "launch_bound", actor=actor)
    return launch


async def park(session: Any, task: Preparation, status: str, retry_s: float) -> Preparation:
    """同一待办没有新证据时不制造新修订，保证确认绑定稳定。"""
    task.status, task.lease_until = status, None
    task.next_attempt_at = datetime.now(UTC) + timedelta(seconds=retry_s)
    return task

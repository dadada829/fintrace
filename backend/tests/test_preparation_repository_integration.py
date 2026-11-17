"""数据库端 request 幂等、所有者隔离与租约接管；运行在独立临时 schema。"""

import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select, update

from app.db.models.preparation import PreparationEvent, PreparationRevision
from app.errors import RunStateConflictError
from app.preparation.contracts import PreparationRequest
from app.preparation.repository import claim, create

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_create_race_same_owner_intent_converges_once(p6_factory):
    key = uuid4()
    request = PreparationRequest(request_id=key, issuer="sec-cik:320193", fiscal_year=2025)
    frozen = {"catalog_sha256": "a" * 64, "access_sha256": "b" * 64}
    results = await asyncio.gather(
        *(
            create(
                p6_factory,
                owner="operator-a",
                product="product-a",
                request=request,
                frozen=frozen,
                timeout_s=3600,
            )
            for _ in range(8)
        )
    )
    assert len({str(task.preparation_id) for task, _ in results}) == 1
    assert sum(created for _, created in results) == 1
    task = results[0][0]
    async with p6_factory() as session:
        assert (
            len(
                (
                    await session.scalars(
                        select(PreparationRevision).where(
                            PreparationRevision.preparation_id == task.preparation_id
                        )
                    )
                ).all()
            )
            == 1
        )
        events = (
            await session.scalars(
                select(PreparationEvent).where(
                    PreparationEvent.preparation_id == task.preparation_id
                )
            )
        ).all()
        assert len(events) == 1
        assert events[0].payload["actor"] == "operator-a"


@pytest.mark.asyncio
async def test_request_conflict_owner_isolation_and_lease_recovery(p6_factory):
    key = uuid4()
    request = PreparationRequest(request_id=key, issuer="sec-cik:320193", fiscal_year=2025)
    frozen = {"catalog_sha256": "a" * 64, "access_sha256": "b" * 64}
    first, created = await create(
        p6_factory,
        owner="operator-a",
        product="product-a",
        request=request,
        frozen=frozen,
        timeout_s=3600,
    )
    assert created
    other, isolated_created = await create(
        p6_factory,
        owner="operator-b",
        product="product-b",
        request=request,
        frozen=frozen,
        timeout_s=3600,
    )
    assert isolated_created and other.preparation_id != first.preparation_id
    async with p6_factory() as session, session.begin():
        await session.execute(
            update(type(other))
            .where(type(other).preparation_id == other.preparation_id)
            .values(status="failed")
        )
    changed = request.model_copy(update={"fiscal_year": 2024})
    with pytest.raises(RunStateConflictError):
        await create(
            p6_factory,
            owner="operator-a",
            product="product-a",
            request=changed,
            frozen=frozen,
            timeout_s=3600,
        )
    claimed = await claim(p6_factory, 60, 4)
    assert claimed and claimed.status == "running" and claimed.generation == 1
    async with p6_factory() as session, session.begin():
        await session.execute(
            update(type(claimed))
            .where(type(claimed).preparation_id == claimed.preparation_id)
            .values(lease_until=__import__("sqlalchemy").func.now() - timedelta(seconds=1))
        )
    recovered = await claim(p6_factory, 60, 4)
    assert recovered and recovered.preparation_id == claimed.preparation_id
    assert recovered.generation == claimed.generation + 1


@pytest.mark.asyncio
async def test_expired_manual_review_is_failed_by_recovery_worker(p6_factory):
    task, created = await create(
        p6_factory,
        owner="operator-a",
        product="product-a",
        request=PreparationRequest(request_id=uuid4(), issuer="sec-cik:320193", fiscal_year=2025),
        frozen={"catalog_sha256": "a" * 64, "access_sha256": "b" * 64},
        timeout_s=3600,
    )
    assert created
    async with p6_factory() as session, session.begin():
        await session.execute(
            update(type(task))
            .where(type(task).preparation_id == task.preparation_id)
            .values(status="waiting_review", deadline=__import__("sqlalchemy").func.now())
        )
    assert await claim(p6_factory, 60, 4) is None
    async with p6_factory() as session:
        current = await session.get(type(task), task.preparation_id)
        assert current.status == "failed"


@pytest.mark.asyncio
@pytest.mark.parametrize("checkpoint", ["acquisition_wait", "fact_wait", "handoff_wait"])
async def test_dependency_review_checkpoints_resume_after_restart(p6_factory, checkpoint):
    task, created = await create(
        p6_factory,
        owner="operator-a",
        product="product-a",
        request=PreparationRequest(request_id=uuid4(), issuer="cn-sse:600000", fiscal_year=2025),
        frozen={"catalog_sha256": "a" * 64, "access_sha256": "b" * 64},
        timeout_s=3600,
    )
    assert created
    async with p6_factory() as session, session.begin():
        await session.execute(
            update(type(task))
            .where(type(task).preparation_id == task.preparation_id)
            .values(
                status="waiting_review",
                checkpoint=checkpoint,
                next_attempt_at=__import__("sqlalchemy").func.now() - timedelta(seconds=1),
            )
        )
    claimed = await claim(p6_factory, 60, 4)
    assert claimed and claimed.preparation_id == task.preparation_id
    assert claimed.checkpoint == checkpoint and claimed.status == "running"

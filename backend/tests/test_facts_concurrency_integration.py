"""两条真实事务并发提交已存 MSFT 原表；临时 schema 隔离并最终清理。"""

import asyncio
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.facts import Fact, FactGap
from app.facts.pipeline import run_facts_pipeline
from app.facts.query import query_facts
from tests.test_facts_pipeline_integration import seed

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def isolated_factory():
    url = EnvSettings().database_url
    schema = "p2_concurrency_" + uuid.uuid4().hex
    admin = create_engine(url.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


async def test_facts_two_transactions_keep_one_active_identity_and_one_gap(isolated_factory):
    async with isolated_factory() as session:
        entity, document_id, parsed, _ = await seed(session)
        entity_id = entity.entity_id
        await session.commit()
    barrier = asyncio.Barrier(2)

    async def worker():
        async with isolated_factory() as session:
            await barrier.wait()
            result = await run_facts_pipeline(
                session,
                entity_id=entity_id,
                document_id=document_id,
                parsed=parsed,
                entity_key="789019",
            )
            await session.commit()
            return result

    async with asyncio.timeout(30):
        first, second = await asyncio.gather(worker(), worker())
    async with isolated_factory() as session:
        facts = await query_facts(session, entity_id=entity_id)
        count = await session.scalar(select(func.count()).select_from(Fact))
        gap_count = await session.scalar(select(func.count()).select_from(FactGap))
        identities = [
            (
                f.metric_code,
                f.scope,
                f.period_type,
                f.period_start,
                f.period_end,
                f.unit,
                f.scale,
                f.currency,
            )
            for f in facts
        ]
        assert len(facts) > 20 and count == len(facts) == len(set(identities))
        assert sorted([first.commit.written, second.commit.written]) == [0, len(facts)]
        assert sum(r.extraction_gaps_written + r.commit.gaps for r in (first, second)) == gap_count
        assert sorted([first.extraction_gaps_written, second.extraction_gaps_written])[0] == 0
        assert all(f.source.cell_id and f.source.chunk_id for f in facts)

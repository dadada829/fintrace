"""Apply the conversation migration in an explicitly designated PostgreSQL test database."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from importlib import import_module
from os import getenv
from uuid import uuid4

import pytest
import pytest_asyncio
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.conversations.admission import drain_status
from app.conversations.repository import ConversationRepository
from app.conversations.service import delete_session
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.dynamic_config import DynamicConfig
from app.db.models.index_jobs import ProductModelCall, ProductQuestion
from app.errors import NotFoundError

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def conversation_factory():
    url = getenv("FINTRACE_CONVERSATION_TEST_DATABASE_URL")
    if not url:
        pytest.skip("需要独立的 FINTRACE_CONVERSATION_TEST_DATABASE_URL")
    schema = f"adr0077_{uuid4().hex}"
    engine = create_async_engine(url, connect_args={"server_settings": {"search_path": schema}})
    previous = import_module("migrations.versions.20261027_1400_product_budget")
    migration = import_module("migrations.versions.20261117_1200_conversations")

    def migrate(connection, *operations):
        with Operations.context(MigrationContext.configure(connection)):
            for operation in operations:
                operation()

    created = False
    try:
        async with engine.begin() as connection:
            await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        created = True
        async with engine.begin() as connection:
            await connection.run_sync(migrate, previous.upgrade, migration.upgrade)
            await connection.run_sync(DynamicConfig.__table__.create)
        yield async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as connection:
            await connection.run_sync(migrate, migration.downgrade, migration.upgrade)
    finally:
        if created:
            async with engine.begin() as connection:
                await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await engine.dispose()


async def test_owner_expiry_and_turn_constraints(conversation_factory):
    ids = [uuid4(), uuid4(), uuid4()]
    async with conversation_factory() as db:
        db.add_all(
            ConversationSession(
                session_id=key,
                principal_id="alice",
                selected_doc_ids=[uuid4()],
                expires_at=datetime.now(UTC) - timedelta(days=1) if offset == 2 else None,
            )
            for offset, key in enumerate(ids)
        )
        await db.commit()

    async with conversation_factory() as db:
        owner = ConversationRepository(db, "alice")
        with pytest.raises(NotFoundError):
            await owner.get(ids[2])
        assert len(await owner.page(after=None, limit=10)) == 2
        with pytest.raises(NotFoundError):
            await ConversationRepository(db, "bob").get(ids[0])

        async def create_turn(seq, key, status):
            question_id = uuid4()
            db.add(ProductQuestion(question_id=question_id, principal="alice", request_sha256="a"))
            await db.flush()
            turn = ConversationTurn(
                session_id=ids[0],
                seq=seq,
                client_request_id=key,
                request_sha256="a",
                question="营业收入是多少？",
                context_version_used=0,
                scope_revision_used=0,
                frozen_scope={},
                question_id=question_id,
                execution_status=status,
                deadline=datetime.now(UTC),
            )
            db.add(turn)
            await db.flush()
            return turn

        key = uuid4()
        turn = await create_turn(1, key, "pending")
        await db.commit()
        draining = await drain_status(conversation_factory, pause=True)
        assert draining.paused and not draining.drained
        assert (draining.pending, draining.running, draining.past_deadline) == (1, 0, 1)
        for seq, candidate_key, status in [
            (1, uuid4(), "completed"),
            (2, key, "completed"),
            (2, uuid4(), "running"),
        ]:
            with pytest.raises(IntegrityError):
                async with db.begin_nested():
                    await create_turn(seq, candidate_key, status)
        with pytest.raises(IntegrityError):
            async with db.begin_nested():
                other = await owner.get(ids[1])
                other.active_turn_id = turn.turn_id
                await db.flush()

        active = await owner.get(ids[0], lock=True)
        active.active_turn_id = turn.turn_id
        active.last_admitted_turn_seq = 1
        db.add(
            ProductModelCall(
                call_id=uuid4(),
                principal="alice",
                role="llm",
                model="fixture",
                request_sha256="a",
                reserved=Decimal("0"),
                state="reserved_unknown",
                conversation_turn_id=turn.turn_id,
                conversation_step="select_quotes:1",
            )
        )
        await db.commit()
        await delete_session(owner, ids[0])
        assert turn.execution_status == "unknown"
        assert turn.error_code == "conversation_deleted"
        assert active.context_version == 1 and active.active_turn_id is None
        await db.commit()
        assert (await drain_status(conversation_factory)).drained
        with pytest.raises(NotFoundError):
            await owner.get(ids[0])

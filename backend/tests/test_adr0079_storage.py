"""Exercise the M1 storage candidate against the real V1 schema in an isolated database."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.conversations.schemas import ContextValue, ConversationContext, Focus
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.index_jobs import ProductQuestion
from tests import adr0079_storage
from tests.test_conversation_api_integration import ALICE, BOB, COLLECTION, build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401
from tests.test_conversation_resolver import DOC_A, DOC_B

pytestmark = pytest.mark.integration


def _apply(connection, operation):
    with Operations.context(MigrationContext.configure(connection)):
        operation()


async def _statement(db, sql, **params):
    return await db.execute(text(sql), params)


async def _session(db, principal="alice"):
    row = ConversationSession(
        session_id=uuid4(),
        principal_id=principal,
        selected_doc_ids=[DOC_A.source.doc_id, DOC_B.source.doc_id],
    )
    db.add(row)
    await db.flush()
    return row.session_id


async def _turn(db, session, seq, *, epoch=None, status="completed"):
    question_id, turn_id = uuid4(), uuid4()
    db.add(ProductQuestion(question_id=question_id, principal="alice", request_sha256="a"))
    await db.flush()
    db.add(
        ConversationTurn(
            turn_id=turn_id,
            session_id=session,
            seq=seq,
            client_request_id=uuid4(),
            request_sha256="a",
            question="营业收入",
            context_version_used=0,
            scope_revision_used=0,
            frozen_scope={},
            question_id=question_id,
            execution_status=status,
            resolution_status="resolved" if status == "completed" else None,
            deadline=datetime.now(UTC),
        )
    )
    await db.flush()
    if epoch is not None:
        await _statement(
            db,
            "UPDATE conversation_turns SET memory_epoch=:epoch WHERE turn_id=:id",
            epoch=epoch,
            id=turn_id,
        )
    return turn_id


def _focus(doc, turn_id):
    return Focus(
        entity=ContextValue[UUID](
            value=doc.entity_id,
            origin="user_explicit",
            confirmation="explicit",
            dependencies=(doc.source,),
            source_turn_id=turn_id,
        )
    )


@pytest_asyncio.fixture
async def memory_schema(conversation_factory):  # noqa: F811
    async with conversation_factory.begin() as db:
        legacy = await _session(db)
        turn_id = await _turn(db, legacy, 1)
        context = ConversationContext(focus=_focus(DOC_A, turn_id))
        await _statement(
            db,
            "UPDATE conversation_sessions SET context=CAST(:context AS jsonb) "
            "WHERE session_id=:session",
            context=context.model_dump_json(),
            session=legacy,
        )

    async def migrate(operation):
        async with conversation_factory.begin() as db:
            connection = await db.connection()
            await connection.run_sync(_apply, operation)

    await migrate(adr0079_storage.upgrade)
    try:
        yield conversation_factory, legacy, context, migrate
    finally:
        await migrate(adr0079_storage.downgrade)


async def _set_epoch(db, session, epoch=1):
    await _statement(
        db,
        "UPDATE conversation_sessions SET memory_epoch=:epoch WHERE session_id=:session",
        epoch=epoch,
        session=session,
    )


async def _put_focus(db, session, seq, *, doc=DOC_A, epoch=1, theme="a", turn_id):
    focus_id = uuid4()
    await _statement(
        db,
        """
        INSERT INTO conversation_focuses
            (focus_id, session_id, memory_epoch, entity_id, theme_sha256, focus,
             dependencies, first_seq, last_seq)
        VALUES (:id, :session, :epoch, :entity, :theme, CAST(:focus AS jsonb),
                CAST(:deps AS jsonb), :seq, :seq)
        """,
        id=focus_id,
        session=session,
        epoch=epoch,
        entity=doc.entity_id,
        theme=theme * 64,
        focus=_focus(doc, turn_id).model_dump_json(),
        deps=json.dumps([doc.source.model_dump(mode="json")]),
        seq=seq,
    )
    return focus_id


_OWNER = """
    SELECT session_id, memory_epoch, selected_doc_ids FROM conversation_sessions
    WHERE session_id=:session AND principal_id=:principal AND status='active'
      AND (expires_at IS NULL OR expires_at > now())
"""
_AUTHORIZED = """
    NOT EXISTS (
        SELECT 1 FROM jsonb_array_elements(dependencies) AS required(source)
        WHERE required.source->>'doc_id' <> ALL (owner.selected_doc_ids::text[])
           OR NOT EXISTS (
               SELECT 1 FROM jsonb_array_elements(CAST(:bindings AS jsonb)) AS allowed(item)
               WHERE allowed.item->'source' = required.source
           )
    )
"""
_SUBJECT = """
    EXISTS (SELECT 1 FROM jsonb_array_elements(CAST(:bindings AS jsonb)) AS allowed(item)
            WHERE allowed.item->>'entity' = entity_id::text
              AND allowed.item->'source'->>'doc_id' = ANY (owner.selected_doc_ids::text[]))
"""


def _bindings(documents):
    return json.dumps(
        [
            {"entity": str(doc.entity_id), "source": doc.source.model_dump(mode="json")}
            for doc in documents
        ]
    )


async def _company(db, session, ordinal, documents, *, principal="alice"):
    result = await _statement(
        db,
        f"""
        WITH owner AS ({_OWNER}), position AS (
            SELECT f.entity_id FROM owner
            JOIN conversation_focuses AS f USING (session_id, memory_epoch)
            GROUP BY f.entity_id ORDER BY min(f.first_seq), f.entity_id OFFSET :offset LIMIT 1
        )
        SELECT f.focus FROM owner JOIN conversation_focuses AS f USING (session_id, memory_epoch)
        JOIN position USING (entity_id)
        WHERE f.status='valid' AND {_AUTHORIZED} AND {_SUBJECT}
        ORDER BY f.last_seq DESC
        """,  # noqa: S608 - constant SQL fragments; fixture data is bound below
        session=session,
        principal=principal,
        offset=ordinal - 1,
        bindings=_bindings(documents),
    )
    return [Focus.model_validate(value) for value in result.scalars()]


async def _question(db, session, seq, documents):
    result = await _statement(
        db,
        f"""
        WITH owner AS ({_OWNER}), eligible AS (
            SELECT memory_focus, source_dependencies AS dependencies,
                   CAST(memory_focus #>> '{{entity,value}}' AS uuid) AS entity_id
            FROM owner JOIN conversation_turns USING (session_id, memory_epoch)
            WHERE seq=:seq AND memory_focus IS NOT NULL
              AND CASE WHEN jsonb_typeof(source_dependencies) = 'array'
                  THEN jsonb_array_length(source_dependencies) > 0 ELSE false END
        )
        SELECT memory_focus FROM eligible CROSS JOIN owner WHERE {_AUTHORIZED} AND {_SUBJECT}
        """,  # noqa: S608 - constant SQL fragments; fixture data is bound below
        session=session,
        principal="alice",
        seq=seq,
        bindings=_bindings(documents),
    )
    return result.scalar_one_or_none()


async def test_legacy_context_and_turn_survive_upgrade_downgrade_reupgrade(
    memory_schema, monkeypatch
):
    factory, session_id, context, migrate = memory_schema
    async with factory.begin() as db:
        view = (
            await _statement(
                db,
                "SELECT context, context_schema_version, memory_epoch, "
                "active_focus_id FROM conversation_sessions WHERE session_id=:id",
                id=session_id,
            )
        ).one()
        assert (
            ConversationContext.from_storage(view.context, view.context_schema_version) == context
        )
        assert view.memory_epoch is None and view.active_focus_id is None
        assert await _question(db, session_id, 1, (DOC_A,)) is None

    app, visible = build_app(monkeypatch, factory=factory)
    visible["alice"].update((DOC_A.source.doc_id, DOC_B.source.doc_id))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://fixture",
    ) as client:
        session_url = f"{COLLECTION}/{session_id}"
        assert (await client.get(session_url, headers=ALICE)).status_code == 200
        assert (await client.get(session_url, headers=BOB)).status_code == 404
        updated = await client.patch(session_url, headers=ALICE, json={"title": "V1 edit"})
        assert updated.status_code == 200 and updated.json()["data"]["title"] == "V1 edit"
        created = await client.post(
            COLLECTION,
            headers=ALICE,
            json={
                "selected_doc_ids": [str(DOC_A.source.doc_id)],
            },
        )
        assert created.status_code == 201
        new_legacy_session = UUID(created.json()["data"]["session_id"])

    async with factory.begin() as db:
        await _turn(db, new_legacy_session, 1)
    await migrate(adr0079_storage.downgrade)
    try:
        async with factory.begin() as db:
            old = await db.get(ConversationSession, session_id)
            assert (
                ConversationContext.from_storage(old.context, old.context_schema_version) == context
            )
            assert old.title == "V1 edit"
    finally:
        await migrate(adr0079_storage.upgrade)
    async with factory.begin() as db:
        assert await _question(db, new_legacy_session, 1, (DOC_A,)) is None


async def test_focus_pointer_and_lineage_require_same_session_and_epoch(memory_schema):
    factory, legacy, _, _ = memory_schema
    async with factory.begin() as db:
        first, other = await _session(db), await _session(db)
        await _set_epoch(db, first)
        await _set_epoch(db, other, 2)
        turn_id = await _turn(db, first, 1, epoch=1)
        focus_id = await _put_focus(db, first, 1, turn_id=turn_id)
        for session_id in (legacy, other):
            with pytest.raises(IntegrityError):
                async with db.begin_nested():
                    await _statement(
                        db,
                        "UPDATE conversation_sessions SET active_focus_id=:focus "
                        "WHERE session_id=:id",
                        focus=focus_id,
                        id=session_id,
                    )
        for session_id, epoch in ((legacy, 1), (first, 2), (other, 2)):
            with pytest.raises(IntegrityError):
                async with db.begin_nested():
                    await _put_focus(db, session_id, 1, turn_id=turn_id, epoch=epoch)
        with pytest.raises(IntegrityError):
            async with db.begin_nested():
                await _put_focus(db, first, 1, turn_id=turn_id)
        await _statement(
            db,
            "UPDATE conversation_sessions SET active_focus_id=:focus WHERE session_id=:id",
            focus=focus_id,
            id=first,
        )
        with pytest.raises(IntegrityError):
            async with db.begin_nested():
                await _set_epoch(db, first, 2)


async def test_sql_order_and_exact_turn_apply_owner_epoch_and_source_identity(memory_schema):
    factory, session, _, _ = memory_schema
    async with factory.begin() as db:
        await _set_epoch(db, session)
        a_turn = await _turn(db, session, 2, epoch=1)
        await _turn(db, session, 3, epoch=1, status="failed")
        b_turn = await _turn(db, session, 4, epoch=1)
        a_focus = await _put_focus(db, session, 2, turn_id=a_turn)
        await _put_focus(db, session, 4, doc=DOC_B, turn_id=b_turn, theme="b")
        for doc, tid in ((DOC_A, a_turn), (DOC_B, b_turn)):
            await _statement(
                db,
                "UPDATE conversation_turns SET memory_focus=CAST(:focus AS jsonb), "
                "source_dependencies=CAST(:deps AS jsonb) WHERE turn_id=:id",
                focus=_focus(doc, tid).model_dump_json(),
                id=tid,
                deps=json.dumps([doc.source.model_dump(mode="json")]),
            )
        assert await _company(db, session, 1, (DOC_A, DOC_B)) == [_focus(DOC_A, a_turn)]
        assert await _company(db, session, 1, (DOC_A, DOC_B), principal="bob") == []
        changed = replace(
            DOC_A, source=DOC_A.source.model_copy(update={"locator_version": "changed"})
        )
        assert await _company(db, session, 1, (changed, DOC_B)) == []
        assert await _company(db, session, 2, (changed, DOC_B)) == [_focus(DOC_B, b_turn)]
        assert await _question(db, session, 2, (changed, DOC_B)) is None
        assert await _question(db, session, 3, (DOC_A, DOC_B)) is None
        assert Focus.model_validate(await _question(db, session, 4, (DOC_A, DOC_B))) == _focus(
            DOC_B, b_turn
        )
        await _statement(
            db,
            "UPDATE conversation_focuses SET status='invalidated' WHERE focus_id=:id",
            id=a_focus,
        )
        assert await _company(db, session, 1, (DOC_A, DOC_B)) == []
        assert await _company(db, session, 2, (DOC_A, DOC_B)) == [_focus(DOC_B, b_turn)]
        await _statement(
            db, "UPDATE conversation_sessions SET expires_at=now() WHERE session_id=:id", id=session
        )
        assert await _company(db, session, 2, (DOC_A, DOC_B)) == []


async def test_reset_is_atomic_and_keeps_old_positions_out_of_new_epoch(memory_schema):
    factory, session, _, _ = memory_schema
    async with factory.begin() as db:
        await _set_epoch(db, session)
        first_turn = await _turn(db, session, 2, epoch=1)
        focus_id = await _put_focus(db, session, 2, turn_id=first_turn)
        await _statement(
            db,
            "UPDATE conversation_sessions SET active_focus_id=:focus, "
            "last_admitted_turn_seq=2 WHERE session_id=:id",
            focus=focus_id,
            id=session,
        )
        await _statement(
            db,
            "UPDATE conversation_sessions SET memory_epoch=memory_epoch+1, "
            "active_focus_id=NULL, context='{}', context_version=context_version+1 "
            "WHERE session_id=:id",
            id=session,
        )
        view = (
            await _statement(
                db,
                "SELECT memory_epoch, active_focus_id, context, context_version, "
                "last_admitted_turn_seq FROM conversation_sessions WHERE session_id=:id",
                id=session,
            )
        ).one()
        assert tuple(view) == (2, None, {}, 1, 2)
        assert await _company(db, session, 1, (DOC_A, DOC_B)) == []
        second_turn = await _turn(db, session, 3, epoch=2)
        await _put_focus(db, session, 3, doc=DOC_B, epoch=2, turn_id=second_turn)
        assert await _company(db, session, 1, (DOC_A, DOC_B)) == [_focus(DOC_B, second_turn)]
        assert await _company(db, session, 2, (DOC_A, DOC_B)) == []


async def test_candidate_publication_failure_rolls_back_answer_focus_and_version(memory_schema):
    factory, session, original_context, _ = memory_schema
    async with factory.begin() as db:
        await _set_epoch(db, session)
        turn_id = await _turn(db, session, 2, epoch=1, status="running")
        await _statement(
            db,
            "UPDATE conversation_sessions SET active_turn_id=:turn, last_admitted_turn_seq=2 "
            "WHERE session_id=:session",
            turn=turn_id,
            session=session,
        )

    with pytest.raises(IntegrityError):
        async with factory.begin() as db:
            focus = _focus(DOC_A, turn_id)
            await _statement(
                db,
                "UPDATE conversation_turns SET execution_status='completed', "
                "resolution_status='resolved', memory_focus=CAST(:focus AS jsonb), "
                "answer_snapshot='{}' WHERE turn_id=:turn",
                focus=focus.model_dump_json(),
                turn=turn_id,
            )
            focus_id = await _put_focus(db, session, 2, turn_id=turn_id)
            await _statement(
                db,
                "UPDATE conversation_sessions SET active_focus_id=:focus, active_turn_id=NULL, "
                "context=CAST(:context AS jsonb), context_version=context_version+1 "
                "WHERE session_id=:session",
                focus=focus_id,
                session=session,
                context=ConversationContext(focus=focus).model_dump_json(),
            )
            await _set_epoch(db, session, 2)

    async with factory.begin() as db:
        turn = (
            await _statement(
                db,
                "SELECT execution_status, resolution_status, memory_focus, answer_snapshot "
                "FROM conversation_turns WHERE turn_id=:turn",
                turn=turn_id,
            )
        ).one()
        assert tuple(turn) == ("running", None, None, None)
        parent = (
            await _statement(
                db,
                "SELECT memory_epoch, active_turn_id, active_focus_id, context_version, context "
                "FROM conversation_sessions WHERE session_id=:session",
                session=session,
            )
        ).one()
        assert tuple(parent) == (1, turn_id, None, 0, original_context.model_dump(mode="json"))
        assert await _company(db, session, 1, (DOC_A, DOC_B)) == []

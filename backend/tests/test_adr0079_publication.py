"""Run the M1 candidate with the real admission, executor and publication transaction."""

import asyncio
import json
from dataclasses import replace
from os import getenv
from time import perf_counter_ns
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from fastapi import Request
from pydantic import TypeAdapter

from app.api.routers.conversations import _run_turn
from app.conversations.history import FocusKey, HistorySnapshot, record_focus
from app.conversations.materials import load_selected
from app.conversations.resolver import resolve_with_history
from app.conversations.schemas import ConversationContext, Focus, SourceIdentity, SubmitTurn
from app.conversations.turns import ConversationTurns
from app.db.models.conversations import ConversationSession
from app.db.models.ingest import Document
from app.embed.jobs import digest
from app.errors import ForbiddenError, RunStateConflictError
from tests import adr0079_storage
from tests.test_adr0079_storage import _apply, _statement
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_api_integration import COLLECTION
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration
_SOURCES = TypeAdapter(list[SourceIdentity])
_THEME = TypeAdapter(FocusKey)
_FIRST_QUESTION = "Upload Test Inc. 2025年合并营业收入是多少"


class CandidateWrites:
    """Isolated adapter for one session and the two shared transaction boundaries."""

    def __init__(self, factory, session_id):
        self.factory = factory
        self.session_id = session_id
        self.selected: dict[UUID, tuple[UUID, int]] = {}
        self.fail_after_write = False

    async def admit(self, db, session, turn):
        await _statement(
            db,
            """
            UPDATE conversation_turns AS t SET memory_epoch=s.memory_epoch
            FROM conversation_sessions AS s
            WHERE s.session_id=t.session_id AND s.session_id=:session AND t.turn_id=:turn
            """,
            session=session.session_id,
            turn=turn.turn_id,
        )

    async def snapshot(self, documents, turn_id):
        async with self.factory() as db:
            row = (
                await _statement(
                    db,
                    """
                SELECT s.memory_epoch AS epoch, f.focus_id, f.last_seq, f.first_seq,
                       f.focus, f.dependencies
                FROM conversation_sessions AS s LEFT JOIN conversation_focuses AS f
                    ON f.session_id=s.session_id AND f.memory_epoch=s.memory_epoch
                    AND f.focus_id=s.active_focus_id AND f.status='valid'
                WHERE s.session_id=:session AND s.principal_id='alice' AND s.status='active'
                    AND (s.expires_at IS NULL OR s.expires_at > now())
                """,
                    session=self.session_id,
                )
            ).one()
        if row.focus_id is None:
            return HistorySnapshot(
                epoch=row.epoch, order_known=True, focuses=(), documents=documents
            )
        focus = Focus.model_validate(row.focus)
        self.selected[turn_id] = (row.focus_id, row.last_seq)
        record = record_focus(
            ConversationContext(focus=focus),
            epoch=row.epoch,
            seq=row.last_seq,
            dependencies=frozenset(_SOURCES.validate_python(row.dependencies)),
        )
        assert record is not None
        return HistorySnapshot(
            epoch=row.epoch,
            order_known=True,
            focuses=(replace(record, first_seq=row.first_seq),),
            documents=documents,
        )

    async def recheck(self, db, turn_id):
        focus_id, last_seq = self.selected[turn_id]
        present = (
            await _statement(
                db,
                """
            SELECT f.focus_id FROM conversation_focuses AS f
            JOIN conversation_sessions AS s USING (session_id, memory_epoch)
            JOIN conversation_turns AS t USING (session_id, memory_epoch)
            WHERE s.session_id=:session AND s.principal_id='alice' AND s.status='active'
                AND f.focus_id=:focus AND f.last_seq=:seq AND f.status='valid'
                AND t.turn_id=:turn
                AND (s.expires_at IS NULL OR s.expires_at > now())
            FOR SHARE OF f
            """,
                session=self.session_id,
                focus=focus_id,
                seq=last_seq,
                turn=turn_id,
            )
        ).scalar()
        if present is None:
            raise ForbiddenError("历史焦点版本已失效")

    async def publish(self, db, session, turn, context):
        if turn.turn_id in self.selected:
            await self.recheck(db, turn.turn_id)
        epoch = (
            await _statement(
                db,
                """
            SELECT s.memory_epoch FROM conversation_sessions AS s
            JOIN conversation_turns AS t USING (session_id, memory_epoch)
            WHERE s.session_id=:session AND t.turn_id=:turn
            """,
                session=session.session_id,
                turn=turn.turn_id,
            )
        ).scalar_one()
        dependencies = _SOURCES.validate_python(turn.frozen_scope["sources"])
        record = record_focus(
            context, epoch=epoch, seq=turn.seq, dependencies=frozenset(dependencies)
        )
        if record is None:
            return
        await db.flush()
        focus_json = record.focus.model_dump_json()
        await _statement(
            db,
            """
            UPDATE conversation_turns SET memory_focus=CAST(:focus AS jsonb) WHERE turn_id=:turn
            """,
            focus=focus_json,
            turn=turn.turn_id,
        )
        focus_id = (
            await _statement(
                db,
                """
            INSERT INTO conversation_focuses
                (focus_id, session_id, memory_epoch, entity_id, theme_sha256,
                 focus, dependencies, first_seq, last_seq)
            VALUES (:focus_id, :session, :epoch, :entity, :theme,
                    CAST(:focus AS jsonb), CAST(:dependencies AS jsonb), :seq, :seq)
            ON CONFLICT (session_id, memory_epoch, theme_sha256) DO UPDATE
            SET last_seq=EXCLUDED.last_seq, dependencies=EXCLUDED.dependencies, focus=EXCLUDED.focus
            RETURNING focus_id
            """,
                focus_id=turn.turn_id,
                session=session.session_id,
                epoch=epoch,
                entity=record.key.entity,
                theme=digest(_THEME.dump_python(record.key, mode="json")),
                focus=focus_json,
                dependencies=json.dumps(_SOURCES.dump_python(dependencies, mode="json")),
                seq=turn.seq,
            )
        ).scalar_one()
        await _statement(
            db,
            """
            UPDATE conversation_sessions SET active_focus_id=:focus WHERE session_id=:session
            """,
            focus=focus_id,
            session=session.session_id,
        )
        if self.fail_after_write:
            raise RunStateConflictError("注入发布失败")


@pytest_asyncio.fixture
async def memory_flow(product):  # noqa: F811
    _, factory, path, doc_id, visible, app = product
    session_id = UUID(path.rsplit("/", 1)[1])
    writes = CandidateWrites(factory, session_id)

    async def authorize(_db):
        return set(visible["alice"])

    flow = ConversationTurns(
        factory, "alice", app.state.config.file, authorize, memory_writes=writes
    )
    request = Request(
        {
            "type": "http",
            "app": app,
            "headers": [],
            "state": {"product_principal": "alice", "allowed_doc_ids": {doc_id}},
        }
    )

    async def execute(resolution, question_id, deadline, guard):
        return await _run_turn(request, resolution, question_id, deadline, guard)

    async def migrate(operation):
        async with factory.begin() as db:
            connection = await db.connection()
            await connection.run_sync(_apply, operation)

    await migrate(adr0079_storage.upgrade)
    try:
        async with factory.begin() as db:
            await _statement(
                db,
                "UPDATE conversation_sessions SET memory_epoch=1 WHERE session_id=:id",
                id=session_id,
            )
        first = await flow.submit(
            session_id,
            SubmitTurn.model_validate(intent(_FIRST_QUESTION)),
            execute=execute,
            budget_seconds=15,
        )
        assert first.sufficiency == "sufficient"
        yield flow, writes, execute, first, doc_id, visible
    finally:
        await migrate(adr0079_storage.downgrade)


def _prepare(flow, writes, after_recall):
    async def no_turn_lookup(_seq):
        pytest.fail("company reference must not read a different turn")

    async def prepare(admission, _deadline, guard):
        async def history():
            return await writes.snapshot(admission.documents, admission.turn_id)

        result = await resolve_with_history(
            "第一家公司 2025年营收是多少",
            turn_id=admission.turn_id,
            context=admission.context,
            scope_revision=admission.scope_revision,
            documents=admission.documents,
            load_history=history,
            load_turn=no_turn_lookup,
        )
        assert result.status == "resolved"
        await after_recall()
        async with flow.factory.begin() as db:
            await guard(db, "memory_consume")
            await writes.recheck(db, admission.turn_id)
        return result

    return prepare


async def _noop():
    pass


async def _stored(flow, writes, seq=2):
    async with flow.factory() as db:
        turns = (
            await _statement(
                db,
                """
            SELECT turn_id, question_id, execution_status, error_code, answer_snapshot, memory_focus
            FROM conversation_turns WHERE session_id=:session ORDER BY seq
            """,
                session=writes.session_id,
            )
        ).all()
        assert len(turns) == seq
        question_count = (
            await _statement(db, "SELECT count(*) FROM product_questions")
        ).scalar_one()
        provider_calls = (
            await _statement(db, "SELECT count(*) FROM product_model_calls")
        ).scalar_one()
        focuses = (
            await _statement(
                db,
                """
            SELECT focus_id, first_seq, last_seq, status FROM conversation_focuses
            WHERE session_id=:session
            """,
                session=writes.session_id,
            )
        ).all()
        row = await db.get(ConversationSession, writes.session_id)
        assert row is not None and row.active_turn_id is None
        return row, turns[-1], focuses, question_count, provider_calls


async def test_history_request_replay_publishes_exactly_once(memory_flow):
    flow, writes, execute, first, _, _ = memory_flow
    executing, release = asyncio.Event(), asyncio.Event()
    executions = 0

    async def held(*args):
        nonlocal executions
        executions += 1
        result = await execute(*args)
        executing.set()
        await release.wait()
        return result

    body = SubmitTurn.model_validate(intent("第一家公司 2025年营收是多少", version=1))
    prepare = _prepare(flow, writes, _noop)
    pending = asyncio.create_task(
        flow.submit(
            writes.session_id,
            body,
            budget_seconds=15,
            execute=held,
            prepare=prepare,
        )
    )
    try:
        await asyncio.wait_for(executing.wait(), timeout=10)
        replay = await flow.submit(
            writes.session_id, body, budget_seconds=15, execute=held, prepare=prepare
        )
        assert replay.execution_status == "running"
        with pytest.raises(RunStateConflictError):
            await flow.submit(
                writes.session_id,
                body.model_copy(update={"question": "上一家"}),
                budget_seconds=15,
                execute=held,
                prepare=prepare,
            )
    finally:
        release.set()
        saved = await pending
    finished = await flow.submit(
        writes.session_id, body, budget_seconds=15, execute=held, prepare=prepare
    )
    assert saved == finished and replay.turn_id == saved.turn_id
    assert executions == 1
    assert saved.sufficiency == "sufficient" and saved.context_version == 2
    row, turn, focuses, questions, calls = await _stored(flow, writes)
    assert row.context_version == 2 and turn.turn_id == saved.turn_id and turn.memory_focus
    assert len(focuses) == 1 and tuple(focuses[0]) == (first.turn_id, 1, 2, "valid")
    assert questions == 2 and calls == 0


@pytest.mark.parametrize(
    "change",
    [
        "revoke_before_consume",
        "version_before_publish",
        "focus_before_publish",
        "abort_after_write",
    ],
)
async def test_history_publication_closes_without_partial_state(memory_flow, change):
    flow, writes, execute, first, doc_id, visible = memory_flow
    executions = 0

    async def after_recall():
        if change == "revoke_before_consume":
            visible["alice"].remove(doc_id)

    async def changed(*args):
        nonlocal executions
        executions += 1
        result = await execute(*args)
        async with flow.factory.begin() as db:
            if change == "version_before_publish":
                document = await db.get(Document, doc_id)
                document.version += 1
            elif change == "focus_before_publish":
                await _statement(
                    db,
                    "UPDATE conversation_focuses SET status='invalidated' WHERE focus_id=:id",
                    id=first.turn_id,
                )
        return result

    writes.fail_after_write = change == "abort_after_write"
    expected_error = RunStateConflictError if writes.fail_after_write else ForbiddenError
    body = SubmitTurn.model_validate(intent("第一家公司 2025年营收是多少", version=1))
    with pytest.raises(expected_error):
        await flow.submit(
            writes.session_id,
            body,
            budget_seconds=15,
            execute=changed,
            prepare=_prepare(flow, writes, after_recall),
        )
    replay = await flow.submit(
        writes.session_id,
        body,
        budget_seconds=15,
        execute=changed,
        prepare=_prepare(flow, writes, after_recall),
    )
    assert replay.execution_status == "failed" and replay.answer is None
    assert executions == (0 if change == "revoke_before_consume" else 1)
    row, turn, focuses, questions, calls = await _stored(flow, writes)
    assert row.context_version == 2 and row.last_turn_seq == 1
    assert (
        turn.execution_status == "failed"
        and turn.answer_snapshot is None
        and turn.memory_focus is None
    )
    assert turn.error_code == ("execution_failed" if writes.fail_after_write else "scope_revoked")
    assert len(focuses) == 1 and focuses[0].last_seq == 1
    assert focuses[0].status == ("invalidated" if change == "focus_before_publish" else "valid")
    assert questions == 2 and calls == 0


async def test_failed_epoch_admission_rolls_back_request_and_question_registration(
    memory_flow, monkeypatch
):
    flow, writes, _, first, _, _ = memory_flow
    provision = writes.admit

    async def abort(db, session, turn):
        await provision(db, session, turn)
        raise RunStateConflictError("注入受理失败")

    async def no_execution(*_args):
        pytest.fail("rolled back admission must not issue an execution")

    monkeypatch.setattr(writes, "admit", abort)
    body = SubmitTurn.model_validate(intent("第一家公司 2025年营收是多少", version=1))
    with pytest.raises(RunStateConflictError, match="注入受理失败"):
        await flow.submit(writes.session_id, body, budget_seconds=15, execute=no_execution)
    row, turn, focuses, questions, calls = await _stored(flow, writes, seq=1)
    assert row.last_admitted_turn_seq == row.last_turn_seq == row.context_version == 1
    assert turn.turn_id == first.turn_id and turn.execution_status == "completed"
    assert len(focuses) == 1 and focuses[0].last_seq == 1
    assert questions == 1 and calls == 0


async def _checkpoint(flow, writes):
    async with flow.factory.begin() as db:
        return await adr0079_storage.pause_checkpoint(
            db,
            session_id=writes.session_id,
            principal=flow.principal,
        )


async def _resume(flow, checkpoint):
    async with flow.factory.begin() as db:
        return await adr0079_storage.resume_writer(db, checkpoint)


async def test_v1_write_during_rollback_starts_new_epoch_on_resume(memory_flow, product):  # noqa: F811
    flow, writes, execute, first, _, _ = memory_flow
    client, _, path, _, _, _ = product
    paused = await _checkpoint(flow, writes)
    response = await client.post(f"{path}/turns", json=intent(_FIRST_QUESTION, version=1))
    assert response.status_code == 200
    v1_turn = response.json()["data"]
    assert v1_turn["seq"] == 2 and v1_turn["context_version"] == 2

    assert await _resume(flow, paused) == 2
    with pytest.raises(RunStateConflictError, match="代次已变化"):
        await _resume(flow, paused)
    async with flow.factory() as db:
        row = await db.get(ConversationSession, writes.session_id)
        assert row is not None and row.context_version == 3 and row.last_admitted_turn_seq == 2
        context = ConversationContext.from_storage(row.context, row.context_schema_version)
        assert context.focus.entity is not None
        assert str(context.focus.entity.source_turn_id) == v1_turn["turn_id"]
        docs = await load_selected(db, await flow._visible(db, set(row.selected_doc_ids)))
    assert (await writes.snapshot(docs, uuid4())).company_at(1) is None

    resumed = await flow.submit(
        writes.session_id,
        SubmitTurn.model_validate(intent(_FIRST_QUESTION, version=3)),
        execute=execute,
        budget_seconds=15,
    )
    assert resumed.seq == 3 and resumed.context_version == 4 and resumed.sufficiency == "sufficient"
    async with flow.factory() as db:
        timeline = (
            await _statement(
                db,
                """
            SELECT seq, memory_epoch, memory_focus IS NOT NULL FROM conversation_turns
            WHERE session_id=:session ORDER BY seq
            """,
                session=writes.session_id,
            )
        ).all()
    assert [tuple(row) for row in timeline] == [(1, 1, True), (2, None, False), (3, 2, True)]
    subject = (await writes.snapshot(docs, uuid4())).company_at(1)
    assert subject is not None and subject.focus.entity.source_turn_id == resumed.turn_id
    legacy = await client.get(f"{path}/turns/{first.turn_id}")
    assert legacy.status_code == 200 and legacy.json()["data"]["answer"]


async def test_title_only_change_retains_epoch_and_active_focus(memory_flow, product):  # noqa: F811
    flow, writes, _, first, _, _ = memory_flow
    client, _, path, _, _, _ = product
    paused = await _checkpoint(flow, writes)
    response = await client.patch(path, json={"title": "保留历史"})
    assert response.status_code == 200
    assert await _resume(flow, paused) == paused.epoch
    async with flow.factory() as db:
        retained = (
            await _statement(
                db,
                """
            SELECT memory_epoch, active_focus_id, context_version FROM conversation_sessions
            WHERE session_id=:session
            """,
                session=writes.session_id,
            )
        ).one()
    assert tuple(retained) == (1, first.turn_id, 1)


async def test_writer_resume_requires_a_drained_session(memory_flow):
    flow, writes, _, _, _, _ = memory_flow
    legacy = ConversationTurns(flow.factory, flow.principal, flow.config, flow.authorize)
    paused = await _checkpoint(flow, writes)
    body = SubmitTurn.model_validate(intent(_FIRST_QUESTION, version=1))
    pending = await legacy._admit(writes.session_id, body, budget_seconds=15)
    assert pending is not None and not isinstance(pending, UUID)
    try:
        with pytest.raises(RunStateConflictError, match="在途轮次"):
            await _resume(flow, paused)
    finally:
        await legacy._interrupt(writes.session_id, pending.turn_id, "interrupted")
    assert await _resume(flow, paused) == 2
    async with flow.factory() as db:
        row = await db.get(ConversationSession, writes.session_id)
        assert row is not None and row.context["blocked_reason"] == "failed"
        assert row.last_admitted_turn_seq == 2 and row.last_turn_seq == 1


@pytest.mark.skipif(
    getenv("FINTRACE_ADR0079_FAST_PATH_PROBE") != "1",
    reason="set FINTRACE_ADR0079_FAST_PATH_PROBE=1 for the isolated latency measurement",
)
async def test_report_paired_fast_path_latency(memory_flow, product):  # noqa: F811
    flow, writes, execute, _, doc_id, _ = memory_flow
    client, _, _, _, _, _ = product
    flow.config.ingest.product_max_questions = 100
    legacy = ConversationTurns(flow.factory, flow.principal, flow.config, flow.authorize)
    response = await client.post(COLLECTION, json={"selected_doc_ids": [str(doc_id)]})
    assert response.status_code == 201
    baseline_session = UUID(response.json()["data"]["session_id"])
    seeded = await legacy.submit(
        baseline_session,
        SubmitTurn.model_validate(intent(_FIRST_QUESTION)),
        execute=execute,
        budget_seconds=15,
    )
    assert seeded.sufficiency == "sufficient"

    async def no_history(*_args):
        pytest.fail("ordinary questions must stay on the fast path")

    async def measure(service, session, body, *, with_history):
        async def prepare(admission, _deadline, _guard):
            return await resolve_with_history(
                body.question,
                turn_id=admission.turn_id,
                context=admission.context,
                scope_revision=admission.scope_revision,
                documents=admission.documents,
                load_history=no_history,
                load_turn=no_history,
            )

        started = perf_counter_ns()
        result = await service.submit(
            session,
            body,
            execute=execute,
            budget_seconds=15,
            prepare=prepare if with_history else None,
        )
        elapsed_ms = (perf_counter_ns() - started) / 1_000_000
        assert result.sufficiency == "sufficient" and result.answer is not None
        (slot,) = result.answer["evidence"]["answer_slots"]
        return elapsed_ms, (slot["value"], slot["scale"], slot["currency"])

    samples = []
    for index in range(44):
        question = _FIRST_QUESTION if index % 2 == 0 else "2025年营业收入呢？"
        body = SubmitTurn.model_validate(intent(question, version=index + 1))
        arms = [(legacy, baseline_session, False), (flow, writes.session_id, True)]
        results = {}
        for service, session, enabled in arms if (index // 2) % 2 == 0 else reversed(arms):
            results[enabled] = await measure(service, session, body, with_history=enabled)
        assert results[True][1] == results[False][1]
        if index >= 4:
            samples.append((results[False][0], results[True][0]))

    def p95(values):
        return round(sorted(values)[(95 * len(values) + 99) // 100 - 1], 3)

    async with flow.factory() as db:
        calls = (await _statement(db, "SELECT count(*) FROM product_model_calls")).scalar_one()
        assert calls == 0
    print(  # noqa: T201
        json.dumps(
            {
                "pairs": len(samples),
                "v1_p95_ms": p95([old for old, _ in samples]),
                "m1_p95_ms": p95([new for _, new in samples]),
                "added_p95_ms": p95([new - old for old, new in samples]),
                "model_calls": calls,
            }
        )
    )

"""Exercise isolated L2 consumption via the existing fact executor and turn transaction."""

import asyncio
from dataclasses import replace
from uuid import UUID

import pytest
import pytest_asyncio
from fastapi import Request

from app.api.routers.conversations import _run_turn
from app.conversations.episode_store import EpisodeStore
from app.conversations.episodes import episode_from_publication, episode_query
from app.conversations.history import HistorySnapshot, TurnMemory
from app.conversations.resolver import ResolvedQuestion, UnsupportedQuestion, resolve_with_history
from app.conversations.schemas import Focus, SourceIdentity, SubmitTurn
from app.conversations.turns import ConversationTurns
from app.errors import ForbiddenError
from app.rag.models import Intent, ResolutionSource
from app.rag.query_analysis import ExplicitConstraints, analyze
from tests import adr0079_episode_schema, adr0079_storage
from tests.test_adr0079_episodes import _schema
from tests.test_adr0079_publication import _FIRST_QUESTION, CandidateWrites, _stored
from tests.test_adr0079_publication_authority import _wait_for_blocker
from tests.test_adr0079_storage import _set_epoch, _statement
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration
_FOLLOW = "上回聊过的2025年营收是多少"


class ConsumptionWrites(CandidateWrites):
    """Keep the selected event pinned until the caller-owned publish transaction."""

    def __init__(self, factory, session_id):
        super().__init__(factory, session_id)
        self.episode_reads = {}

    async def check_episode(self, db, turn_id, *, lock=False):
        read = self.episode_reads.get(turn_id)
        if read is None:
            return
        candidate, documents = read
        store = EpisodeStore(db, "alice", self.session_id)
        if await store.revalidate(candidate, documents, lock=lock) is None:
            raise ForbiddenError("历史情景已失效")

    async def publish(self, db, session, turn, context):
        await self.check_episode(db, turn.turn_id, lock=True)
        await super().publish(db, session, turn, context)
        draft = episode_from_publication(turn, context)
        if draft is not None:
            assert await EpisodeStore(db, "alice", self.session_id).publish(turn.turn_id, draft)


@pytest_asyncio.fixture
async def consumption(product):  # noqa: F811
    _, factory, path, doc_id, visible, app = product
    session_id = UUID(path.rsplit("/", 1)[1])
    await _schema(factory, adr0079_storage.upgrade)
    await _schema(factory, adr0079_episode_schema.upgrade)
    async with factory.begin() as db:
        await _set_epoch(db, session_id)
    writes = ConsumptionWrites(factory, session_id)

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

    try:
        initial = await flow.submit(
            session_id,
            SubmitTurn.model_validate(intent(_FIRST_QUESTION)),
            execute=execute,
            budget_seconds=15,
        )
        assert initial.sufficiency == "sufficient"
        yield flow, writes, execute, initial, doc_id, visible
    finally:
        await _schema(factory, adr0079_episode_schema.downgrade)
        await _schema(factory, adr0079_storage.downgrade)


def _prepare_fact_episode(flow, writes, question, after_lookup):
    """The probe consumes only a unique single-period fact, using M1 to resolve its exact turn."""

    async def prepare(admission, _deadline, guard):
        query = episode_query(question)
        assert query is not None
        async with flow.factory.begin() as db:
            await guard(db, "episode_search")
            store = EpisodeStore(db, "alice", writes.session_id)
            candidates = await store.search(query, admission.documents, limit=2)
        if len(candidates) != 1 or candidates[0].intent != Intent.FACT_QUERY:
            return UnsupportedQuestion("restate_complete_question")
        (candidate,) = candidates
        writes.episode_reads[admission.turn_id] = (candidate, admission.documents)
        await after_lookup(candidate)
        async with flow.factory.begin() as db:
            await guard(db, "episode_consume")
            await writes.check_episode(db, admission.turn_id)
            row = (
                await _statement(
                    db,
                    """
                    SELECT memory_epoch, memory_focus, source_dependencies
                    FROM conversation_turns
                    WHERE session_id=:session AND turn_id=:turn
                    """,
                    session=writes.session_id,
                    turn=candidate.source_turn_id,
                )
            ).one()
        focus = Focus.model_validate(row.memory_focus)
        sources = frozenset(SourceIdentity.model_validate(item) for item in row.source_dependencies)

        async def load_history():
            return HistorySnapshot(
                epoch=row.memory_epoch, order_known=True, focuses=(), documents=admission.documents
            )

        async def load_turn(seq):
            assert seq == candidate.source_seq
            return TurnMemory(seq, row.memory_epoch, focus, sources)

        resolution = await resolve_with_history(
            f"第{candidate.source_seq}个问题",
            turn_id=admission.turn_id,
            context=admission.context,
            documents=admission.documents,
            scope_revision=admission.scope_revision,
            load_history=load_history,
            load_turn=load_turn,
        )
        if not isinstance(resolution, ResolvedQuestion):
            return resolution
        parsed = resolution.parsed
        constraints = parsed.constraints
        requested = analyze(
            question,
            explicit=ExplicitConstraints(
                allowed_doc_ids=constraints.allowed_doc_ids, metric_code=candidate.metric_code
            ),
        )
        if (
            parsed.intent != Intent.FACT_QUERY
            or requested.intent != Intent.FACT_QUERY
            or requested.requested_output_unit is not None
            or requested.sources.get("period") == ResolutionSource.AMBIGUOUS
            or requested.constraints.scope not in (None, constraints.scope)
            or constraints.entity_id != candidate.entity_id
            or constraints.metric_code != candidate.metric_code
            or constraints.period != candidate.period
        ):
            return UnsupportedQuestion("restate_complete_question")
        return replace(resolution, parsed=replace(parsed, query=question))

    return prepare


async def _revise(factory, episode_id):
    async with factory.begin() as db:
        await _statement(
            db,
            """
            UPDATE memory_episodes SET revision=revision+1, pending_index_revision=revision+1
            WHERE episode_id=:episode
            """,
            episode=episode_id,
        )


@pytest.mark.parametrize(
    "scenario",
    [
        "fresh_fact",
        "no_match",
        "ambiguous",
        "explicit_comparison",
        "conflicting_scope",
        "revoke_before_consume",
        "revision_before_consume",
        "revision_before_publish",
    ],
)
async def test_episode_drives_new_fact_answer_or_fails_closed(consumption, scenario):
    flow, writes, execute, first, doc_id, visible = consumption
    second = None
    if scenario == "ambiguous":
        second = await flow.submit(
            writes.session_id,
            SubmitTurn.model_validate(intent(_FIRST_QUESTION, version=1)),
            execute=execute,
            budget_seconds=15,
        )
    version = 2 if second is not None else 1
    question = {
        "no_match": "上次分析过的2023年营业收入",
        "explicit_comparison": "上回聊过的2025年营收同比是多少",
        "conflicting_scope": "上回聊过的2025年母公司口径营收是多少",
    }.get(scenario, _FOLLOW)
    if scenario == "fresh_fact":
        # Deliberately poison the old payload in this disposable schema. Only the
        # new fact lookup may supply the answer value.
        async with flow.factory.begin() as db:
            await _statement(
                db,
                """
                UPDATE conversation_turns SET
                    answer_snapshot=jsonb_set(answer_snapshot, '{answer}', '"poisoned-999999"'),
                    evidence_snapshot=jsonb_set(
                        evidence_snapshot, '{answer_slots,0,value}', '"999999"'
                    )
                WHERE turn_id=:turn
                """,
                turn=first.turn_id,
            )

    async def after_lookup(candidate):
        if scenario == "revoke_before_consume":
            visible["alice"].remove(doc_id)
        if scenario == "revision_before_consume":
            await _revise(flow.factory, candidate.episode_id)

    executions = 0

    async def run(*args):
        nonlocal executions
        executions += 1
        result = await execute(*args)
        if scenario == "revision_before_publish":
            await _revise(flow.factory, first.turn_id)
        return result

    body = SubmitTurn.model_validate(intent(question, version=version))
    prepare = _prepare_fact_episode(flow, writes, question, after_lookup)

    async def submit():
        return await flow.submit(
            writes.session_id, body, execute=run, prepare=prepare, budget_seconds=15
        )

    if scenario in {"revoke_before_consume", "revision_before_consume", "revision_before_publish"}:
        with pytest.raises(ForbiddenError):
            await submit()
        failed = await submit()
        assert failed.execution_status == "failed" and failed.answer is None
        assert executions == int(scenario == "revision_before_publish")
    else:
        result = await submit()
        assert await submit() == result
        if scenario == "fresh_fact":
            assert executions == 1 and result.sufficiency == "sufficient"
            assert result.answer["evidence"]["answer_slots"][0]["value"] == "100"
            assert result.answer["evidence"]["bundle_id"] != first.answer["evidence"]["bundle_id"]
            assert result.answer["citations"]
        else:
            assert executions == 0 and result.resolution_status == "unsupported"
            assert result.answer is None

    owner, turn, _, questions, calls = await _stored(flow, writes, seq=version + 1)
    assert questions == version + 1 and calls == 0
    async with flow.factory() as db:
        episodes = (
            (await _statement(db, "SELECT source_seq FROM memory_episodes ORDER BY source_seq"))
            .scalars()
            .all()
        )
    assert episodes == ([1, 2] if scenario in {"fresh_fact", "ambiguous"} else [1])
    if scenario in {"revoke_before_consume", "revision_before_consume", "revision_before_publish"}:
        assert owner.context_version == version + 1 and owner.last_turn_seq == version
        assert owner.context["blocked_reason"] == "revoked"
        assert turn.execution_status == "failed" and turn.error_code == "scope_revoked"
        assert turn.answer_snapshot is None and turn.memory_focus is None


async def test_event_revision_write_waits_for_the_publication_lock(consumption, monkeypatch):
    flow, writes, execute, first, _, _ = consumption
    writer_pid = asyncio.get_running_loop().create_future()
    holder_pid = asyncio.get_running_loop().create_future()
    release = asyncio.Event()
    check_episode = writes.check_episode

    async def hold_after_recheck(db, turn_id, *, lock=False):
        await check_episode(db, turn_id, lock=lock)
        if lock:
            holder_pid.set_result((await _statement(db, "SELECT pg_backend_pid()")).scalar_one())
            await release.wait()

    monkeypatch.setattr(writes, "check_episode", hold_after_recheck)

    async def after_lookup(_candidate):
        pass

    async def revise():
        async with flow.factory.begin() as db:
            writer_pid.set_result((await _statement(db, "SELECT pg_backend_pid()")).scalar_one())
            await _statement(
                db,
                """
                UPDATE memory_episodes SET status='invalidated', revision=revision+1,
                    pending_index_revision=revision+1 WHERE episode_id=:episode
                """,
                episode=first.turn_id,
            )

    body = SubmitTurn.model_validate(intent(_FOLLOW, version=1))
    async with asyncio.timeout(12), asyncio.TaskGroup() as tasks:
        publication = tasks.create_task(
            flow.submit(
                writes.session_id,
                body,
                execute=execute,
                budget_seconds=15,
                prepare=_prepare_fact_episode(flow, writes, _FOLLOW, after_lookup),
            )
        )
        blocking = await holder_pid
        invalidation = tasks.create_task(revise())
        waiting = await writer_pid
        await _wait_for_blocker(flow.factory, waiting, blocking)
        assert not invalidation.done() and not publication.done()
        release.set()
    assert publication.result().sufficiency == "sufficient"
    assert writes.episode_reads
    async with flow.factory() as db:
        rows = (
            await _statement(
                db, "SELECT source_seq, status FROM memory_episodes ORDER BY source_seq"
            )
        ).all()
        assert [tuple(row) for row in rows] == [(1, "invalidated"), (2, "valid")]
        for turn_id in writes.episode_reads:
            with pytest.raises(ForbiddenError):
                await writes.check_episode(db, turn_id)

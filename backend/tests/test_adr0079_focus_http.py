"""Exact focus and timeline references through the opt-in product HTTP route."""

import asyncio
from contextlib import asynccontextmanager
from uuid import UUID

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import func, select, text

from app.api.routers import conversations
from app.conversations.episode_store import EpisodeStore
from app.conversations.focus_history import FocusHistoryTurn
from app.db.models.conversations import ConversationTurn
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.errors import RunStateConflictError
from app.ingest.models import SourceKind
from tests.test_adr0079_m3 import (
    _FIRST_QUESTION,
    _PREVIOUS,
    history_http_product,  # noqa: F401
    qualified_history_http,  # noqa: F401
)
from tests.test_adr0079_publication_authority import _install_authority
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_api_integration import BOB, COLLECTION
from tests.test_conversation_repository import conversation_factory  # noqa: F401
from tests.test_upload_facts_integration import annual, upload

pytestmark = [pytest.mark.integration, pytest.mark.parametrize("product", ["cny"], indirect=True)]


@pytest_asyncio.fixture
async def exact_http(qualified_history_http, monkeypatch):  # noqa: F811
    product_run, revoke_grant, profile, _ = qualified_history_http
    client, factory, _, doc_id, _, app = product_run
    app.state.conversation_history = conversations.ConversationHistoryRuntime(model_parsing=True)
    app.state.config.file.ingest.product_max_questions = 40
    original_post = httpx.AsyncClient.post

    async def post(sender, url, **kwargs):
        assert str(url).startswith(COLLECTION), "exact references cannot dispatch a model"
        return await original_post(sender, url, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return client, factory, doc_id, app, profile, revoke_grant


async def _new_session(client, *doc_ids):
    response = await client.post(
        COLLECTION, json={"selected_doc_ids": [str(doc) for doc in doc_ids]}
    )
    assert response.status_code == 201, response.text
    return f"{COLLECTION}/{response.json()['data']['session_id']}"


async def _body(client, path, question):
    session = await client.get(path)
    assert session.status_code == 200, session.text
    return intent(question, version=session.json()["data"]["context_version"])


async def _ask(client, path, question):
    response = await client.post(f"{path}/turns", json=await _body(client, path, question))
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _answer(turn, value, year):
    assert turn["sufficiency"] == "sufficient", turn
    evidence = turn["answer"]["evidence"]
    (slot,) = evidence["answer_slots"]
    item = next(item for item in evidence["items"] if item["evidence_id"] == slot["evidence_id"])
    assert (slot["value"], slot["currency"], item["period_end"]) == (value, "CNY", f"{year}-12-31")
    return evidence


async def _no_model_rows(factory):
    async with factory() as db:
        assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0


async def _change_context(client, path, **changes):
    state = (await client.get(path)).json()["data"]
    response = await client.patch(
        path, json={**changes, "expected_context_version": state["context_version"]}
    )
    assert response.status_code == 200, response.text


@asynccontextmanager
async def _second_document(factory, *, expose_revocation=False):
    raw = annual(cik="1234568").replace(b"Upload Test Inc.", b"Other Test Inc.")
    raw = raw.replace(b"USD in millions", b"CNY in millions").replace(b">100<", b">125<")
    worker, facts, job, result = await upload(factory, raw)
    try:
        assert result.status == "succeeded", result.reason
        _, revoke = await _install_authority(factory, job.doc_id, "upload", None)
        yield (job.doc_id, revoke) if expose_revocation else job.doc_id
    finally:
        await worker.close()
        await facts.close()


async def test_reviewed_conversation_scopes_each_turn_to_its_resolved_company(exact_http):
    client, factory, first_doc, app, profile, _ = exact_http
    async with _second_document(factory, expose_revocation=True) as (other, revoke):
        async with factory.begin() as db:
            doc = await db.get(Document, other)
            job = await db.scalar(
                select(FactProductionJob).where(FactProductionJob.doc_id == other)
            )
            doc.source_kind = SourceKind.NATIVE_PDF
            db.add(EntityIdentifier(namespace="cn-szse", value="000002", entity_id=job.entity_id))
            await db.flush()
            job.entity_namespace, job.entity_value = "cn-szse", "000002"
            (first,) = profile.reports
            second = first.model_copy(
                update={
                    "doc_id": other,
                    "sha256": doc.file_hash,
                    "entity_id": job.entity_id,
                    "ticker": "000002",
                    "source_version": doc.version,
                    "issuer_name": "Other Test Incorporated",
                }
            )
        app.state.config.file.answer_synthesis.a_share_profile = profile.model_copy(
            update={"reports": (first, second)}
        )
        path = await _new_session(client, first_doc, other)

        async def check_company(turn, value, doc_id):
            evidence = _answer(turn, value, 2025)
            assert {
                f["doc_id"] for item in evidence["items"] for f in item["source_fragments"]
            } == {str(doc_id)}
            async with factory() as db:
                saved = await db.get(ConversationTurn, UUID(turn["turn_id"]))
                assert saved.parsed_question["query"]["constraints"]["allowed_doc_ids"] == [
                    str(doc_id)
                ]

        choice = await _ask(client, path, "2025年合并营业收入是多少？")
        assert choice["answer"] is None
        assert set(choice["clarification"]["entity_options"]) == {
            str(first.entity_id),
            str(second.entity_id),
        }
        body = await _body(client, path, "Other Test Inc.")
        body["clarification"] = {
            "clarification_of_turn_id": choice["turn_id"],
            "answer": str(second.entity_id),
        }
        reply = await client.post(f"{path}/turns", json=body)
        assert reply.status_code == 200, reply.text
        await check_company(reply.json()["data"], "125", other)
        named = _FIRST_QUESTION.replace("Upload Test Inc.", "Other Test Incorporated")
        other_answer = await _ask(client, path, named)
        await check_company(other_answer, "125", other)
        await check_company(await _ask(client, path, _FIRST_QUESTION), "100", first_doc)
        await check_company(await _ask(client, path, "上一家公司"), "125", other)

        async with factory.begin() as db:
            await db.execute(revoke)
        blocked = await client.get(f"{path}/turns/{other_answer['turn_id']}")
        assert blocked.status_code == 200, blocked.text
        assert blocked.json()["data"]["content_hidden"]
        for issuer in ("Other Test Incorporated", "000002"):
            denied = await client.post(
                f"{path}/turns",
                json=await _body(client, path, f"前面提到的{issuer} 2025年合并营业收入"),
            )
            assert denied.status_code == 403, denied.text
        recalled = await _ask(client, path, "前面提到的2025年合并营业收入")
        await check_company(recalled, "100", first_doc)
        await _no_model_rows(factory)


async def test_exact_timeline_does_not_slide_over_failed_turn(exact_http, monkeypatch):
    client, factory, doc_id, _, _, _ = exact_http
    path = await _new_session(client, doc_id)
    original_execute = conversations._run_turn
    original_search = EpisodeStore.search
    original_read = FocusHistoryTurn._read
    executions = []
    history_reads = []
    searches = 0
    interrupt = False

    async def execute(*args, **kwargs):
        executions.append(kwargs.get("facts_only", False))
        if interrupt:
            raise TimeoutError
        return await original_execute(*args, **kwargs)

    async def search(*args, **kwargs):
        nonlocal searches
        searches += 1
        return await original_search(*args, **kwargs)

    async def read(turn, *args, **kwargs):
        history_reads.append(turn.reference.ordinal)
        return await original_read(turn, *args, **kwargs)

    monkeypatch.setattr(conversations, "_run_turn", execute)
    monkeypatch.setattr(EpisodeStore, "search", search)
    monkeypatch.setattr(FocusHistoryTurn, "_read", read)
    first = await _ask(client, path, _FIRST_QUESTION)
    first_evidence = _answer(first, "100", 2025)
    interrupt = True
    failed = await client.post(f"{path}/turns", json=await _body(client, path, _PREVIOUS))
    assert failed.status_code == 409, failed.text
    failure = await client.get(f"{path}/turns/{failed.json()['details']['turn_id']}")
    assert (failure.json()["data"]["seq"], failure.json()["data"]["execution_status"]) == (
        2,
        "failed",
    )
    interrupt = False
    third = await _ask(client, path, _PREVIOUS)
    assert third["seq"] == 3
    _answer(third, "90", 2024)
    assert history_reads == [] and searches == 0

    body = await _body(client, path, "请继续第一个问题")
    foreign = await client.post(f"{path}/turns", headers=BOB, json=body)
    assert foreign.status_code == 404
    result = await client.post(f"{path}/turns", json=body)
    assert result.status_code == 200
    answer = result.json()["data"]
    assert _answer(answer, "100", 2025)["bundle_id"] != first_evidence["bundle_id"]
    replay = await client.post(f"{path}/turns", json=body)
    assert replay.json()["data"] == answer
    assert set(history_reads) == {1} and searches == 0
    topic = await _ask(client, path, "前面讨论过的2024年合并营业收入")
    _answer(topic, "90", 2024)
    assert searches == 1
    unavailable = await _ask(client, path, "继续第二个问题")
    assert unavailable["clarification"]["reason"] == "history_reference_unavailable"
    assert unavailable["answer"] is None
    assert set(history_reads) == {1, 2} and searches == 1
    assert executions == [False, False, False, True, False]
    await _no_model_rows(factory)


async def test_company_reference_keeps_all_topics_and_profile_gates(exact_http):
    client, factory, doc_id, app, profile, _ = exact_http
    path = await _new_session(client, doc_id)
    _answer(await _ask(client, path, _FIRST_QUESTION), "100", 2025)
    _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
    no_topic = await _ask(client, path, "回到第一家公司")
    assert (
        no_topic["answer"] is None and no_topic["clarification"]["reason"] == "choose_history_topic"
    )

    other = await _new_session(client, doc_id)
    await _ask(client, other, _FIRST_QUESTION)
    qualified = await _ask(client, other, "请回到第一家公司2024年合并营业收入是多少")
    _answer(qualified, "90", 2024)
    (report,) = profile.reports
    app.state.config.file.answer_synthesis.a_share_profile = profile.model_copy(
        update={"reports": (report.model_copy(update={"ticker": "000002"}),)}
    )
    rejected = await _ask(client, other, "继续第一个问题")
    assert rejected["answer"] is None and rejected["reason"] == "profile_source_unverified"
    await _no_model_rows(factory)


@pytest.mark.parametrize("mode", ["live", "invalidated", "not_offered"])
async def test_company_topic_choice_checks_its_original_focus(exact_http, mode):
    client, factory, doc_id, _, _, _ = exact_http
    path = await _new_session(client, doc_id)
    first = await _ask(client, path, _FIRST_QUESTION)
    _answer(first, "100", 2025)
    _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
    clarification = await _ask(client, path, "回到第一家公司")
    assert clarification["answer"] is None
    options = clarification["clarification"]["answer_options"]
    assert len(options) == 2
    (topic,) = [option for option in options if "2025" in option]
    if mode == "not_offered":
        topic = topic.replace("第1轮", "第2轮")
    body = await _body(client, path, topic)
    body["clarification"] = {"clarification_of_turn_id": clarification["turn_id"], "answer": topic}
    if mode == "invalidated":
        async with factory.begin() as db:
            await db.execute(
                text("UPDATE conversation_focuses SET status='invalidated' WHERE focus_id=:id"),
                {"id": UUID(first["turn_id"])},
            )
    response = await client.post(f"{path}/turns", json=body)
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    if mode == "invalidated":
        assert result["answer"] is None
        assert result["clarification"]["reason"] == "history_reference_unavailable"
    elif mode == "not_offered":
        assert result["answer"] is None and result["reason"] == "invalid_history_topic_choice"
    else:
        _answer(result, "100", 2025)
    await _no_model_rows(factory)


async def test_opt_in_does_not_import_existing_v1_history(exact_http):
    client, factory, doc_id, app, _, _ = exact_http
    runtime = app.state.conversation_history
    app.state.conversation_history = None
    path = await _new_session(client, doc_id)
    first = await _ask(client, path, _FIRST_QUESTION)
    _answer(first, "100", 2025)

    app.state.conversation_history = runtime
    unavailable = await _ask(client, path, "继续第一个问题")
    assert unavailable["answer"] is None
    assert unavailable["clarification"]["reason"] == "history_reference_unavailable"
    third = await _ask(client, path, _PREVIOUS)
    assert third["seq"] == 3
    _answer(await _ask(client, path, "继续第三个问题"), "90", 2024)
    await _no_model_rows(factory)


@pytest.mark.parametrize("reset", ["explicit", "scope_round_trip"])
async def test_reset_starts_new_epoch_for_both_history_paths(exact_http, reset):
    client, factory, doc_id, _, _, _ = exact_http
    path = await _new_session(client, doc_id)
    first = await _ask(client, path, _FIRST_QUESTION)
    renamed = await client.patch(path, json={"title": "name only"})
    assert renamed.status_code == 200
    _answer(await _ask(client, path, "继续第一个问题"), "100", 2025)

    if reset == "explicit":
        await _change_context(client, path, reset_context=True)
    else:
        async with _second_document(factory) as other:
            await _change_context(client, path, selected_doc_ids=[str(other)])
            await _change_context(client, path, selected_doc_ids=[str(doc_id)])
    old = await client.get(f"{path}/turns/{first['turn_id']}")
    assert old.status_code == 200
    _answer(old.json()["data"], "100", 2025)

    unavailable = await _ask(client, path, "继续第一个问题")
    assert unavailable["clarification"]["reason"] == "history_reference_unavailable"
    new = await _ask(client, path, _PREVIOUS)
    _answer(new, "90", 2024)
    l2 = await _ask(client, path, "之前聊过的2025年合并营业收入")
    assert l2["answer"] is None and l2["clarification"]["reason"] == "history_reference_unavailable"
    await _no_model_rows(factory)


@pytest.mark.parametrize("changed", ["grant", "report_version", "focus", "turn"])
async def test_exact_publication_is_blocked_after_change(exact_http, changed, monkeypatch):
    client, factory, doc_id, _, _, revoke_grant = exact_http
    path = await _new_session(client, doc_id)
    first = await _ask(client, path, _FIRST_QUESTION)
    source_turn = UUID(first["turn_id"])
    original_execute = conversations._run_turn
    executions = 0

    async def execute(*args, **kwargs):
        nonlocal executions
        executions += 1
        assert kwargs["facts_only"]
        answer = await original_execute(*args, **kwargs)
        assert answer["sufficiency"] == "sufficient"
        async with factory.begin() as db:
            if changed == "grant":
                await db.execute(revoke_grant)
            elif changed == "report_version":
                document = await db.get(Document, doc_id)
                document.version += 1
            elif changed == "focus":
                await db.execute(
                    text("UPDATE conversation_focuses SET status='invalidated' WHERE focus_id=:id"),
                    {"id": source_turn},
                )
            else:
                await db.execute(
                    text("UPDATE conversation_turns SET memory_focus=NULL WHERE turn_id=:id"),
                    {"id": source_turn},
                )
        return answer

    monkeypatch.setattr(conversations, "_run_turn", execute)
    question = "回到第一家公司" if changed == "focus" else "继续第一个问题"
    body = await _body(client, path, question)
    rejected = await client.post(f"{path}/turns", json=body)
    assert rejected.status_code == 403, rejected.text
    details = rejected.json()["details"]
    retired = await client.post(f"{path}/turns", json=body)
    assert retired.status_code == 409 and retired.json()["details"]["turn_id"] == details["turn_id"]
    assert executions == 1 and details["reason"] == "scope_revoked"
    async with factory() as db:
        target = await db.get(ConversationTurn, UUID(details["turn_id"]))
        assert (
            target is not None
            and target.answer_snapshot is None
            and target.evidence_snapshot is None
        )
        records = await db.execute(
            text(
                "SELECT source_seq FROM memory_episodes "
                "WHERE session_id=:session ORDER BY source_seq"
            ),
            {"session": target.session_id},
        )
        assert list(records.scalars()) == [1]
    await _no_model_rows(factory)


async def test_first_company_keeps_its_position_after_focus_invalidates(exact_http):
    client, factory, first_doc, app, _, _ = exact_http
    # A-share admission is single-issuer; exercise multi-issuer ordering without that profile.
    app.state.config.file.answer_synthesis.a_share_profile = None
    async with _second_document(factory) as other:
        path = await _new_session(client, first_doc, other)
        first = await _ask(client, path, _FIRST_QUESTION)
        _answer(first, "100", 2025)
        _answer(await _ask(client, path, _FIRST_QUESTION.replace("Upload", "Other")), "125", 2025)
        _answer(await _ask(client, path, "上一家公司"), "100", 2025)
        async with factory.begin() as db:
            await db.execute(
                text("UPDATE conversation_focuses SET status='invalidated' WHERE focus_id=:id"),
                {"id": UUID(first["turn_id"])},
            )
        unavailable = await _ask(client, path, "回到第一家公司")
        assert unavailable["answer"] is None
        assert unavailable["clarification"]["reason"] == "history_reference_unavailable"
        # Clear the unresolved turn with a complete new query; B must still be the second company.
        _answer(await _ask(client, path, _FIRST_QUESTION.replace("Upload", "Other")), "125", 2025)
        _answer(await _ask(client, path, "回到第二家公司"), "125", 2025)
        await _no_model_rows(factory)


@pytest.mark.parametrize("invalidate", [False, True])
async def test_history_company_choice_keeps_its_exact_episode(exact_http, invalidate):
    client, factory, first_doc, app, _, _ = exact_http
    app.state.config.file.answer_synthesis.a_share_profile = None
    async with _second_document(factory) as other:
        path = await _new_session(client, first_doc, other)
        _answer(await _ask(client, path, _FIRST_QUESTION), "100", 2025)
        _answer(await _ask(client, path, _FIRST_QUESTION.replace("Upload", "Other")), "125", 2025)
        latest = await _ask(client, path, _FIRST_QUESTION)
        _answer(latest, "100", 2025)

        ask = await _ask(client, path, "前面讨论过的2025年合并营业收入")
        assert ask["answer"] is None
        gap = ask["clarification"]
        assert gap["reason"] == "choose_history_entity"
        assert {choice["name"] for choice in gap["entity_choices"]} == {
            "Upload Test Inc.",
            "Other Test Inc.",
        }
        choice = next(
            option for option in gap["entity_choices"] if option["name"] == "Upload Test Inc."
        )
        body = await _body(client, path, choice["name"])
        body["clarification"] = {
            "clarification_of_turn_id": ask["turn_id"],
            "answer": choice["entity_id"],
        }
        if invalidate:
            async with factory.begin() as db:
                await db.execute(
                    text("UPDATE memory_episodes SET status='invalidated' WHERE episode_id=:id"),
                    {"id": UUID(latest["turn_id"])},
                )

        reply = await client.post(f"{path}/turns", json=body)
        assert reply.status_code == 200, reply.text
        resolved = reply.json()["data"]
        if invalidate:
            assert resolved["answer"] is None
            assert resolved["clarification"]["reason"] == "history_reference_unavailable"
        else:
            _answer(resolved, "100", 2025)
            assert {item["doc_id"] for item in resolved["answer"]["citations"]} == {str(first_doc)}
        await _no_model_rows(factory)


async def _memory_state(factory, path):
    session = UUID(path.rsplit("/", 1)[1])
    async with factory() as db:
        return (
            await db.execute(
                text("""
                    SELECT s.memory_epoch, s.active_focus_id,
                           (SELECT count(*) FROM conversation_focuses f
                             WHERE f.session_id=s.session_id) AS focuses,
                           (SELECT count(*) FROM memory_episodes e
                             WHERE e.session_id=s.session_id) AS episodes
                    FROM conversation_sessions s WHERE s.session_id=:session
                """),
                {"session": session},
            )
        ).one()


@pytest.mark.parametrize("legacy", ["none", "turn", "failed_turn", "reset", "scope_round_trip"])
async def test_writer_cutover_never_reuses_history_after_legacy_mutation(
    exact_http, legacy, monkeypatch
):
    client, factory, doc_id, app, _, _ = exact_http
    runtime = app.state.conversation_history
    path = await _new_session(client, doc_id)
    body = intent(_FIRST_QUESTION)
    first = await client.post(f"{path}/turns", json=body)
    assert first.status_code == 200, first.text
    published = first.json()["data"]
    _answer(published, "100", 2025)
    before = await _memory_state(factory, path)
    assert before.memory_epoch == before.focuses == before.episodes == 1
    assert str(before.active_focus_id) == published["turn_id"]

    app.state.conversation_history = None
    if legacy == "none":
        assert (await client.patch(path, json={"title": "V1 title only"})).status_code == 200
        replay = await client.post(f"{path}/turns", json=body)
        assert replay.json()["data"] == published
    elif legacy == "turn":
        _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
    elif legacy == "failed_turn":

        async def timeout(*_args, **_kwargs):
            raise TimeoutError

        with monkeypatch.context() as patch:
            patch.setattr(conversations, "_run_turn", timeout)
            failed = await client.post(f"{path}/turns", json=await _body(client, path, _PREVIOUS))
        assert failed.status_code == 409
    elif legacy == "reset":
        await _change_context(client, path, reset_context=True)
    else:
        async with _second_document(factory) as other:
            await _change_context(client, path, selected_doc_ids=[str(other)])
            await _change_context(client, path, selected_doc_ids=[str(doc_id)])
    assert await _memory_state(factory, path) == before

    app.state.conversation_history = runtime
    if legacy == "none":
        _answer(await _ask(client, path, "继续第一个问题"), "100", 2025)
        kept = await _memory_state(factory, path)
        assert kept.memory_epoch == 1 and kept.active_focus_id == before.active_focus_id
        assert kept.focuses == 1 and kept.episodes == 2
    else:
        _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
        renewed = await _memory_state(factory, path)
        assert renewed.memory_epoch == 2 and renewed.active_focus_id != before.active_focus_id
        assert renewed.focuses == renewed.episodes == 2
        stale_episode = await _ask(client, path, "前面讨论过的2025年合并营业收入")
        assert stale_episode["clarification"]["reason"] == "history_reference_unavailable"
        _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
        stale_focus = await _ask(client, path, "继续第一个问题")
        assert stale_focus["clarification"]["reason"] == "history_reference_unavailable"
        assert stale_episode["answer"] is stale_focus["answer"] is None
        assert (await _memory_state(factory, path)).memory_epoch == 2
    old = await client.get(f"{path}/turns/{published['turn_id']}")
    assert old.status_code == 200
    readback = old.json()["data"]
    assert (readback["turn_id"], readback["seq"], readback["answer"]) == (
        published["turn_id"],
        published["seq"],
        published["answer"],
    )
    assert readback["context_version"] > published["context_version"]
    await _no_model_rows(factory)


async def test_writer_cutover_does_not_admit_over_an_active_turn(exact_http, monkeypatch):
    client, factory, doc_id, app, _, _ = exact_http
    runtime = app.state.conversation_history
    path = await _new_session(client, doc_id)
    reached, finish = asyncio.Event(), asyncio.Event()
    original_execute = conversations._run_turn

    async def execute(*args, **kwargs):
        reached.set()
        await finish.wait()
        return await original_execute(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(conversations, "_run_turn", execute)
        async with asyncio.TaskGroup() as group:
            running = group.create_task(client.post(f"{path}/turns", json=intent(_FIRST_QUESTION)))
            try:
                await asyncio.wait_for(reached.wait(), timeout=5)
                app.state.conversation_history = None
                rejected = await client.post(f"{path}/turns", json=intent(_PREVIOUS))
                assert rejected.status_code == 409
                assert (await _memory_state(factory, path)).episodes == 0
            finally:
                finish.set()
    assert running.result().status_code == 200
    assert (await _memory_state(factory, path)).episodes == 1
    _answer(await _ask(client, path, _PREVIOUS), "90", 2024)
    app.state.conversation_history = runtime
    stale = await _ask(client, path, "继续第一个问题")
    assert stale["clarification"]["reason"] == "history_reference_unavailable"
    assert (await _memory_state(factory, path)).active_focus_id is None
    await _no_model_rows(factory)


async def test_builtin_writer_rolls_back_answer_focus_and_episode_together(exact_http, monkeypatch):
    client, factory, doc_id, _, _, _ = exact_http
    path = await _new_session(client, doc_id)
    original_publish = EpisodeStore.publish

    async def fail_after_write(store, turn_id, draft):
        assert await original_publish(store, turn_id, draft) == turn_id
        raise RunStateConflictError("fixture: crash after staging the episode")

    body = intent(_FIRST_QUESTION)
    with monkeypatch.context() as patch:
        patch.setattr(EpisodeStore, "publish", fail_after_write)
        failure = await client.post(f"{path}/turns", json=body)
    assert failure.status_code == 409, failure.text
    retired = await client.post(f"{path}/turns", json=body)
    assert retired.status_code == 409
    assert retired.json()["details"]["turn_id"] == failure.json()["details"]["turn_id"]
    state = await _memory_state(factory, path)
    assert state.memory_epoch == 1 and state.active_focus_id is None
    assert state.focuses == state.episodes == 0
    async with factory() as db:
        turn = await db.get(ConversationTurn, UUID(failure.json()["details"]["turn_id"]))
        assert turn.answer_snapshot is None and turn.evidence_snapshot is None
    new = await _ask(client, path, _FIRST_QUESTION)
    _answer(new, "100", 2025)
    memory = await _memory_state(factory, path)
    assert memory.memory_epoch == memory.focuses == memory.episodes == 1
    assert str(memory.active_focus_id) == new["turn_id"]
    await _no_model_rows(factory)

"""Run isolated M2 publication and recall on the registered 600582 FY2025 PDF."""

import asyncio
import hashlib
import json
from decimal import Decimal
from os import getenv
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from sqlalchemy import func, select

from app.api.routers.conversations import _run_turn
from app.config.models import IngestSection
from app.conversations.episode_intent import EpisodeIntentTurn
from app.conversations.episode_store import EpisodeStore
from app.conversations.episodes import episode_from_publication, episode_query
from app.conversations.materials import load_selected
from app.conversations.schemas import SubmitTurn
from app.conversations.turns import ConversationTurns
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.index_jobs import ProductModelCall, ProductQuestion
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.embed.client import EmbeddingClient
from app.errors import ForbiddenError
from app.facts.issuer import IssuerIdentity
from app.facts.production import FactProductionRuntime, get_job
from app.ingest.jobs import IngestRuntime, submit_job
from tests.test_adr0079_episodes import episode_schema  # noqa: F401
from tests.test_adr0079_m2_lexical_probe import _write
from tests.test_adr0079_publication import CandidateWrites
from tests.test_adr0079_storage import _set_epoch, _statement, memory_schema  # noqa: F401
from tests.test_conversation_answer_integration import install_numeric_schema, intent
from tests.test_conversation_api_integration import build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401

_ORIGINAL_SHA256 = "29f721abe4e55614a4c2bfae97ca67b4a4620e7a9ae814c1dc8acfbf49a7cedc"
# Reference cells were verified in the earlier exposed 600582 development run.
_PUBLISH = (
    ("资产总计", "total_assets", "59856856441.56", 73),
    ("营业收入", "total_revenue", "29242405598.11", 76),
    ("经营活动现金流量净额", "cfo_operating", "-490179159.42", 80),
)
_RECALL = (
    ("之前讨论过的2025年总资产", (1,)),
    ("上回聊过的公司全部家当", (1,)),
    ("刚才分析过的营业收入", (2,)),
    ("之前提过的做生意的进账", (2,)),
    ("回顾上次说过的2025年经营现金流", (3,)),
    ("先前聊过的日常运转带回的现钱", (3,)),
    ("先前说的2025年经营现金流，不必再看", ()),
    ("上次分析过的2024年营业收入", ()),
    ("之前讨论的2025年归母净利润", ()),
    ("刚才聊过的是哪种审计意见", ()),
)
_BALANCE_LIABILITIES = ("负债合计", "total_liabilities", "27626490192.44", 74)
_M3_MODES = ("disabled", "earlier", "invalid")
_M3_ASSETS = {2024: "57262202744.92", 2025: _PUBLISH[0][2]}
_M3_QUESTION = "回看前面聊到过的合并资产总计，讲讲报告期更早的那次"
_PROBE_QUESTIONS = len(_PUBLISH) + 6 + 3 * len(_M3_MODES)


class ReportWrites(CandidateWrites):
    async def publish(self, db, session, turn, context):
        await super().publish(db, session, turn, context)
        episode = episode_from_publication(turn, context)
        if episode is not None:
            result = await EpisodeStore(db, "alice", session.session_id).publish(
                turn.turn_id, episode
            )
            assert result == turn.turn_id


async def _ingest_report(factory, raw):
    facts = FactProductionRuntime(factory)
    embed = EmbeddingClient(base_url="", api_key="", model="disabled")
    ingest = IngestRuntime(factory, IngestSection(ocr_enabled=False), embed, facts=facts)
    try:
        job = await submit_job(
            factory, data=raw, filename="600582-2025.pdf", embed=False, trace_id="adr0079-report"
        )
        await ingest.run(job.job_id)
        async with factory() as db:
            stored = await db.get(IngestJob, job.job_id)
            assert stored.status.value == "succeeded" and stored.doc_id, stored.progress
        async with asyncio.timeout(90):
            fact_job = await get_job(factory, UUID(stored.progress["facts"]["job_id"]))
            if fact_job.status == "awaiting_entity":
                await facts.confirm(
                    fact_job.job_id,
                    IssuerIdentity("cn-sse", "600582", "天地科技股份有限公司"),
                    actor="adr0079-report",
                    reason="Use issuer identity from the prior exposed 600582 admission receipt",
                )
            while fact_job.status in {"awaiting_entity", "pending", "running"}:
                await asyncio.sleep(0.1)
                fact_job = await get_job(factory, fact_job.job_id)
            assert fact_job.status == "succeeded", fact_job.reason
        return stored.doc_id, fact_job.result["commit"]["written"]
    finally:
        await ingest.close()
        await facts.close()


def _check_fact(answer, value, page):
    assert answer is not None and answer["evidence"]["route"] == "facts"
    (slot,) = answer["evidence"]["answer_slots"]
    assert Decimal(slot["value"]) == Decimal(value)
    pages = {
        loc["page_no"]
        for citation in answer["citations"]
        for loc in citation["locators"]
        if loc.get("page_no") is not None
    }
    assert page in pages
    return sorted(pages)


async def _exercise_report_consumption(flow, session_id, execute, allowed, doc_id):
    async with flow.factory() as db:
        version, epoch = (
            await _statement(
                db,
                "SELECT context_version, memory_epoch FROM conversation_sessions "
                "WHERE session_id=:id",
                id=session_id,
            )
        ).one()
    answers = {}
    values = {}
    for label, metric, value, page in (_PUBLISH[0], _BALANCE_LIABILITIES, _PUBLISH[2]):
        period = "2025年末" if metric.startswith("total_") else "2025年"
        body = SubmitTurn.model_validate(intent(f"{period}合并{label}是多少", version=version))
        answer = await flow.submit(session_id, body, execute=execute, budget_seconds=20)
        _check_fact(answer.answer, value, page)
        answers[metric] = answer
        values[metric] = (value, page)
        version = answer.context_version

    followups = (
        ("2025年末合并资产总计，能不能回看上次谈到的那段吗", "total_assets"),
        ("请把此前聊到的2025年末合并负债合计翻出来吗", "total_liabilities"),
    )
    receipts = []
    for question, metric in followups:
        body = SubmitTurn.model_validate(intent(question, version=version))
        turn = EpisodeIntentTurn(flow, session_id, body)
        result = await turn.submit(execute=execute, budget_seconds=20)
        assert result.sufficiency == "sufficient", result
        assert turn._selected is not None and turn._selected.source_seq == answers[metric].seq
        value, page = values[metric]
        pages = _check_fact(result.answer, value, page)
        assert (
            result.answer["evidence"]["bundle_id"]
            != answers[metric].answer["evidence"]["bundle_id"]
        )
        replay = EpisodeIntentTurn(flow, session_id, body)
        assert await replay.submit(execute=execute, budget_seconds=20) == result
        receipts.append(
            {
                "question": question,
                "selected_seq": turn._selected.source_seq,
                "metric": metric,
                "value": value,
                "pages": pages,
                "fresh_evidence_bundle": True,
            }
        )
        version = result.context_version

    async def revoke_before_publish(*args):
        answer = await execute(*args)
        _check_fact(answer, *values["cfo_operating"])
        allowed.remove(doc_id)
        return answer

    body = SubmitTurn.model_validate(
        intent("能否回顾一下以前聊到的2025年合并经营现金流", version=version)
    )
    interrupted = EpisodeIntentTurn(flow, session_id, body)
    try:
        with pytest.raises(ForbiddenError) as revoked:
            await interrupted.submit(execute=revoke_before_publish, budget_seconds=20)
        assert interrupted._selected is not None
        assert interrupted._selected.source_seq == answers["cfo_operating"].seq
        turn_id = UUID(revoked.value.details["turn_id"])
    finally:
        allowed.add(doc_id)
    async with flow.factory() as db:
        failed = await db.get(ConversationTurn, turn_id)
        assert failed.execution_status == "failed" and failed.error_code == "scope_revoked"
        assert failed.answer_snapshot is None and failed.evidence_snapshot is None
        episodes = (
            (
                await _statement(
                    db,
                    "SELECT source_seq FROM memory_episodes "
                    "WHERE session_id=:id AND memory_epoch=:epoch",
                    id=session_id,
                    epoch=epoch,
                )
            )
            .scalars()
            .all()
        )
        assert len(episodes) == len(answers) + len(receipts) and failed.seq not in episodes
    assert await EpisodeIntentTurn(flow, session_id, body).submit(
        execute=execute, budget_seconds=20
    ) == await flow.get(session_id, turn_id)
    return receipts


async def _report_session(factory, doc_id):
    session_id = uuid4()
    async with factory.begin() as db:
        db.add(
            ConversationSession(
                session_id=session_id, principal_id="alice", selected_doc_ids=[doc_id]
            )
        )
        await db.flush()
        await _set_epoch(db, session_id)
    return session_id


async def _exercise_report_disambiguation(flow, execute, doc_id):
    async def run(mode):
        session_id = await _report_session(flow.factory, doc_id)
        scenario = ConversationTurns(
            flow.factory,
            flow.principal,
            flow.config,
            flow.authorize,
            memory_writes=ReportWrites(flow.factory, session_id),
        )
        published = {}
        for version, (year, value) in enumerate(_M3_ASSETS.items()):
            body = SubmitTurn.model_validate(
                intent(f"{year}年末合并资产总计是多少", version=version)
            )
            result = await scenario.submit(session_id, body, execute=execute, budget_seconds=20)
            assert result.sufficiency == "sufficient", result
            _check_fact(result.answer, value, 73)
            published[year] = result

        parser_calls = executor_calls = 0
        offered_periods = []

        async def parse(payload, _question_id, _deadline):
            nonlocal parser_calls
            parser_calls += 1
            packet = json.loads(payload)
            assert packet["question"] == _M3_QUESTION
            options = packet["candidates"]
            assert len(options) == 2
            offered_periods.extend(sorted(option["end"] for option in options))
            assert offered_periods == ["2024-12-31", "2025-12-31"]
            assert all(option["metric"] == "total_assets" for option in options)
            for identifier in (doc_id, session_id, *(row.turn_id for row in published.values())):
                assert str(identifier) not in payload
            assert not any(value in payload for value in _M3_ASSETS.values())
            earlier = min(options, key=lambda option: option["end"])
            candidate_id = earlier["id"] if mode == "earlier" else "unoffered-candidate"
            return json.dumps(
                {
                    "selection": {
                        "candidate_id": candidate_id,
                        "intent": earlier["intent"],
                        "slots": dict.fromkeys(("entity", "metric", "period"), candidate_id),
                    }
                }
            )

        async def counted(*args):
            nonlocal executor_calls
            executor_calls += 1
            return await execute(*args)

        body = SubmitTurn.model_validate(intent(_M3_QUESTION, version=len(_M3_ASSETS)))
        kwargs = (
            {"parser": parse, "count_tokens": lambda payload: len(payload.encode())}
            if mode != "disabled"
            else {}
        )
        turn = EpisodeIntentTurn(scenario, session_id, body, **kwargs)
        result = await turn.submit(execute=counted, budget_seconds=20)
        assert await turn.submit(execute=counted, budget_seconds=20) == result
        assert parser_calls == int(mode != "disabled") and executor_calls == int(mode == "earlier")
        recorded = {
            "mode": mode,
            "parser_calls": parser_calls,
            "followup_executions": executor_calls,
            "offered_periods": offered_periods,
        }
        if mode == "earlier":
            earlier = published[2024]
            assert result.sufficiency == "sufficient", result
            assert turn._selected is not None and turn._selected.source_seq == earlier.seq
            pages = _check_fact(result.answer, _M3_ASSETS[2024], 73)
            assert result.answer["evidence"]["bundle_id"] != earlier.answer["evidence"]["bundle_id"]
            recorded.update(year=2024, value=_M3_ASSETS[2024], pages=pages)
        else:
            expected = "choose_history_topic" if mode == "disabled" else "invalid_history_selection"
            assert result.clarification is not None and result.clarification.reason == expected
            assert result.answer is None
            recorded["reason"] = expected
        async with flow.factory() as db:
            stored = (
                (
                    await _statement(
                        db,
                        "SELECT source_seq FROM memory_episodes "
                        "WHERE session_id=:id ORDER BY source_seq",
                        id=session_id,
                    )
                )
                .scalars()
                .all()
            )
            assert list(stored) == ([1, 2, 3] if mode == "earlier" else [1, 2])
        return recorded

    return [await run(mode) for mode in _M3_MODES]


@pytest.mark.integration
@pytest.mark.skipif(not getenv("FINTRACE_ADR0079_M2_REPORT_PDF"), reason="opt-in public PDF probe")
async def test_m2_real_report_publication_and_recall(episode_schema, monkeypatch):  # noqa: F811
    pdf = Path(getenv("FINTRACE_ADR0079_M2_REPORT_PDF", ""))
    raw = await asyncio.to_thread(pdf.read_bytes)
    assert hashlib.sha256(raw).hexdigest() == _ORIGINAL_SHA256
    factory, _ = episode_schema
    await install_numeric_schema(factory)
    doc_id, fact_count = await _ingest_report(factory, raw)
    app, visible = build_app(monkeypatch, factory=factory)
    app.state.resources = SimpleNamespace(engine=factory.kw["bind"], embedding=None, rerank=None)
    visible["alice"].add(doc_id)
    session_id = await _report_session(factory, doc_id)
    async with factory.begin() as db:
        initial_questions = (
            await db.scalar(select(func.count()).select_from(ProductQuestion))
        ) or 0

    async def authorize(_db):
        return set(visible["alice"])

    config = app.state.config.file
    config = config.model_copy(
        update={
            "ingest": config.ingest.model_copy(
                update={"product_max_questions": initial_questions + _PROBE_QUESTIONS}
            )
        }
    )
    flow = ConversationTurns(
        factory,
        "alice",
        config,
        authorize,
        memory_writes=ReportWrites(factory, session_id),
    )
    request = Request(
        {
            "type": "http",
            "app": app,
            "headers": [],
            "state": {"product_principal": "alice", "allowed_doc_ids": {doc_id}},
        }
    )
    executions = 0

    async def execute(resolution, question_id, deadline, guard):
        nonlocal executions
        executions += 1
        return await _run_turn(request, resolution, question_id, deadline, guard)

    publications = []
    for version, (label, metric, value, page) in enumerate(_PUBLISH):
        period = "2025年末" if metric == "total_assets" else "2025年"
        body = SubmitTurn.model_validate(intent(f"{period}合并{label}是多少", version=version))
        submitted = await flow.submit(session_id, body, execute=execute, budget_seconds=20)
        assert submitted.sufficiency == "sufficient", submitted
        assert await flow.submit(session_id, body, execute=execute, budget_seconds=20) == submitted
        pages = _check_fact(submitted.answer, value, page)
        publications.append({"seq": submitted.seq, "metric": metric, "pages": pages})

    receipts = []
    async with factory.begin() as db:
        store = EpisodeStore(db, "alice", session_id)
        documents = await load_selected(db, await flow._visible(db, {doc_id}))
        for question, gold in _RECALL:
            query = episode_query(question)
            assert query is not None
            ranked = await store.search(query, documents)
            seen = tuple(row.source_seq for row in ranked)
            assert seen == gold, question
            for row in ranked:
                assert row.metric_code == _PUBLISH[row.source_seq - 1][1]
                assert row.references and {ref.doc_id for ref in row.references} == {doc_id}
                assert await store.revalidate(row, documents) == row
            receipts.append({"question": question, "gold": list(gold), "ranked": list(seen)})
        query = episode_query(_RECALL[0][0])
        (candidate,) = await store.search(query, documents)
        assert not await EpisodeStore(db, "bob", session_id).search(query, documents)
        assert not await EpisodeStore(db, "alice", uuid4()).search(query, documents)
        visible["alice"].remove(doc_id)
        revoked = await load_selected(db, await flow._visible(db, {doc_id}))
        assert not await store.search(query, revoked)
        assert await store.revalidate(candidate, revoked) is None
        visible["alice"].add(doc_id)
        document = await db.get(Document, doc_id)
        document.version += 1
        await db.flush()
        replaced = await load_selected(db, await flow._visible(db, {doc_id}))
        assert not await store.search(query, replaced)
        assert await store.revalidate(candidate, replaced) is None
        document.version -= 1
        await db.flush()
        # The candidate reset changes the epoch and clears the old focus in one write.
        await _statement(
            db,
            """
            UPDATE conversation_sessions SET memory_epoch=memory_epoch+1,
                active_focus_id=NULL, context='{}', context_version=context_version+1
            WHERE session_id=:session
            """,
            session=session_id,
        )
        assert not await store.search(query, documents)
        assert await store.revalidate(candidate, documents) is None
    assert executions == len(_PUBLISH)
    consumption = await _exercise_report_consumption(
        flow, session_id, execute, visible["alice"], doc_id
    )
    disambiguation = await _exercise_report_disambiguation(flow, execute, doc_id)
    async with factory() as db:
        calls = await db.scalar(select(func.count()).select_from(ProductModelCall))
        questions = await db.scalar(select(func.count()).select_from(ProductQuestion))
    assert questions is not None
    assert questions - initial_questions == _PROBE_QUESTIONS
    assert executions == _PROBE_QUESTIONS - 2 and calls == 0

    if destination := getenv("FINTRACE_ADR0079_M2_REPORT_OUTPUT"):
        await asyncio.to_thread(
            _write,
            Path(destination),
            {
                "source_sha256": _ORIGINAL_SHA256,
                "publications": publications,
                "fact_count": fact_count,
                "recall": receipts,
                "consumption": consumption,
                "disambiguation": disambiguation,
                "revoke_before_consumption_publish": "no_answer_or_episode",
                "empty_scope_checks": [
                    "other_principal",
                    "other_session",
                    "revoked",
                    "new_version",
                    "new_epoch",
                ],
                "executions": executions,
                "registered_questions": questions - initial_questions,
                "model_calls": calls,
            },
        )

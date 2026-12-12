"""Exercise the optional M3 entry point against PostgreSQL and the V1 fact executor."""

import asyncio
import json
import time
from decimal import Decimal
from uuid import UUID

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app import __version__
from app.api import product_access
from app.api.product_access import allowed_documents
from app.api.product_budget import BudgetSender, RequestModelBudget
from app.api.routers import conversations
from app.config.manager import ConfigManager
from app.config.models import AnswerSynthesisSection, AShareProfile, AShareReport
from app.conversations.episode_intent import EpisodeIntentTurn, EpisodeParserUnavailableError
from app.conversations.episode_parser import MeteredEpisodeParser
from app.conversations.resolver import UnsupportedQuestion
from app.conversations.schemas import SubmitTurn
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Document
from app.errors import ForbiddenError
from app.ingest.models import SourceKind
from app.rag.hydration import LOCATOR_VERSION
from tests import adr0079_episode_schema, adr0079_storage
from tests.conftest import make_env
from tests.test_adr0079_episodes import _schema
from tests.test_adr0079_m2_consumption import (
    ConsumptionWrites,
    _revise,
    consumption,  # noqa: F401
)
from tests.test_adr0079_publication import _FIRST_QUESTION, _stored
from tests.test_adr0079_publication_authority import _install_authority
from tests.test_adr0079_storage import _set_epoch, _statement
from tests.test_conversation_answer_integration import intent, product  # noqa: F401
from tests.test_conversation_api_integration import BOB
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration
_PREVIOUS = "Upload Test Inc. 2024年合并营业收入是多少"
_EARLIER = "上回聊过的营收，我想找报告期更早的那次"
_LATER = "回顾之前讨论过的营业收入，我想继续看报告期靠后的那次"
_OPTION_FIELDS = {
    "id",
    "subject",
    "position",
    "topic",
    "metric",
    "start",
    "end",
    "intent",
    "scope",
    "currency",
}


def _count(payload):
    return len(payload.encode())


def _choice(option, **updates):
    ref = option["id"]
    selection = {
        "candidate_id": ref,
        "intent": option["intent"],
        "slots": dict.fromkeys(("entity", "metric", "period"), ref),
    }
    return json.dumps({"selection": {**selection, **updates}})


@pytest_asyncio.fixture
async def two_periods(consumption):  # noqa: F811
    flow, writes, execute, first, _, _ = consumption
    prior = await flow.submit(
        writes.session_id,
        SubmitTurn.model_validate(intent(_PREVIOUS, version=1)),
        execute=execute,
        budget_seconds=15,
    )
    assert prior.sufficiency == "sufficient"
    assert prior.answer["evidence"]["answer_slots"][0]["value"] == "90"
    assert first.answer["evidence"]["answer_slots"][0]["value"] == "100"
    return consumption


def _m3(state, question, parser=None, *, count=_count, fallback=None):
    flow, writes, *_ = state
    return EpisodeIntentTurn(
        flow,
        writes.session_id,
        SubmitTurn.model_validate(intent(question, version=2)),
        parser=parser,
        count_tokens=count if parser else None,
        fallback=fallback,
    )


@pytest.mark.parametrize("question,value", [(_EARLIER, "90"), (_LATER, "100")])
@pytest.mark.parametrize("enabled", [False, True])
async def test_paired_complex_references(two_periods, question, value, enabled):
    flow, writes, execute, first, doc_id, _ = two_periods
    parser_calls = executor_calls = 0

    async def parse(payload, _question_id, _deadline):
        nonlocal parser_calls
        parser_calls += 1
        packet = json.loads(payload)
        assert set(packet) == {"question", "candidates"}
        assert packet["question"] == question
        assert not any(
            str(identifier) in payload for identifier in (first.turn_id, doc_id, writes.session_id)
        )
        assert len(packet["candidates"]) == 2
        assert all(set(option) == _OPTION_FIELDS for option in packet["candidates"])
        selected = min if "更早" in packet["question"] else max
        return _choice(selected(packet["candidates"], key=lambda option: option["end"]))

    async def counted(*args):
        nonlocal executor_calls
        executor_calls += 1
        return await execute(*args)

    turn = _m3(two_periods, question, parse if enabled else None)
    result = await turn.submit(execute=counted, budget_seconds=15)
    assert await turn.submit(execute=counted, budget_seconds=15) == result
    assert parser_calls == executor_calls == int(enabled)
    if enabled:
        assert result.sufficiency == "sufficient"
        assert result.answer["evidence"]["answer_slots"][0]["value"] == value
        assert result.answer["citations"]
    else:
        assert result.clarification.reason == "choose_history_topic"
        assert result.answer is None
    _, _, _, questions, model_calls = await _stored(flow, writes, seq=3)
    assert questions == 3 and model_calls == 0


async def test_choose_an_annual_duration_from_verified_history(two_periods):
    flow, writes, execute, *_ = two_periods
    turn = _m3(two_periods, "前面问过的合并营业收入")
    result = await turn.submit(execute=execute, budget_seconds=15)
    assert result.clarification.field == "period"
    assert result.clarification.answer_options == ("2024年", "2025年")
    body = SubmitTurn.model_validate(
        {
            **intent("2024年", version=result.context_version),
            "clarification": {"clarification_of_turn_id": result.turn_id, "answer": "2024年"},
        }
    )
    reply = await EpisodeIntentTurn(flow, writes.session_id, body).submit(
        execute=execute,
        budget_seconds=15,
    )
    assert reply.sufficiency == "sufficient"
    assert reply.answer["evidence"]["answer_slots"][0]["value"] == "90"


@pytest.mark.parametrize(
    ("question", "value"),
    [
        ("上回聊过的营收，接着讲报告期更早的那次。", "90"),
        ("把上回聊过的营收找出来，按报告期选更晚的那次。", "100"),
    ],
)
async def test_explicit_history_order_uses_verified_periods_without_parser(
    two_periods, question, value
):
    _, _, execute, *_ = two_periods

    async def no_parser(*_args):
        pytest.fail("Explicit date ordering is deterministic")

    turn = _m3(two_periods, question, no_parser)
    result = await turn.submit(execute=execute, budget_seconds=15)
    assert result.sufficiency == "sufficient"
    assert result.answer["evidence"]["answer_slots"][0]["value"] == value


@pytest.mark.parametrize(
    "mode,reason,calls",
    [
        ("unknown", "invalid_history_selection", 1),
        ("mixed_slots", "invalid_history_selection", 1),
        ("untrusted_value", "invalid_history_selection", 1),
        ("wrong_intent", "invalid_history_selection", 1),
        ("malformed", "invalid_history_selection", 1),
        ("abstain", "choose_history_topic", 1),
        ("timeout", "history_parser_unavailable", 1),
        ("unavailable", "history_parser_unavailable", 1),
        ("budget", "history_parse_budget_exceeded", 0),
    ],
)
async def test_parser_cannot_expand_the_resolution(two_periods, mode, reason, calls):
    seen = 0

    async def parse(payload, _question_id, _deadline):
        nonlocal seen
        seen += 1
        first, second = json.loads(payload)["candidates"]
        if mode == "timeout":
            await asyncio.sleep(3)
        if mode == "unavailable":
            raise EpisodeParserUnavailableError
        return {
            "unknown": _choice(first, candidate_id="c99"),
            "mixed_slots": _choice(
                first, slots={"entity": second["id"], "metric": first["id"], "period": first["id"]}
            ),
            "untrusted_value": _choice(first, amount="10000"),
            "wrong_intent": _choice(first, intent="compute"),
            "malformed": "{",
            "abstain": '{"selection":null}',
        }[mode]

    async def no_execution(*_args):
        pytest.fail("Unaccepted parser output must not reach the facts executor")

    turn = _m3(two_periods, _EARLIER, parse, count=(lambda _: 4097) if mode == "budget" else _count)
    result = await turn.submit(execute=no_execution, budget_seconds=15)
    assert await turn.submit(execute=no_execution, budget_seconds=15) == result
    assert seen == calls
    assert result.resolution_status == "ambiguous" and result.answer is None
    assert result.clarification.reason == reason
    flow, writes, *_ = two_periods
    _, row, _, _, model_calls = await _stored(flow, writes, seq=3)
    assert row.answer_snapshot is None and row.memory_focus is None and model_calls == 0


@pytest.mark.parametrize("stage", ["pre_send", "after_parse", "before_publish"])
async def test_selected_event_and_authority_are_rechecked(two_periods, stage, monkeypatch):
    flow, writes, execute, first, doc_id, visible = two_periods
    parse_calls = execute_calls = 0
    if stage == "pre_send":
        guard = flow._guard

        def revoke_before_send(session, admitted):
            inner = guard(session, admitted)

            async def check(db, step):
                if step == "episode_parser":
                    visible["alice"].remove(doc_id)
                return await inner(db, step)

            return check

        monkeypatch.setattr(flow, "_guard", revoke_before_send)

    async def parse(payload, _question_id, _deadline):
        nonlocal parse_calls
        parse_calls += 1
        option = max(json.loads(payload)["candidates"], key=lambda item: item["end"])
        if stage == "after_parse":
            await _revise(flow.factory, first.turn_id)
        return _choice(option)

    async def counted(*args):
        nonlocal execute_calls
        execute_calls += 1
        data = await execute(*args)
        if stage == "before_publish":
            await _revise(flow.factory, first.turn_id)
        return data

    request = _m3(two_periods, _LATER, parse)
    with pytest.raises(ForbiddenError):
        await request.submit(execute=counted, budget_seconds=15)
    failed = await request.submit(execute=counted, budget_seconds=15)
    assert failed.execution_status == "failed" and failed.answer is None
    assert parse_calls == int(stage != "pre_send") and execute_calls == int(
        stage == "before_publish"
    )
    session, row, _, _, model_calls = await _stored(flow, writes, seq=3)
    assert session.last_turn_seq == 2 and row.error_code == "scope_revoked"
    assert row.answer_snapshot is None and row.memory_focus is None and model_calls == 0


@pytest.mark.parametrize(
    "question,status,answer",
    [
        (_FIRST_QUESTION, "resolved", "100"),
        ("上回聊过的2024年营业收入是多少", "resolved", "90"),
        ("之前谈过的排放核算", "unsupported", None),
        ("之前聊过的2025年母公司口径营业收入", "ambiguous", None),
        ("之前聊过的2025年营业收入同比", "ambiguous", None),
        ("之前聊过的华新股份有限公司2025年营业收入", "ambiguous", None),
        ("第一个问题", "unsupported", None),
    ],
)
async def test_fast_routes_unique_and_explicit_conflicts_bypass_parser(
    two_periods, question, status, answer
):
    async def no_model(*_args):
        pytest.fail("This request must bypass the M3 parser")

    async def exact_fallback(*_args):
        return UnsupportedQuestion("history_reference_unavailable")

    execute = two_periods[2]
    fallback = exact_fallback if question == "第一个问题" else None
    result = await _m3(two_periods, question, no_model, fallback=fallback).submit(
        execute=execute, budget_seconds=15
    )
    assert result.resolution_status == status
    if answer is not None:
        assert result.answer["evidence"]["answer_slots"][0]["value"] == answer
    else:
        assert result.answer is None


async def test_verified_comparison_reuses_the_v1_operation(two_periods):
    flow, writes, execute, *_ = two_periods
    calculation = "Upload Test Inc. 2025年合并营业收入同比增长额是多少"
    verified = await flow.submit(
        writes.session_id,
        SubmitTurn.model_validate(intent(calculation, version=2)),
        execute=execute,
        budget_seconds=15,
    )
    assert verified.sufficiency == "sufficient"
    question = "上回聊过的2025年营业收入同比增长额是多少"
    selected = EpisodeIntentTurn(
        flow, writes.session_id, SubmitTurn.model_validate(intent(question, version=3))
    )
    result = await selected.submit(execute=execute, budget_seconds=15)
    assert result.sufficiency == "sufficient"
    assert result.answer["evidence"]["answer_slots"][0]["value"] == "10"


@pytest.mark.parametrize("retained", [2, 5])
async def test_only_transmitted_candidates_can_be_selected(two_periods, retained):
    flow, writes, execute, *_ = two_periods
    for version in range(2, 6):
        first = SubmitTurn.model_validate(intent(_FIRST_QUESTION, version=version))
        assert (
            await flow.submit(writes.session_id, first, execute=execute, budget_seconds=15)
        ).sufficiency == "sufficient"
    offered_counts = []

    def count(payload):
        offered = len(json.loads(payload)["candidates"])
        offered_counts.append(offered)
        return 4097 if offered > retained else _count(payload)

    async def parse(payload, _question_id, _deadline):
        options = json.loads(payload)["candidates"]
        assert len(options) == retained
        return _choice(options[0], candidate_id=f"c{retained + 1}")

    async def no_execution(*_args):
        pytest.fail("A candidate absent from the packet must not reach the executor")

    body = SubmitTurn.model_validate(intent(_EARLIER, version=6))
    turn = EpisodeIntentTurn(flow, writes.session_id, body, parser=parse, count_tokens=count)
    result = await turn.submit(execute=no_execution, budget_seconds=15)
    assert offered_counts == list(range(5, retained - 1, -1))
    assert result.clarification.reason == "invalid_history_selection" and result.answer is None


@pytest.mark.parametrize(
    "mode",
    [
        "success",
        "timeout",
        "request_budget",
        "provider_mismatch",
        "candidate_changed",
        "source_revoked",
    ],
)
async def test_metered_history_parser_records_one_guarded_dispatch(two_periods, mode, monkeypatch):
    flow, writes, execute, first, doc_id, visible = two_periods
    config = flow.config.model_copy(deep=True)
    config.ingest.product_models_enabled = True
    config.ingest.product_billing_reference = "fixture"
    config.ingest.product_llm_input_price_per_million = Decimal("1")
    config.ingest.product_llm_output_price_per_million = Decimal("1")
    config.ingest.indexing_total_budget = Decimal("1")
    env = make_env(
        llm_base_url="https://history.fixture.invalid/v1",
        llm_model="fixture-history",
        llm_api_key="fixture-key",
    )
    config.answer_synthesis = AnswerSynthesisSection(
        model="another-model" if mode == "provider_mismatch" else "fixture-history",
        provider="https://history.fixture.invalid/v1",
        billing_reference="fixture",
    )
    manager = ConfigManager(env, file_config=config)
    budget = RequestModelBudget(
        time.monotonic() + 15, Decimal(0 if mode == "request_budget" else 1), intent_parsing=True
    )
    sends = 0

    async def provider(request):
        nonlocal sends
        sends += 1
        assert str(request.url) == "https://history.fixture.invalid/v1/chat/completions"
        async with flow.factory() as db:
            call = (await db.scalars(select(ProductModelCall))).one()
            assert call.state == "reserved_unknown" and call.reserved > 0
            assert call.conversation_turn_id and call.conversation_step == "episode_parser"
        raw = json.loads(request.content)["messages"][1]["content"]
        assert all(str(key) not in raw for key in (doc_id, writes.session_id, first.turn_id))
        packet = json.loads(raw)
        assert packet["question"] == _EARLIER and len(packet["candidates"]) == 2
        chosen = min(packet["candidates"], key=lambda row: row["end"])
        if mode == "timeout":
            raise httpx.ReadTimeout("fixture timeout", request=request)
        assert mode == "success"
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": _choice(chosen)}}],
                "usage": {"prompt_tokens": 30, "completion_tokens": 10},
            },
        )

    permission_changed = mode in {"candidate_changed", "source_revoked"}
    if permission_changed:
        bind = BudgetSender.bind

        def change_candidate(sender, *args):
            send = bind(sender, *args)

            async def guarded(client, *, headers):
                if mode == "source_revoked":
                    visible["alice"].remove(doc_id)
                else:
                    await _revise(flow.factory, first.turn_id)
                return await send(client, headers=headers)

            return guarded

        monkeypatch.setattr(BudgetSender, "bind", change_candidate)

    adapter = MeteredEpisodeParser(
        manager, flow.factory, flow.principal, budget, transport=httpx.MockTransport(provider)
    )
    body = SubmitTurn.model_validate(intent(_EARLIER, version=2))
    turn = EpisodeIntentTurn(flow, writes.session_id, body, guarded_parser=adapter)
    fact_calls = 0

    async def counted(*args):
        nonlocal fact_calls
        fact_calls += 1
        assert mode == "success" and budget.reserved_for("intent_parsing") > 0
        return await execute(*args)

    if permission_changed:
        with pytest.raises(ForbiddenError):
            await turn.submit(execute=counted, budget_seconds=15)
        visible["alice"].add(doc_id)
        replay = EpisodeIntentTurn(flow, writes.session_id, body, guarded_parser=adapter)
        failed = await replay.submit(execute=counted, budget_seconds=15)
        assert failed.execution_status == "failed" and failed.answer is None
    else:
        result = await turn.submit(execute=counted, budget_seconds=15)
        assert await turn.submit(execute=counted, budget_seconds=15) == result
        if mode == "success":
            assert result.sufficiency == "sufficient"
            assert result.answer["evidence"]["answer_slots"][0]["value"] == "90"
        else:
            assert result.clarification.reason == "history_parser_unavailable"
            assert result.answer is None
    assert fact_calls == int(mode == "success")
    assert sends == int(mode in {"success", "timeout"})
    async with flow.factory() as db:
        rows = (await db.scalars(select(ProductModelCall))).all()
        assert len(rows) == sends
        if rows:
            (call,) = rows
            assert call.role == "intent_parsing"
            if mode == "success":
                assert call.state == "provider_succeeded" and call.actual == Decimal("0.00004")
            else:
                assert call.state == "reserved_unknown" and call.actual is None


@pytest_asyncio.fixture
async def history_http_product(product):  # noqa: F811
    _, factory, path, *_ = product
    session_id = UUID(path.rsplit("/", 1)[1])
    await _schema(factory, adr0079_storage.upgrade)
    await _schema(factory, adr0079_episode_schema.upgrade)
    try:
        async with factory.begin() as db:
            await _set_epoch(db, session_id)
        yield product
    finally:
        await _schema(factory, adr0079_episode_schema.downgrade)
        await _schema(factory, adr0079_storage.downgrade)


def configure_history_metering(app, profile):
    config = app.state.config.file
    config.ingest.product_models_enabled = True
    config.ingest.product_billing_reference = "fixture"
    config.ingest.product_llm_input_price_per_million = Decimal("1")
    config.ingest.product_llm_output_price_per_million = Decimal("1")
    config.ingest.indexing_total_budget = Decimal("1")
    config.answer_synthesis = AnswerSynthesisSection(
        model="history-fixture",
        provider="https://history.fixture.invalid/v1",
        billing_reference="fixture",
        request_budget_cny=Decimal("1"),
        a_share_profile=profile,
    )
    app.state.config = ConfigManager(
        make_env(
            llm_base_url="https://history.fixture.invalid/v1",
            llm_model="history-fixture",
            llm_api_key="fixture-key",
        ),
        file_config=config,
    )


@pytest_asyncio.fixture
async def qualified_history_http(history_http_product, monkeypatch):
    _, factory, _, doc_id, _, app = history_http_product
    # Use a real upload grant for current checks and the publication lock.
    _, revoke_grant = await _install_authority(factory, doc_id, "upload", None)
    monkeypatch.setattr(product_access, "allowed_documents", allowed_documents)
    async with factory.begin() as db:
        # The synthetic report was ingested as HTML; simulate reviewed PDF metadata.
        document = await db.get(Document, doc_id)
        document.source_kind = SourceKind.NATIVE_PDF
        job = await db.scalar(select(FactProductionJob).where(FactProductionJob.doc_id == doc_id))
        db.add(EntityIdentifier(namespace="cn-szse", value="000001", entity_id=job.entity_id))
        await db.flush()
        job.entity_namespace, job.entity_value = "cn-szse", "000001"
        report = AShareReport(
            doc_id=doc_id,
            sha256=document.file_hash,
            source_version=document.version,
            parser_version=__version__,
            locator_version=LOCATOR_VERSION,
            entity_id=job.entity_id,
            exchange_namespace="cn-szse",
            ticker="000001",
            fiscal_year=2025,
            official_report_ref="fixture",
            nonfinancial_industry_ref="fixture",
        )
    profile = AShareProfile(
        policy_version="fixture", metric_codes={"total_revenue"}, reports=(report,)
    )
    configure_history_metering(app, profile)
    return history_http_product, revoke_grant, profile, report


@pytest.mark.parametrize("product", ["cny"], indirect=True)
@pytest.mark.parametrize("mode", ["model_off", "model_on", "profile_rejected", "grant_revoked"])
async def test_opt_in_history_http_route_uses_the_admitted_turn(
    qualified_history_http, mode, monkeypatch
):
    product_run, revoke_grant, profile, report = qualified_history_http
    client, factory, path, _, _, app = product_run
    should_send = mode in {"model_on", "grant_revoked"}
    app.state.conversation_history = conversations.ConversationHistoryRuntime(
        lambda _principal, session: ConsumptionWrites(factory, session),
        model_parsing=mode != "model_off",
    )

    sends = 0
    original_post = httpx.AsyncClient.post

    async def post(sender, url, **kwargs):
        nonlocal sends
        if not str(url).startswith("https://"):
            return await original_post(sender, url, **kwargs)
        assert should_send and url == "https://history.fixture.invalid/v1/chat/completions"
        sends += 1
        packet = json.loads(kwargs["json"]["messages"][1]["content"])
        assert packet["question"] == _EARLIER and len(packet["candidates"]) == 2
        assert all(set(option) == _OPTION_FIELDS for option in packet["candidates"])
        selected = min(packet["candidates"], key=lambda row: row["end"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": _choice(selected)}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 20},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    original_execute = conversations._run_turn
    shared_reservations = []

    async def observed(request, resolution, question_id, deadline, guard, request_budget=None):
        if resolution.parsed.query == _EARLIER:
            assert request_budget is not None
            shared_reservations.append(request_budget.reserved_for("intent_parsing"))
        result = await original_execute(
            request, resolution, question_id, deadline, guard, request_budget
        )
        if resolution.parsed.query == _EARLIER and mode == "grant_revoked":
            async with factory.begin() as db:
                await db.execute(revoke_grant)
        return result

    monkeypatch.setattr(conversations, "_run_turn", observed)
    url = f"{path}/turns"
    for version, question in enumerate((_FIRST_QUESTION, _PREVIOUS)):
        reply = await client.post(url, json=intent(question, version=version))
        assert reply.status_code == 200 and reply.json()["data"]["sufficiency"] == "sufficient"
    assert sends == 0
    if mode == "profile_rejected":
        app.state.config.file.answer_synthesis.a_share_profile = profile.model_copy(
            update={"reports": (report.model_copy(update={"ticker": "000002"}),)}
        )

    body = intent(_EARLIER, version=2)
    foreign = await client.post(url, headers=BOB, json=body)
    assert foreign.status_code == 404
    reply = await client.post(url, json=body)
    replay = await client.post(url, json=body)
    assert sends == int(should_send)
    if mode == "grant_revoked":
        assert reply.status_code == 403, reply.text
        assert replay.status_code == 409, replay.text
        turn_id = reply.json()["details"]["turn_id"]
        assert replay.json()["details"]["turn_id"] == turn_id
    else:
        assert reply.status_code == 200, reply.text
        result = reply.json()["data"]
        assert replay.status_code == 200 and replay.json()["data"] == result
        turn_id = result["turn_id"]
        if mode == "model_on":
            assert result["sufficiency"] == "sufficient"
            evidence = result["answer"]["evidence"]
            (slot,) = evidence["answer_slots"]
            item = next(
                item for item in evidence["items"] if item["evidence_id"] == slot["evidence_id"]
            )
            assert (slot["value"], slot["currency"], item["period_end"]) == (
                "90",
                "CNY",
                "2024-12-31",
            )
        elif mode == "model_off":
            assert result["answer"] is None
            assert result["clarification"]["reason"] == "choose_history_topic"
        else:
            assert result["answer"] is None and result["reason"] == "profile_source_unverified"
    if should_send:
        (reserved,) = shared_reservations
        assert reserved > 0
    async with factory() as db:
        calls = (await db.scalars(select(ProductModelCall))).all()
        assert len(calls) == sends
        if calls:
            (call,) = calls
            assert str(call.conversation_turn_id) == turn_id
            assert call.conversation_step == "episode_parser" and call.state == "provider_succeeded"
        if mode == "grant_revoked":
            turn = (
                await _statement(
                    db,
                    """
                    SELECT error_code, answer_snapshot, memory_focus, EXISTS (
                        SELECT 1 FROM memory_episodes AS episode
                        WHERE episode.episode_id = turn.turn_id
                    ) AS episode_written
                    FROM conversation_turns AS turn WHERE turn.turn_id = :turn_id
                    """,
                    turn_id=UUID(turn_id),
                )
            ).one()
            assert turn.error_code == "scope_revoked"
            assert turn.answer_snapshot is None and turn.memory_focus is None
            assert not turn.episode_written

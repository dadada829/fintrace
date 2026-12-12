"""Exercise the product turn route against PostgreSQL and the existing fact pipeline."""

import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from json import dumps
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import MetaData, func, select, text

from app import __version__
from app.api.product_budget import BudgetSender
from app.api.routers import conversations, retrieve, upload_product
from app.config.models import AnswerR06Policy, AnswerSynthesisSection, AShareProfile, AShareReport
from app.db.models import Base
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.index_jobs import IndexBatch, ProductModelCall, ProductQuestion
from app.db.models.ingest import Block, Document
from app.errors import RunStateConflictError
from app.ingest.models import SourceKind
from app.rag.calibration import COMPOSITE_COVERAGE_POLICY, runtime_config
from app.rag.evaluation import (
    CalibrationRegistry,
    EvidenceItem,
    RankingRecord,
    Requirement,
    RequirementKind,
    ScoreCalibration,
    SourceType,
    _constraints_view,
)
from app.rag.hydration import LOCATOR_VERSION, SourceLocator, normalize_quote, quote_hash
from app.rag.models import Intent, ResolutionSource, RouteChannel
from tests.test_answer_a_share import EXPRESSION
from tests.test_answer_synthesis import draft_payload, verification_payload
from tests.test_conversation_api_integration import ALICE, BOB, COLLECTION, build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401
from tests.test_upload_facts_integration import annual, upload

pytestmark = pytest.mark.integration
DISCLOSURE = "Revenue increased primarily due to stronger demand for existing products."
OPERATING_CASH_FLOW = (
    "<h2>CONSOLIDATED STATEMENTS OF CASH FLOWS</h2><p>(in millions)</p>"
    "<table><tr><th>USD in millions</th><th>Year Ended December 31, 2025</th>"
    "<th>Year Ended December 31, 2024</th></tr>"
    "<tr><td>Net cash provided by operating activities</td><td>20</td><td>20</td></tr></table>"
)


async def install_numeric_schema(factory):
    names = {
        "documents",
        "pages",
        "blocks",
        "tables",
        "table_cells",
        "chunks",
        "ingest_jobs",
        "ingest_events",
        "entities",
        "entity_identifiers",
        "metric_dict",
        "facts",
        "fact_gaps",
        "xbrl_facts",
        "concept_map",
        "fact_production_jobs",
        "fact_production_events",
        "index_jobs",
        "index_batches",
    }
    schema = MetaData(naming_convention=Base.metadata.naming_convention)
    for table in Base.metadata.sorted_tables:
        if table.name in names:
            table.to_metadata(schema)
    # The numeric path runs without lexical retrieval. Avoid installing extensions into public.
    schema.tables["chunks"].c.content_tsv.computed.sqltext = text(
        "to_tsvector('pg_catalog.simple'::regconfig, text)"
    )
    engine = factory.kw["bind"]
    async with engine.begin() as conn:
        await conn.run_sync(schema.create_all)


@pytest_asyncio.fixture
async def product(conversation_factory, monkeypatch, request):  # noqa: F811
    fixture = conversation_factory
    app, visible = build_app(monkeypatch, factory=fixture)
    engine = fixture.kw["bind"]
    await install_numeric_schema(fixture)
    extra = f"<h2>Management discussion</h2><p>{DISCLOSURE}</p>"
    if getattr(request, "param", None) == "r06":
        extra = OPERATING_CASH_FLOW + extra
    report = annual(extra=extra)
    if getattr(request, "param", None) == "cny":
        report = report.replace(b"USD in millions", b"CNY in millions")
    ingest, facts, document_job, result = await upload(fixture, report)
    try:
        assert result.status == "succeeded", result.reason
        visible["alice"].add(document_job.doc_id)
        app.state.resources = SimpleNamespace(engine=engine, embedding=None, rerank=None)
        app.state.config.file.ingest.product_max_questions = 12
        app.include_router(upload_product.router, prefix="/api/v1")
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://fixture",
            headers=ALICE,
        ) as client:
            created = await client.post(
                COLLECTION, json={"selected_doc_ids": [str(document_job.doc_id)]}
            )
            assert created.status_code == 201, created.text
            path = f"{COLLECTION}/{created.json()['data']['session_id']}"
            yield client, fixture, path, document_job.doc_id, visible, app
    finally:
        await ingest.close()
        await facts.close()


def intent(query, *, version=0):
    return {
        "client_request_id": str(uuid4()),
        "expected_context_version": version,
        "question": query,
    }


@pytest.mark.parametrize("product", ["r06"], indirect=True)
async def test_r06_reads_persisted_facts_and_replays_the_verified_conversation(product):
    client, factory, path, doc_id, visible, app = product
    app.state.config.file.answer_synthesis.r06_policy = AnswerR06Policy(
        revenue_metric="total_revenue", max_period_day_difference=1, divergence_threshold="0.05"
    )
    question = "Upload Test Inc. 2025年合并营业收入与经营现金流增速是否背离？"
    request = {"query": question, "allowed_doc_ids": [str(doc_id)]}
    stateless_response = await client.post("/api/v1/answers", json=request)
    assert stateless_response.status_code == 200, stateless_response.text

    response = await client.post(f"{path}/turns", json=intent(question))
    assert response.status_code == 200, response.text
    turn = response.json()["data"]
    answer = turn["answer"]
    rule = answer["analysis"]["rule"]
    assert answer["sufficiency"] == "sufficient", answer
    assert rule["outcome"] == "triggered"
    assert len(rule["inputs"]) == 4
    assert rule == stateless_response.json()["data"]["analysis"]["rule"]
    assert {item["doc_id"] for item in answer["sources"]} == {str(doc_id)}
    assert len(answer["evidence"]["answer_slots"]) == 4

    url = f"{path}/turns/{turn['turn_id']}"
    saved = (await client.get(url)).json()["data"]
    assert saved["answer"] == answer
    async with factory() as db:
        assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0
    visible["alice"].remove(doc_id)
    after_revocation = (await client.get(url)).json()["data"]
    assert after_revocation["content_hidden"] and after_revocation["answer"] is None


async def test_real_retrieval_followups_replay_and_revoke(product):
    client, factory, path, doc_id, visible, app = product
    turns = f"{path}/turns"
    view_header = {"X-FinTrace-Answer-View": "1"}
    first_body = intent("Upload Test Inc. 2025年合并营业收入是多少")
    response = await client.post(turns, json=first_body)
    assert response.status_code == 200, response.text
    first = response.json()["data"]
    assert first["sufficiency"] == "sufficient", first
    assert first["answer"]["evidence"]["answer_slots"][0]["value"] == "100"
    assert first["answer"]["citations"]
    app.state.config.file.answer_presentation.v2_enabled = True
    old = (await client.get(f"{turns}/{first['turn_id']}", headers=view_header)).json()["data"]
    assert old["answer"] == first["answer"] and "answer_view" not in old["answer"]
    follow_body = intent("那同比增长额呢？", version=1)
    response = await client.post(turns, json=follow_body, headers=view_header)
    assert response.status_code == 200, response.text
    follow = response.json()["data"]
    assert follow["sufficiency"] == "sufficient", follow
    assert follow["answer"]["evidence"]["answer_slots"][0]["value"] == "10"
    assert follow["answer"]["citations"]
    assert follow["answer"]["answer_view"]["numeric_segment_indexes"] == [0]
    assert (
        follow["answer"]["answer_view"]["source_refs"]
        == follow["answer"]["segments"][0]["source_refs"]
    )
    saved = (await client.get(f"{turns}/{follow['turn_id']}", headers=view_header)).json()["data"]
    assert saved["answer"] == follow["answer"]
    legacy = (await client.get(f"{turns}/{follow['turn_id']}")).json()["data"]
    assert "answer_view" not in legacy["answer"]
    assert {
        item["period_end"]
        for item in follow["answer"]["evidence"]["items"]
        if item["source_type"] == "fact"
    } == {"2024-12-31", "2025-12-31"}
    assert follow["context_version"] == 2
    replay = await client.post(turns, json=first_body)
    assert replay.json()["data"]["turn_id"] == first["turn_id"]
    assert replay.json()["data"]["answer"] == first["answer"]
    assert (await client.post(turns, json={**first_body, "question": "异参"})).status_code == 409
    assert (await client.get(turns, headers=BOB)).status_code == 404

    # Clarification uses the newest turn and resumes the original operation.
    ambiguous = (await client.post(turns, json=intent("2025年呢", version=2))).json()["data"]
    assert ambiguous["clarification"]["answer_options"] == ["单期", "同比增长额"]
    clarification = {
        **intent("单期", version=3),
        "clarification": {"clarification_of_turn_id": ambiguous["turn_id"], "answer": "单期"},
    }
    continued = await client.post(turns, json=clarification)
    assert continued.status_code == 200, continued.text
    assert continued.json()["data"]["sufficiency"] == "sufficient"
    assert continued.json()["data"]["answer"]["evidence"]["answer_slots"][0]["value"] == "100"
    page = (await client.get(turns, params={"limit": 2})).json()["data"]
    assert [turn["seq"] for turn in page["items"]] == [1, 2]
    assert page["next_cursor"] == 2
    newer = (await client.get(turns, params={"after": 2})).json()["data"]
    assert [turn["seq"] for turn in newer["items"]] == [3, 4]

    visible["alice"].remove(doc_id)
    revoked = (await client.get(f"{turns}/{follow['turn_id']}", headers=view_header)).json()["data"]
    assert revoked["content_hidden"] and revoked["answer"] is None
    assert revoked["resolution_status"] is None and revoked["sufficiency"] is None
    old_replay = (await client.post(turns, json=follow_body)).json()["data"]
    assert old_replay["answer"] is None and old_replay["content_hidden"]
    assert (await client.post(turns, json=intent("那同比呢", version=4))).status_code == 403
    visible["alice"].add(doc_id)
    async with factory() as db:
        assert await db.scalar(select(func.count()).select_from(ProductQuestion)) == 4
        assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0
        # Changing a source generation also hides the stored answer, even with the same ID.
        document = await db.get(Document, doc_id)
        document.version += 1
        await db.commit()
    assert (await client.get(f"{turns}/{follow['turn_id']}")).json()["data"]["content_hidden"]


async def test_concurrent_replay_and_revocation_during_execution(product, monkeypatch):
    client, factory, path, _, visible, _ = product
    turns = f"{path}/turns"
    began, release = asyncio.Event(), asyncio.Event()
    run = conversations._run_turn

    async def held(*args, **kwargs):
        result = await run(*args, **kwargs)
        began.set()
        await release.wait()
        return result

    monkeypatch.setattr(conversations, "_run_turn", held)
    body = intent("Upload Test Inc. 2025年合并营业收入是多少")
    pending = asyncio.create_task(client.post(turns, json=body))
    try:
        await asyncio.wait_for(began.wait(), timeout=5)
        retry = await client.post(turns, json=body)
        assert retry.status_code == 202, retry.text
        accepted = retry.json()["data"]
        assert accepted["execution_status"] == "running"
        competing = await client.post(turns, json=intent("2024年营业收入是多少"))
        assert competing.status_code == 409
        visible["alice"].clear()
    finally:
        release.set()
        failed = await pending
    assert failed.status_code == 403, failed.text
    view = (await client.get(f"{turns}/{accepted['turn_id']}")).json()["data"]
    assert view["execution_status"] == "failed" and view["answer"] is None
    assert view["reason"] == "scope_revoked" and not view["can_continue"]
    async with factory() as db:
        assert await db.scalar(select(func.count()).select_from(ProductQuestion)) == 1
        row = await db.get(ConversationSession, UUID(path.rsplit("/", 1)[1]))
        assert row.active_turn_id is None and row.context_version == 1
        assert row.context["blocked_reason"] == "revoked"


async def test_interrupted_dispatch_is_durable_and_never_sent_again(product, monkeypatch):
    client, factory, path, _, _, app = product
    turns = f"{path}/turns"
    config = app.state.config.file.ingest
    config.product_models_enabled = True
    config.product_billing_reference = "fixture"
    config.product_llm_input_price_per_million = 1
    config.product_llm_output_price_per_million = 1
    config.indexing_total_budget = 1
    sent = []

    async def handler(request):
        sent.append(request.url)
        raise httpx.ReadTimeout("provider response lost")

    async def dispatch(_, resolution, question_id, deadline, guard, request_budget=None):
        sender = BudgetSender(factory, config, "alice", "llm", guard=guard, step="quote_selection")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as provider:
            await sender.bind("https://fixture.invalid", {"model": "fixture", "messages": []})(
                provider, headers={}
            )

    monkeypatch.setattr(conversations, "_run_turn", dispatch)
    body = intent("Upload Test Inc. 2025年合并营业收入是多少")
    response = await client.post(turns, json=body)
    assert response.status_code == 500
    turn_id = response.json()["details"]["turn_id"]
    retry = await client.post(turns, json=body)
    assert retry.status_code == 409
    assert len(sent) == 1
    saved = (await client.get(f"{turns}/{turn_id}")).json()["data"]
    assert saved["execution_status"] == "unknown" and saved["answer"] is None
    async with factory() as db:
        assert await db.scalar(select(func.count()).select_from(IndexBatch)) == 0
        calls = list(await db.scalars(select(ProductModelCall)))
        assert len(calls) == 1
        assert calls[0].conversation_turn_id == UUID(turn_id)
        assert calls[0].conversation_step == "quote_selection"
        assert calls[0].state == "reserved_unknown"


async def test_expiry_recovers_pending_turn_and_rejects_late_work(product):
    client, factory, path, _, visible, app = product
    session_id = UUID(path.rsplit("/", 1)[1])
    from app.conversations.schemas import SubmitTurn
    from app.conversations.turns import Admission, ConversationTurns

    async def authorize(_db):
        return visible["alice"]

    flow = ConversationTurns(factory, "alice", app.state.config.file, authorize)
    payload = SubmitTurn.model_validate(intent("Upload Test Inc. 2025年合并营业收入是多少"))
    admitted = await flow._admit(session_id, payload, budget_seconds=30)
    assert isinstance(admitted, Admission)
    async with factory() as db:
        turn = await db.get(ConversationTurn, admitted.turn_id)
        turn.deadline = datetime.now(UTC) - timedelta(seconds=5)
        await db.commit()
    view = await client.get(f"{path}/turns/{admitted.turn_id}")
    assert view.json()["data"]["execution_status"] == "failed"
    assert view.json()["data"]["context_version"] == 1
    with pytest.raises(RunStateConflictError):
        await flow._claim(session_id, admitted)


async def test_expired_executor_cannot_overwrite_a_newer_turn(product, monkeypatch):
    client, factory, path, *_ = product
    turns = f"{path}/turns"
    began, release = asyncio.Event(), asyncio.Event()
    run = conversations._run_turn

    async def held(request, resolution, *args):
        answer = await run(request, resolution, *args)
        if resolution.parsed.constraints.period.period_end.year == 2025:
            began.set()
            await release.wait()
        return answer

    monkeypatch.setattr(conversations, "_run_turn", held)
    body = intent("Upload Test Inc. 2025年合并营业收入是多少")
    pending = asyncio.create_task(client.post(turns, json=body))
    try:
        await asyncio.wait_for(began.wait(), timeout=5)
        old = (await client.post(turns, json=body)).json()["data"]
        async with factory() as db:
            row = await db.get(ConversationTurn, UUID(old["turn_id"]))
            row.deadline = datetime.now(UTC) - timedelta(seconds=5)
            await db.commit()
        failed = (await client.get(f"{turns}/{old['turn_id']}")).json()["data"]
        assert failed["execution_status"] == "failed"
        response = await client.post(
            turns, json=intent("Upload Test Inc. 2024年合并营业收入是多少", version=1)
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["answer"]["evidence"]["answer_slots"][0]["value"] == "90"
    finally:
        release.set()
        late = await pending
    assert late.status_code == 409
    history = (await client.get(turns)).json()["data"]
    assert [turn["execution_status"] for turn in history["items"]] == ["failed", "completed"]
    assert history["context_version"] == 2 and history["items"][0]["answer"] is None


async def test_growth_rechecks_direction_and_shares_legacy_question_limit(product):
    client, factory, path, doc_id, _, app = product
    turns = f"{path}/turns"
    app.state.config.file.ingest.product_max_questions = 4
    direct = await client.post(
        "/api/v1/answers",
        json={"query": "2025年合并营业收入是多少", "allowed_doc_ids": [str(doc_id)]},
    )
    assert direct.status_code == 200 and direct.json()["data"]["sufficiency"] == "sufficient"
    for version, question in enumerate(
        ("Upload Test Inc. 2025年合并营业收入是多少", "那同比呢", "为什么增长？")
    ):
        response = await client.post(turns, json=intent(question, version=version))
        assert response.status_code == 200, response.text
    growth = response.json()["data"]
    assert growth["sufficiency"] == "insufficient"
    assert growth["answer"]["reason"] == "growth_disclosure_unqualified"
    assert growth["answer"]["evidence"]["answer_slots"][0]["value"] == "10"
    assert (await client.post(turns, json=intent("2024年呢", version=3))).status_code == 409
    async with factory() as db:
        assert await db.scalar(select(func.count()).select_from(ProductQuestion)) == 4
        assert await db.scalar(select(func.count()).select_from(ConversationTurn)) == 3
        assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0


@pytest.mark.parametrize("decision", ["supported", "unknown", "stale_calibration"])
@pytest.mark.parametrize("diagnostics_enabled", [False, True])
async def test_growth_disclosure_publication_and_replay(
    product, monkeypatch, caplog, decision, diagnostics_enabled
):
    client, factory, path, doc_id, _, app = product
    manager = app.state.config
    config = manager.file.ingest
    config.product_models_enabled = True
    config.product_billing_reference = "fixture"
    config.product_llm_input_price_per_million = 1
    config.product_llm_output_price_per_million = 1
    config.indexing_total_budget = 1
    caplog.set_level(logging.INFO, logger="app.answer.requirement_diagnostics")
    manager.file.answer_synthesis = AnswerSynthesisSection(
        enabled=True,
        composite_enabled=True,
        rag_requirement_diagnostics_enabled=diagnostics_enabled,
        model=manager.llm_model,
        provider=manager.llm_base_url,
        billing_reference="fixture",
        request_budget_cny="0.25",
    )
    calibration_config = {**runtime_config(manager), "coverage_policy": COMPOSITE_COVERAGE_POLICY}
    registry = CalibrationRegistry()
    registry.register(
        ScoreCalibration(
            "rerank",
            min_relevant_score=0.8,
            config_ref=(
                {**calibration_config, "pipeline_sha256": "0" * 64}
                if decision == "stale_calibration"
                else calibration_config
            ),
        )
    )
    app.state.calibrations = registry
    async with factory() as db:
        anchor = await db.scalar(
            select(Block.source_anchor).where(Block.doc_id == doc_id, Block.text == DISCLOSURE)
        )
    assert anchor

    run_retrieval = retrieve.run_evidence_retrieval
    numeric = None
    disclosure_queries = []

    async def retrieval(deps, *, parsed=None, **kwargs):
        nonlocal numeric
        if parsed.intent is not Intent.TEXT_EVIDENCE:
            numeric = await run_retrieval(deps, parsed=parsed, **kwargs)
            return numeric
        assert deps.calibration_config["coverage_policy"] == COMPOSITE_COVERAGE_POLICY
        assert parsed.constraints.allowed_doc_ids == {doc_id}
        assert parsed.constraints.scope == "consolidated"
        assert parsed.constraints.period.period_end.isoformat() == "2025-12-31"
        disclosure_queries.append(parsed.query)
        assert numeric is not None and numeric.answer_slots[0].value == 10
        original = next(
            item.source_fragments[0]
            for item in numeric.items
            if item.source_type is SourceType.FACT
            and item.period_end == parsed.constraints.period.period_end
        )
        normalized = normalize_quote(DISCLOSURE)
        fragment = replace(
            original,
            quote=DISCLOSURE,
            quote_normalized=normalized,
            quote_hash=quote_hash(normalized),
            locators=(SourceLocator(source_anchor=anchor),),
        )
        return replace(
            numeric,
            bundle_id=uuid4(),
            query=parsed.query,
            intent=Intent.TEXT_EVIDENCE,
            route=RouteChannel.TEXT_RETRIEVAL,
            constraints=_constraints_view(parsed),
            requirements=(Requirement(RequirementKind.TEXT_SUPPORT, parsed.query, True),),
            items=(EvidenceItem(uuid4(), SourceType.NARRATIVE, (fragment,)),),
            answer_slots=(),
            ranking=RankingRecord(
                1,
                0,
                1,
                1,
                1,
                0,
                "rerank",
                "rerank",
                manager.rerank_model,
                config_ref=calibration_config,
                calibration_ref="integration-fixture",
            ),
        )

    monkeypatch.setattr(retrieve, "run_evidence_retrieval", retrieval)
    calls = []

    async def provider(_, url, *, headers, json):
        content = json["messages"][1]["content"]
        calls.append(content)
        if len(calls) == 1:
            assert DISCLOSURE in content
            payload = {
                "ids": ["quote-0-0"],
                "complete": True,
                "missing": [],
                "support": [{"id": "quote-0-0", "quote": DISCLOSURE}],
            }
        elif len(calls) == 2:
            payload = draft_payload()
            payload["claims"][0]["text_template"] = "营业收入增长主要来自现有产品需求走强。"
        else:
            assert len(calls) == 3 and "现有产品需求走强" in content
            payload = verification_payload()
            payload["claims"][0]["status"] = decision
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": dumps(payload, ensure_ascii=False)},
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 30},
            },
        )

    turns = f"{path}/turns"
    for version, question in enumerate(("Upload Test Inc. 2025年合并营业收入是多少", "那同比呢")):
        first = await client.post(turns, json=intent(question, version=version))
        assert first.status_code == 200, first.text
        assert first.json()["data"]["sufficiency"] == "sufficient"
    with monkeypatch.context() as patch:
        # Preserve real reservation and settlement; only the supplier response is simulated.
        original_post = httpx.AsyncClient.post

        async def post(sender, url, **kwargs):
            if url == manager.llm_base_url.rstrip("/") + "/chat/completions":
                return await provider(sender, url, **kwargs)
            return await original_post(sender, url, **kwargs)

        patch.setattr(httpx.AsyncClient, "post", post)
        followup = intent("为什么增长？", version=2)
        response = await client.post(turns, json=followup)
        assert response.status_code == 200, response.text
        turn = response.json()["data"]
        again = await client.post(turns, json=followup)
        assert again.status_code == 200 and again.json()["data"] == turn

    if decision == "supported":
        assert turn["sufficiency"] == "sufficient", turn
        assert turn["answer"]["analysis"]["complete"]
        assert "公司披露：营业收入增长主要来自现有产品需求走强" in turn["answer"]["answer"]
        assert any(c["quote"] == DISCLOSURE for c in turn["answer"]["citations"])
    else:
        assert turn["sufficiency"] == "insufficient"
        assert turn["answer"]["reason"] == "growth_disclosure_unqualified"
        assert "需求走强" not in turn["answer"]["answer"]

    traces = [
        record.requirement_diagnostics
        for record in caplog.records
        if record.name == "app.answer.requirement_diagnostics"
    ]
    if diagnostics_enabled:
        (receipt,) = traces
        assert (
            receipt["stage"]
            == {
                "supported": "joint_validation",
                "unknown": "semantic_verification",
                "stale_calibration": "disclosure_setup",
            }[decision]
        )
        assert receipt["joint_complete"] == (decision == "supported")
        assert DISCLOSURE not in dumps(receipt)
    else:
        assert not traces
    assert "requirement_diagnostics" not in dumps(turn)

    async with factory() as db:
        recorded = list(await db.scalars(select(ProductModelCall)))
    if decision == "stale_calibration":
        assert not disclosure_queries and not calls and not recorded
    else:
        assert len(disclosure_queries) == 1 and len(calls) == len(recorded) == 3
        assert {call.conversation_step for call in recorded} == {
            "quote_selection",
            "answer_generation",
            "answer_verification",
        }
        assert all(
            call.conversation_turn_id == UUID(turn["turn_id"])
            and call.state == "provider_succeeded"
            for call in recorded
        )


async def test_a_share_profile_uses_one_metered_intent_per_entry_and_rechecks_scope(
    product, monkeypatch
):
    client, factory, path, doc_id, visible, app = product
    manager = app.state.config
    async with factory() as db, db.begin():
        # Synthetic profile metadata for this wiring test. Keep the original USD
        # facts, so a qualified intent must still fail CNY evidence admission.
        document = await db.get(Document, doc_id)
        document.source_kind = SourceKind.NATIVE_PDF
        job = await db.scalar(select(FactProductionJob).where(FactProductionJob.doc_id == doc_id))
        db.add(EntityIdentifier(namespace="cn-szse", value="000001", entity_id=job.entity_id))
        await db.flush()
        job.entity_namespace, job.entity_value = "cn-szse", "000001"
        profile = AShareProfile(
            policy_version="fixture",
            hybrid_intent_enabled=True,
            metric_codes={"total_assets"},
            reports=(
                AShareReport(
                    doc_id=doc_id,
                    sha256=document.file_hash,
                    source_version=document.version,
                    parser_version=__version__,
                    locator_version=LOCATOR_VERSION,
                    entity_id=job.entity_id,
                    exchange_namespace="cn-szse",
                    ticker="000001",
                    fiscal_year=2025,
                    official_report_ref="test-annual",
                    nonfinancial_industry_ref="test-industry",
                ),
            ),
        )

    config = manager.file.ingest
    config.product_models_enabled = True
    config.product_billing_reference = "fixture"
    config.product_llm_input_price_per_million = 1
    config.product_llm_output_price_per_million = 1
    config.indexing_total_budget = 1
    manager.file.answer_synthesis = AnswerSynthesisSection(
        model=manager.llm_model,
        provider=manager.llm_base_url,
        billing_reference="fixture",
        request_budget_cny="0.25",
        a_share_profile=profile,
    )
    observed = []
    run_retrieval = retrieve.run_evidence_retrieval

    async def retrieval(deps, *, parsed=None, **kwargs):
        assert parsed.sources["metric_code"] is ResolutionSource.MODEL_CANDIDATE
        assert parsed.constraints.currency == "CNY"
        assert parsed.constraints.allowed_doc_ids == {doc_id}
        kwargs["structured_only"] = True
        return await run_retrieval(deps, parsed=parsed, **kwargs)

    monkeypatch.setattr(retrieve, "run_evidence_retrieval", retrieval)
    original_post = httpx.AsyncClient.post

    async def post(sender, url, **kwargs):
        if url == manager.llm_base_url.rstrip("/") + "/chat/completions":
            observed.append(kwargs["json"]["messages"][1]["content"])
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "choices": [
                        {"finish_reason": "stop", "message": {"content": '{"candidate":"M1"}'}}
                    ],
                    "usage": {"prompt_tokens": 30, "completion_tokens": 10},
                },
            )
        assert url.startswith("/"), f"Unexpected provider call {url}"
        return await original_post(sender, url, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    question = EXPRESSION.replace("2024", "2025")
    body = {"query": question, "allowed_doc_ids": [str(doc_id)]}
    answer = await client.post("/api/v1/answers", json=body)
    assert answer.status_code == 200, answer.text
    assert not answer.json()["data"]["evidence"]["answer_slots"]
    turns = f"{path}/turns"
    payload = intent(question)
    result = await client.post(turns, json=payload)
    assert result.status_code == 200, result.text
    assert result.json()["data"]["sufficiency"] == "insufficient"
    repeated = await client.post(turns, json=payload)
    assert repeated.json() == result.json()

    joint = intent(
        f"{question}？并请同一份年报中说明资产计量方法和适用条件",
        version=1,
    )
    joined = await client.post(turns, json=joint)
    assert joined.status_code == 200, joined.text
    assert (
        joined.json()["data"]["answer"]["analysis"]["reason_code"]
        == "composite_numeric_unavailable"
    )

    async with factory() as db, db.begin():
        await db.execute(
            text("UPDATE conversation_sessions SET context = jsonb_strip_nulls(context)")
        )
    out_of_scope = intent("2025年第一季度资产总计是多少", version=2)
    rejected = await client.post(turns, json=out_of_scope)
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["data"]["reason"] == "unsupported_profile"
    visible["alice"].clear()
    assert (await client.post("/api/v1/answers", json=body)).status_code == 403
    assert len(observed) == 3
    async with factory() as db:
        calls = list(
            await db.scalars(select(ProductModelCall).order_by(ProductModelCall.created_at))
        )
    assert [call.role for call in calls] == ["intent_parsing"] * 3
    assert [call.conversation_step for call in calls] == [None, "intent_parsing", "intent_parsing"]
    assert all(call.state == "provider_succeeded" for call in calls)


async def test_oversized_snapshot_is_never_published(product):
    client, factory, path, _, _, app = product
    app.state.config.file.conversations.max_snapshot_bytes = 1024
    body = intent("Upload Test Inc. 2025年合并营业收入是多少")
    response = await client.post(f"{path}/turns", json=body)
    assert response.status_code == 413, response.text
    turn_id = response.json()["details"]["turn_id"]
    saved = (await client.get(f"{path}/turns/{turn_id}")).json()["data"]
    assert saved["execution_status"] == "failed" and saved["reason"] == "snapshot_too_large"
    assert saved["answer"] is None
    async with factory() as db:
        row = await db.get(ConversationTurn, UUID(turn_id))
        assert row.answer_snapshot is None and row.evidence_snapshot is None


async def test_oversized_unanswered_turn_retains_diagnostics(product, monkeypatch):
    client, _, path, _, _, app = product
    run_turn = conversations._run_turn

    async def unanswered(*args, **kwargs):
        answer = await run_turn(*args, **kwargs)
        bundle = answer["evidence"]
        bundle["items"] *= 15
        bundle["answer_slots"] = []
        bundle["sufficiency"] = "insufficient"
        bundle["gaps"] = ["原格不足"]
        answer["sufficiency"] = "insufficient"
        answer["answer"] = "证据不足"
        answer["citations"] = []
        answer["sources"] = []
        answer["segments"] = []
        app.state.config.file.conversations.max_snapshot_bytes = 8192
        assert len(dumps(answer, ensure_ascii=False).encode()) > 8192
        return answer

    monkeypatch.setattr(conversations, "_run_turn", unanswered)
    response = await client.post(
        f"{path}/turns", json=intent("Upload Test Inc. 2025年合并营业收入是多少")
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["execution_status"] == "completed" and result["sufficiency"] == "insufficient"
    bundle = result["answer"]["evidence"]
    assert bundle["items"] == bundle["answer_slots"] == []
    assert bundle["gaps"] == ["原格不足"]


async def test_optional_answer_view_yields_to_snapshot_capacity(product, monkeypatch):
    client, _, path, _, _, app = product
    app.state.config.file.answer_presentation.v2_enabled = True
    run_turn = conversations._run_turn

    async def fit_base_answer(*args, **kwargs):
        answer = await run_turn(*args, **kwargs)
        app.state.config.file.conversations.max_snapshot_bytes = len(
            dumps(answer, ensure_ascii=False).encode()
        )
        return answer

    monkeypatch.setattr(conversations, "_run_turn", fit_base_answer)
    response = await client.post(
        f"{path}/turns",
        json=intent("Upload Test Inc. 2025年合并营业收入是多少"),
        headers={"X-FinTrace-Answer-View": "1"},
    )
    assert response.status_code == 200, response.text
    answer = response.json()["data"]["answer"]
    assert answer["answer_mode"] == "deterministic" and "answer_view" not in answer

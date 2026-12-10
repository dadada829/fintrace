"""Opt-in numeric acceptance against frozen official annual report bytes."""

import asyncio
import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from uuid import UUID

import httpx
import pymupdf
import pytest
from sqlalchemy import func, select

from app.api import product_access
from app.api.product_access import allowed_documents
from app.api.routers.conversations import ConversationHistoryRuntime
from app.config.models import IngestSection
from app.conversations.materials import current_sources, load_selected
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Fact
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Table, TableCell
from app.db.models.jobs import IngestJob
from app.embed.client import EmbeddingClient
from app.facts.issuer import IssuerIdentity
from app.facts.production import FactProductionRuntime, get_job
from app.ingest.jobs import IngestRuntime, submit_job
from tests import adr0079_episode_schema, adr0079_storage
from tests.test_adr0079_episodes import _schema
from tests.test_adr0079_publication_authority import _install_authority
from tests.test_conversation_answer_integration import install_numeric_schema, intent
from tests.test_conversation_api_integration import ALICE, COLLECTION, build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration
ROOT = Path(__file__).parents[2]
REFERENCE = ROOT / "docs/evaluation/answer/conversation-v1/references.json"
SAMPLES = json.loads(REFERENCE.read_text(encoding="utf-8"))
TWO_REPORTS = ROOT / "scripts/fixtures/p7_annual_cold_reference.json"


async def prepare_report(factory, ingest, facts, source, reference, issuer):
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == reference["sha256"]
    job = await submit_job(
        factory, data=raw, filename=source.name, embed=False, trace_id="conversation-acceptance"
    )
    await ingest.run(job.job_id)
    async with factory() as db:
        done = await db.get(IngestJob, job.job_id)
        assert done.doc_id is not None, done.error
        assert done.progress.get("facts"), done.progress
    confirmed = False
    async with asyncio.timeout(180):
        while True:
            fact_job = await get_job(factory, UUID(done.progress["facts"]["job_id"]))
            if fact_job.status == "awaiting_entity" and not confirmed:
                await facts.confirm(
                    fact_job.job_id,
                    issuer,
                    actor="conversation-acceptance",
                    reason="SHA-256 and issuer checked against the registered report cover",
                )
                confirmed = True
                continue
            if fact_job.status not in {"pending", "running"}:
                break
            await asyncio.sleep(0.1)
    assert fact_job.status == "succeeded", (fact_job.reason, fact_job.error)
    return done.doc_id, confirmed


async def checked_case_context(factory, doc_ids):
    async with factory() as db:
        sources = await current_sources(db, set(doc_ids))
        metadata = await load_selected(db, sources)
        scoped = await db.execute(
            select(
                Table.doc_id,
                Fact.metric_code,
                Fact.period_start,
                Fact.period_end,
                Fact.period_precision,
                Fact.scope,
                Fact.currency,
                Fact.value_num,
                Fact.scale,
            )
            .select_from(Fact)
            .join(TableCell, TableCell.cell_id == Fact.source_cell_id)
            .join(Table, Table.table_id == TableCell.table_id)
            .where(
                Table.doc_id.in_(doc_ids),
                Fact.superseded_by.is_(None),
                Fact.metric_code.in_(["total_revenue", "cfo_operating"]),
            )
            .order_by(Fact.metric_code, Fact.period_end)
        )
        return {
            "calendar": [(str(doc.source.doc_id), doc.calendar_year_end) for doc in metadata],
            "facts": [tuple(row) for row in scoped],
        }


@pytest.mark.parametrize("case", SAMPLES, ids=[item["issuer"] for item in SAMPLES])
async def test_conversation_numeric_acceptance_on_public_reports(
    case,
    conversation_factory,  # noqa: F811
    monkeypatch,
):
    raw_root = os.environ.get("FINTRACE_CONVERSATION_REPORTS")
    if not raw_root:
        pytest.skip("set FINTRACE_CONVERSATION_REPORTS to the frozen source directory")
    source = Path(raw_root) / case["filename"]
    factory = conversation_factory
    await install_numeric_schema(factory)
    facts = FactProductionRuntime(factory)
    embedding = EmbeddingClient(base_url="", api_key="", model="offline")
    ingest = IngestRuntime(factory, IngestSection(ocr_enabled=False), embedding, facts=facts)
    app, visible = build_app(monkeypatch, factory=factory)
    app.state.resources = SimpleNamespace(engine=factory.kw["bind"], embedding=None, rerank=None)
    try:
        issuer = IssuerIdentity(case["namespace"], case["issuer"], case["company"])
        doc_id, confirmed = await prepare_report(factory, ingest, facts, source, case, issuer)
        bound = {doc_id: case}
        if prior := case.get("prior"):
            prior_id, _ = await prepare_report(
                factory, ingest, facts, Path(raw_root) / prior["filename"], prior, issuer
            )
            bound[prior_id] = prior
        visible["alice"].update(bound)
        diagnostics = await checked_case_context(factory, bound.keys())
        print(json.dumps({"issuer": case["issuer"], **diagnostics}, default=str), flush=True)  # noqa: T201
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://fixture",
            headers=ALICE,
        ) as client:
            start = await client.post(
                COLLECTION, json={"selected_doc_ids": [str(doc) for doc in bound]}
            )
            assert start.status_code == 201, start.text
            url = f"{COLLECTION}/{start.json()['data']['session_id']}/turns"
            current, base = Decimal(case["current"]), Decimal(case["base"])
            table = [
                (f"{case['issuer']}的2024年合并营业收入是多少？", current, case["revenue_page"]),
                ("那同比增长额呢？", current - base, case["revenue_page"]),
                ("为什么增长？", current - base, case["revenue_page"]),
                ("经营现金流呢？", Decimal(case["cash"]), case["cash_page"]),
                ("2023年营业收入呢？", base, case["revenue_page"]),
            ]
            if case["role"] == "development":
                # ADR-0077 specifies three turns for the BOE development example.
                table = table[:3]
            results = []
            for index, (question, expected, expected_page) in enumerate(table):
                began = monotonic()
                response = await client.post(url, json=intent(question, version=index))
                elapsed = monotonic() - began
                assert response.status_code == 200, response.text[:1200]
                assert elapsed < app.state.config.file.http.request_timeout_s
                turn = response.json()["data"]
                assert turn["sufficiency"] == ("insufficient" if index == 2 else "sufficient"), (
                    question,
                    turn.get("reason"),
                    turn.get("clarification"),
                    (turn.get("answer") or {}).get("gaps"),
                )
                answer = turn["answer"]
                slots = answer["evidence"]["answer_slots"]
                assert len(slots) == 1 and slots[0]["currency"] == "CNY"
                value = Decimal(slots[0]["value"]) * slots[0]["scale"]
                assert value == expected, (question, value, expected)
                expected_citations = {(case["sha256"], expected_page)}
                if index in {1, 2, 4} and prior:
                    expected_citations.add((prior["sha256"], prior["revenue_page"]))
                actual_citations = {
                    (fragment["document_hash"], locator["page_no"])
                    for fragment in answer["citations"]
                    for locator in fragment["locators"]
                    if fragment["doc_id"] in {str(doc) for doc in bound}
                }
                assert expected_citations & actual_citations, (question, expected_citations)
                if index in {1, 2}:
                    observed_inputs = {}
                    for item in answer["evidence"]["items"]:
                        if item["source_type"] != "fact" or item["metric_code"] != "total_revenue":
                            continue
                        assert item["scope"] == "consolidated" and item["currency"] == "CNY"
                        observed_inputs[item["period_end"]] = (
                            Decimal(item["value"]) * item["scale"],
                            {
                                (fragment["document_hash"], point["page_no"])
                                for fragment in item["source_fragments"]
                                for point in fragment["locators"]
                            },
                        )
                    current_input = observed_inputs["2024-12-31"]
                    prior_input = observed_inputs["2023-12-31"]
                    assert current_input[0] == current and prior_input[0] == base
                    assert (case["sha256"], case["revenue_page"]) in current_input[1]
                    assert expected_citations & prior_input[1]
                if index == 2:
                    expected_reason = (
                        "growth_disclosure_unqualified"
                        if current > base
                        else "growth_premise_unconfirmed"
                    )
                    assert answer["reason"] == expected_reason
                results.append({"value": str(value), "latency_ms": round(elapsed * 1000)})
            receipt = {"issuer": case["issuer"], "confirmed": confirmed, "results": results}
            print(json.dumps(receipt, ensure_ascii=False), flush=True)  # noqa: T201
        async with factory() as db:
            assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0
    finally:
        await ingest.close()
        await facts.close()


def check_revenue_cells(answer, *, case, source, doc_id, entity_id, yoy):
    evidence = answer["evidence"]
    (slot,) = evidence["answer_slots"]
    current = Decimal(case["revenue"].replace(",", ""))
    value = Decimal(slot["value"]) * slot["scale"]
    expected = {"2024-12-31": case["revenue"]}
    if yoy:
        assert slot["source_type"] == "calc" and slot["unit"] == "ratio"
        assert (value * 100).quantize(Decimal("0.01")) == Decimal(case["yoy_percent"])
        expected["2023-12-31"] = case["prior_revenue"]
    else:
        assert slot["source_type"] == "fact" and slot["currency"] == "CNY"
        assert value == current

    facts = [item for item in evidence["items"] if item["source_type"] == "fact"]
    assert len(facts) == len(expected)
    assert {item["period_end"] for item in facts} == set(expected)
    assert answer["citations"]
    assert {fragment["doc_id"] for fragment in answer["citations"]} == {str(doc_id)}
    cited_locators = [point for citation in answer["citations"] for point in citation["locators"]]
    with pymupdf.open(source) as pdf:
        page = pdf[case["page"] - 1]
        for item in facts:
            assert item["entity_id"] == str(entity_id)
            assert item["period_start"] == f"{item['period_end'][:4]}-01-01"
            assert (item["metric_code"], item["scope"], item["currency"]) == (
                "total_revenue",
                "consolidated",
                "CNY",
            )
            amount = expected[item["period_end"]]
            assert Decimal(item["value"]) * item["scale"] == Decimal(amount.replace(",", ""))
            fragments = item["source_fragments"]
            for fragment in fragments:
                assert fragment["doc_id"] == str(doc_id)
                assert fragment["document_hash"] == case["review"]["sha256"]
                assert fragment["source_version"] == case["review"]["source_version"]
            points = [
                point
                for fragment in fragments
                for point in fragment["locators"]
                if point in cited_locators
                and point["page_no"] == case["page"]
                and point["bbox"]
                and all(point[key] is not None for key in ("table_ordinal", "row_idx", "col_idx"))
            ]
            texts = [page.get_textbox(pymupdf.Rect(point["bbox"])).split() for point in points]
            assert any(set(words) == {amount} for words in texts), (
                source.name,
                item["period_end"],
                amount,
                points,
                texts,
            )


async def test_g4_two_public_reports_one_conversation(conversation_factory, monkeypatch):  # noqa: F811
    raw_root = os.environ.get("FINTRACE_G4_REPORTS")
    if not raw_root:
        pytest.skip("set FINTRACE_G4_REPORTS to the frozen Opple and Flyco source directory")
    cases = json.loads(TWO_REPORTS.read_text(encoding="utf-8"))
    factory = conversation_factory
    await install_numeric_schema(factory)
    await _schema(factory, adr0079_storage.upgrade)
    await _schema(factory, adr0079_episode_schema.upgrade)
    facts = FactProductionRuntime(factory)
    embedding = EmbeddingClient(base_url="", api_key="", model="offline")
    ingest = IngestRuntime(factory, IngestSection(ocr_enabled=False), embedding, facts=facts)
    app, _ = build_app(monkeypatch, factory=factory)
    monkeypatch.setattr(product_access, "allowed_documents", allowed_documents)
    app.state.resources = SimpleNamespace(engine=factory.kw["bind"], embedding=None, rerank=None)
    app.state.conversation_history = ConversationHistoryRuntime(model_parsing=False)
    app.state.config.file.ingest.product_max_questions = 10
    reports = {}
    try:
        for key, case in cases.items():
            review = case["review"]
            ticker = review["ticker"]
            source = Path(raw_root) / f"{ticker}-{review['fiscal_year']}.pdf"
            issuer = IssuerIdentity(review["exchange_namespace"], ticker, review["issuer_name"])
            doc_id, _ = await prepare_report(factory, ingest, facts, source, review, issuer)
            _, revoke = await _install_authority(factory, doc_id, "upload", None)
            async with factory() as db:
                entity_id = await db.scalar(
                    select(FactProductionJob.entity_id).where(FactProductionJob.doc_id == doc_id)
                )
            assert entity_id is not None
            reports[key] = (source, doc_id, entity_id, revoke)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture", headers=ALICE
        ) as client:
            start = await client.post(
                COLLECTION,
                json={"selected_doc_ids": [str(report[1]) for report in reports.values()]},
            )
            assert start.status_code == 201, start.text
            url = f"{COLLECTION}/{start.json()['data']['session_id']}/turns"
            dialogue = (
                ("欧普照明2024年合并营业收入是多少？", "opple-2024", False),
                ("飞科电器2024年合并营业收入是多少？", "flyco-2024", False),
                ("那同比呢？", "flyco-2024", True),
                ("回到第一家公司", "opple-2024", False),
            )
            for version, (question, key, yoy) in enumerate(dialogue):
                body = intent(question, version=version)
                response = await client.post(url, json=body)
                assert response.status_code == 200, response.text
                turn = response.json()["data"]
                assert turn["context_version"] == version + 1
                assert turn["sufficiency"] == "sufficient", (
                    question,
                    turn["reason"],
                    turn["clarification"],
                    (turn["answer"] or {}).get("gaps"),
                )
                source, doc_id, entity_id, _ = reports[key]
                check_revenue_cells(
                    turn["answer"],
                    case=cases[key],
                    source=source,
                    doc_id=doc_id,
                    entity_id=entity_id,
                    yoy=yoy,
                )
            turn_url = f"{url}/{turn['turn_id']}"
            saved = await client.get(turn_url)
            replay = await client.post(url, json=body)
            assert saved.status_code == replay.status_code == 200
            assert saved.json()["data"] == replay.json()["data"] == turn

            ambiguous = await client.post(url, json=intent("2024年合并营业收入是多少？", version=4))
            assert ambiguous.status_code == 200, ambiguous.text
            unresolved = ambiguous.json()["data"]
            assert unresolved["answer"] is None
            assert unresolved["clarification"]["reason"] == "choose_entity"
            assert set(unresolved["clarification"]["entity_options"]) == {
                str(report[2]) for report in reports.values()
            }
            assert {
                choice["entity_id"]: choice["name"]
                for choice in unresolved["clarification"]["entity_choices"]
            } == {
                str(report[2]): cases[key]["review"]["issuer_name"]
                for key, report in reports.items()
            }
            choice = next(
                item
                for item in unresolved["clarification"]["entity_choices"]
                if item["entity_id"] == str(reports["flyco-2024"][2])
            )
            continued = await client.post(
                url,
                json={
                    **intent(choice["name"], version=5),
                    "clarification": {
                        "clarification_of_turn_id": unresolved["turn_id"],
                        "answer": choice["entity_id"],
                    },
                },
            )
            assert continued.status_code == 200, continued.text
            resolved = continued.json()["data"]
            assert resolved["sufficiency"] == "sufficient", resolved
            source, doc_id, entity_id, _ = reports["flyco-2024"]
            check_revenue_cells(
                resolved["answer"],
                case=cases["flyco-2024"],
                source=source,
                doc_id=doc_id,
                entity_id=entity_id,
                yoy=False,
            )

            recall = await client.post(
                url, json=intent("前面讨论过的2024年合并营业收入", version=6)
            )
            assert recall.status_code == 200, recall.text
            recall_turn = recall.json()["data"]
            assert recall_turn["answer"] is None
            assert recall_turn["clarification"]["reason"] == "choose_history_entity", recall_turn
            assert (
                recall_turn["clarification"]["entity_choices"]
                == unresolved["clarification"]["entity_choices"]
            )
            source, doc_id, entity_id, _ = reports["opple-2024"]
            recall_reply = {
                **intent(cases["opple-2024"]["review"]["issuer_name"], version=7),
                "clarification": {
                    "clarification_of_turn_id": recall_turn["turn_id"],
                    "answer": str(entity_id),
                },
            }
            recalled = await client.post(url, json=recall_reply)
            assert recalled.status_code == 200, recalled.text
            recalled_turn = recalled.json()["data"]
            assert recalled_turn["sufficiency"] == "sufficient", recalled_turn
            check_revenue_cells(
                recalled_turn["answer"],
                case=cases["opple-2024"],
                source=source,
                doc_id=doc_id,
                entity_id=entity_id,
                yoy=False,
            )
            replay = await client.post(url, json=recall_reply)
            assert replay.status_code == 200 and replay.json()["data"] == recalled_turn

            switch = await client.post(url, json=intent("回到第二家公司", version=8))
            assert switch.status_code == 200, switch.text
            topic_turn = switch.json()["data"]
            assert topic_turn["answer"] is None
            choices = topic_turn["clarification"]["answer_options"]
            assert len(choices) == 2, topic_turn["clarification"]
            (comparison,) = [choice for choice in choices if "同比增长率" in choice]
            assert all("营业收入" in choice for choice in choices)
            topic_reply = {
                **intent(comparison, version=9),
                "clarification": {
                    "clarification_of_turn_id": topic_turn["turn_id"],
                    "answer": comparison,
                },
            }
            selected_topic = await client.post(url, json=topic_reply)
            assert selected_topic.status_code == 200, selected_topic.text
            compared = selected_topic.json()["data"]
            assert compared["sufficiency"] == "sufficient", compared
            source, doc_id, entity_id, _ = reports["flyco-2024"]
            check_revenue_cells(
                compared["answer"],
                case=cases["flyco-2024"],
                source=source,
                doc_id=doc_id,
                entity_id=entity_id,
                yoy=True,
            )
            replay = await client.post(url, json=topic_reply)
            assert replay.status_code == 200 and replay.json()["data"] == compared

            async with factory.begin() as db:
                await db.execute(reports["opple-2024"][3])
            hidden = await client.get(turn_url)
            replay = await client.post(url, json=body)
            for result in (hidden, replay):
                assert result.status_code == 200, result.text
                withdrawn = result.json()["data"]
                assert withdrawn["content_hidden"] and withdrawn["answer"] is None
            for clarification_turn in (unresolved, recall_turn, topic_turn):
                revoked = await client.get(f"{url}/{clarification_turn['turn_id']}")
                assert revoked.status_code == 200, revoked.text
                hidden_choices = revoked.json()["data"]
                assert hidden_choices["content_hidden"] and hidden_choices["clarification"] is None
            denied = await client.post(url, json=intent("继续第一个问题", version=10))
            assert denied.status_code == 403, denied.text
        async with factory() as db:
            assert await db.scalar(select(func.count()).select_from(ProductModelCall)) == 0
    finally:
        await ingest.close()
        await facts.close()
        await _schema(factory, adr0079_episode_schema.downgrade)
        await _schema(factory, adr0079_storage.downgrade)

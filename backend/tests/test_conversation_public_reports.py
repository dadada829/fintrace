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
import pytest
from sqlalchemy import func, select

from app.config.models import IngestSection
from app.conversations.materials import current_sources, load_selected
from app.db.models.facts import Fact
from app.db.models.index_jobs import ProductModelCall
from app.db.models.ingest import Table, TableCell
from app.db.models.jobs import IngestJob
from app.embed.client import EmbeddingClient
from app.facts.issuer import IssuerIdentity
from app.facts.production import FactProductionRuntime, get_job
from app.ingest.jobs import IngestRuntime, submit_job
from tests.test_conversation_answer_integration import install_numeric_schema, intent
from tests.test_conversation_api_integration import ALICE, COLLECTION, build_app
from tests.test_conversation_repository import conversation_factory  # noqa: F401

pytestmark = pytest.mark.integration
REFERENCE = Path(__file__).parents[2] / "docs/evaluation/answer/conversation-v1/references.json"
SAMPLES = json.loads(REFERENCE.read_text(encoding="utf-8"))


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

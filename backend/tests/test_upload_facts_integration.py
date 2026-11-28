"""仅在显式登记的新独立库测试上传、事实、确认、恢复及迁移；不碰默认库。"""

import asyncio
import hashlib
import json
import os
import re
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.middleware.errors import register_exception_handlers
from app.api.routers import documents, fact_production
from app.config.models import IngestSection
from app.db.models import Base
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.facts import Entity, Fact, XbrlFact
from app.db.models.ingest import Table, TableCell
from app.db.models.jobs import IngestJob
from app.embed.client import EmbeddingClient
from app.errors import RunStateConflictError
from app.facts.issuer import IssuerIdentity
from app.facts.models import PeriodType, Scope
from app.facts.official_reference import OfficialReferenceManifest
from app.facts.production import FactProductionRuntime, get_job, job_info
from app.facts.validation import OfficialObservation
from app.facts.xbrl import store_xbrl_observations
from app.ingest.jobs import IngestRuntime, submit_job

pytestmark = pytest.mark.integration


def annual(*, cik="1234567", with_identity=True, extra="", currency=True):
    identity = (
        (
            f'<ix:nonNumeric name="dei:EntityCentralIndexKey">{cik}</ix:nonNumeric>'
            '<ix:nonNumeric name="dei:EntityRegistrantName">Upload Test Inc.</ix:nonNumeric>'
        )
        if with_identity
        else ""
    )
    return (
        '<html xmlns:dei="http://xbrl.sec.gov/dei/2025" '
        'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"><body>'
        + identity
        + "<h2>CONSOLIDATED STATEMENTS OF OPERATIONS</h2><p>(in millions)</p>"
        "<table><tr><th>" + ("USD in millions" if currency else "in millions") + "</th>"
        "<th>Year Ended December 31, 2025</th>"
        "<th>Year Ended December 31, 2024</th></tr>"
        "<tr><td>Total revenue</td><td>100</td><td>90</td></tr>"
        "<tr><td>Cost of revenue</td><td>40</td><td>35</td></tr>"
        "<tr><td>Gross profit</td><td>60</td><td>55</td></tr></table>" + extra + "</body></html>"
    ).encode()


@pytest_asyncio.fixture
async def factory():
    path = os.environ.get("FINTRACE_UPLOAD_FACTS_RESOURCES")
    if not path:
        pytest.skip("需要显式登记的独立上传事实测试库，不回落默认库")
    resources = json.loads(await asyncio.to_thread(Path(path).read_bytes))
    admin_url, app_url = make_url(resources["admin_url"]), make_url(resources["app_url"])
    database = resources["database"]
    role = resources["app_role"]
    assert re.fullmatch(r"fintrace_upload_facts_[0-9a-f]{12}", database)
    assert admin_url.database == app_url.database == database
    assert re.fullmatch(r"ft_upload_app_[0-9a-f]{12}", role)
    assert app_url.username == role
    schema = "upload_facts_" + uuid.uuid4().hex
    admin = create_engine(admin_url)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
        Base.metadata.create_all(connection, checkfirst=False)
        connection.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{role}"'))
        connection.execute(
            text(
                f'GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA "{schema}" TO "{role}"'
            )
        )
        connection.execute(
            text(f'GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA "{schema}" TO "{role}"')
        )
    engine = create_async_engine(
        app_url, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    try:
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()

        def cleanup():
            with admin.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            admin.dispose()

        await asyncio.to_thread(cleanup)


async def upload(factory, raw, *, embed=False, embedding=None, facts=None):
    if facts is None:
        facts = FactProductionRuntime(factory)
    embedding = embedding or EmbeddingClient(base_url="", api_key="", model="test")
    ingest = IngestRuntime(factory, IngestSection(ocr_enabled=False), embedding, facts=facts)
    try:
        job = await submit_job(
            factory, data=raw, filename="annual.htm", embed=embed, trace_id="upload-facts-test"
        )
        await ingest.run(job.job_id)
        async with factory() as session:
            stored = await session.get(IngestJob, job.job_id)
            assert stored.doc_id is not None
            fact_id = uuid.UUID(stored.progress["facts"]["job_id"])
        async with asyncio.timeout(30):
            while True:
                produced = await get_job(factory, fact_id)
                if produced.status not in {"pending", "running"}:
                    break
                await asyncio.sleep(0.02)
        return ingest, facts, stored, produced
    except BaseException:
        await ingest.close()
        await facts.close()
        raise


async def count_document_facts(factory, doc_id):
    async with factory() as session:
        return await session.scalar(
            select(func.count())
            .select_from(Fact)
            .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
            .join(Table, TableCell.table_id == Table.table_id)
            .where(Table.doc_id == doc_id)
        )


async def test_official_observations_preserve_disagreement_and_deduplicate_replay(factory):
    async with factory() as session, session.begin():
        entity = Entity(name="Official observation disagreement")
        session.add(entity)
        await session.flush()
        observations = [
            OfficialObservation(
                "net_income",
                Decimal(value),
                "USD",
                date(2025, 12, 31),
                date(2025, 1, 1),
                Scope.CONSOLIDATED,
                PeriodType.DURATION,
                "1234567",
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0001234567.json",
                "NetIncomeLoss",
                "0001234567-26-000001",
            )
            for value in (100, 120, 100)
        ]
        assert (
            await store_xbrl_observations(
                session, entity_id=entity.entity_id, observations=observations
            )
            == 2
        )
        assert (
            await store_xbrl_observations(
                session, entity_id=entity.entity_id, observations=observations
            )
            == 0
        )
        values = (await session.scalars(select(XbrlFact.value_num))).all()
        assert sorted(values) == [Decimal(100), Decimal(120)]


async def test_upload_auto_registers_and_produces_source_bound_facts(factory):
    ingest, facts, document_job, result = await upload(factory, annual())
    try:
        assert document_job.status.value == "succeeded"
        assert result.status == "succeeded", job_info(result)
        assert result.entity_value == "1234567"
        assert result.result["commit"]["written"] > 0
        async with factory() as session:
            rows = (await session.scalars(select(Fact))).all()
            assert len(rows) == 6
            assert {f.xbrl_agreement for f in rows} == {"no_data"}
            assert all(f.source_cell_id is not None and f.source_chunk_id is not None for f in rows)
            assert (await session.scalar(select(func.count()).select_from(EntityIdentifier))) == 1
    finally:
        await ingest.close()
        await facts.close()


async def test_unidentified_upload_preserves_document_then_confirm_auto_resumes(factory):
    ingest, facts, document_job, result = await upload(factory, annual(with_identity=False))
    try:
        assert result.status == "awaiting_entity"
        assert await count_document_facts(factory, document_job.doc_id) == 0
        await facts.confirm(
            result.job_id,
            IssuerIdentity("sec-cik", "1234567", "Upload Test Inc."),
            actor="test-reviewer",
            reason="核对原文确认发行主体",
        )
        for _ in range(100):
            result = await get_job(factory, result.job_id)
            if result.status == "succeeded":
                break
            await asyncio.sleep(0.02)
        assert result.status == "succeeded", job_info(result)
        assert result.confirmation["actor_declaration"] == "test-reviewer"
        assert await count_document_facts(factory, document_job.doc_id) == 6
    finally:
        await ingest.close()
        await facts.close()


async def test_duplicate_upload_and_parallel_run_do_not_duplicate_facts(factory):
    ingest, facts, document_job, result = await upload(factory, annual())
    try:
        duplicate = await submit_job(
            factory, data=annual(), filename="renamed.htm", embed=False, trace_id="duplicate"
        )
        await ingest.run(duplicate.job_id)
        await asyncio.gather(facts.run(result.job_id), facts.run(result.job_id))
        assert await count_document_facts(factory, document_job.doc_id) == 6
        async with factory() as session:
            assert await session.scalar(select(func.count()).select_from(FactProductionJob)) == 1
            assert await session.scalar(select(func.count()).select_from(Entity)) == 1
    finally:
        await ingest.close()
        await facts.close()


async def test_fact_failure_rolls_back_and_retries_without_reingesting(factory, monkeypatch):
    import app.facts.production as production

    original = production.run_facts_pipeline

    async def fail_after_pipeline(*args, **kwargs):
        await original(*args, **kwargs)
        raise RuntimeError("injected after writes before commit")

    monkeypatch.setattr(production, "run_facts_pipeline", fail_after_pipeline)
    ingest, facts, document_job, result = await upload(factory, annual())
    try:
        assert document_job.status.value == "succeeded"
        assert result.status == "failed"
        assert await count_document_facts(factory, document_job.doc_id) == 0
        monkeypatch.setattr(production, "run_facts_pipeline", original)
        await facts.retry(result.job_id)
        for _ in range(100):
            result = await get_job(factory, result.job_id)
            if result.status == "succeeded":
                break
            await asyncio.sleep(0.02)
        assert result.status == "succeeded", job_info(result)
        assert result.attempt == 2
        assert await count_document_facts(factory, document_job.doc_id) == 6
    finally:
        await ingest.close()
        await facts.close()


async def test_changed_producer_refuses_resume_and_confirm_cannot_overwrite_cik(factory):
    raw = annual(
        extra='<ix:nonNumeric name="dei:EntityRegistrantName">Conflicting Name Inc.</ix:nonNumeric>'
    )
    ingest, facts, document_job, result = await upload(factory, raw)
    try:
        assert result.status == "awaiting_entity"
        with pytest.raises(RunStateConflictError):
            await facts.confirm(
                result.job_id,
                IssuerIdentity("sec-cik", "789019", "Other"),
                actor="reviewer",
                reason="attempt wrong binding",
            )
        async with factory() as session:
            job = await session.get(FactProductionJob, result.job_id)
            job.status = "pending"
            job.producer_sha256 = "0" * 64
            await session.commit()
        await facts.run(result.job_id)
        result = await get_job(factory, result.job_id)
        assert result.status == "failed"
        assert await count_document_facts(factory, document_job.doc_id) == 0
    finally:
        await ingest.close()
        await facts.close()


async def test_missing_currency_is_a_visible_gap_not_a_guessed_fact(factory):
    ingest, facts, document_job, result = await upload(factory, annual(currency=False))
    try:
        assert result.status == "succeeded"
        assert result.reason == "completed_with_gaps"
        assert result.result["commit"]["gaps"] > 0
        assert await count_document_facts(factory, document_job.doc_id) == 0
    finally:
        await ingest.close()
        await facts.close()


def api_app(ingest, facts):
    app = FastAPI()
    app.state.ingest, app.state.facts = ingest, facts
    register_exception_handlers(app)
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(fact_production.router, prefix="/api/v1")
    return app


async def wait_facts(factory, job_id):
    async with asyncio.timeout(30):
        while True:
            result = await get_job(factory, job_id)
            if result.status not in {"pending", "running"}:
                return result
            await asyncio.sleep(0.02)


async def test_http_upload_status_events_and_idempotent_backfill(factory):
    facts = FactProductionRuntime(factory)
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="test"),
        facts=facts,
    )
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api_app(ingest, facts)), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/documents", files={"file": ("annual.htm", annual(), "text/html")}
            )
            assert response.status_code == 202, response.text
            job_id = response.json()["data"]["job_id"]
            async with asyncio.timeout(30):
                while True:
                    state = (await client.get(f"/api/v1/ingest-jobs/{job_id}")).json()["data"]
                    if state["status"] in {"succeeded", "failed"}:
                        break
                    await asyncio.sleep(0.02)
            assert state["status"] == "succeeded", state
            document_id = state["doc_id"]
            state_response = await client.get(f"/api/v1/documents/{document_id}/fact-production")
            assert state_response.status_code == 200
            fact_id = uuid.UUID(state_response.json()["data"]["job_id"])
            result = await wait_facts(factory, fact_id)
            assert result.status == "succeeded", job_info(result)
            repeated = await client.post(f"/api/v1/documents/{document_id}/fact-production")
            assert repeated.status_code == 202 and repeated.json()["data"]["job_id"] == str(fact_id)
            events = (await client.get(f"/api/v1/fact-production-jobs/{fact_id}/events")).json()[
                "data"
            ]["events"]
            assert [e["event_type"] for e in events] == ["queued", "started", "succeeded"]
            assert [e["event_id"] for e in events] == [1, 2, 3]
            assert await count_document_facts(factory, uuid.UUID(document_id)) == 6
    finally:
        await ingest.close()
        await facts.close()


async def test_historical_targeted_backfill_and_source_drift_rejection(factory):
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="test"),
    )
    facts = FactProductionRuntime(factory)
    try:
        original = await submit_job(
            factory, data=annual(), filename="old.htm", embed=False, trace_id=None
        )
        await ingest.run(original.job_id)
        async with factory() as session:
            original = await session.get(IngestJob, original.job_id)
            doc_id = original.doc_id
        assert await count_document_facts(factory, doc_id) == 0
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api_app(ingest, facts)), base_url="http://test"
        ) as client:
            response = await client.post(f"/api/v1/documents/{doc_id}/fact-production")
            assert response.status_code == 202, response.text
            result = await wait_facts(factory, uuid.UUID(response.json()["data"]["job_id"]))
            assert result.status == "succeeded", job_info(result)
            assert await count_document_facts(factory, doc_id) == 6
            # 另一个旧文档的表口径被改动，补产必须在写入前拒绝。
            other = await submit_job(
                factory, data=annual(cik="2345678"), filename="old2.htm", embed=False, trace_id=None
            )
            await ingest.run(other.job_id)
            async with factory() as session:
                other = await session.get(IngestJob, other.job_id)
                table = await session.scalar(select(Table).where(Table.doc_id == other.doc_id))
                table.currency = "EUR"
                await session.commit()
            rejected = await client.post(f"/api/v1/documents/{other.doc_id}/fact-production")
            assert rejected.status_code == 202, rejected.text
            failed = await wait_facts(factory, uuid.UUID(rejected.json()["data"]["job_id"]))
            assert failed.status == "failed"
            assert failed.reason == "source_or_producer_conflict"
            assert await count_document_facts(factory, other.doc_id) == 0
    finally:
        await ingest.close()
        await facts.close()


async def test_embedding_failure_does_not_block_fact_production(factory):
    class FailedEmbedding(EmbeddingClient):
        async def embed_texts(self, texts):
            raise RuntimeError("test embedding unavailable")

    ingest, facts, document_job, result = await upload(
        factory,
        annual(),
        embed=True,
        embedding=FailedEmbedding(base_url="", api_key="", model="test"),
    )
    try:
        assert document_job.status.value == "failed"
        assert document_job.doc_id is not None
        assert result.status == "succeeded", job_info(result)
        assert await count_document_facts(factory, document_job.doc_id) == 6
    finally:
        await ingest.close()
        await facts.close()


async def test_recovery_claims_abandoned_job_and_replays_original_snapshot(factory, monkeypatch):
    paused = FactProductionRuntime(factory)
    monkeypatch.setattr(paused, "start", lambda job_id: None)
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="test"),
        facts=paused,
    )
    recovered = FactProductionRuntime(factory)
    try:
        original = await submit_job(
            factory, data=annual(), filename="annual.htm", embed=False, trace_id=None
        )
        await ingest.run(original.job_id)
        async with factory() as session:
            job = await session.scalar(select(FactProductionJob))
            job.status, job.owner_token, job.attempt = "running", "abandoned-owner", 1
            job_id = job.job_id
            await session.commit()
        recovered.start_recovery()
        result = await wait_facts(factory, job_id)
        assert result.status == "succeeded", job_info(result)
        assert result.attempt == 2
        assert result.owner_token != "abandoned-owner"
    finally:
        await ingest.close()
        await paused.close()
        await recovered.close()


async def test_committer_rechecks_stored_entity_scope_for_external_candidate(factory):
    from datetime import date
    from decimal import Decimal

    from app.db.models.facts import FactGap
    from app.facts.committer import commit_facts
    from app.facts.models import FactCandidate, PeriodPrecision, PeriodType, Scope, UnitSource

    extra = (
        '<xbrli:context id="child"><xbrli:entity><xbrli:segment>'
        '<xbrldi:explicitMember dimension="dei:LegalEntityAxis">'
        "issuer:ChildMember</xbrldi:explicitMember>"
        "</xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2023-01-01</xbrli:startDate>"
        "<xbrli:endDate>2023-12-31</xbrli:endDate></xbrli:period></xbrli:context>"
        "<h2>CONSOLIDATED STATEMENTS OF OPERATIONS</h2>"
        "<table><tr><th>USD in millions</th><th>Year Ended December 31, 2023</th></tr>"
        '<tr><td>Income tax expense</td><td><ix:nonFraction name="us-gaap:IncomeTaxExpenseBenefit" '
        'contextRef="child">500</ix:nonFraction></td></tr></table>'
    )
    ingest, facts, _, produced = await upload(factory, annual(extra=extra))
    try:
        async with factory() as session:
            before = await session.scalar(select(func.count()).select_from(Fact))
            candidate = FactCandidate(
                metric_code="income_tax_expense",
                value=Decimal("500"),
                source_table_ordinal=1,
                source_cell=(1, 1),
                label="Income tax expense external candidate",
                scope=Scope.CONSOLIDATED,
                period_start=date(2023, 1, 1),
                period_end=date(2023, 12, 31),
                period_type=PeriodType.DURATION,
                period_precision=PeriodPrecision.EXACT,
                unit="million",
                scale=1000000,
                currency="USD",
                unit_source=UnitSource.TABLE,
            )
            report = await commit_facts(
                session,
                entity_id=produced.entity_id,
                document_id=produced.doc_id,
                candidates=[candidate],
            )
            await session.commit()
            assert report.written == 0 and report.gaps == 1
            assert await session.scalar(select(func.count()).select_from(Fact)) == before
            reason = await session.scalar(
                select(FactGap.reason).where(FactGap.label == candidate.label)
            )
            assert reason is not None and "子范围" in reason
    finally:
        await ingest.close()
        await facts.close()


@pytest.mark.parametrize(
    "metric,label,concept,heading",
    [
        ("deposits", "Time deposits", "TimeDepositsAtCarryingValue", "BALANCE SHEETS"),
        (
            "general_and_administrative",
            "Selling, general and administrative expenses",
            "",
            "STATEMENTS OF OPERATIONS",
        ),
        (
            "general_and_administrative",
            "General and administrative",
            "SellingGeneralAndAdministrativeExpense",
            "STATEMENTS OF OPERATIONS",
        ),
    ],
)
async def test_committer_rechecks_original_metric_boundaries(
    factory, metric, label, concept, heading
):
    from datetime import date
    from decimal import Decimal

    from app.db.models.facts import FactGap
    from app.facts.committer import commit_facts
    from app.facts.models import FactCandidate, PeriodPrecision, PeriodType, Scope, UnitSource

    amount = (
        f'<ix:nonFraction name="us-gaap:{concept}" contextRef="original">500</ix:nonFraction>'
        if concept
        else "500"
    )
    extra = (
        f"<h2>CONSOLIDATED {heading}</h2><table><tr><th>USD in millions</th>"
        f"<th>Year Ended December 31, 2023</th></tr><tr><td>{label}</td>"
        f"<td>{amount}</td></tr></table>"
    )
    ingest, facts, _, produced = await upload(factory, annual(extra=extra))
    try:
        async with factory() as session:
            before = await session.scalar(select(func.count()).select_from(Fact))
            candidate = FactCandidate(
                metric_code=metric,
                value=Decimal("500"),
                source_table_ordinal=1,
                source_cell=(1, 1),
                label="External candidate with renamed source label",
                scope=Scope.CONSOLIDATED,
                period_end=date(2023, 12, 31),
                period_start=None if metric == "deposits" else date(2023, 1, 1),
                period_type=PeriodType.POINT_IN_TIME
                if metric == "deposits"
                else PeriodType.DURATION,
                period_precision=PeriodPrecision.EXACT,
                unit="million",
                scale=1000000,
                currency="USD",
                unit_source=UnitSource.TABLE,
            )
            report = await commit_facts(
                session,
                entity_id=produced.entity_id,
                document_id=produced.doc_id,
                candidates=[candidate],
            )
            await session.commit()
            assert report.written == 0 and report.gaps == 1
            assert await session.scalar(select(func.count()).select_from(Fact)) == before
            reason = await session.scalar(
                select(FactGap.reason).where(FactGap.label == candidate.label)
            )
            assert reason and ("存款" in reason or "合并费用" in reason)
    finally:
        await ingest.close()
        await facts.close()


def official_provider(raw, directory=None, *, filed_at=None):
    # 受控反例沿用真实SEC金额；仅把测试输入摘要登记到测试清单，不冒充年报原件。
    evidence = (
        Path(__file__).resolve().parents[2]
        / "docs/review/2026-10-27-upload-facts-official-binding-evidence"
    )
    payload = json.loads((evidence / "official-reference-manifest.json").read_bytes())
    entry = payload["entries"][0]
    entry["source_file_sha256"] = hashlib.sha256(raw).hexdigest()
    if filed_at:
        entry["filed_at"] = filed_at
    payload["entries"] = [entry]
    data = json.dumps(payload).encode()
    return OfficialReferenceManifest(data, hashlib.sha256(data).hexdigest(), directory or evidence)


def official_annual():
    # 实际Revenues概念189031百万美元；2024故意错值，缺概念时不能择近挑数。
    return (
        annual(cik="93410")
        .replace(
            b"<td>100</td>",
            b'<td><ix:nonFraction name="us-gaap:Revenues">189031</ix:nonFraction></td>',
        )
        .replace(
            b"<td>90</td>", b'<td><ix:nonFraction name="us-gaap:Revenues">90</ix:nonFraction></td>'
        )
    )


async def test_official_reference_persists_match_and_mismatch(factory):
    raw = official_annual()
    runtime = FactProductionRuntime(factory, official_references=official_provider(raw))
    ingest, facts, _source, job = await upload(factory, raw, facts=runtime)
    try:
        assert job.status == "succeeded", job_info(job)
        async with factory() as session:
            rows = (await session.scalars(select(Fact))).all()
        current_revenue = next(
            f for f in rows if f.metric_code == "total_revenue" and f.period_end.year == 2025
        )
        assert current_revenue.xbrl_agreement == "match"
        assert any(f.xbrl_agreement == "mismatch" for f in rows)
        assert job.result["active_fact_validation_counts"]["match"] >= 1
        assert job.result["candidate_validation_counts"]["mismatch"] >= 1
        assert job.result["official_reference"]["accession"] == "0000093410-26-000078"
        assert job.result["external_requests"] == job.result["model_calls"] == 0
        again = await submit_job(
            factory, data=raw, filename="repeat.htm", embed=False, trace_id="same-reference"
        )
        await ingest.run(again.job_id)
        async with factory() as session:
            duplicate = await session.get(IngestJob, again.job_id)
            assert duplicate.progress["facts"]["job_id"] == str(job.job_id)
            assert await session.scalar(select(func.count()).select_from(FactProductionJob)) == 1
    finally:
        await ingest.close()
        await facts.close()


async def test_official_recovery_uses_frozen_input_without_cache(factory, tmp_path):
    raw = official_annual()
    producer = FactProductionRuntime(factory, official_references=official_provider(raw))
    producer.start = lambda job_id: None
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="test"),
        facts=producer,
    )
    restarted = FactProductionRuntime(factory, official_references=official_provider(raw, tmp_path))
    try:
        source = await submit_job(
            factory, data=raw, filename="annual.htm", embed=False, trace_id="frozen-official"
        )
        await ingest.run(source.job_id)
        async with factory() as session:
            stored = await session.get(IngestJob, source.job_id)
            job_id = uuid.UUID(stored.progress["facts"]["job_id"])
        await restarted.run(job_id)
        job = await get_job(factory, job_id)
        assert job.status == "succeeded", job_info(job)
        assert job.result["active_fact_validation_counts"]["match"] >= 1
    finally:
        await ingest.close()
        await producer.close()
        await restarted.close()


async def test_changed_manifest_cannot_resume_old_job(factory):
    raw = official_annual()
    first = FactProductionRuntime(factory, official_references=official_provider(raw))
    first.start = lambda job_id: None
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="test"),
        facts=first,
    )
    changed = FactProductionRuntime(
        factory, official_references=official_provider(raw, filed_at="2026-02-25")
    )
    try:
        source = await submit_job(
            factory, data=raw, filename="annual.htm", embed=False, trace_id="wrong-manifest"
        )
        await ingest.run(source.job_id)
        async with factory() as session:
            stored = await session.get(IngestJob, source.job_id)
            job_id = uuid.UUID(stored.progress["facts"]["job_id"])
        assert changed.producer_version != first.producer_version
        await changed.run(job_id)
        job = await get_job(factory, job_id)
        assert job.status == "failed" and job.reason == "source_or_producer_conflict"
        assert await count_document_facts(factory, stored.doc_id) == 0
    finally:
        await ingest.close()
        await first.close()
        await changed.close()


async def test_reference_configuration_does_not_rewrite_existing_facts(factory):
    raw = official_annual()
    ingest, facts, source, old_job = await upload(factory, raw)
    runtime = FactProductionRuntime(factory, official_references=official_provider(raw))
    try:
        async with factory() as session:
            before = [
                (str(f.fact_id), f.xbrl_agreement)
                for f in (await session.scalars(select(Fact).order_by(Fact.fact_id))).all()
            ]
            from app.db.models.ingest import Document
            from app.ingest.parser import parse_document

            doc = await session.get(Document, source.doc_id)
            job = await runtime.enqueue(
                session, doc, parse_document(raw, filename="annual.htm", ocr_enabled=False), raw
            )
            await session.commit()
        await runtime.run(job.job_id)
        new_job = await get_job(factory, job.job_id)
        assert new_job.status == "succeeded", job_info(new_job)
        assert new_job.result["candidate_validation_counts"]["match"] >= 1
        assert new_job.result["active_fact_validation_counts"] == {"no_data": 6}
        async with factory() as session:
            after = [
                (str(f.fact_id), f.xbrl_agreement)
                for f in (await session.scalars(select(Fact).order_by(Fact.fact_id))).all()
            ]
        assert before == after
        assert old_job.job_id != new_job.job_id
    finally:
        await ingest.close()
        await facts.close()
        await runtime.close()


async def test_official_wrong_issuer_rejects_entire_fact_transaction(factory):
    raw = annual(cik="1234567")
    runtime = FactProductionRuntime(factory, official_references=official_provider(raw))
    ingest, facts, source, job = await upload(factory, raw, facts=runtime)
    try:
        assert job.status == "failed", job_info(job)
        assert await count_document_facts(factory, source.doc_id) == 0
        async with factory() as session:
            assert await session.scalar(select(func.count()).select_from(Entity)) == 0
    finally:
        await ingest.close()
        await facts.close()


async def test_historical_backfill_freezes_official_reference(factory):
    from app.db.models.ingest import Document

    raw = official_annual()
    runtime = FactProductionRuntime(factory, official_references=official_provider(raw))
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="test"),
    )
    try:
        source = await submit_job(
            factory, data=raw, filename="annual.htm", embed=False, trace_id="history-official"
        )
        await ingest.run(source.job_id)
        async with factory() as session:
            source = await session.get(IngestJob, source.job_id)
            doc = await session.get(Document, source.doc_id)
            job = await runtime.enqueue_history(
                session, doc, source.job_id, "annual.htm", ocr_enabled=False
            )
            await session.commit()
        await runtime.run(job.job_id)
        completed = await get_job(factory, job.job_id)
        assert completed.status == "succeeded", job_info(completed)
        assert completed.result["active_fact_validation_counts"]["match"] >= 1
    finally:
        await ingest.close()
        await runtime.close()

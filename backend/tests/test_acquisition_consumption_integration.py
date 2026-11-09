"""Explicit fact processing consumes published acquisition identity; synthetic P1 only."""

import uuid
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy import func, select

from app.acquisition.consumption import verified_fact_issuer
from app.acquisition.source_store import SourceStore
from app.api.middleware.errors import register_exception_handlers
from app.api.product_access import AccessRegistry, ProductAccessMiddleware
from app.api.routers import fact_production
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document
from app.errors import RunStateConflictError
from app.facts.issuer import IssuerEvidence, IssuerIdentity, IssuerResolution
from app.facts.production import FactProductionRuntime, get_job, job_info
from tests.test_acquisition_actions_integration import (
    finish_p1,
    synthetic_parse,
)
from tests.test_acquisition_actions_integration import (
    setup_actions as setup_actions,
)
from tests.test_acquisition_source import (
    make_store as make_store,
)
from tests.test_acquisition_source import (
    unpaced as unpaced,
)
from tests.test_upload_facts_integration import wait_facts

pytestmark = pytest.mark.integration


async def test_retained_company_table_identity_is_recoverable_from_stored_cells(p6_factory):
    import json
    from datetime import UTC, datetime
    from pathlib import Path

    from app.acquisition.contracts import AcquisitionRequest, IssuerKey
    from app.acquisition.verification import verify_document
    from app.db.models.ingest import TableCell
    from app.ingest.models import (
        BlockData,
        BlockKind,
        Extractor,
        ParseResult,
        SourceKind,
        TableData,
    )
    from app.ingest.store import store_document

    raw = (Path(__file__).parent / "fixtures/acquisition/identity-832885-v1.json").read_bytes()
    fixture = json.loads(raw)
    blocks = [
        BlockData(**{**b, "block_type": BlockKind(b["block_type"])}) for b in fixture["blocks"]
    ]
    table = TableData(
        grid=[[c["text"] for c in fixture["table_cells"]]],
        ordinal=fixture["table_ordinal"],
        page_no=6,
        extractor=Extractor.PDF_LINES,
    )
    result = ParseResult(source_kind=SourceKind.NATIVE_PDF, blocks=blocks)
    from app.ingest.models import PageData

    result.pages = [PageData(page_no=6, width=595, height=842, tables=[table])]
    intent = AcquisitionRequest(
        request_id=uuid.uuid4(),
        issuer=IssuerKey(namespace="cn-bse", value="832885"),
        fiscal_year=2024,
    ).freeze(datetime.now(UTC))
    async with p6_factory() as session:
        outcome = await store_document(session, data=raw, result=result)
        await session.commit()
    # Reopen the session: proof must use persisted cells, not the fixture grid.
    async with p6_factory() as session:
        doc = await session.get(Document, outcome.doc_id)
        proof = await verify_document(session, doc, intent)
        identity = proof["issuer"]["identity"]
        assert (identity["namespace"], identity["value"]) == ("cn-bse", "832885")
        assert {t["fiscal_year"] for t in proof["cover_titles"]} == {2024}
        assert proof["reasons"] == ["full_annual_statements_unproven"]
        assert len(proof["issuer_tables"]) == 2
        for evidence in proof["issuer_tables"]:
            stored = await session.get(TableCell, uuid.UUID(evidence["cell_id"]))
            assert stored.raw_text == evidence["raw_text"]
            assert (stored.row_idx, stored.col_idx) == (evidence["row"], evidence["col"])
            assert str(stored.table_id) == evidence["table_id"]


@pytest_asyncio.fixture
async def acquired(p6_factory, setup_actions, monkeypatch):
    job, worker, owner, _, _, ingest, _ = await setup_actions()
    await worker.execute_run(job.run_id, owner["fencing_token"])
    done = await finish_p1(p6_factory, job, worker, ingest)
    monkeypatch.setattr("app.facts.production.parse_document", synthetic_parse)
    return done, ingest


def product_app(ingest, facts):
    import hashlib

    app = FastAPI()
    app.state.ingest, app.state.facts = ingest, facts
    app.include_router(fact_production.router, prefix="/api/v1")
    app.add_middleware(
        ProductAccessMiddleware,
        prefix="/api/v1",
        registry=AccessRegistry(
            entries=[
                {"principal": "product-user", "token_sha256": hashlib.sha256(b"test").hexdigest()}
            ]
        ),
    )
    register_exception_handlers(app)
    return app


async def document(factory, acquired):
    from app.db.models.acquisition import ReportDocumentBinding

    async with factory() as session:
        binding = await session.get(ReportDocumentBinding, acquired[0].binding_id)
        return await session.get(Document, binding.doc_id)


async def test_explicit_fact_request_registers_verified_identity_once(p6_factory, acquired):
    doc = await document(p6_factory, acquired)
    facts = FactProductionRuntime(p6_factory)
    try:
        async with p6_factory() as session:
            for model in (Entity, Fact, FactProductionJob):
                assert await session.scalar(select(func.count()).select_from(model)) == 0
            assert await verified_fact_issuer(session, doc, creator=None) is None
            assert await verified_fact_issuer(session, doc, creator="unrelated-user") is None
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=product_app(acquired[1], facts)),
            base_url="http://test",
            headers={"Authorization": "Bearer test"},
        ) as client:
            path = f"/api/v1/documents/{doc.doc_id}/fact-production"
            response = await client.post(path)
            assert response.status_code == 202, response.text
            job_id = uuid.UUID(response.json()["data"]["job_id"])
            result = await wait_facts(p6_factory, job_id)
            assert result.status == "succeeded", job_info(result)
            assert result.confirmation is None
            assert (result.entity_namespace, result.entity_value) == ("cn-sse", "600519")
            assert result.issuer_evidence["acquisition"]["acquisition_id"] == str(
                acquired[0].acquisition_id
            )
            repeated = await client.post(path)
            assert repeated.json()["data"]["job_id"] == str(job_id)
            async with p6_factory() as session:
                identity = await session.get(EntityIdentifier, ("cn-sse", "600519"))
                assert identity.entity_id == result.entity_id
                entity = await session.get(Entity, identity.entity_id)
                assert entity.name == result.issuer_evidence["identity"]["name"]
                assert await session.scalar(select(func.count()).select_from(Entity)) == 1
                assert (
                    await session.scalar(select(func.count()).select_from(FactProductionJob)) == 1
                )
                snapshot = await session.scalar(select(FactProductionJob.source_snapshot))
                assert snapshot["verified_acquisition_issuer"] == result.issuer_evidence
    finally:
        await facts.close()


async def test_frozen_identity_survives_worker_restart(p6_factory, acquired):
    doc = await document(p6_factory, acquired)
    queued = FactProductionRuntime(p6_factory)
    async with p6_factory() as session:
        proof = await verified_fact_issuer(session, doc, creator="product-user")
        job = await queued.enqueue_history(
            session,
            doc,
            acquired[0].ingest_job_id,
            "annual.pdf",
            ocr_enabled=False,
            issuer_evidence=proof,
        )
        await session.commit()
    await queued.close()
    restarted = FactProductionRuntime(p6_factory)
    try:
        restarted.start_recovery()
        result = await wait_facts(p6_factory, job.job_id)
        assert result.status == "succeeded", job_info(result)
        assert result.entity_value == "600519" and result.confirmation is None
        assert result.issuer_evidence == proof
    finally:
        await restarted.close()


async def test_manual_resolution_retains_published_identity(p6_factory, acquired):
    doc = await document(p6_factory, acquired)
    facts = FactProductionRuntime(p6_factory)
    try:
        async with p6_factory() as session:
            legacy = Entity(name="Legacy synthetic company", ticker="600519", market="CN")
            session.add(legacy)
            proof = await verified_fact_issuer(session, doc, creator="product-user")
            # The report's stock-overview block can carry the identity without
            # separate cn-security-code/cn-exchange evidence items.
            proof["evidence"] = [
                {"kind": "cn-stock-overview", "value": "synthetic section", "page": 2}
            ]
            job = await facts.enqueue_history(
                session,
                doc,
                acquired[0].ingest_job_id,
                "annual.pdf",
                ocr_enabled=False,
                issuer_evidence=proof,
            )
            await session.commit()
        await facts.run(job.job_id)
        assert (await get_job(p6_factory, job.job_id)).status == "awaiting_entity"
        with pytest.raises(RunStateConflictError, match="已核对"):
            await facts.confirm(
                job.job_id,
                IssuerIdentity("cn-szse", "000001", "Other"),
                actor="reviewer",
                reason="synthetic manual resolution",
            )
        await facts.confirm(
            job.job_id,
            IssuerIdentity("cn-sse", "600519", None),
            actor="reviewer",
            reason="resolve legacy company record",
            entity_id=legacy.entity_id,
        )
        result = await wait_facts(p6_factory, job.job_id)
        assert result.status == "succeeded", job_info(result)
        assert result.entity_id == legacy.entity_id
        assert result.confirmation["actor_declaration"] == "reviewer"
    finally:
        await facts.close()


@pytest.mark.parametrize(
    "reason,evidence",
    [
        ("explicit_identifier", (IssuerEvidence("cn-security-code", "000001"),)),
        ("explicit_identifier", (IssuerEvidence("cn-exchange", "cn-szse"),)),
        ("issuer_conflict", ()),
        ("issuer_identifier_invalid", ()),
    ],
)
async def test_replay_conflict_cannot_be_overwritten(
    p6_factory, acquired, monkeypatch, reason, evidence
):
    doc = await document(p6_factory, acquired)
    monkeypatch.setattr(
        "app.facts.production.identify_issuer",
        lambda *a, **kw: IssuerResolution(None, reason, evidence),
    )
    facts = FactProductionRuntime(p6_factory)
    try:
        async with p6_factory() as session:
            proof = await verified_fact_issuer(session, doc, creator="product-user")
            job = await facts.enqueue_history(
                session,
                doc,
                acquired[0].ingest_job_id,
                "annual.pdf",
                ocr_enabled=False,
                issuer_evidence=proof,
            )
            await session.commit()
        await facts.run(job.job_id)
        result = await get_job(p6_factory, job.job_id)
        assert result.status == "failed" and result.reason == "source_or_producer_conflict"
        async with p6_factory() as session:
            assert await session.scalar(select(func.count()).select_from(Entity)) == 0
            assert await session.scalar(select(func.count()).select_from(Fact)) == 0
    finally:
        await facts.close()


async def test_missing_replay_identity_uses_published_company_section(
    p6_factory, acquired, monkeypatch
):
    monkeypatch.setattr(
        "app.facts.production.identify_issuer",
        lambda *a, **kw: IssuerResolution(None, "issuer_identifier_missing", ()),
    )
    doc = await document(p6_factory, acquired)
    facts = FactProductionRuntime(p6_factory)
    try:
        async with p6_factory() as session:
            proof = await verified_fact_issuer(session, doc, creator="product-user")
            job = await facts.enqueue_history(
                session,
                doc,
                acquired[0].ingest_job_id,
                "annual.pdf",
                ocr_enabled=False,
                issuer_evidence=proof,
            )
            await session.commit()
        await facts.run(job.job_id)
        result = await get_job(p6_factory, job.job_id)
        assert result.status == "succeeded", job_info(result)
        assert result.confirmation is None
    finally:
        await facts.close()


async def test_queued_official_facts_stop_before_parse_and_retry_after_source_restoration(
    p6_factory, acquired, monkeypatch
):
    doc = await document(p6_factory, acquired)
    facts = FactProductionRuntime(p6_factory)
    try:
        async with p6_factory() as session:
            proof = await verified_fact_issuer(session, doc, creator="product-user")
            job = await facts.enqueue_history(
                session,
                doc,
                acquired[0].ingest_job_id,
                "annual.pdf",
                ocr_enabled=False,
                issuer_evidence=proof,
            )
            await session.commit()
        config = proof["acquisition"]["source_execution_config"]
        source = SourceStore(Path(config["source_manifest_file"]), config["source_manifest_sha256"])
        usage = source.usage(str(acquired[0].acquisition_id))
        await source.set_enabled(False, actor="deployment", reason="isolated source disable")
        async with p6_factory() as session:
            assert await verified_fact_issuer(session, doc, creator="product-user") is None

        def must_not_parse(*a, **kw):
            raise AssertionError("disabled source reached fact parsing")

        monkeypatch.setattr("app.facts.production.parse_document", must_not_parse)
        await facts.run(job.job_id)
        failed = await get_job(p6_factory, job.job_id)
        assert failed.status == "failed" and failed.reason == "source_unavailable"
        async with p6_factory() as session:
            assert await session.scalar(select(func.count()).select_from(Fact)) == 0
            assert await session.scalar(select(func.count()).select_from(Entity)) == 0
        await source.set_enabled(True, actor="deployment", reason="isolated source restoration")
        monkeypatch.setattr("app.facts.production.parse_document", synthetic_parse)
        await facts.retry(job.job_id)
        result = await wait_facts(p6_factory, job.job_id)
        assert result.status == "succeeded", job_info(result)
        assert result.source_snapshot_sha256 == job.source_snapshot_sha256
        assert source.usage(str(acquired[0].acquisition_id)) == usage
    finally:
        await facts.close()

"""Cutoff selection using persisted verified disclosure and Fact rows."""

import hashlib
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from time import monotonic
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pymupdf
import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import select

from app.acquisition.contracts import Candidate, IssuerKey
from app.acquisition.verification import VERSION
from app.api.middleware.errors import register_exception_handlers
from app.api.routers import retrieve, upload_product
from app.api.routers.retrieve import RetrievalDeps, run_evidence_retrieval
from app.api.schemas.retrieve import RetrieveRequest
from app.config.manager import ConfigManager
from app.config.models import ConfigFile
from app.db.models.acquisition import ReportDisclosure, ReportDocumentBinding
from app.db.models.facts import Entity, Fact, MetricDict
from app.db.models.ingest import Document, Table, TableCell
from app.db.models.jobs import IngestJob, JobStatus
from app.facts.authority import AUTHORITY_REPLACEMENT_REASON
from app.ingest.models import Extractor, SourceKind
from app.rag.evaluation import Sufficiency
from app.rag.models import HistoricalFactRevision
from tests import test_upload_index_integration as support
from tests.conftest import make_env

factory = support.factory
pytestmark = pytest.mark.integration
CN_TIME = timezone(timedelta(hours=8))
ISSUER = IssuerKey(namespace="cn-szse", value="000725")


async def test_active_facts_use_only_reports_proven_available_at_cutoff(factory):
    async with factory() as db, db.begin():
        entity = Entity(name="Cutoff fixture")
        db.add_all(
            [
                entity,
                MetricDict(
                    code="total_revenue",
                    name_cn="营业收入",
                    name_en="Revenue",
                    statement="income_statement",
                    period_type="duration",
                ),
            ]
        )
        await db.flush()
        docs = []
        for index, (version, parent_index, day, raw, scale) in enumerate(
            (
                (1, None, 1, "100", 1),
                (2, 0, 3, "110", 1_000),
                (3, 1, 5, "120", 1_000_000),
                (2, 0, 4, "140", 1_000_000_000),
                (1, None, 1, "150", 10_000),
                (1, None, 1, "160", 100_000),
            )
        ):
            with pymupdf.open() as report:
                page = report.new_page()
                page.insert_text((50, 50), f"2024 annual report\nRevenue {raw}\nGross profit 35")
                source = report.tobytes()
            document = Document(
                file_hash=hashlib.sha256(source).hexdigest(),
                byte_size=len(source),
                source_kind=SourceKind.NATIVE_PDF,
                version=version,
                supersedes_id=docs[parent_index] if parent_index is not None else None,
            )
            db.add(document)
            await db.flush()
            docs.append(document.doc_id)
            db.add(
                IngestJob(
                    doc_id=document.doc_id,
                    file_hash=document.file_hash,
                    source_data=source,
                    status=JobStatus.SUCCEEDED,
                )
            )
            if index != 4:
                candidate = Candidate(
                    candidate_id=f"cutoff-{index}",
                    attachment_id=f"finalpage/report-{index}.pdf",
                    issuer=ISSUER,
                    org_id="cutoff-fixture",
                    title="2024年年度报告",
                    fiscal_year=2024,
                    report_type="annual_full",
                    language="zh",
                    disclosed_at=datetime(2025, 4, day, tzinfo=CN_TIME),
                    observed_at=datetime(2025, 4, 6, tzinfo=CN_TIME),
                    revision_kind="original" if version == 1 else "revised",
                    source_record_sha256=f"{index + 5:064x}",
                    evidence_ref="synthetic-disclosure",
                )
                disclosure = ReportDisclosure(
                    disclosure_id=uuid4(),
                    source_id=candidate.source_id,
                    candidate_id=candidate.candidate_id,
                    attachment_id=candidate.attachment_id,
                    source_record_sha256=candidate.source_record_sha256,
                    candidate=candidate.model_dump(mode="json"),
                    observed_at=candidate.observed_at,
                )
                db.add(disclosure)
                await db.flush()
                db.add(
                    ReportDocumentBinding(
                        binding_id=uuid4(),
                        disclosure_id=disclosure.disclosure_id,
                        file_sha256=document.file_hash,
                        byte_count=document.byte_size,
                        doc_id=document.doc_id,
                        download_receipt={},
                        status="content_verified",
                        verification={
                            "version": VERSION,
                            "qualified": True,
                            "doc_id": str(document.doc_id),
                            "file_sha256": document.file_hash if index < 4 else "0" * 64,
                            "issuer": {"identity": {**ISSUER.model_dump(), "name": "示例公司"}},
                            "cover_titles": [{"fiscal_year": 2024}],
                        },
                    )
                )
            table = Table(
                doc_id=document.doc_id, ordinal=1, extractor=Extractor.PDF_LINES, n_rows=1, n_cols=1
            )
            db.add(table)
            await db.flush()
            cell = TableCell(
                table_id=table.table_id, row_idx=0, col_idx=0, raw_text=raw, value_num=Decimal(raw)
            )
            db.add(cell)
            await db.flush()
            db.add(
                Fact(
                    entity_id=entity.entity_id,
                    metric_code="total_revenue",
                    scope="consolidated",
                    period_type="duration",
                    period_start=date(2024, 1, 1),
                    period_end=date(2024, 12, 31),
                    unit="元",
                    scale=scale,
                    currency="CNY",
                    value_num=Decimal(raw),
                    source_cell_id=cell.cell_id,
                    source_table_ordinal=1,
                    source_row=0,
                    source_col=0,
                )
            )
        entity_id = entity.entity_id

    def request_body(indices, cutoff, *, formula=False):
        return RetrieveRequest(
            query="2024年合并毛利率是多少" if formula else "2024年合并营业收入是多少",
            allowed_doc_ids=[docs[index] for index in indices],
            entity_id=entity_id,
            metric_code="gross_margin" if formula else "total_revenue",
            scope="consolidated",
            period_type="duration",
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
            as_of=cutoff,
        )

    async def answer(indices, cutoff, *, structured_only=False, formula=False):
        return await run_evidence_retrieval(
            RetrievalDeps(factory, None, None),
            body=request_body(indices, cutoff, formula=formula),
            deadline=monotonic() + 60,
            structured_only=structured_only,
        )

    for selected, cutoff in (
        (0, "2025-04-02T00:00:00+08:00"),
        (0, "2025-04-03T23:59:59+08:00"),
        (1, "2025-04-03T16:00:00Z"),
        (2, "2025-04-06T00:00:00+08:00"),
    ):
        bundle = await answer([0, 1, 2], cutoff)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert [slot.value for slot in bundle.answer_slots] == [Decimal(100 + 10 * selected)]
        assert {fragment.doc_id for item in bundle.items for fragment in item.source_fragments} == {
            docs[selected]
        }
        assert bundle.manifest_ref["report_cutoff"]["document_ids"] == [str(docs[selected])]

    for indices, cutoff, reason in (
        ([0, 1], "2025-04-01T23:59:59+08:00", "PERIOD_UNRESOLVED"),
        ([2], "2025-04-04T00:00:00+08:00", "PERIOD_UNRESOLVED"),
        ([0, 2], "2025-04-06T00:00:00+08:00", "MULTIPLE_VALUES"),
        ([0, 1, 3], "2025-04-06T00:00:00+08:00", "MULTIPLE_VALUES"),
        ([0, 4], "2025-04-06T00:00:00+08:00", "AUTHORITY_MISMATCH"),
        ([0, 5], "2025-04-06T00:00:00+08:00", "AUTHORITY_MISMATCH"),
    ):
        bundle = await answer(indices, cutoff)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not bundle.answer_slots and not bundle.items
        assert any(gap.startswith(reason) for gap in bundle.gaps)
        assert bundle.manifest_ref["report_cutoff"]["document_ids"] == []

    legacy = await answer([0, 1], None)
    assert legacy.sufficiency is Sufficiency.AMBIGUOUS and not legacy.answer_slots
    assert "report_cutoff" not in legacy.manifest_ref

    with pytest.raises(ValidationError):
        await answer([0], "2025-04-06T00:00:00")

    app = FastAPI()
    app.include_router(upload_product.router, prefix="/api/v1")
    register_exception_handlers(app)
    app.state.ingest = SimpleNamespace(factory=factory)
    app.state.resources = SimpleNamespace(engine=factory.kw["bind"], embedding=None, rerank=None)
    app.state.config = ConfigManager(make_env(), file_config=ConfigFile())

    @app.middleware("http")
    async def product_session(request, call_next):
        request.state.product_principal = "cutoff-fixture"
        request.state.allowed_doc_ids = set(docs[:3])
        return await call_next(request)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        body = request_body([0, 1], "2025-04-06T00:00:00+08:00").model_dump(mode="json")
        response = await client.post("/api/v1/answers", json=body)
        assert response.status_code == 200, response.text
        evidence = response.json()["data"]["evidence"]
        assert [slot["value"] for slot in evidence["answer_slots"]] == ["110"]
        assert evidence["manifest_ref"]["report_cutoff"]["document_ids"] == [str(docs[1])]
        response = await client.post(
            "/api/v1/answers", json={**body, "as_of": "2025-04-06T00:00:00"}
        )
        assert response.status_code == 422

    async with factory() as db, db.begin():
        old, revision, current = (
            await db.scalars(
                select(Fact)
                .where(Fact.entity_id == entity_id, Fact.value_num.in_([100, 110, 120]))
                .order_by(Fact.value_num)
            )
        ).all()
        assert [row.value_num for row in (old, revision, current)] == [100, 110, 120]
        old.superseded_by = revision.fact_id
        revision.superseded_by = current.fact_id
        await db.flush()
        revision.scale = current.scale = 1
        revision.chosen_reason = current.chosen_reason = AUTHORITY_REPLACEMENT_REASON
        history_ids = [old.fact_id, revision.fact_id]
        revision_id = revision.fact_id
        old_cell = await db.get(TableCell, old.source_cell_id)
        table = await db.get(Table, old_cell.table_id)
        table.n_rows = 2
        gross_cell = TableCell(
            table_id=table.table_id, row_idx=1, col_idx=0, raw_text="35", value_num=Decimal("35")
        )
        db.add_all(
            [
                gross_cell,
                MetricDict(
                    code="gross_profit",
                    name_cn="毛利",
                    name_en="Gross profit",
                    statement="income_statement",
                    period_type="duration",
                ),
            ]
        )
        await db.flush()
        db.add(
            Fact(
                entity_id=entity_id,
                metric_code="gross_profit",
                scope=old.scope,
                period_type=old.period_type,
                period_start=old.period_start,
                period_end=old.period_end,
                unit=old.unit,
                scale=old.scale,
                currency=old.currency,
                value_num=Decimal("35"),
                source_cell_id=gross_cell.cell_id,
                source_table_ordinal=table.ordinal,
                source_row=1,
                source_col=0,
            )
        )

    for selected, cutoff in (
        (0, "2025-04-03T23:59:59+08:00"),
        (1, "2025-04-03T16:00:00Z"),
        (2, "2025-04-06T00:00:00+08:00"),
    ):
        bundle = await answer([0, 1, 2], cutoff, structured_only=True)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert [slot.value for slot in bundle.answer_slots] == [Decimal(100 + 10 * selected)]
        assert {source.doc_id for item in bundle.items for source in item.source_fragments} == {
            docs[selected]
        }
        assert bundle.manifest_ref["report_cutoff"]["historical_fact_ids"] == [
            str(fact_id) for fact_id in history_ids[selected : selected + 1]
        ]

    historical_formula = await answer(
        [0, 1, 2], "2025-04-03T23:59:59+08:00", structured_only=True, formula=True
    )
    assert historical_formula.sufficiency is Sufficiency.SUFFICIENT
    assert [slot.value for slot in historical_formula.answer_slots] == [Decimal("0.35")]
    assert historical_formula.manifest_ref["report_cutoff"]["historical_fact_ids"] == [
        str(history_ids[0])
    ]

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        body = request_body([0, 1, 2], "2025-04-03T23:59:59+08:00").model_dump(mode="json")
        response = await client.post("/api/v1/answers", json=body)
        assert response.status_code == 200, response.text
        evidence = response.json()["data"]["evidence"]
        assert [slot["value"] for slot in evidence["answer_slots"]] == ["100"]
        assert evidence["manifest_ref"]["report_cutoff"]["historical_fact_ids"] == [
            str(history_ids[0])
        ]
        assert {
            source["doc_id"] for item in evidence["items"] for source in item["source_fragments"]
        } == {str(docs[0])}

    current_bundle = await answer([0, 1, 2], None, structured_only=True)
    assert [slot.value for slot in current_bundle.answer_slots] == [Decimal("120")]

    unbound_body = request_body([0], None)
    reused = retrieve._parse(unbound_body)
    reused = replace(
        reused,
        constraints=replace(
            reused.constraints,
            historical_fact_revisions=(
                HistoricalFactRevision(docs[0], "1" * 64, docs[1], "2" * 64),
            ),
        ),
    )
    unbound = await run_evidence_retrieval(
        RetrievalDeps(factory, None, None),
        body=unbound_body,
        deadline=monotonic() + 60,
        structured_only=True,
        parsed=reused,
    )
    assert unbound.sufficiency is Sufficiency.INSUFFICIENT and not unbound.answer_slots

    for indices, cutoff in (
        ([0], None),
        ([0], "2025-04-03T23:59:59+08:00"),
    ):
        bundle = await answer(indices, cutoff, structured_only=True)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT and not bundle.answer_slots

    async with factory() as db, db.begin():
        revision = await db.get(Fact, revision_id)
        revision.chosen_reason = "原来源资格复核失效：工程反例；旧行保留在版本链"
    invalidated = await answer([0, 1, 2], "2025-04-03T23:59:59+08:00", structured_only=True)
    assert invalidated.sufficiency is Sufficiency.INSUFFICIENT and not invalidated.answer_slots

    async with factory() as db, db.begin():
        revision = await db.get(Fact, revision_id)
        revision.chosen_reason = AUTHORITY_REPLACEMENT_REASON
        old = await db.get(Fact, history_ids[0])
        old_cell = await db.get(TableCell, old.source_cell_id)
        old_cell.value_num = Decimal("101")
    drift = await answer([0, 1, 2], "2025-04-03T23:59:59+08:00", structured_only=True)
    assert drift.sufficiency is Sufficiency.INSUFFICIENT and not drift.answer_slots

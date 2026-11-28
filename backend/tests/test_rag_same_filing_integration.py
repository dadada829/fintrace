"""Compare separate persisted report variants using an explicit filing binding."""

import hashlib
import json
from datetime import date
from time import monotonic

import pytest
from sqlalchemy import select, update

from app.api.routers.retrieve import RetrievalDeps, run_evidence_retrieval
from app.api.schemas.retrieve import RetrieveRequest
from app.config.models import IngestSection
from app.db.models.facts import Fact
from app.db.models.ingest import Table
from app.facts.official_reference import OfficialReferenceManifest
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from app.rag.evaluation import Sufficiency
from tests.test_upload_facts_integration import annual, upload
from tests.test_upload_facts_integration import factory as factory

pytestmark = pytest.mark.integration


def filing_manifest(tmp_path, originals, accessions):
    entries = [
        {
            "source_file_sha256": hashlib.sha256(raw).hexdigest(),
            "cik": "1234567",
            "accession": accession,
            "form": "10-K",
            "report_date": "2025-12-31",
            "filed_at": "2026-02-26",
            "response_file": "companyfacts.json",
            "response_sha256": "a" * 64,
        }
        for raw, accession in zip(originals, accessions, strict=True)
    ]
    data = json.dumps({"version": "sec-official-reference-v1", "entries": entries}).encode()
    return OfficialReferenceManifest(data, hashlib.sha256(data).hexdigest(), tmp_path)


async def ingest_variant(factory, raw):
    runtime = IngestRuntime(factory, IngestSection(ocr_enabled=False), None)
    try:
        job = await submit_job(
            factory, data=raw, filename="annual.htm", embed=False, trace_id="same-filing-test"
        )
        await runtime.run(job.job_id)
        result = await get_job(factory, job.job_id)
        assert result.status.value == "succeeded" and result.doc_id is not None
        return result.doc_id
    finally:
        await runtime.close()


async def test_fact_checks_cross_document_values_only_for_authorized_same_filing(factory, tmp_path):
    original = annual()
    variant = original.replace(b"<td>100</td>", b"<td>120</td>", 1).replace(
        b"<h2>CONSOLIDATED STATEMENTS OF OPERATIONS</h2><p>(in millions)</p>",
        b"<table><tr><td>Financial Table of Contents</td><td></td></tr>"
        b"<tr><td>Consolidated Statement of Income</td><td></td></tr>"
        b"<tr><td>Millions of dollars</td><td></td></tr></table>",
    )
    original_runtime, facts, first, job = await upload(factory, original)
    try:
        assert job.status == "succeeded"
        second = await ingest_variant(factory, variant)
        async with factory() as session, session.begin():
            # Recreate a stored data table from before layout captions were attached.
            cleared = await session.execute(
                update(Table)
                .where(Table.doc_id == second, Table.statement_kind == "income_statement")
                .values(title=None)
                .returning(Table.table_id)
            )
            assert len(cleared.all()) == 1
        missing_row = original.replace(b"<td>Total revenue</td>", b"<td>Other amount</td>", 1)
        third = await ingest_variant(factory, missing_row)
        duplicate = annual(extra="<p>Alternate rendering</p>")
        fourth = await ingest_variant(factory, duplicate)
        assert first.doc_id != second
        async with factory() as session:
            entity = await session.scalar(select(Fact.entity_id).limit(1))
        body = RetrieveRequest(
            query="What was the consolidated total revenue for 2025?",
            entity_id=entity,
            allowed_doc_ids=[first.doc_id, second],
            metric_code="total_revenue",
            scope="consolidated",
            period_type="duration",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            currency="USD",
        )
        accession = "0001234567-26-000001"
        same = filing_manifest(tmp_path, (original, variant), (accession, accession))
        different = filing_manifest(
            tmp_path, (original, variant), (accession, "0001234567-26-000002")
        )
        same_but_incomplete = filing_manifest(
            tmp_path, (original, missing_row), (accession, accession)
        )
        same_and_equal = filing_manifest(tmp_path, (original, duplicate), (accession, accession))

        for manifest, docs, expected in (
            (same, [first.doc_id, second], Sufficiency.CONFLICTING),
            (different, [first.doc_id, second], Sufficiency.SUFFICIENT),
            (None, [first.doc_id, second], Sufficiency.SUFFICIENT),
            (same, [first.doc_id], Sufficiency.SUFFICIENT),
            (same_but_incomplete, [first.doc_id, third], Sufficiency.INSUFFICIENT),
            (same_and_equal, [first.doc_id, fourth], Sufficiency.SUFFICIENT),
        ):
            result = await run_evidence_retrieval(
                RetrievalDeps(factory, None, None, official_references=manifest),
                body=body.model_copy(update={"allowed_doc_ids": docs}),
                deadline=monotonic() + 30,
            )
            assert result.sufficiency is expected
            recheck = result.manifest_ref["statement_recheck"]
            examined = {str(first.doc_id)}
            if expected is Sufficiency.CONFLICTING:
                examined.add(str(second))
                assert not result.answer_slots
                assert any(
                    source.doc_id == second and source.quote == "Consolidated Statement of Income"
                    for item in result.items
                    for source in item.source_fragments
                )
            elif expected is Sufficiency.INSUFFICIENT:
                examined.add(str(third))
                assert not result.answer_slots and recheck["incomplete_reason"] is not None
            else:
                assert result.answer_slots
                if fourth in docs:
                    examined.add(str(fourth))
            assert set(recheck["document_ids"]) == examined
    finally:
        await original_runtime.close()
        await facts.close()

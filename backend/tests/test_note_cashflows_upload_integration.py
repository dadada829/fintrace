"""B4 完整原件经 HTTP 上传、队列重启恢复及独立 P5 回读；只用隔离 schema。"""

import asyncio
import hashlib
import json
import os
import uuid
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from app.config.models import IngestSection
from app.db.models.chunks import Chunk
from app.db.models.facts import Fact
from app.db.models.ingest import Table, TableCell
from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.embed.client import EmbeddingClient
from app.facts.committer import _load_note_tables
from app.facts.note_cashflows import CASH_FLOW_METRICS
from app.facts.production import FactProductionRuntime, get_job, producer_digest
from app.ingest.jobs import IngestRuntime
from tests import test_other_facts_integration as other_fixtures
from tests.test_note_cashflows import POSITIVES, ROOT
from tests.test_upload_facts_integration import api_app, count_document_facts

contract = other_fixtures.contract
pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


async def processing(client, doc_id):
    response = await client.get(f"/api/v1/documents/{doc_id}/fact-production")
    assert response.status_code == 200
    return response.json()["data"]


async def uploaded(client, path, raw):
    response = await client.post("/api/v1/documents", files={"file": (path.name, raw)})
    assert response.status_code == 202
    job_id = response.json()["data"]["job_id"]
    async with asyncio.timeout(600):
        while True:
            response = await client.get(f"/api/v1/ingest-jobs/{job_id}")
            response.raise_for_status()
            state = response.json()["data"]
            if state["status"] in {"succeeded", "failed"}:
                assert state["status"] == "succeeded", state
                return state
            await asyncio.sleep(0.2)


async def finished(factory, job_id):
    async with asyncio.timeout(600):
        while True:
            result = await get_job(factory, job_id)
            if result.status not in {"pending", "running"}:
                assert result.status == "succeeded", (result.status, result.reason, result.error)
                return result
            await asyncio.sleep(0.2)


@pytest.mark.parametrize("contract", [set()], indirect=True)
async def test_original_http_upload_recovery_and_zero_readback(contract, monkeypatch):
    factory, reader, _, schema = contract
    code = producer_digest()
    facts = FactProductionRuntime(factory)
    ingest = IngestRuntime(
        factory,
        IngestSection(ocr_enabled=False, auto_embed_enabled=False),
        EmbeddingClient(base_url="", api_key="", model="unused"),
        facts=facts,
    )
    app = api_app(ingest, facts)
    receipts = []
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://b4-test"
        ) as client:
            for index, source in enumerate(dict.fromkeys(r["source"] for r in POSITIVES)):
                refs = [r for r in POSITIVES if r["source"] == source]
                path = ROOT / source
                raw = await asyncio.to_thread(path.read_bytes)
                queued = []
                if index == 1:
                    # 在真实 pending 事务提交后、调度开始前停机，不改业务状态或结果。
                    monkeypatch.setattr(facts, "start", queued.append)
                state = await uploaded(client, path, raw)
                doc_id = uuid.UUID(state["doc_id"])
                queued_state = await processing(client, doc_id)
                job_id = uuid.UUID(queued_state["job_id"])
                snapshot_sha = None
                if index == 1:
                    assert queued == [job_id]
                    pending = await get_job(factory, job_id)
                    assert pending.status == "pending" and pending.attempt == 0
                    snapshot_sha = pending.source_snapshot_sha256
                    assert await count_document_facts(reader, doc_id) == 0
                    await ingest.close()
                    await facts.close()
                    facts = FactProductionRuntime(factory)
                    ingest = IngestRuntime(
                        factory,
                        IngestSection(ocr_enabled=False, auto_embed_enabled=False),
                        EmbeddingClient(base_url="", api_key="", model="unused"),
                        facts=facts,
                    )
                    app.state.ingest, app.state.facts = ingest, facts
                    facts.start_recovery()
                result = await finished(factory, job_id)
                assert result.producer_sha256 == code
                assert result.source_file_sha256 == hashlib.sha256(raw).hexdigest()
                if snapshot_sha:
                    assert result.source_snapshot_sha256 == snapshot_sha and result.attempt == 1
                async with reader() as session:
                    rows = list(
                        (
                            await session.scalars(
                                select(Fact)
                                .join(TableCell, Fact.source_cell_id == TableCell.cell_id)
                                .join(Table, TableCell.table_id == Table.table_id)
                                .where(
                                    Table.doc_id == doc_id,
                                    Fact.metric_code.in_(CASH_FLOW_METRICS),
                                    Fact.superseded_by.is_(None),
                                )
                            )
                        ).all()
                    )
                    assert len(rows) == len(refs)
                    tables = await _load_note_tables(
                        session, doc_id, {r["table_ordinal"] for r in refs}
                    )
                    sources = []
                    for ref in refs:
                        fact = next(
                            f
                            for f in rows
                            if f.metric_code == ref["metric_code"]
                            and str(f.period_end) == ref["period_end"]
                        )
                        assert fact.value_num == Decimal(ref["value"])
                        assert fact.source_authority == "note"
                        cell = await session.get(TableCell, fact.source_cell_id)
                        table = await session.get(Table, cell.table_id)
                        chunk = await session.get(Chunk, fact.source_chunk_id)
                        value = qualify_fact(
                            fact,
                            cell,
                            table,
                            chunk,
                            result.source_file_sha256,
                            note_table=tables[table.ordinal],
                        )
                        assert SnapshotFact.model_validate_json(value.model_dump_json()) == value
                        sources.append(
                            {"reference": ref, "snapshot": value.model_dump(mode="json")}
                        )
                    total_before = await session.scalar(select(func.count()).select_from(Fact))
                # 完整原件重复上传沿用同一文档和事实作业，不产生新版本。
                repeated = await uploaded(client, path, raw)
                assert repeated["doc_id"] == str(doc_id)
                assert (await processing(client, doc_id))["job_id"] == str(job_id)
                async with reader() as session:
                    assert (
                        await session.scalar(select(func.count()).select_from(Fact)) == total_before
                    )
                receipts.append(
                    {
                        "source": source,
                        "doc_id": str(doc_id),
                        "job_id": str(job_id),
                        "recovered_from_pending": index == 1,
                        "attempt": result.attempt,
                        "unchanged_snapshot_sha256": snapshot_sha,
                        "duplicate_upload_unchanged": True,
                        "facts": sources,
                    }
                )
    finally:
        await ingest.close()
        await facts.close()
    assert producer_digest() == code
    if output := os.environ.get("FINTRACE_B4_UPLOAD_RESULT"):
        path = await asyncio.to_thread(Path(output).resolve)
        assert path.is_relative_to(ROOT / "docs/implementation")
        with path.open("x", encoding="utf8") as stream:
            json.dump(
                {
                    "app_sha256": code,
                    "schema": schema,
                    "scope": (
                        "Complete originals over HTTP/ASGI, actual queued-job restart, "
                        "separate read-only P5 replay; not report publication or browser"
                    ),
                    "model_calls": 0,
                    "rows": receipts,
                },
                stream,
                ensure_ascii=False,
                indent=2,
            )
            stream.write("\n")

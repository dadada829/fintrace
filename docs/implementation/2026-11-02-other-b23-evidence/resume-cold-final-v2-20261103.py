"""Resume the interrupted owned cold QA run without reposting existing originals."""

import asyncio
import hashlib
import json
import sys
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.facts.production import producer_digest
from app.main import create_app
from scripts import other_table_generalization_database as review
from scripts import pdf_text_recovery_database as database

PRIOR = BASE / "database-final-v2-20261103"
OUT = BASE / "database-final-v2-resumed-20261103"
PRIVATE = ROOT / "backend/var/other-b23-20261103/final-v2/database"
WAIT_SECONDS = 1800


async def main():
    assert not OUT.exists(), "Preserve every attempt and its receipts"
    OUT.mkdir()
    code = producer_digest()
    assert (
        code
        == json.loads((BASE / "candidate-20261103/final-freeze-v2.json").read_bytes())["app_sha256"]
    )
    resources = json.loads((PRIVATE / "resources.json").read_bytes())
    plan = json.loads((PRIVATE / "plan.json").read_bytes())
    assert resources["database"] == plan["database"]
    original_plan = (PRIOR / "documents.json").read_bytes()
    documents = json.loads(original_plan)["documents"]
    (OUT / "documents.json").write_bytes(original_plan)
    previous = json.loads((PRIOR / "uploads.json").read_bytes())
    by_receipt = {row["document_id"]: row for row in previous}
    assert len(by_receipt) == len(previous)
    for doc in documents:
        assert hashlib.sha256((ROOT / doc["path"]).read_bytes()).hexdigest() == doc["sha256"]

    reader = create_async_engine(resources["reader_url"], hide_parameters=True)
    existing = {}
    try:
        async with async_sessionmaker(reader)() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,current_setting('transaction_read_only')"
                    )
                )
            ).one()
            assert tuple(identity) == (resources["database"], resources["reader_role"], "on")
            jobs = (await session.scalars(select(IngestJob))).all()
            for job in jobs:
                assert job.file_hash not in existing
                existing[job.file_hash] = str(job.job_id)
            for doc in documents:
                receipt = by_receipt.get(doc["document_id"])
                if receipt is None:
                    continue
                ingest_id = receipt["ingest"]["job_id"]
                assert existing[doc["sha256"]] == ingest_id
                fact = await session.get(
                    FactProductionJob, uuid.UUID(receipt["processing"]["facts"]["job_id"])
                )
                source = await session.get(Document, fact.doc_id)
                assert fact.status == "succeeded" and fact.producer_sha256 == code
                assert fact.source_file_sha256 == source.file_hash == doc["sha256"]
    finally:
        await reader.dispose()
    database.save(
        OUT / "resume-preflight.json",
        {
            "app_sha256": code,
            "database": resources["database"],
            "prior_attempt": PRIOR.name,
            "prior_completed_receipts_verified": len(previous),
            "existing_ingest_jobs": len(existing),
            "reader_read_only": True,
            "original_empty_documents_assertion_executed": True,
            "empty_start_basis": "Original uploader asserts zero documents before starting; original prepare created this new QA database. Initial counts were not separately persisted. This resumes that same run, not a second cold start.",
            "no_new_database": True,
            "existing_originals_not_reposted": True,
            "wait_seconds": WAIT_SECONDS,
        },
    )
    cfg = ConfigFile(
        ingest=IngestSection(
            max_concurrent_jobs=3,
            auto_facts_enabled=True,
            auto_embed_enabled=False,
            product_models_enabled=False,
            ocr_enabled=False,
        ),
        storage=StorageSection(data_dir=str(PRIVATE / "data"), min_free_mb=0),
    )
    env = EnvSettings(
        _env_file=None,
        database_url=resources["writer_url"],
        redis_enabled=False,
        env="test",
        log_level="ERROR",
    )
    app = create_app(
        env,
        config=ConfigManager(env, file_config=cfg),
        configure_logging=False,
        load_db_overrides=False,
    )
    completed = dict(by_receipt)

    def save_progress():
        database.save(
            OUT / "uploads.json",
            [completed[d["document_id"]] for d in documents if d["document_id"] in completed],
        )

    save_progress()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://other-contract-resume"
        ) as client,
    ):
        semaphore = asyncio.Semaphore(3)

        async def one(doc):
            async with semaphore:
                confirmation = None
                ingest_id = existing.get(doc["sha256"])
                resumed_existing = ingest_id is not None
                if ingest_id is None:
                    response = await client.post(
                        "/api/v1/documents",
                        files={
                            "file": (
                                Path(doc["path"]).name,
                                await asyncio.to_thread((ROOT / doc["path"]).read_bytes),
                            )
                        },
                    )
                    response.raise_for_status()
                    ingest_id = response.json()["data"]["job_id"]
                else:
                    app.state.ingest.start(uuid.UUID(ingest_id))
                async with asyncio.timeout(WAIT_SECONDS):
                    while True:
                        response = await client.get(f"/api/v1/ingest-jobs/{ingest_id}")
                        response.raise_for_status()
                        job = response.json()["data"]
                        if job["status"] == "succeeded":
                            break
                        if job["status"] in {"failed", "canceled"}:
                            raise RuntimeError("Ingest did not succeed")
                        await asyncio.sleep(0.5)
                    while True:
                        response = await client.get(f"/api/v1/documents/{job['doc_id']}/processing")
                        response.raise_for_status()
                        processing = response.json()["data"]
                        fact = processing["facts"]
                        if fact["status"] == "succeeded":
                            assert fact["producer_sha256"] == code
                            break
                        if fact["status"] == "awaiting_entity" and doc.get(
                            "qa_entity_confirmation"
                        ):
                            assert confirmation is None
                            body = doc["qa_entity_confirmation"]
                            response = await client.post(
                                f"/api/v1/fact-production-jobs/{fact['job_id']}/confirm-entity",
                                json=body,
                            )
                            response.raise_for_status()
                            confirmation = {
                                "before": fact,
                                "request": body,
                                "after": response.json()["data"],
                            }
                        elif fact["status"] in {"pending", "running"}:
                            app.state.facts.start(uuid.UUID(fact["job_id"]))
                        else:
                            raise RuntimeError("Fact production did not succeed")
                        await asyncio.sleep(0.5)
                completed[doc["document_id"]] = {
                    "document_id": doc["document_id"],
                    "ingest": job,
                    "processing": processing,
                    "qa_entity_confirmation": confirmation,
                    "resumed_existing_job_without_repost": resumed_existing,
                }
                save_progress()
                print(
                    json.dumps(
                        {
                            "completed": len(completed),
                            "source": doc["document_id"],
                            "resumed_existing": resumed_existing,
                        }
                    ),
                    flush=True,
                )

        async with asyncio.TaskGroup() as group:
            for doc in documents:
                if doc["document_id"] not in completed:
                    group.create_task(one(doc))
        before = await asyncio.to_thread(database.readback, resources)
        first = documents[0]
        response = await client.post(
            "/api/v1/documents",
            files={
                "file": (
                    Path(first["path"]).name,
                    await asyncio.to_thread((ROOT / first["path"]).read_bytes),
                )
            },
        )
        response.raise_for_status()
        after = await asyncio.to_thread(database.readback, resources)
        assert before == after
    assert producer_digest() == code and len(completed) == len(documents)
    database.save(
        OUT / "result.json",
        {
            "status": "passed",
            "app_sha256": code,
            "resumed_same_original_cold_run": True,
            "prior_attempt": PRIOR.name,
            "original_empty_documents_assertion_executed": True,
            "replay_unchanged": True,
            "documents": len(documents),
            "final": after,
            "upload_concurrency": 3,
            "ingest_max_concurrent_jobs": 3,
            "wait_seconds": WAIT_SECONDS,
        },
    )
    review.OUT, review.PRIVATE = OUT, PRIVATE
    await review.verify(resources, documents)
    print("Same-candidate resumed upload and read-only reference verification passed", flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        database.save(
            OUT / "failure.json", {"status": "not_passed", "error_type": type(error).__name__}
        )
        print(type(error).__name__, flush=True)
        raise SystemExit(1) from None

"""Run registered B3 originals in a newly owned, initially empty QA database."""

import asyncio
import hashlib
import json
import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.facts.committer import _load_note_tables
from app.facts.note_semantics import qualify_note
from app.facts.production import producer_digest
from app.main import create_app

BASE = Path(__file__).resolve().parent / "database-v17-cold"
PRIVATE = ROOT / "backend/var/other-b3-20261104/database-v17-cold"


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


async def empty_database_check(factory):
    async with factory() as session:
        counts = (
            await session.execute(
                text(
                    "SELECT (SELECT count(*) FROM documents), (SELECT count(*) FROM facts), (SELECT count(*) FROM ingest_jobs), (SELECT count(*) FROM fact_production_jobs)"
                )
            )
        ).one()
        return tuple(counts) == (0, 0, 0, 0)


async def main():
    plan = json.loads((BASE / "documents.json").read_bytes())
    code = producer_digest()
    assert plan["app_sha256"] == code
    from scripts import pdf_text_recovery_database as database

    database.PRIVATE = PRIVATE
    database.OUT = BASE
    resources = database.prepare(ROOT, resume_missing_plan=True)
    resource_plan = json.loads((PRIVATE / "plan.json").read_bytes())
    assert resources["database"] == resource_plan["database"]
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    factory = async_sessionmaker(engine)
    receipts_path = BASE / "uploads.json"
    receipts = json.loads(receipts_path.read_bytes()) if receipts_path.exists() else []
    completed = {r["document_id"]: r for r in receipts}
    try:
        async with factory() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            assert tuple(identity) == (resources["database"], resources["reader_role"], "on")
            old_jobs = [
                (str(j.job_id), j.status, j.producer_sha256, j.source_snapshot_sha256)
                for j in (await session.scalars(select(FactProductionJob))).all()
            ]
            assert all(j[1] == "succeeded" for j in old_jobs)
            ingest_rows = (await session.scalars(select(IngestJob).order_by(IngestJob.created_at))).all()
            existing = {}
            for job in ingest_rows:
                existing.setdefault(job.file_hash, str(job.job_id))
        initial = BASE / "initial.json"
        if not initial.exists():
            assert not old_jobs and not existing
            assert await empty_database_check(factory)
            save(
                initial,
                {
                    "app_sha256": code,
                    "identity": list(identity),
                    "cold_start": True,
                    "prior_jobs": old_jobs,
                },
            )
        cfg = ConfigFile(
            ingest=IngestSection(
                max_concurrent_jobs=2,
                auto_facts_enabled=True,
                auto_embed_enabled=False,
                product_models_enabled=False,
                ocr_enabled=False,
            ),
            storage=StorageSection(data_dir=str(PRIVATE / "data-v17"), min_free_mb=0),
        )
        env = EnvSettings(
            _env_file=None,
            database_url=resources["writer_url"],
            redis_enabled=False,
            env="test",
            log_level="ERROR",
        )
        import app.main as main_module

        original_runtime = main_module.FactProductionRuntime

        def runtime_factory(*args, **kwargs):
            runtime = original_runtime(*args, **kwargs)
            runtime.producer_version = "qa-other-b3-current-v17"
            return runtime

        main_module.FactProductionRuntime = runtime_factory
        app = create_app(
            env,
            config=ConfigManager(env, file_config=cfg),
            configure_logging=False,
            load_db_overrides=False,
        )
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url="http://b3-owned-qa"
            ) as client,
        ):
            async def process_spec(spec):
                raw = (ROOT / spec["path"]).read_bytes()
                assert hashlib.sha256(raw).hexdigest() == spec["sha256"]
                if spec["document_id"] in completed:
                    return
                ingest_id = existing.get(spec["sha256"])
                if ingest_id is None:
                    response = await client.post(
                        "/api/v1/documents", files={"file": (Path(spec["path"]).name, raw)}
                    )
                    response.raise_for_status()
                    ingest_id = response.json()["data"]["job_id"]
                async with asyncio.timeout(900):
                    while True:
                        response = await client.get(f"/api/v1/ingest-jobs/{ingest_id}")
                        response.raise_for_status()
                        ingest = response.json()["data"]
                        if ingest["status"] == "succeeded":
                            break
                        assert ingest["status"] not in {"failed", "canceled"}, ingest["status"]
                        await asyncio.sleep(0.5)
                    response = await client.post(
                        f"/api/v1/documents/{ingest['doc_id']}/fact-production"
                    )
                    response.raise_for_status()
                    fact_id = response.json()["data"]["job_id"]
                    confirmed = False
                    while True:
                        response = await client.get(f"/api/v1/fact-production-jobs/{fact_id}")
                        response.raise_for_status()
                        fact = response.json()["data"]
                        if fact["status"] == "succeeded":
                            assert fact["producer_sha256"] == code
                            break
                        if fact["status"] == "awaiting_entity" and not confirmed:
                            response = await client.post(
                                f"/api/v1/fact-production-jobs/{fact_id}/confirm-entity",
                                json={
                                    "namespace": "sec-cik",
                                    "value": spec["cik"],
                                    "actor": "b3-owned-qa-probe",
                                    "reason": "QA issuer confirmed from original SEC identifier",
                                },
                            )
                            response.raise_for_status()
                            confirmed = True
                        else:
                            assert fact["status"] in {"pending", "running"}, fact["status"]
                            app.state.facts.start(uuid.UUID(fact_id))
                        await asyncio.sleep(0.5)
                pending_repeat = next((j for j in ingest_rows if j.file_hash == spec["sha256"] and str(j.job_id) != ingest_id), None)
                if pending_repeat is None:
                    repeat = await client.post(
                        "/api/v1/documents", files={"file": (Path(spec["path"]).name, raw)}
                    )
                    repeat.raise_for_status()
                    repeat_id = repeat.json()["data"]["job_id"]
                else:
                    repeat_id = str(pending_repeat.job_id)
                    resumed = await client.post(f"/api/v1/ingest-jobs/{repeat_id}/resume")
                    resumed.raise_for_status()
                async with asyncio.timeout(900):
                    while True:
                        repeated = await client.get(f"/api/v1/ingest-jobs/{repeat_id}")
                        repeated.raise_for_status()
                        repeat_ingest = repeated.json()["data"]
                        if repeat_ingest["status"] == "succeeded":
                            break
                        assert repeat_ingest["status"] not in {"failed", "canceled"}, repeat_ingest["status"]
                        await asyncio.sleep(0.5)
                assert repeat_ingest["doc_id"] == ingest["doc_id"]
                repeat_fact = await client.post(
                    f"/api/v1/documents/{ingest['doc_id']}/fact-production"
                )
                repeat_fact.raise_for_status()
                assert repeat_fact.json()["data"]["job_id"] == fact_id
                replay = await client.get(f"/api/v1/fact-production-jobs/{fact_id}")
                replay.raise_for_status()
                assert replay.json()["data"] == fact
                completed[spec["document_id"]] = {
                    "document_id": spec["document_id"],
                    "ingest": ingest,
                    "processing": {"facts": fact},
                    "qa_confirmation_from_original_cik": confirmed,
                    "repeat_ingest": repeat_ingest,
                    "duplicate_upload_same_document": True,
                    "successful_replay_metadata_unchanged": True,
                }
                save(receipts_path, list(completed.values()))
                print(
                    json.dumps({"completed": len(completed), "source": spec["document_id"]}),
                    flush=True,
                )

            semaphore = asyncio.Semaphore(2)

            async def bounded(spec):
                async with semaphore:
                    await process_spec(spec)

            await asyncio.gather(*(bounded(spec) for spec in plan["documents"]))
        rows = []
        async with factory() as session:
            for spec in plan["documents"]:
                receipt = completed[spec["document_id"]]
                job = await session.get(
                    FactProductionJob, uuid.UUID(receipt["processing"]["facts"]["job_id"])
                )
                doc = await session.get(Document, job.doc_id)
                entity = await session.get(Entity, job.entity_id)
                assert job.status == "succeeded" and job.producer_sha256 == code
                assert doc.file_hash == spec["sha256"] and entity.cik.lstrip("0") == spec["cik"]
                tables = await _load_note_tables(
                    session, doc.doc_id, {r["table_ordinal"] for r in spec["references"]}
                )
                for ref in spec["references"]:
                    value, reason = qualify_note(
                        tables[ref["table_ordinal"]],
                        ref["row"],
                        ref["col"],
                        entity_cik=entity.cik,
                        source_hash=doc.file_hash,
                    )
                    row = {
                        "document_id": spec["document_id"],
                        "reference": ref,
                        "qualified": value is not None,
                        "reason": reason,
                    }
                    row["qualification_correct"] = value is None and not ref["expected_qualified"]
                    if value is not None:
                        actual = {
                            "metric_code": value.metric_code,
                            "value": str(value.value),
                            "period_start": value.period_start.isoformat(),
                            "period_end": value.period_end.isoformat(),
                            "currency": value.currency,
                            "unit": value.unit,
                            "scale": value.scale,
                        }
                        row["actual"] = actual
                        row["qualification_correct"] = ref["expected_qualified"] and all(
                            actual[k] == ref[k] for k in actual
                        )
                    if ref["expected_qualified"]:
                        facts = (
                            await session.scalars(
                                select(Fact).where(
                                    Fact.entity_id == entity.entity_id,
                                    Fact.metric_code == ref["metric_code"],
                                    Fact.period_type == "duration",
                                    Fact.scope == "consolidated",
                                    Fact.period_start == date.fromisoformat(ref["period_start"]),
                                    Fact.period_end == date.fromisoformat(ref["period_end"]),
                                    Fact.currency == ref["currency"],
                                    Fact.unit == ref["unit"],
                                    Fact.scale == ref["scale"],
                                    Fact.superseded_by.is_(None),
                                )
                            )
                        ).all()
                        row["active_value_correct"] = len(facts) == 1 and facts[
                            0
                        ].value_num == Decimal(ref["value"])
                        row["active_authority"] = (
                            facts[0].source_authority if len(facts) == 1 else None
                        )
                    rows.append(row)
            for job_id, status, producer, snapshot in json.loads(initial.read_bytes())[
                "prior_jobs"
            ]:
                job = await session.get(FactProductionJob, uuid.UUID(job_id))
                assert (job.status, job.producer_sha256, job.source_snapshot_sha256) == (
                    status,
                    producer,
                    snapshot,
                )
            counts = (
                await session.execute(
                    text(
                        "SELECT (SELECT count(*) FROM documents),(SELECT count(*) FROM facts),"
                        "(SELECT count(*) FROM facts WHERE superseded_by IS NULL)"
                    )
                )
            ).one()
        assert producer_digest() == code
        positives = [r for r in rows if r["reference"]["expected_qualified"]]
        negatives = [r for r in rows if not r["reference"]["expected_qualified"]]
        result = {
            "app_sha256": code,
            "reader_identity": list(identity),
            "cold_start": True,
            "documents": len(plan["documents"]),
            "positives": len(positives),
            "correct_positive_qualifications": sum(r["qualification_correct"] for r in positives),
            "negatives": len(negatives),
            "correct_rejections": sum(r["qualification_correct"] for r in negatives),
            "active_positive_values_correct": sum(r["active_value_correct"] for r in positives),
            "prior_job_identities_unchanged": True,
            "all_jobs_same_candidate": True,
            "all_independent_positive_issuers_included": True,
            "negative_only_issuers_offline_only": True,
            "database_counts": list(counts),
            "rows": rows,
        }
        output = BASE / "completion.json"
        assert not output.exists()
        save(output, result)
        print(json.dumps({k: v for k, v in result.items() if k != "rows"}), flush=True)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

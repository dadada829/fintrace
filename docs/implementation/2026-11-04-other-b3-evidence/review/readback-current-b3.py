"""Read every frozen B3 cell from the owned QA database using its read-only role."""

import asyncio
import json
import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document
from app.facts.committer import _load_note_tables
from app.facts.note_semantics import qualify_note
from app.facts.production import producer_digest
from app.facts.query import query_facts

BASE = Path(__file__).resolve().parent


async def main():
    output = BASE / "database-v16-recheck" / sys.argv[1]
    output.parent.mkdir(exist_ok=True)
    if output.exists():
        raise RuntimeError("Preserve every readback receipt")
    resources = json.loads(
        (ROOT / "backend/var/other-b3-20261104/database-v1/resources.json").read_bytes()
    )
    docs = []
    receipts = {}
    for directory in ("database-v1-resumed", "database-v15-incremental"):
        docs += json.loads((BASE / directory / "documents.json").read_bytes())["documents"]
        receipts.update(
            {
                r["document_id"]: r
                for r in json.loads((BASE / directory / "uploads.json").read_bytes())
            }
        )
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    code = producer_digest()
    rows, jobs, mismatches = [], [], []
    try:
        async with async_sessionmaker(engine)() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(identity) != (resources["database"], resources["reader_role"], "on"):
                raise RuntimeError("Read-only identity mismatch")
            for spec in docs:
                receipt = receipts[spec["document_id"]]
                job = await session.get(
                    FactProductionJob, uuid.UUID(receipt["processing"]["facts"]["job_id"])
                )
                doc = await session.get(Document, job.doc_id)
                entity = await session.get(Entity, job.entity_id)
                if job.status != "succeeded" or doc.file_hash != spec["sha256"]:
                    raise RuntimeError("Job/source identity mismatch")
                if job.producer_sha256 != receipt["processing"]["facts"]["producer_sha256"]:
                    raise RuntimeError("Historical successful job was rewritten")
                jobs.append(
                    {
                        "document_id": spec["document_id"],
                        "job_id": str(job.job_id),
                        "status": job.status,
                        "producer_sha256": job.producer_sha256,
                    }
                )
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
                    actual = {"qualified": value is not None, "reason": reason}
                    correct = value is None and not ref["expected_qualified"]
                    if value is not None:
                        actual.update(
                            metric_code=value.metric_code,
                            value=str(value.value),
                            period_start=value.period_start.isoformat()
                            if value.period_start
                            else None,
                            period_end=value.period_end.isoformat(),
                            currency=value.currency,
                            unit=value.unit,
                            scale=value.scale,
                        )
                        correct = ref["expected_qualified"] and all(
                            actual[k] == ref[k]
                            for k in (
                                "metric_code",
                                "value",
                                "period_start",
                                "period_end",
                                "currency",
                                "unit",
                                "scale",
                            )
                        )
                    row = {
                        "document_id": spec["document_id"],
                        "reference": ref,
                        "actual": actual,
                        "qualification_correct": correct,
                    }
                    if ref["expected_qualified"]:
                        fact = (
                            await session.scalars(
                                select(Fact).where(
                                    Fact.entity_id == entity.entity_id,
                                    Fact.metric_code == ref["metric_code"],
                                    Fact.period_type == "duration",
                                    Fact.period_start == date.fromisoformat(ref["period_start"]),
                                    Fact.period_end == date.fromisoformat(ref["period_end"]),
                                    Fact.scope == "consolidated",
                                    Fact.currency == ref["currency"],
                                    Fact.unit == ref["unit"],
                                    Fact.scale == ref["scale"],
                                    Fact.superseded_by.is_(None),
                                )
                            )
                        ).one_or_none()
                        row["active_value_correct"] = (
                            fact is not None and fact.value_num == Decimal(ref["value"])
                        )
                        views = await query_facts(
                            session,
                            entity_id=entity.entity_id,
                            metric_code=ref["metric_code"],
                            scope="consolidated",
                            period_type="duration",
                            currency=ref["currency"],
                            period_start=date.fromisoformat(ref["period_start"]),
                            period_end=date.fromisoformat(ref["period_end"]),
                        )
                        matches = [
                            v for v in views if (v.unit, v.scale) == (ref["unit"], ref["scale"])
                        ]
                        row["query_correct"] = len(matches) == 1 and all(
                            v.scaled_value == Decimal(ref["value"]) * ref["scale"] for v in views
                        )
                        row["query_source_complete"] = len(matches) == 1 and bool(
                            matches[0].source.cell_id and matches[0].source.chunk_id
                        )
                        row["active_authority"] = fact.source_authority if fact else None
                        row["actual_active_value"] = str(fact.value_num) if fact else None
                        if not row["active_value_correct"]:
                            mismatches.append(
                                {
                                    "document_id": spec["document_id"],
                                    "reference": ref,
                                    "actual_active_value": row["actual_active_value"],
                                }
                            )
                    rows.append(row)
            counts = (
                await session.execute(
                    text(
                        "SELECT (SELECT count(*) FROM documents), (SELECT count(*) FROM ingest_jobs), (SELECT count(*) FROM fact_production_jobs), (SELECT count(*) FROM facts), (SELECT count(*) FROM facts WHERE superseded_by IS NULL)"
                    )
                )
            ).one()
        if producer_digest() != code:
            raise RuntimeError("Application changed during readback")
        positives = [r for r in rows if r["reference"]["expected_qualified"]]
        negatives = [r for r in rows if not r["reference"]["expected_qualified"]]
        result = {
            "app_sha256": code,
            "reader_identity": list(identity),
            "sample_role": "development engineering; mixed upload producer versions, not a new cold-start or independent trial",
            "documents": len(jobs),
            "references": len(rows),
            "positives": len(positives),
            "correct_positive_qualifications": sum(r["qualification_correct"] for r in positives),
            "negatives": len(negatives),
            "correct_rejections": sum(r["qualification_correct"] for r in negatives),
            "active_positive_values_correct": sum(r["active_value_correct"] for r in positives),
            "positive_mismatches": mismatches,
            "jobs": jobs,
            "query_values_correct": sum(r["query_correct"] for r in positives),
            "query_sources_complete": sum(r["query_source_complete"] for r in positives),
            "cold_start": False,
            "natural_business_gap_measurement": False,
            "counts": dict(
                zip(
                    ["documents", "ingest_jobs", "fact_jobs", "fact_records", "active_facts"],
                    counts,
                    strict=True,
                )
            ),
            "rows": rows,
        }
        output.open("x", encoding="utf-8").write(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        )
        print(
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k not in {"rows", "jobs", "positive_mismatches"}
                }
            )
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

"""Use persisted source cells to correct only the four registered mismatches in the existing QA DB."""
import asyncio
import hashlib
import json
import sys
import uuid
from dataclasses import asdict, replace
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Fact
from app.facts.committer import _existing_fact_query, _existing_source_rejection, _load_note_tables, _stored_excluded_groups, commit_facts
from app.facts.note_semantics import extract_note_table
from app.facts.production import producer_digest

BASE = Path(__file__).resolve().parent
OUT = BASE / "source-repair-existing-20261103d"

def save(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")

def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()

async def snapshot(session, excluded_ids=()):
    rows = (await session.execute(select(Fact).order_by(Fact.fact_id))).scalars().all()
    rows = [{c.name: getattr(f, c.name) for c in Fact.__table__.columns} for f in rows if f.fact_id not in excluded_ids]
    jobs = (await session.execute(select(FactProductionJob.job_id, FactProductionJob.status, FactProductionJob.attempt, FactProductionJob.producer_sha256, FactProductionJob.source_snapshot_sha256).order_by(FactProductionJob.job_id))).all()
    return {"facts": len(rows), "facts_sha256": digest(rows), "job_metadata_sha256": digest([list(x) for x in jobs]), "documents": await session.scalar(text("select count(*) from documents")), "ingest_jobs": await session.scalar(text("select count(*) from ingest_jobs")), "fact_jobs": len(jobs)}

async def main():
    assert not OUT.exists(), "Preserve prior correction receipts"
    OUT.mkdir()
    resources = json.loads((ROOT / "backend/var/other-b23-20261103/final-v2/database/resources.json").read_bytes())
    assert resources["database"] == "fintrace_pdf_216d0858b9ac"
    failures = json.loads((BASE / "database-incremental-existing-20261103/completion-readback.json").read_bytes())["positive_mismatches"]
    receipts = {r["document_id"]: r for r in json.loads((BASE / "database-incremental-existing-20261103/uploads.json").read_bytes())}
    assert len(failures) == 4
    code = producer_digest()
    engine = create_async_engine(resources["writer_url"], hide_parameters=True)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    groups = {}
    plan = []
    old_ids = set()
    async with factory() as session:
        assert await session.scalar(text("select current_database()")) == resources["database"]
        baseline = await snapshot(session)
        for failure in failures:
            ref = failure["reference"]
            job = await session.get(FactProductionJob, uuid.UUID(receipts[failure["document_id"]]["processing"]["facts"]["job_id"]))
            tables = await _load_note_tables(session, job.doc_id, {ref["table_ordinal"]})
            candidate = next(c for c in extract_note_table(tables[ref["table_ordinal"]]).candidates if c.source_cell == (ref["row"], ref["col"]) and c.metric_code == ref["metric_code"])
            assert candidate.value == Decimal(ref["value"])
            assert candidate.period_end.isoformat() == ref["period_end"]
            assert (candidate.unit, candidate.scale, candidate.currency) == (ref["unit"], ref["scale"], ref["currency"])
            old = await session.scalar(_existing_fact_query(entity_id=job.entity_id, candidate=candidate))
            assert str(old.value_num) == failure["actual_active_value"]
            excluded = await _stored_excluded_groups(session, job.doc_id)
            reason = await _existing_source_rejection(session, old, job.doc_id, excluded)
            assert reason is not None
            old_ids.add(old.fact_id)
            groups.setdefault((job.entity_id, job.doc_id), []).append(candidate)
            plan.append({"document_id": failure["document_id"], "old_fact_id": old.fact_id, "old_value": old.value_num, "old_source_table": old.source_table_ordinal, "old_source_cell": [old.source_row, old.source_col], "source_rejection": reason, "replacement": asdict(candidate)})
        baseline_others = await snapshot(session, old_ids)
    save("plan.json", {"database": resources["database"], "app_sha256": code, "targets": plan, "before": baseline, "no_reupload_or_reparse": True})

    checks = {}
    # Ordinary authority arbitration must still reject lower-ranked conflicting notes.
    async with factory() as session:
        reports = [await commit_facts(session, entity_id=e, document_id=d, candidates=c) for (e,d), c in groups.items()]
        assert sum(r.written for r in reports) == 0
        assert sum(r.rejected_conflicts for r in reports) == 4
        await session.rollback()
    checks["ordinary_authority_preserved"] = True
    # Revalidation cannot authorize a value fabricated by the caller.
    async with factory() as session:
        reports = [await commit_facts(session, entity_id=e, document_id=d, candidates=[replace(x, value=x.value+1) for x in c], revalidate_existing_sources=True) for (e,d), c in groups.items()]
        assert sum(r.written for r in reports) == 0
        await session.rollback()
    checks["forged_values_rejected"] = True
    async with factory() as session:
        reports = [await commit_facts(session, entity_id=e, document_id=d, candidates=c, revalidate_existing_sources=True) for (e,d), c in groups.items()]
        assert sum(r.written for r in reports) == sum(r.superseded for r in reports) == 4
        again = [await commit_facts(session, entity_id=e, document_id=d, candidates=c, revalidate_existing_sources=True) for (e,d), c in groups.items()]
        assert sum(r.written for r in again) == 0
        assert sum(r.duplicates for r in again) == 4
        await session.rollback()
    async with factory() as session:
        assert await snapshot(session) == baseline
    checks["transaction_rollback_unchanged"] = True
    checks["targeted_replay_idempotent"] = True
    save("guardrails.json", checks)
    if "--apply" not in sys.argv:
        await engine.dispose()
        print("Targeted rollback checks passed; no correction committed", flush=True)
        return
    async with factory() as session:
        reports = [await commit_facts(session, entity_id=e, document_id=d, candidates=c, revalidate_existing_sources=True) for (e,d), c in groups.items()]
        assert sum(r.written for r in reports) == sum(r.superseded for r in reports) == 4
        replacements = []
        new_ids = set()
        for (entity_id, doc_id), candidates in groups.items():
            for candidate in candidates:
                active = await session.scalar(_existing_fact_query(entity_id=entity_id, candidate=candidate))
                assert active.value_num == candidate.value
                old = next(x for x in plan if x["old_fact_id"] in old_ids and x["replacement"]["metric_code"] == candidate.metric_code and x["replacement"]["period_end"] == candidate.period_end and receipts[x["document_id"]]["processing"]["facts"]["entity_id"] == str(entity_id))
                previous = await session.get(Fact, old["old_fact_id"])
                assert previous.superseded_by == active.fact_id
                assert previous.value_num == old["old_value"]
                new_ids.add(active.fact_id)
                replacements.append({"old_fact_id": previous.fact_id, "new_fact_id": active.fact_id, "new_value": active.value_num, "metric_code": active.metric_code, "period_end": active.period_end, "source_table": active.source_table_ordinal, "source_cell": [active.source_row,active.source_col], "chosen_reason": active.chosen_reason})
        assert await snapshot(session, old_ids | new_ids) == baseline_others
        assert producer_digest() == code
        await session.commit()
    async with factory() as session:
        final = await snapshot(session)
    await engine.dispose()
    save("result.json", {"status": "passed", "scope": "four evidence-proven source corrections, not full B2.3 acceptance", "database": resources["database"], "app_sha256": code, "corrected": len(replacements), "old_rows_preserved": True, "other_facts_and_all_jobs_unchanged": True, "before": baseline, "after": final, "checks": checks, "replacements": replacements})
    print("Four source corrections committed in original database; old rows retained; other facts and all jobs unchanged", flush=True)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        import traceback
        if OUT.exists():save("failure.json", {"error_type":type(error).__name__, "message":str(error)[:200], "frames":[{"file":Path(f.filename).name,"line":f.lineno,"function":f.name} for f in traceback.extract_tb(error.__traceback__)[-8:]]})
        print(type(error).__name__, flush=True)
        raise SystemExit(1) from None

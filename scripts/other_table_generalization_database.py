"""新泛化候选：独立空库 HTTP 上传及受限 reader 持久资格复查。"""

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document
from app.facts.committer import _load_note_tables
from app.facts.extractor import extract_facts
from app.facts.note_semantics import note_candidate_reason, qualify_note
from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source
from scripts import other_table_repair_database as upload
from scripts import pdf_text_recovery_database as database

OUT = ROOT / "docs/implementation/2026-10-31-other-generalization-evidence/database"
PRIVATE = ROOT / "backend/var/other-generalization-20261031/database"
UPLOAD_CONCURRENCY = 1
WAIT_SECONDS = 300
VERIFY_ACTIVE_POSITIVES = False


async def verify(resources, documents):
    engine = create_async_engine(resources["reader_url"])
    rows = []
    uploaded = json.loads((OUT / "uploads.json").read_bytes())
    try:
        async with async_sessionmaker(engine)() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(identity) != (
                resources["database"],
                resources["reader_role"],
                "on",
            ):
                raise ValueError("独立只读身份不符")
            for expected, receipt in zip(documents, uploaded, strict=True):
                if expected["document_id"] != receipt["document_id"]:
                    raise ValueError("来源身份顺序不符")
                job = await session.get(
                    FactProductionJob,
                    uuid.UUID(receipt["processing"]["facts"]["job_id"]),
                )
                doc = await session.get(Document, job.doc_id)
                entity = await session.get(Entity, job.entity_id)
                if (
                    job.status != "succeeded"
                    or job.producer_sha256 != producer_digest()
                    or doc.file_hash != expected["sha256"]
                ):
                    raise ValueError("作业/原件/候选不符")
                payload = await session.scalar(
                    select(FactProductionJob.source_snapshot).where(
                        FactProductionJob.job_id == job.job_id
                    )
                )
                parsed = restore_source(payload, job.source_snapshot_sha256)
                candidates, _ = extract_facts(parsed.tables, parsed.blocks)
                stored = await _load_note_tables(
                    session,
                    doc.doc_id,
                    {r["table_ordinal"] for r in expected["references"]},
                )
                for ref in expected["references"]:
                    table = stored[ref["table_ordinal"]]
                    value, reason = qualify_note(
                        table,
                        ref["row"],
                        ref["col"],
                        entity_cik=entity.cik,
                        source_hash=doc.file_hash,
                    )
                    if not ref["expected_qualified"]:
                        if value is not None:
                            raise ValueError("持久反例被放行")
                        rows.append(
                            {
                                "document_id": expected["document_id"],
                                "reference": ref,
                                "disposition": "rejected",
                                "reason": reason,
                            }
                        )
                        continue
                    candidate = next(
                        c
                        for c in candidates
                        if c.source_authority == "note"
                        and c.source_table_ordinal == ref["table_ordinal"]
                        and c.source_cell == (ref["row"], ref["col"])
                    )
                    if value is None or note_candidate_reason(
                        table,
                        candidate,
                        entity_cik=entity.cik,
                        source_hash=doc.file_hash,
                    ):
                        raise ValueError("持久候选复查不符")
                    fact = (
                        await session.scalars(
                            select(Fact).where(
                                Fact.entity_id == entity.entity_id,
                                Fact.metric_code == candidate.metric_code,
                                Fact.period_type == candidate.period_type.value,
                                Fact.period_start == candidate.period_start,
                                Fact.period_end == candidate.period_end,
                                Fact.scope == candidate.scope.value,
                                Fact.unit == candidate.unit,
                                Fact.scale == candidate.scale,
                                Fact.currency == candidate.currency,
                                Fact.superseded_by.is_(None),
                            )
                        )
                    ).one()
                    if fact.value_num != candidate.value:
                        raise ValueError("事实与源格金额不符")
                    rows.append(
                        {
                            "document_id": expected["document_id"],
                            "reference": ref,
                            "disposition": "qualified_and_active_value_verified",
                            "active_authority": fact.source_authority,
                            "fact_id": str(fact.fact_id),
                        }
                    )
        database.save(
            OUT / "reference-cells.json",
            {
                "app_sha256": producer_digest(),
                "rows": rows,
                "qualified": sum(r["disposition"] != "rejected" for r in rows),
                "rejected": sum(r["disposition"] == "rejected" for r in rows),
                "reader_read_only": True,
            },
        )
    finally:
        await engine.dispose()


async def main():
    documents = json.loads((OUT / "documents.json").read_bytes())["documents"]
    upload.PRIVATE, upload.OUT = PRIVATE, OUT
    database.PRIVATE, database.OUT = PRIVATE, OUT
    resources = database.prepare(ROOT, resume_missing_plan=True)
    await upload.run(
        resources,
        documents=documents,
        concurrency=UPLOAD_CONCURRENCY,
        wait_seconds=WAIT_SECONDS,
        verify_active_positives=VERIFY_ACTIVE_POSITIVES,
    )
    await verify(resources, documents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, default=OUT)
    parser.add_argument("--private-dir", type=Path, default=PRIVATE)
    parser.add_argument("--upload-concurrency", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--wait-seconds", type=int, default=300)
    parser.add_argument("--verify-active-positives", action="store_true")
    args = parser.parse_args()
    OUT, PRIVATE = args.evidence_dir.resolve(), args.private_dir.resolve()
    UPLOAD_CONCURRENCY = args.upload_concurrency
    WAIT_SECONDS = args.wait_seconds
    VERIFY_ACTIVE_POSITIVES = args.verify_active_positives
    if not OUT.is_relative_to(ROOT / "docs/implementation") or not PRIVATE.is_relative_to(
        ROOT / "backend/var"
    ):
        raise SystemExit("验证目录必须位于工作区登记范围")
    if (OUT / "result.json").exists():
        raise SystemExit("已完成的冷启动结果不得覆盖；只读复查请调用 verify")
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001 -- CLI 只记录错误类型，避免泄漏数据库凭据
        database.save(
            OUT / "failure.json",
            {"status": "not_passed", "error_type": type(exc).__name__},
        )
        raise SystemExit(type(exc).__name__) from None

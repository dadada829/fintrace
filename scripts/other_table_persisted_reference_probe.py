"""C4 最终候选由独立 reader 回查 17 格资格、活跃主表与去重裁决。"""

from __future__ import annotations

import asyncio
import json
import sys
from decimal import Decimal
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
from app.facts.note_semantics import note_candidate_reason
from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source


async def main() -> None:
    private = ROOT / "backend/var/other-table-repair-20261030/c4-v2"
    out = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/c4/final"
    resources = json.loads((private / "resources.json").read_bytes())
    uploads = json.loads((out / "uploads.json").read_bytes())
    plan = json.loads(
        (ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes()
    )
    engine = create_async_engine(resources["reader_url"])
    rows = []
    code = producer_digest()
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
            if tuple(identity) != (resources["database"], resources["reader_role"], "on"):
                raise ValueError("独立只读身份不符")
            for document, uploaded in zip(plan["documents"], uploads, strict=True):
                if document["document_id"] != uploaded["document_id"]:
                    raise ValueError("来源顺序不符")
                import uuid

                job = await session.get(
                    FactProductionJob, uuid.UUID(uploaded["processing"]["facts"]["job_id"])
                )
                doc = await session.get(Document, job.doc_id)
                entity = await session.get(Entity, job.entity_id)
                if (
                    job.status != "succeeded"
                    or job.producer_sha256 != code
                    or doc.file_hash != document["sha256"]
                ):
                    raise ValueError("作业/源码/原件身份不符")
                payload = await session.scalar(
                    select(FactProductionJob.source_snapshot).where(
                        FactProductionJob.job_id == job.job_id
                    )
                )
                parsed = restore_source(payload, job.source_snapshot_sha256)
                candidates, _ = extract_facts(parsed.tables, parsed.blocks)
                ordinals = {r["table_ordinal"] for r in document["references"]}
                stored = await _load_note_tables(session, doc.doc_id, ordinals)
                for ref in document["references"]:
                    candidate = next(
                        c
                        for c in candidates
                        if c.source_table_ordinal == ref["table_ordinal"]
                        and c.source_cell == (ref["row"], ref["col"])
                    )
                    error = note_candidate_reason(
                        stored[ref["table_ordinal"]],
                        candidate,
                        entity_cik=entity.cik,
                        source_hash=doc.file_hash,
                    )
                    if error is not None:
                        raise ValueError("持久资格不符：" + error)
                    fact = (
                        await session.scalars(
                            select(Fact).where(
                                Fact.entity_id == entity.entity_id,
                                Fact.metric_code == candidate.metric_code,
                                Fact.period_end == candidate.period_end,
                                Fact.period_start == candidate.period_start,
                                Fact.period_type == candidate.period_type.value,
                                Fact.currency == candidate.currency,
                                Fact.scope == candidate.scope.value,
                                Fact.unit == candidate.unit,
                                Fact.scale == candidate.scale,
                                Fact.superseded_by.is_(None),
                            )
                        )
                    ).one()
                    if (
                        fact.value_num != Decimal(ref["value"])
                        or fact.source_authority != "statement"
                    ):
                        raise ValueError("主表优先或数值不符")
                    if not any(
                        f"{candidate.metric_code} {candidate.period_end} " in detail
                        and candidate.label in detail
                        for detail in job.result["commit"]["duplicate_details"]
                    ):
                        raise ValueError("未找到该附注同值裁决")
                    rows.append(
                        {
                            "document_id": document["document_id"],
                            "reference": ref,
                            "source_sha256": doc.file_hash,
                            "qualification": "passed_from_persisted_source",
                            "disposition": "duplicate_primary_kept",
                            "active_fact_id": str(fact.fact_id),
                            "active_authority": fact.source_authority,
                            "validation": fact.xbrl_agreement,
                        }
                    )
        (out / "reference-cells.json").write_text(
            json.dumps(
                {
                    "app_sha256": code,
                    "identity": list(identity),
                    "reference_cells": len(rows),
                    "qualified": len(rows),
                    "duplicates_primary_kept": len(rows),
                    "natural_new_active_from_notes": 0,
                    "rows": rows,
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )
        print(
            json.dumps(
                {
                    "qualified": len(rows),
                    "duplicates_primary_kept": len(rows),
                    "natural_new_active_from_notes": 0,
                }
            )
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

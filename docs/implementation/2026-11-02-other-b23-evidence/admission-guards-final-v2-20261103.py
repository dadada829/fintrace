"""Cold QA: every original positive reaches duplicate adjudication; tampering rolls back."""

import asyncio
import copy
import json
import sys
import uuid
from dataclasses import asdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Table, TableCell
from app.facts.committer import commit_facts
from app.facts.extractor import extract_facts
from app.facts.production import producer_digest
from app.facts.source_snapshot import restore_source
from app.ingest.normalize import parse_number


async def original(session, receipt, references):
    job = await session.get(FactProductionJob, uuid.UUID(receipt["processing"]["facts"]["job_id"]))
    assert job.status == "succeeded" and job.producer_sha256 == producer_digest()
    payload = await session.scalar(
        select(FactProductionJob.source_snapshot).where(FactProductionJob.job_id == job.job_id)
    )
    parsed = restore_source(payload, job.source_snapshot_sha256)
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    wanted = {(r["table_ordinal"], (r["row"], r["col"]), r["metric_code"]) for r in references}
    selected = [
        c
        for c in candidates
        if c.source_authority == "note"
        and (c.source_table_ordinal, c.source_cell, c.metric_code) in wanted
    ]
    assert len(selected) == len(references)
    return job, selected


async def main():
    out = BASE / "admission-guards-final-v2-20261103.json"
    assert not out.exists()
    code = producer_digest()
    resources = json.loads(
        (ROOT / "backend/var/other-b23-20261103/final-v2/database/resources.json").read_bytes()
    )
    assert (
        json.loads((BASE / "database-final-v2-20261103/reference-cells.json").read_bytes())["app_sha256"]
        == code
    )
    uploads = {
        r["document_id"]: r
        for r in json.loads((BASE / "database-final-v2-20261103/uploads.json").read_bytes())
    }
    documents = json.loads((BASE / "database-final-v2-20261103/documents.json").read_bytes())["documents"]
    engine = create_async_engine(resources["writer_url"], hide_parameters=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    cases, mutations = [], {}

    async def counts():
        async with sessions() as session:
            return [
                await session.scalar(select(func.count()).select_from(m))
                for m in (Fact, FactGap, Entity)
            ]

    try:
        async with sessions() as session:
            identity = (await session.execute(text("SELECT current_database(),current_user"))).one()
            assert tuple(identity) == (resources["database"], resources["writer_role"])
        before = await counts()
        for doc in documents:
            refs = [r for r in doc["references"] if r["expected_qualified"]]
            if not refs:
                continue
            async with sessions() as session:
                job, candidates = await original(session, uploads[doc["document_id"]], refs)
                report = await commit_facts(
                    session, entity_id=job.entity_id, document_id=job.doc_id, candidates=candidates
                )
                assert report.duplicates == len(refs)
                assert (
                    report.written
                    == report.superseded
                    == report.gaps
                    == report.unresolved_cells
                    == report.rejected_conflicts
                    == 0
                )
                cases.append(
                    {
                        "document_id": doc["document_id"],
                        "positive_cells": len(refs),
                        "report": asdict(report),
                        "rolled_back": True,
                    }
                )
                for candidate in candidates:
                    table = await session.scalar(
                        select(Table).where(
                            Table.doc_id == job.doc_id,
                            Table.ordinal == candidate.source_table_ordinal,
                        )
                    )
                    cell = await session.scalar(
                        select(TableCell).where(
                            TableCell.table_id == table.table_id,
                            TableCell.row_idx == candidate.source_cell[0],
                            TableCell.col_idx == candidate.source_cell[1],
                        )
                    )
                    visible = parse_number(cell.norm_text)
                    if visible is not None and visible < 0 and candidate.value > 0:
                        mutations.setdefault(
                            "deduction-" + candidate.metric_code,
                            (
                                doc,
                                candidate.source_cell,
                                candidate.source_table_ordinal,
                                "source_value",
                            ),
                        )
                    raw = (
                        table.extract_quality.get("inline_source_evidence", {})
                        .get("cells", {})
                        .get(f"{candidate.source_cell[0]},{candidate.source_cell[1]}", [])
                    )
                    if len(raw) > 1 and any(not b["text"].strip() for b in raw):
                        mutations.setdefault(
                            "empty-binding",
                            (
                                doc,
                                candidate.source_cell,
                                candidate.source_table_ordinal,
                                "note_source",
                            ),
                        )
                    if doc.get("qa_entity_confirmation"):
                        mutations.setdefault(
                            "confirmed-entity",
                            (
                                doc,
                                candidate.source_cell,
                                candidate.source_table_ordinal,
                                "note_source",
                            ),
                        )
                await session.rollback()
        assert sum(c["positive_cells"] for c in cases) == 180
        assert {
            "deduction-short_term_borrowings",
            "deduction-long_term_debt_current",
            "empty-binding",
            "confirmed-entity",
        } <= mutations.keys()
        mutation_results = []
        for name, (doc, at, ordinal, field) in mutations.items():
            refs = [
                r
                for r in doc["references"]
                if r["expected_qualified"]
                and r["table_ordinal"] == ordinal
                and (r["row"], r["col"]) == at
            ]
            async with sessions() as session:
                job, candidates = await original(session, uploads[doc["document_id"]], refs)
                table = await session.scalar(
                    select(Table).where(Table.doc_id == job.doc_id, Table.ordinal == ordinal)
                )
                if name.startswith("deduction-"):
                    cell = await session.scalar(
                        select(TableCell).where(
                            TableCell.table_id == table.table_id,
                            TableCell.row_idx == at[0],
                            TableCell.col_idx == at[1],
                        )
                    )
                    assert cell.value_num < 0
                    cell.value_num = -cell.value_num
                elif name == "empty-binding":
                    metadata = copy.deepcopy(table.extract_quality)
                    bindings = metadata["inline_source_evidence"]["cells"][f"{at[0]},{at[1]}"]
                    next(b for b in bindings if not b["text"].strip())["text"] = str(
                        candidates[0].value
                    )
                    table.extract_quality = metadata
                else:
                    entity = await session.get(Entity, job.entity_id)
                    known = {
                        e["value"]
                        for e in job.issuer_evidence["evidence"]
                        if e["kind"] == "sec-cik"
                    }
                    other = known - {entity.cik}
                    assert len(other) == 1
                    entity.cik = next(iter(other))
                await session.flush()
                report = await commit_facts(
                    session, entity_id=job.entity_id, document_id=job.doc_id, candidates=candidates
                )
                await session.flush()
                assert (
                    report.written
                    == report.superseded
                    == report.duplicates
                    == report.rejected_conflicts
                    == report.unresolved_cells
                    == 0
                )
                gaps = (
                    await session.scalars(
                        select(FactGap).where(
                            FactGap.document_id == job.doc_id,
                            FactGap.source_table_ordinal == ordinal,
                            FactGap.source_row == at[0],
                        )
                    )
                ).all()
                assert report.gaps == 1 and any(field in (g.missing_fields or []) for g in gaps)
                mutation_results.append(
                    {
                        "case": name,
                        "document_id": doc["document_id"],
                        "cell": [ordinal, *at],
                        "guard": field,
                        "report": asdict(report),
                        "rolled_back": True,
                    }
                )
                await session.rollback()
        after = await counts()
        assert before == after and producer_digest() == code
        out.write_text(
            json.dumps(
                {
                    "status": "passed",
                    "app_sha256": code,
                    "positive_cells": 180,
                    "original_admissions": cases,
                    "mutations": mutation_results,
                    "facts_gaps_entities_before": before,
                    "facts_gaps_entities_after": after,
                },
                indent=2,
            )
            + "\n"
        )
        print(
            json.dumps(
                {
                    "positive_cells": 180,
                    "mutations": len(mutation_results),
                    "rollback_unchanged": True,
                }
            )
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

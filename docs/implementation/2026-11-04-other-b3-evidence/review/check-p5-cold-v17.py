"""Check the existing P5 source-qualification boundary on persisted B3 facts."""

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

from app.db.models.chunks import Chunk
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Fact
from app.db.models.ingest import Document, Table, TableCell
from app.diligence.snapshot import qualify_fact
from app.facts.production import producer_digest
from app.facts.committer import _load_note_tables
from app.diligence.contracts import SnapshotFact
from app.diligence.report_reader import _source_view

BASE = Path(__file__).resolve().parent


async def main():
    out = BASE / "database-v17-cold/p5-source-consumer.json"
    assert not out.exists()
    code = producer_digest()
    resources = json.loads(
        (ROOT / "backend/var/other-b3-20261104/database-v17-cold/resources.json").read_bytes()
    )
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    rows = []
    note_tables = {}
    try:
        async with async_sessionmaker(engine)() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,current_setting('transaction_read_only')"
                    )
                )
            ).one()
            assert tuple(identity) == (
                resources["database"],
                resources["reader_role"],
                "on",
            )
            for directory in ("database-v17-cold",):
                receipts = {
                    r["document_id"]: r
                    for r in json.loads(
                        (BASE / directory / "uploads.json").read_bytes()
                    )
                }
                for spec in json.loads(
                    (BASE / directory / "documents.json").read_bytes()
                )["documents"]:
                    receipt = receipts[spec["document_id"]]
                    job = await session.get(
                        FactProductionJob,
                        uuid.UUID(receipt["processing"]["facts"]["job_id"]),
                    )
                    assert job.producer_sha256 == code
                    for ref in (
                        r for r in spec["references"] if r["expected_qualified"]
                    ):
                        fact = (
                            await session.scalars(
                                select(Fact).where(
                                    Fact.entity_id == job.entity_id,
                                    Fact.metric_code == ref["metric_code"],
                                    Fact.scope == "consolidated",
                                    Fact.period_type == "duration",
                                    Fact.period_start
                                    == date.fromisoformat(ref["period_start"]),
                                    Fact.period_end
                                    == date.fromisoformat(ref["period_end"]),
                                    Fact.unit == ref["unit"],
                                    Fact.scale == ref["scale"],
                                    Fact.currency == ref["currency"],
                                    Fact.superseded_by.is_(None),
                                )
                            )
                        ).one()
                        assert fact.value_num == Decimal(ref["value"])
                        cell = await session.get(TableCell, fact.source_cell_id)
                        table = await session.get(Table, cell.table_id)
                        chunk = await session.get(Chunk, fact.source_chunk_id)
                        doc = await session.get(Document, table.doc_id)
                        row = {
                            "document_id": spec["document_id"],
                            "reference": ref,
                            "fact_id": str(fact.fact_id),
                            "fact_value": str(fact.value_num),
                            "raw_text": cell.raw_text,
                            "cell_value": str(cell.value_num),
                            "active_source": [
                                table.ordinal,
                                cell.row_idx,
                                cell.col_idx,
                            ],
                        }
                        try:
                            key = (doc.doc_id, table.ordinal)
                            if key not in note_tables:
                                restored = await _load_note_tables(
                                    session, doc.doc_id, {table.ordinal}
                                )
                                note_tables[key] = restored.get(table.ordinal)
                            qualified = qualify_fact(
                                fact,
                                cell,
                                table,
                                chunk,
                                doc.file_hash,
                                note_table=note_tables[key],
                            )
                            assert (
                                SnapshotFact.model_validate_json(
                                    qualified.model_dump_json()
                                )
                                == qualified
                            )
                            row["normalization_proof_bytes"] = (
                                len(
                                    qualified.source.normalization_proof.payload_json.encode()
                                )
                                if qualified.source.normalization_proof
                                else 0
                            )
                            row["source_view"] = _source_view(qualified)
                            assert qualified.value == fact.value_num
                            row["qualified"] = True
                        except ValueError as error:
                            row.update(
                                qualified=False,
                                error_type=type(error).__name__,
                                reason=str(error),
                            )
                        rows.append(row)
        assert producer_digest() == code
        result = {
            "app_sha256": code,
            "reader_identity": list(identity),
            "consumer": "existing app.diligence.snapshot.qualify_fact on actual persisted fact/cell/table/chunk",
            "reference_cells": len(rows),
            "qualified": sum(r["qualified"] for r in rows),
            "rejected": sum(not r["qualified"] for r in rows),
            "full_snapshot_report_browser_test": False,
            "rows": rows,
        }
        with out.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print({k: v for k, v in result.items() if k != "rows"})
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

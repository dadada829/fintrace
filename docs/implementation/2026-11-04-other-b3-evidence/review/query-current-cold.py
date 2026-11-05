"""Read current B3 QA facts through the existing query API, preserving source coordinates."""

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

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.fact_jobs import FactProductionJob
from app.facts.extractor import extract_facts
from app.facts.note_semantics import extract_note_table
from app.facts.production import producer_digest
from app.facts.query import query_facts
from app.facts.source_snapshot import freeze_source
from app.ingest.parser import parse_document

BASE = Path(__file__).resolve().parent / "database-v16-cold"


async def main():
    code = producer_digest()
    plan = json.loads((BASE / "documents.json").read_bytes())
    completion = json.loads((BASE / "completion.json").read_bytes())
    assert completion["app_sha256"] == plan["app_sha256"] == code
    resources = json.loads(
        (ROOT / "backend/var/other-b3-20261104/database-v16-cold/resources.json").read_bytes()
    )
    receipts = {r["document_id"]: r for r in json.loads((BASE / "uploads.json").read_bytes())}
    engine = create_async_engine(resources["reader_url"], hide_parameters=True)
    rows = []
    unique = {}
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
            assert tuple(identity) == (resources["database"], resources["reader_role"], "on")
            for spec in plan["documents"]:
                receipt = receipts[spec["document_id"]]
                job = await session.get(
                    FactProductionJob, uuid.UUID(receipt["processing"]["facts"]["job_id"])
                )
                assert job.status == "succeeded" and job.producer_sha256 == code
                raw = (ROOT / spec["path"]).read_bytes()
                assert hashlib.sha256(raw).hexdigest() == spec["sha256"] == job.source_file_sha256
                parsed = parse_document(raw, filename=Path(spec["path"]).name)
                _, snapshot_sha = freeze_source(parsed)
                assert snapshot_sha == job.source_snapshot_sha256
                candidates, _ = extract_facts(parsed.tables, parsed.blocks)
                primary = [c for c in candidates if c.source_authority != "note"]
                tables = {t.ordinal: t for t in parsed.tables}
                for ref in (r for r in spec["references"] if r["expected_qualified"]):
                    target = next(
                        c
                        for c in extract_note_table(tables[ref["table_ordinal"]]).candidates
                        if c.source_cell == (ref["row"], ref["col"])
                        and c.metric_code == ref["metric_code"]
                    )
                    same_identity_primary = [c for c in primary if c.identity == target.identity]
                    views = await query_facts(
                        session,
                        entity_id=job.entity_id,
                        metric_code=ref["metric_code"],
                        scope="consolidated",
                        period_type="duration",
                        currency=ref["currency"],
                        period_start=date.fromisoformat(ref["period_start"]),
                        period_end=date.fromisoformat(ref["period_end"]),
                    )
                    matches = [v for v in views if (v.unit, v.scale) == (ref["unit"], ref["scale"])]
                    expected_base = Decimal(ref["value"]) * ref["scale"]
                    correct = len(matches) == 1 and all(
                        v.scaled_value == expected_base for v in views
                    )
                    source_complete = len(matches) == 1 and bool(
                        matches[0].source.cell_id and matches[0].source.chunk_id
                    )
                    row = {
                        "document_id": spec["document_id"],
                        "sample_role": spec["sample_role"],
                        "primary_candidate_count": len(same_identity_primary),
                        "primary_same_value_candidates": sum(
                            c.value == target.value for c in same_identity_primary
                        ),
                        "primary_conflicting_values": [
                            str(c.value) for c in same_identity_primary if c.value != target.value
                        ],
                        "snapshot_reproduced_from_original": True,
                        "reference": ref,
                        "returned_views": len(views),
                        "correct": correct,
                        "source_coordinates_complete": source_complete,
                    }
                    if len(matches) == 1:
                        view = matches[0]
                        row["fact"] = {
                            "fact_id": str(view.fact_id),
                            "value": str(view.value),
                            "unit": view.unit,
                            "scale": view.scale,
                            "scaled_value": str(view.scaled_value),
                            "source_authority": view.source_authority,
                            "source_table_ordinal": view.source.table_ordinal,
                            "source_row": view.source.row,
                            "source_col": view.source.col,
                            "source_cell_id": str(view.source.cell_id),
                            "source_chunk_id": str(view.source.chunk_id),
                        }
                        unique[str(view.fact_id)] = row["fact"]
                    row["fills_primary_gap_in_this_original"] = (
                        correct
                        and not same_identity_primary
                        and len(matches) == 1
                        and matches[0].source_authority == "note"
                    )
                    rows.append(row)
        assert producer_digest() == code
        result = {
            "app_sha256": code,
            "reader_identity": list(identity),
            "consumer": "existing app.facts.query.query_facts with full identity filters",
            "reference_cells": len(rows),
            "correct_queries": sum(r["correct"] for r in rows),
            "complete_sources": sum(r["source_coordinates_complete"] for r in rows),
            "unique_active_facts": len(unique),
            "unique_note_active_facts": sum(
                f["source_authority"] == "note" for f in unique.values()
            ),
            "natural_business_gap_measurement": "bounded: current candidate full raw primary extraction on unchanged originals, matched to real note-active facts; no production growth estimate",
            "primary_gap_reference_cells": sum(
                r["fills_primary_gap_in_this_original"] for r in rows
            ),
            "primary_gap_unique_facts": len(
                {r["fact"]["fact_id"] for r in rows if r["fills_primary_gap_in_this_original"]}
            ),
            "independent_primary_gap_unique_facts": len(
                {
                    r["fact"]["fact_id"]
                    for r in rows
                    if r["fills_primary_gap_in_this_original"]
                    and r["sample_role"] == "independent-public-not-formal-unseen"
                }
            ),
            "independent_reference_cells": sum(
                r["sample_role"] == "independent-public-not-formal-unseen" for r in rows
            ),
            "report_browser_and_wr_acceptance": False,
            "rows": rows,
        }
        output = BASE / "query-consumer.json"
        with output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps({k: v for k, v in result.items() if k != "rows"}))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

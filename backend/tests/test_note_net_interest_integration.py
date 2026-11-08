"""B5.2 完整原件经正常事实链路写入并从隔离 QA 库回读。"""

import asyncio
import hashlib
import json
import os
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Table, TableCell
from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.facts.committer import _load_note_tables, commit_facts
from app.facts.extractor import extract_facts
from app.facts.note_semantics import qualify_note
from app.facts.pipeline import run_facts_pipeline
from app.facts.production import producer_digest
from app.facts.query import query_facts
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document
from tests import test_other_facts_integration as other_fixtures
from tests.test_note_net_interest import BASE, ROOT

contract = other_fixtures.contract
pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


@pytest.mark.parametrize("contract", [set()], indirect=True)
async def test_original_net_interest_persists_and_replays(contract):
    factory, reader, _, schema = contract
    code = producer_digest()
    plan_path = Path(
        os.environ.get("FINTRACE_B52_DATABASE_PLAN", BASE / "b52-database-plan-v1.json")
    )
    plan_bytes = await asyncio.to_thread(plan_path.read_bytes)
    plan = json.loads(plan_bytes)
    test_bytes = await asyncio.to_thread(Path(__file__).read_bytes)
    assert plan["application_sha256"] == code
    assert plan["test_sha256"] == hashlib.sha256(test_bytes).hexdigest()
    for expected in plan["frozen_expectations"]:
        expected_bytes = await asyncio.to_thread((ROOT / expected["path"]).read_bytes)
        assert hashlib.sha256(expected_bytes).hexdigest() == expected["sha256"]
    receipts = []
    for source in plan["sources"]:
        raw = await asyncio.to_thread((ROOT / source["path"]).read_bytes)
        assert hashlib.sha256(raw).hexdigest() == source["sha256"]
        parsed = parse_html_filing(raw)
        replay = restore_source(*freeze_source(parsed))
        candidates, _ = extract_facts(replay.tables, replay.blocks)
        notes = {
            (c.source_table_ordinal, c.source_cell): c
            for c in candidates
            if c.source_authority == "note" and c.metric_code == "net_interest_income"
        }
        refs = source["references"]
        assert all((r["table_ordinal"], (r["row"], r["col"])) in notes for r in refs)
        async with factory() as session:
            outcome = await store_document(session, data=raw, result=parsed)
            assert outcome.created
            entity = Entity(name="B5.2 净利息隔离验收", cik=source["cik"])
            session.add(entity)
            await session.flush()
            first = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                parsed=parsed,
                entity_key=source["cik"],
                llm=None,
            )
            assert first.commit.written > 0
            await session.commit()
        async with factory() as session:
            repeated = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                parsed=parsed,
                entity_key=source["cik"],
                llm=None,
            )
            assert repeated.commit.written == repeated.commit.superseded == 0
            forged = await commit_facts(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                candidates=[
                    replace(next(iter(notes.values())), metric_code="provision_for_credit_losses")
                ],
            )
            assert forged.gaps == 1 and forged.written == forged.duplicates == 0
            await session.rollback()
        verified = []
        async with reader() as session:
            tables = await _load_note_tables(
                session, outcome.doc_id, {ref["table_ordinal"] for ref in refs}
            )
            for ref in refs:
                table = tables[ref["table_ordinal"]]
                assert not table.cell_concepts
                note, reason = qualify_note(
                    table,
                    ref["row"],
                    ref["col"],
                    entity_cik=source["cik"],
                    source_hash=source["sha256"],
                )
                assert reason is None
                assert (note.metric_code, note.value, note.unit, note.scale, note.currency) == (
                    "net_interest_income",
                    Decimal(ref["value"]),
                    ref["unit"],
                    ref["scale"],
                    ref["currency"],
                )
                start, end = (date.fromisoformat(ref[k]) for k in ("period_start", "period_end"))
                assert (note.period_start, note.period_end) == (start, end)
                views = await query_facts(
                    session,
                    entity_id=entity.entity_id,
                    metric_code=note.metric_code,
                    period_start=start,
                    period_end=end,
                    period_type="duration",
                    scope="consolidated",
                    currency=note.currency,
                )
                assert len(views) == 1 and views[0].scaled_value == note.value * note.scale
                fact = await session.get(Fact, views[0].fact_id)
                assert fact.source_authority in {"statement", "note"}
                cell = await session.get(TableCell, fact.source_cell_id)
                source_table = await session.get(Table, cell.table_id)
                chunk = await session.get(Chunk, fact.source_chunk_id)
                snapshot = qualify_fact(
                    fact,
                    cell,
                    source_table,
                    chunk,
                    source["sha256"],
                    note_table=tables.get(source_table.ordinal),
                )
                assert SnapshotFact.model_validate_json(snapshot.model_dump_json()) == snapshot
                verified.append(
                    {
                        "reference": ref,
                        "active_fact_id": str(fact.fact_id),
                        "active_value": str(fact.value_num),
                        "active_scale": fact.scale,
                        "active_authority": fact.source_authority,
                        "active_cell": [source_table.ordinal, cell.row_idx, cell.col_idx],
                        "active_raw_text": cell.raw_text,
                    }
                )
        receipts.append({"source": source["path"], "role": source["role"], "rows": verified})
    assert producer_digest() == code
    if output := os.environ.get("FINTRACE_B52_DATABASE_RESULT"):
        path = Path(output)
        assert path.is_relative_to(ROOT / "docs/implementation")
        assert not await asyncio.to_thread(path.exists)
        result = {
            "app_sha256": code,
            "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
            "schema": schema,
            "model_calls": 0,
            "sources": receipts,
            "references": sum(len(s["rows"]) for s in receipts),
        }
        await asyncio.to_thread(
            path.write_text,
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

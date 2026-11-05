"""B4 真实完整原件：隔离 schema 的流水线、重复执行和独立会话 P5 回读。"""

import asyncio
import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Table, TableCell
from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.facts.committer import _load_note_tables
from app.facts.note_cashflows import CASH_FLOW_METRICS
from app.facts.note_semantics import qualify_note
from app.facts.pipeline import run_facts_pipeline
from app.facts.production import producer_digest
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document
from tests import test_other_facts_integration as other_fixtures
from tests.test_note_cashflows import BASE, POSITIVES, ROOT

contract = other_fixtures.contract

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


async def test_full_original_cashflows_write_replay_and_p5(contract):
    factory, reader, _, schema = contract
    code = producer_digest()
    receipts = []
    registration = json.loads((BASE / "development-b/registration.json").read_bytes())
    for path in dict.fromkeys(r["source"] for r in POSITIVES):
        refs = [r for r in POSITIVES if r["source"] == path]
        raw = (ROOT / path).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert (
            next(r["sha256"] for r in registration["independent_sources"] if r["path"] == path)
            == digest
        )
        parsed = parse_html_filing(raw)
        original = next(t for t in parsed.tables if t.ordinal == refs[0]["table_ordinal"])
        cik = original.inline_source_evidence.scope_context["cik"]
        async with factory() as session:
            outcome = await store_document(session, data=raw, result=parsed)
            assert outcome.created
            entity = Entity(name="B4 真实原件隔离工程验收", cik=cik)
            session.add(entity)
            await session.flush()
            report = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                parsed=parsed,
                entity_key=cik,
                llm=None,
            )
            assert report.commit.written >= len(refs)
            await session.commit()
        async with factory() as session:
            repeated = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                parsed=parsed,
                entity_key=cik,
                llm=None,
            )
            assert repeated.commit.written == repeated.commit.superseded == 0
            assert repeated.commit.duplicates >= len(refs)
            await session.commit()
        async with reader() as session:
            facts = list(
                (
                    await session.scalars(
                        select(Fact).where(
                            Fact.entity_id == entity.entity_id,
                            Fact.metric_code.in_(CASH_FLOW_METRICS),
                            Fact.superseded_by.is_(None),
                        )
                    )
                ).all()
            )
            assert len(facts) == len(refs)
            tables = await _load_note_tables(
                session, outcome.doc_id, {r["table_ordinal"] for r in refs}
            )
            for ref in refs:
                fact = next(
                    f
                    for f in facts
                    if f.metric_code == ref["metric_code"]
                    and str(f.period_end) == ref["period_end"]
                )
                assert fact.value_num == Decimal(ref["value"])
                assert fact.source_authority == "note" and fact.source_format == "html_table"
                assert (fact.source_table_ordinal, fact.source_row, fact.source_col) == (
                    ref["table_ordinal"],
                    ref["row"],
                    ref["col"],
                )
                cell = await session.get(TableCell, fact.source_cell_id)
                table = await session.get(Table, cell.table_id)
                chunk = await session.get(Chunk, fact.source_chunk_id)
                value, reason = qualify_note(
                    tables[table.ordinal],
                    ref["row"],
                    ref["col"],
                    entity_cik=cik,
                    source_hash=digest,
                )
                assert reason is None and value.value == fact.value_num
                snapshot = qualify_fact(
                    fact, cell, table, chunk, digest, note_table=tables[table.ordinal]
                )
                assert SnapshotFact.model_validate_json(snapshot.model_dump_json()) == snapshot
                receipts.append(
                    {
                        "source": path,
                        "reference": ref,
                        "fact_id": str(fact.fact_id),
                        "raw_text": cell.raw_text,
                        "value": str(fact.value_num),
                        "source_authority": fact.source_authority,
                        "proof_version": snapshot.source.normalization_proof.version
                        if snapshot.source.normalization_proof
                        else None,
                    }
                )
    assert producer_digest() == code
    if output := os.environ.get("FINTRACE_B4_DATABASE_RESULT"):
        target = Path(output)
        assert target.is_relative_to(ROOT / "docs/implementation") and not await asyncio.to_thread(
            target.exists
        )
        await asyncio.to_thread(
            target.write_text,
            json.dumps(
                {
                    "app_sha256": code,
                    "schema": schema,
                    "scope": (
                        "Full originals through store_document/run_facts_pipeline, repeat and "
                        "separate read-only session/P5; not HTTP upload, recovery or publication"
                    ),
                    "verified_active_b4_facts": len(receipts),
                    "model_calls": 0,
                    "rows": receipts,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

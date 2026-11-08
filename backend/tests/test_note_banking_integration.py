"""B5.1 完整独立原件、自然主表裁决与只读 P5 回放；使用登记 QA 库的自有 schema。"""

import asyncio
import hashlib
import json
import os
from dataclasses import asdict, replace
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Table, TableCell
from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.facts.committer import _load_note_tables, commit_facts
from app.facts.extractor import extract_facts
from app.facts.note_banking import BANKING_METRICS
from app.facts.note_semantics import qualify_note
from app.facts.pipeline import run_facts_pipeline
from app.facts.production import producer_digest
from app.facts.query import query_facts
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document
from tests import test_other_facts_integration as other_fixtures
from tests.test_note_banking import BASE, ROOT

contract = other_fixtures.contract
pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


@pytest.mark.parametrize("contract", [set()], indirect=True)
async def test_independent_banking_originals_persist_and_replay(contract):
    factory, reader, _, schema = contract
    code = producer_digest()
    plan_path = Path(os.environ.get("FINTRACE_B5_DATABASE_PLAN", BASE / "database-plan-v1.json"))
    plan_bytes = await asyncio.to_thread(plan_path.read_bytes)
    plan = json.loads(plan_bytes)
    assert plan["application_sha256"] == code
    test_bytes = await asyncio.to_thread(Path(__file__).read_bytes)
    assert plan["test_sha256"] == hashlib.sha256(test_bytes).hexdigest()
    for expected in plan["frozen_expectations"]:
        expected_bytes = await asyncio.to_thread((ROOT / expected["path"]).read_bytes)
        assert hashlib.sha256(expected_bytes).hexdigest() == expected["sha256"]
    receipts = []
    for source in plan["sources"]:
        raw = (ROOT / source["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == source["sha256"]
        parsed = parse_html_filing(raw)
        candidates, _ = extract_facts(parsed.tables, parsed.blocks)
        refs = source["references"]
        notes = [
            c
            for c in candidates
            if c.source_authority == "note" and c.metric_code in BANKING_METRICS
        ]
        assert notes
        async with factory() as session:
            outcome = await store_document(session, data=raw, result=parsed)
            assert outcome.created
            entity = Entity(name="B5 独立来源隔离链路验收", cik=source["cik"])
            session.add(entity)
            await session.flush()
            report = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                parsed=parsed,
                entity_key=source["cik"],
                llm=None,
            )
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
            # 原始证据复查先于重复裁决：同格改指标不能借已有事实通过。
            forged = await commit_facts(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                candidates=[replace(notes[0], metric_code="goodwill")],
            )
            assert forged.gaps == 1 and forged.written == forged.duplicates == 0
            await session.rollback()
        async with reader() as session:
            facts = list(
                (
                    await session.scalars(
                        select(Fact).where(
                            Fact.entity_id == entity.entity_id,
                            Fact.metric_code.in_(BANKING_METRICS),
                            Fact.superseded_by.is_(None),
                            Fact.scope == "consolidated",
                        )
                    )
                ).all()
            )
            tables = await _load_note_tables(
                session,
                outcome.doc_id,
                {r["table_ordinal"] for r in refs} | {f.source_table_ordinal for f in facts},
            )
            verified = []
            for ref in refs:
                table = tables[ref["table_ordinal"]]
                assert not table.cell_concepts
                value, reason = qualify_note(
                    table,
                    ref["row"],
                    ref["col"],
                    entity_cik=source["cik"],
                    source_hash=source["sha256"],
                )
                assert reason is None
                assert (
                    value.metric_code,
                    value.value,
                    value.period_start,
                    value.period_end.isoformat(),
                    value.currency,
                    value.unit,
                    value.scale,
                ) == (
                    ref["metric_code"],
                    Decimal(ref["value"]),
                    None,
                    ref["period_end"],
                    ref["currency"],
                    ref["unit"],
                    ref["scale"],
                )
                matches = [
                    f
                    for f in facts
                    if f.metric_code == ref["metric_code"]
                    and f.period_end.isoformat() == ref["period_end"]
                    and f.period_start is None
                    and (f.unit, f.scale, f.currency)
                    == (ref["unit"], ref["scale"], ref["currency"])
                ]
                assert len(matches) == 1
                fact = matches[0]
                # 权威排序不能把原文明确的平均余额冲突包装成期末业务验收通过。
                assert fact.value_num == Decimal(ref["value"])
                views = await query_facts(
                    session,
                    entity_id=entity.entity_id,
                    metric_code=ref["metric_code"],
                    period_end=fact.period_end,
                    period_type="point_in_time",
                    scope="consolidated",
                    currency=ref["currency"],
                )
                assert len(views) == 1
                assert (views[0].fact_id, views[0].value, views[0].source.cell_id) == (
                    fact.fact_id,
                    fact.value_num,
                    fact.source_cell_id,
                )
                if fact.source_authority == "note":
                    adjudication = "active_note"
                else:
                    assert fact.source_authority == "statement"
                    assert any(
                        c.source_authority == "statement"
                        and c.metric_code == fact.metric_code
                        and c.value == fact.value_num
                        and c.source_table_ordinal == fact.source_table_ordinal
                        and c.source_cell == (fact.source_row, fact.source_col)
                        for c in candidates
                    )
                    adjudication = "primary_same_value"
                cell = await session.get(TableCell, fact.source_cell_id)
                stored_table = await session.get(Table, cell.table_id)
                chunk = await session.get(Chunk, fact.source_chunk_id)
                snapshot = qualify_fact(
                    fact,
                    cell,
                    stored_table,
                    chunk,
                    source["sha256"],
                    note_table=tables.get(stored_table.ordinal),
                )
                assert SnapshotFact.model_validate_json(snapshot.model_dump_json()) == snapshot
                verified.append(
                    {
                        "reference": ref,
                        "adjudication": adjudication,
                        "fact_id": str(fact.fact_id),
                        "active_value": str(fact.value_num),
                        "active_authority": fact.source_authority,
                        "active_cell": [stored_table.ordinal, cell.row_idx, cell.col_idx],
                        "active_raw_text": cell.raw_text,
                    }
                )
            receipts.append(
                {
                    "source": source["path"],
                    "sample_role": source["sample_role"],
                    "source_sha256": source["sha256"],
                    "document_created": outcome.created,
                    "commit": asdict(report.commit),
                    "repeat": asdict(repeated.commit),
                    "forged": asdict(forged),
                    "rows": verified,
                }
            )
    assert producer_digest() == code
    if output := os.environ.get("FINTRACE_B5_DATABASE_RESULT"):
        target = Path(output)
        assert target.is_relative_to(ROOT / "docs/implementation")
        assert not await asyncio.to_thread(target.exists)
        await asyncio.to_thread(
            target.write_text,
            json.dumps(
                {
                    "app_sha256": code,
                    "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
                    "schema": schema,
                    "scope": (
                        "Full originals, natural primary precedence, repeat, "
                        "forged-before-duplicate, independent read-only P5; "
                        "no HTTP publication or production activation claim"
                    ),
                    "verified_references": sum(len(r["rows"]) for r in receipts),
                    "model_calls": 0,
                    "rows": receipts,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

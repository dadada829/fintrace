"""B4 独立发行人完整原件：自然主表裁决、持久复查及只读 P5 消费。"""

import asyncio
import hashlib
import json
import os
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from psycopg import sql
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document, Table, TableCell
from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.facts.committer import _load_note_tables
from app.facts.extractor import extract_facts
from app.facts.note_cashflows import CASH_FLOW_METRICS
from app.facts.note_semantics import qualify_note
from app.facts.pipeline import run_facts_pipeline
from app.facts.production import producer_digest
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document
from tests import test_other_facts_integration as other_fixtures
from tests.test_note_cashflows import BASE, ROOT

contract = other_fixtures.contract
pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


if os.environ.get("FINTRACE_B4_INDEPENDENT_RESUME_SCHEMA"):

    @pytest_asyncio.fixture(scope="module", loop_scope="module")
    async def contract(request):
        """只续验收据明确登记且保留完整原件的本任务 schema。"""
        interrupted = json.loads(
            (BASE / "independent-acceptance-v1/database-interruption-v1.json").read_bytes()
        )
        schema = os.environ["FINTRACE_B4_INDEPENDENT_RESUME_SCHEMA"]
        assert schema == interrupted["schema"]
        assert producer_digest() == interrupted["application_sha256"]
        resources = json.loads((other_fixtures.PRIVATE / "resources.json").read_bytes())
        plan = json.loads((other_fixtures.PRIVATE / "plan.json").read_bytes())
        writer = make_url(resources["writer_url"])
        assert writer.database == resources["database"] == plan["database"]
        engine = create_async_engine(
            writer, connect_args={"server_settings": {"search_path": f"{schema},public"}}
        )
        reader_engine = create_async_engine(
            resources["reader_url"],
            connect_args={"server_settings": {"search_path": f"{schema},public"}},
        )
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        reader = async_sessionmaker(reader_engine, expire_on_commit=False)
        passed = False
        try:
            async with reader() as session:
                hashes = set((await session.scalars(select(Document.file_hash))).all())
                entities = (await session.execute(select(Entity.name, Entity.cik))).all()
                assert hashes == set(interrupted["persisted_original_sha256"])
                assert {e.cik for e in entities} == set(interrupted["persisted_ciks"])
                assert all(e.name == "B4 独立来源隔离链路验收" for e in entities)
            yield factory, reader, [], schema
            passed = request.session.testsfailed == 0
        finally:
            await engine.dispose()
            await reader_engine.dispose()
            if passed:
                maintenance = make_url(other_fixtures.EnvSettings().database_url)
                assert maintenance.database == "postgres"
                assert (maintenance.host, maintenance.port) == (plan["host"], plan["port"])
                admin = create_engine(
                    maintenance.set(database=writer.database, drivername="postgresql+psycopg"),
                    hide_parameters=True,
                )
                with admin.begin() as connection:
                    connection.execute(
                        text(
                            sql.SQL("DROP SCHEMA {} CASCADE")
                            .format(sql.Identifier(schema))
                            .as_string()
                        )
                    )
                admin.dispose()


@pytest.mark.parametrize("contract", [set()], indirect=True)
async def test_independent_originals_preserve_primary_and_read_back_payments(contract):
    factory, reader, _, schema = contract
    code = producer_digest()
    plan_bytes = (BASE / "independent-acceptance-v1/plan.json").read_bytes()
    plan = json.loads(plan_bytes)
    assert plan["application_sha256"] == code
    receipts = []
    for source in plan["sources"]:
        refs = source["references"]
        raw = (ROOT / source["path"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == source["sha256"]
        parsed = parse_html_filing(raw)
        candidates, _ = extract_facts(parsed.tables, parsed.blocks)
        async with factory() as session:
            outcome = await store_document(session, data=raw, result=parsed)
            if outcome.created:
                entity = Entity(name="B4 独立来源隔离链路验收", cik=source["cik"])
                session.add(entity)
                await session.flush()
            else:
                assert schema == os.environ["FINTRACE_B4_INDEPENDENT_RESUME_SCHEMA"]
                entity = (
                    await session.scalars(select(Entity).where(Entity.cik == source["cik"]))
                ).one()
            report = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=outcome.doc_id,
                parsed=parsed,
                entity_key=source["cik"],
                llm=None,
            )
            if not outcome.created:
                assert report.commit.written == report.commit.superseded == 0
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
            await session.commit()
        async with reader() as session:
            facts = list(
                (
                    await session.scalars(
                        select(Fact).where(
                            Fact.entity_id == entity.entity_id,
                            Fact.metric_code.in_(CASH_FLOW_METRICS),
                            Fact.scope == "consolidated",
                            Fact.superseded_by.is_(None),
                        )
                    )
                ).all()
            )
            tables = await _load_note_tables(
                session,
                outcome.doc_id,
                {r["table_ordinal"] for r in refs} | {f.source_table_ordinal for f in facts},
            )
            rows = []
            for ref in refs:
                value, reason = qualify_note(
                    tables[ref["table_ordinal"]],
                    ref["row"],
                    ref["col"],
                    entity_cik=source["cik"],
                    source_hash=digest,
                )
                assert reason is None
                assert (
                    value.metric_code,
                    str(value.value),
                    value.period_start.isoformat(),
                    value.period_end.isoformat(),
                    value.currency,
                    value.unit,
                    value.scale,
                ) == tuple(
                    ref[k]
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
                matches = [
                    f
                    for f in facts
                    if f.metric_code == ref["metric_code"]
                    and str(f.period_start) == ref["period_start"]
                    and str(f.period_end) == ref["period_end"]
                    and (f.currency, f.unit, f.scale)
                    == (ref["currency"], ref["unit"], ref["scale"])
                ]
                assert len(matches) == 1
                fact = matches[0]
                if fact.source_authority == "note":
                    assert fact.value_num == Decimal(ref["value"])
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
                    adjudication = (
                        "primary_same_value"
                        if fact.value_num == Decimal(ref["value"])
                        else "primary_conflict_preserved"
                    )
                cell = await session.get(TableCell, fact.source_cell_id)
                table = await session.get(Table, cell.table_id)
                chunk = await session.get(Chunk, fact.source_chunk_id)
                snapshot = qualify_fact(
                    fact, cell, table, chunk, digest, note_table=tables.get(table.ordinal)
                )
                assert SnapshotFact.model_validate_json(snapshot.model_dump_json()) == snapshot
                rows.append(
                    {
                        "reference": ref,
                        "adjudication": adjudication,
                        "fact_id": str(fact.fact_id),
                        "active_value": str(fact.value_num),
                        "active_source_authority": fact.source_authority,
                        "active_source_cell": [table.ordinal, cell.row_idx, cell.col_idx],
                        "active_raw_text": cell.raw_text,
                    }
                )
            receipts.append(
                {
                    "source": source["path"],
                    "source_sha256": digest,
                    "document_created": outcome.created,
                    "commit": asdict(report.commit),
                    "repeat": asdict(repeated.commit),
                    "rows": rows,
                }
            )
    assert producer_digest() == code
    if output := os.environ.get("FINTRACE_B4_INDEPENDENT_DATABASE_RESULT"):
        target = Path(output)
        assert target.is_relative_to(ROOT / "docs/implementation") and not await asyncio.to_thread(
            target.exists
        )
        await asyncio.to_thread(
            target.write_text,
            json.dumps(
                {
                    "app_sha256": code,
                    "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
                    "schema": schema,
                    "scope": (
                        "Full originals, natural primary precedence, repeat, "
                        "independent read-only P5; "
                        "no HTTP/publication or production activation claim"
                    ),
                    "verified_references": sum(len(r["rows"]) for r in receipts),
                    "resumed_interrupted_schema": bool(
                        os.environ.get("FINTRACE_B4_INDEPENDENT_RESUME_SCHEMA")
                    ),
                    "model_calls": 0,
                    "rows": receipts,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

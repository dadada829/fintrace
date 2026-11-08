"""ESEF 完整原件的 LEI 作业、持久复查与 P2/P5 原格链路。"""

import asyncio
import hashlib
import importlib.util
import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.fact_jobs import EntityIdentifier, FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document, Table, TableCell
from app.diligence.contracts import SnapshotFact
from app.diligence.snapshot import qualify_fact
from app.errors import RunStateConflictError
from app.facts.committer import _load_note_tables, commit_facts
from app.facts.extractor import extract_facts
from app.facts.issuer import IssuerIdentity, identify_issuer
from app.facts.note_fees import FEE_EXPENSE_METRIC, FEE_METRICS
from app.facts.note_semantics import qualify_note
from app.facts.pipeline import run_facts_pipeline
from app.facts.production import FactProductionRuntime, _entity, get_job, producer_digest
from app.facts.query import query_facts
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document
from tests import test_other_facts_integration as fixtures

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-07-other-b5-evidence"
contract = fixtures.contract
pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


def write_json(path, data, mode="x"):
    with path.open(mode, encoding="utf-8") as output:
        output.write(json.dumps(data, ensure_ascii=False) + "\n")


def migrate_in_schema(schema):
    """仅在夹具拥有的临时 schema 重放新迁移，验证旧约束升级。"""
    resources = json.loads((fixtures.PRIVATE / "resources.json").read_bytes())
    url = make_url(EnvSettings().database_url).set(
        database=resources["database"], drivername="postgresql+psycopg"
    )
    engine = create_engine(url, hide_parameters=True)
    path = ROOT / "backend/migrations/versions/20261108_1200_lei_issuer.py"
    spec = importlib.util.spec_from_file_location("lei_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    try:
        with engine.begin() as connection:
            connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
            with Operations.context(MigrationContext.configure(connection)):
                migration.downgrade()
                migration.upgrade()
    finally:
        engine.dispose()


@pytest.mark.parametrize("contract", [set()], indirect=True)
async def test_original_esef_job_persists_and_replays(contract):
    factory, reader, _, schema = contract
    plan_path = Path(os.environ["FINTRACE_B52_ESEF_DATABASE_PLAN"])
    plan_bytes = await asyncio.to_thread(plan_path.read_bytes)
    plan = json.loads(plan_bytes)
    code = producer_digest()
    assert plan["application_sha256"] == code
    test_bytes = await asyncio.to_thread(Path(__file__).read_bytes)
    assert plan["test_sha256"] == hashlib.sha256(test_bytes).hexdigest()
    await asyncio.to_thread(migrate_in_schema, schema)
    progress = Path(os.environ["FINTRACE_B52_ESEF_DATABASE_PROGRESS"])
    await asyncio.to_thread(write_json, progress, {"schema": schema, "candidate": code})
    runtime = FactProductionRuntime(factory)
    receipts = []
    try:
        for source in plan["sources"]:
            raw = await asyncio.to_thread((ROOT / source["path"]).read_bytes)
            assert hashlib.sha256(raw).hexdigest() == source["sha256"]
            parsed = parse_html_filing(raw)
            identity = identify_issuer(raw, parsed).identity
            assert identity.namespace == "lei" and identity.value == source["lei"]
            candidates, _ = extract_facts(parsed.tables, parsed.blocks)
            notes = [
                c
                for c in candidates
                if c.source_authority == "note" and c.metric_code in FEE_METRICS
            ]
            async with factory() as session:
                outcome = await store_document(session, data=raw, result=parsed)
                assert outcome.created
                doc = await session.get(Document, outcome.doc_id)
                job = await runtime.enqueue(session, doc, parsed, raw)
                assert job.status == "pending"
                await session.commit()
            await runtime.run(job.job_id)
            produced = await get_job(factory, job.job_id)
            assert produced.status == "succeeded", (
                produced.status,
                produced.reason,
                produced.error,
            )
            entity_id = produced.entity_id
            assert (produced.entity_namespace, produced.entity_value) == ("lei", source["lei"])
            async with factory() as session:
                entity = await session.get(Entity, entity_id)
                assert entity.cik is None and entity.ticker is None and entity.market is None
                registry = await session.get(EntityIdentifier, ("lei", source["lei"]))
                assert registry.entity_id == entity_id
                repeat = await run_facts_pipeline(
                    session,
                    entity_id=entity_id,
                    document_id=outcome.doc_id,
                    parsed=parsed,
                    entity_key=source["lei"],
                    llm=None,
                )
                assert repeat.commit.written == repeat.commit.superseded == 0
                # 明确标记为隔离边界检查；不能给所选实体追加另一 LEI。
                # 明确为隔离合成标识，不占用任何真实发行人的注册记录。
                prefix = "TEST" + "0" * 14
                digits = "".join(str(ord(c) - 55) if c.isalpha() else c for c in prefix)
                other_lei = prefix + f"{98 - int(digits + '00') % 97:02d}"
                async with session.begin_nested():
                    with pytest.raises(RunStateConflictError, match="LEI"):
                        await _entity(
                            session,
                            IssuerIdentity("lei", other_lei, "Isolated test"),
                            entity_id,
                        )
                wrong_entity = await _entity(
                    session, IssuerIdentity("lei", other_lei, "Isolated test")
                )
                rejection = await commit_facts(
                    session,
                    entity_id=wrong_entity.entity_id,
                    document_id=outcome.doc_id,
                    candidates=[notes[0]],
                )
                assert rejection.gaps == 1 and rejection.written == 0
                await session.rollback()
            verified = []
            async with reader() as session:
                refs = source["references"]
                tables = await _load_note_tables(
                    session, outcome.doc_id, {r["table_ordinal"] for r in refs}
                )
                for ref in refs:
                    table = tables[ref["table_ordinal"]]
                    value, reason = qualify_note(
                        table,
                        ref["row"],
                        ref["col"],
                        source_hash=source["sha256"],
                        entity_identifier=("lei", source["lei"]),
                    )
                    assert reason is None and value.value == Decimal(ref["value"])
                    views = await query_facts(
                        session,
                        entity_id=entity_id,
                        metric_code=ref["metric_code"],
                        period_start=date.fromisoformat(ref["period_start"]),
                        period_end=date.fromisoformat(ref["period_end"]),
                        period_type="duration",
                        scope="consolidated",
                        currency=ref["currency"],
                    )
                    assert len(views) == 1 and views[0].scaled_value == value.value * value.scale
                    fact = await session.get(Fact, views[0].fact_id)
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
                    if fact.metric_code == FEE_EXPENSE_METRIC and fact.source_authority == "note":
                        assert (
                            snapshot.source.normalization_proof.version
                            == "p5-b52-esef-fee-expense-v1"
                        )
                    verified.append(
                        {
                            "reference": ref,
                            "fact_id": str(fact.fact_id),
                            "active_authority": fact.source_authority,
                            "active_value": str(fact.value_num),
                            "active_cell": [stored_table.ordinal, cell.row_idx, cell.col_idx],
                            "raw_text": cell.raw_text,
                        }
                    )
            # 隔离状态测试：原件 LEI 即使进入待确认，也不能被其他标识覆盖。
            async with factory() as session:
                stored_job = await session.get(FactProductionJob, job.job_id)
                stored_job.status = "awaiting_entity"
                await session.commit()
            with pytest.raises(RunStateConflictError, match="LEI"):
                await runtime.confirm(
                    job.job_id,
                    IssuerIdentity("sec-cik", "1", "Isolated test"),
                    actor="test",
                    reason="isolated confirmation boundary",
                )
            async with factory() as session:
                stored_job = await session.get(FactProductionJob, job.job_id)
                stored_job.status = "succeeded"
                await session.commit()
            receipts.append({"source": source["path"], "role": source["role"], "rows": verified})
            await asyncio.to_thread(
                write_json, progress, {"source": source["path"], "references": len(verified)}, "a"
            )
    finally:
        await runtime.close()
    assert producer_digest() == code
    await asyncio.to_thread(
        write_json,
        Path(os.environ["FINTRACE_B52_ESEF_DATABASE_RESULT"]),
        {
            "application_sha256": code,
            "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
            "schema": schema,
            "migration_upgrade": True,
            "sources": receipts,
            "references": sum(len(s["rows"]) for s in receipts),
            "model_calls": 0,
        },
    )

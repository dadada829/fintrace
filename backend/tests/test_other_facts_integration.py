"""ADR-0069：仅在显式登记 C4 新库的随机 schema 验证真实来源与事务。"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from psycopg import sql
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models import Base
from app.db.models.fact_jobs import FactProductionEvent, FactProductionJob
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Document
from app.facts.committer import commit_facts, seed_metric_dict
from app.facts.extractor import extract_facts
from app.facts.production import FactProductionRuntime, get_job, producer_digest
from app.ingest.parser import parse_html_filing
from app.ingest.store import store_document

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/c4"
PRIVATE = ROOT / "backend/var/other-table-repair-20261030/c4-v1"
if os.environ.get("FINTRACE_OTHER_CONTRACT_PRIVATE"):
    PRIVATE = Path(os.environ["FINTRACE_OTHER_CONTRACT_PRIVATE"]).resolve()
    OUT = Path(os.environ["FINTRACE_OTHER_CONTRACT_OUT"]).resolve()
    if not PRIVATE.is_relative_to(ROOT / "backend/var") or not OUT.is_relative_to(
        ROOT / "docs/implementation"
    ):
        raise ValueError("合同验证目录须位于登记的工作区证据范围")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def contract(request):
    resources = json.loads((PRIVATE / "resources.json").read_bytes())
    plan = json.loads((PRIVATE / "plan.json").read_bytes())
    writer = make_url(resources["writer_url"])
    assert resources["database"] == plan["database"] == writer.database
    assert writer.username == resources["writer_role"]
    assert writer.database.startswith("fintrace_pdf_")
    schema = "other_contract_" + uuid.uuid4().hex
    maintenance = make_url(EnvSettings().database_url)
    assert maintenance.database == "postgres"
    assert (maintenance.host, maintenance.port) == (plan["host"], plan["port"])
    admin = create_engine(
        maintenance.set(database=writer.database, drivername="postgresql+psycopg"),
        hide_parameters=True,
    )
    with admin.begin() as conn:
        conn.execute(text(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)).as_string()))
        conn.execute(
            text(
                sql.SQL("SET LOCAL search_path TO {},public")
                .format(sql.Identifier(schema))
                .as_string()
            )
        )
        Base.metadata.create_all(conn, checkfirst=False)
        for role, rights in (
            (resources["writer_role"], "SELECT,INSERT,UPDATE,DELETE"),
            (resources["reader_role"], "SELECT"),
        ):
            conn.execute(
                text(
                    sql.SQL("GRANT USAGE ON SCHEMA {} TO {}")
                    .format(sql.Identifier(schema), sql.Identifier(role))
                    .as_string()
                )
            )
            conn.execute(
                text(
                    sql.SQL("GRANT " + rights + " ON ALL TABLES IN SCHEMA {} TO {}")
                    .format(sql.Identifier(schema), sql.Identifier(role))
                    .as_string()
                )
            )
    engine = create_async_engine(
        writer, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    reader_engine = create_async_engine(
        resources["reader_url"],
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    reader = async_sessionmaker(reader_engine, expire_on_commit=False)
    sources = []
    try:
        inventory = json.loads(
            (ROOT / "docs/review/2026-10-28-other-table-inventory-evidence/plan.json").read_bytes()
        )
        async with factory() as session:
            await seed_metric_dict(session)
            for source in inventory["documents"]:
                selected = getattr(request, "param", None)
                if selected is not None and source["document_id"] not in selected:
                    continue
                raw = (ROOT / source["path"]).read_bytes()
                parsed = parse_html_filing(raw)
                outcome = await store_document(session, data=raw, result=parsed)
                assert outcome.created
                candidates, _ = extract_facts(parsed.tables, parsed.blocks)
                # 共享事务专项沿用冻结的原 A17 格；新增指标不能悄悄改变控制组。
                reference_cells = {
                    (ref["table_ordinal"], (ref["row"], ref["col"]), ref["metric_code"])
                    for ref in source["references"]
                }
                notes = [
                    c
                    for c in candidates
                    if c.source_authority == "note"
                    and (c.source_table_ordinal, c.source_cell, c.metric_code) in reference_cells
                ]
                assert len(notes) == len(reference_cells)
                cik = next(
                    t.inline_source_evidence.scope_context["cik"]
                    for t in parsed.tables
                    if t.inline_source_evidence and t.inline_source_evidence.scope_context
                )
                entity = Entity(name="真实原件的隔离合同验证", cik=cik)
                session.add(entity)
                await session.flush()
                primary = [
                    next(
                        c
                        for c in candidates
                        if c.source_authority == "statement"
                        and c.identity == n.identity
                        and c.value == n.value
                    )
                    for n in notes
                ]
                sources.append(
                    {
                        "doc": outcome.doc_id,
                        "entity": entity.entity_id,
                        "raw": raw,
                        "parsed": parsed,
                        "notes": notes,
                        "primary": primary,
                        "baseline": [c for c in candidates if c.source_authority != "note"],
                    }
                )
            await session.commit()
        yield factory, reader, sources, schema
    finally:
        await engine.dispose()
        await reader_engine.dispose()
        # 仅回收本次新库内的固定前缀随机 schema，不涉及公开上传回执或旧库。
        assert (
            schema.startswith("other_contract_")
            and len(schema.removeprefix("other_contract_")) == 32
        )
        with admin.begin() as conn:
            conn.execute(
                text(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)).as_string())
            )
        admin.dispose()


async def active(session, entity):
    return list(
        (
            await session.scalars(
                select(Fact).where(Fact.entity_id == entity, Fact.superseded_by.is_(None))
            )
        ).all()
    )


async def test_real_note_commit_order_rollback_and_jobs(contract):
    factory, reader, sources, schema = contract
    code = producer_digest()
    evidence = []

    def record(name, result):
        evidence.append({"case": name, "result": result})
        (OUT / "contract-scenarios.json").write_text(
            json.dumps(
                {
                    "schema": schema,
                    "app_sha256": code,
                    "kind": "engineering_real_sources_not_new_business_samples",
                    "cases": evidence,
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )

    # 每个顺序场景在真实事务中执行并 rollback；不删除原始主表来制造收益。
    for scenario in (
        "note_first_repeat",
        "primary_then_note",
        "note_then_primary",
        "forged_same_value",
        "primary_conflict_note",
        "note_conflict_primary",
        "full_baseline_then_notes",
    ):
        totals = {
            "written": 0,
            "duplicates": 0,
            "superseded": 0,
            "gaps": 0,
            "rejected_conflicts": 0,
        }
        async with factory() as session:
            for source in sources:

                async def commit(candidates, current_source):
                    return await commit_facts(
                        session,
                        entity_id=current_source["entity"],
                        document_id=current_source["doc"],
                        candidates=candidates,
                    )

                notes, primary = source["notes"], source["primary"]
                if scenario == "full_baseline_then_notes":
                    first = await commit(source["baseline"], source)
                    await session.flush()
                    before = {
                        (f.metric_code, f.period_end, f.scope, f.scale): f.value_num
                        for f in await active(session, source["entity"])
                    }
                    second = await commit(notes, source)
                    after = {
                        (f.metric_code, f.period_end, f.scope, f.scale): f.value_num
                        for f in await active(session, source["entity"])
                    }
                    assert before == after and second.duplicates == len(notes)
                    for key in totals:
                        totals[key] += getattr(second, key)
                    continue
                if scenario in {"primary_conflict_note", "note_conflict_primary"}:
                    first = await commit(
                        primary if scenario == "primary_conflict_note" else notes, source
                    )
                    await session.flush()
                    # 故障注入到既有事实值；入站候选仍来自未改写的真实原格。
                    for fact in await active(session, source["entity"]):
                        fact.value_num += Decimal("1")
                    await session.flush()
                    second = await commit(
                        notes if scenario == "primary_conflict_note" else primary, source
                    )
                    if scenario == "primary_conflict_note":
                        assert second.rejected_conflicts == len(notes) and second.written == 0
                    else:
                        assert second.superseded == len(notes)
                    for key in totals:
                        totals[key] += getattr(second, key)
                    continue
                if scenario == "note_first_repeat":
                    first = await commit(notes, source)
                    second = await commit(notes, source)
                    assert first.written == second.duplicates == len(notes)
                elif scenario == "primary_then_note":
                    first = await commit(primary, source)
                    second = await commit(notes, source)
                    assert first.written == second.duplicates == len(notes)
                elif scenario == "note_then_primary":
                    first = await commit(notes, source)
                    second = await commit(primary, source)
                    assert second.written == second.superseded == len(notes)
                    assert all(
                        f.source_authority == "statement"
                        for f in await active(session, source["entity"])
                    )
                else:
                    first = await commit(primary, source)
                    second = await commit(
                        [replace(n, source_authority="statement") for n in notes], source
                    )
                    assert second.gaps == len(notes) and second.duplicates == second.written == 0
                assert len(await active(session, source["entity"])) == len(notes)
                for key in totals:
                    totals[key] += getattr(second, key)
            await session.rollback()
        async with reader() as check:
            assert await check.scalar(select(func.count()).select_from(Fact)) == 0
            assert await check.scalar(select(func.count()).select_from(FactGap)) == 0
        record(scenario, totals)

    # 提交前异常：事实、缺口与外层作业结果不得泄漏。
    with pytest.raises(RuntimeError, match="injected_before_commit"):
        async with factory() as session, session.begin():
            source = sources[0]
            await commit_facts(
                session,
                entity_id=source["entity"],
                document_id=source["doc"],
                candidates=source["notes"],
            )
            raise RuntimeError("injected_before_commit")
    async with reader() as check:
        assert await check.scalar(select(func.count()).select_from(Fact)) == 0
    record("transaction_rollback", "passed")

    runtime = FactProductionRuntime(factory)
    competing = FactProductionRuntime(factory)
    try:
        source = sources[0]
        async with factory() as session:
            doc = await session.get(Document, source["doc"])
            job = await runtime.enqueue(session, doc, source["parsed"], source["raw"])
            await session.commit()
            job_id = job.job_id
        await asyncio.gather(runtime.run(job_id), competing.run(job_id))
        result = await get_job(factory, job_id)
        assert result.status == "succeeded" and result.attempt == 1
        async with reader() as check:
            events = list(
                (
                    await check.scalars(
                        select(FactProductionEvent.event_type).where(
                            FactProductionEvent.job_id == job_id
                        )
                    )
                ).all()
            )
            before = await check.scalar(select(func.count()).select_from(Fact))
        assert events.count("succeeded") == events.count("started") == 1
        record(
            "two_workers_same_job", {"attempt": result.attempt, "events": events, "facts": before}
        )
        # 重试已成功作业代表提交回执丢失后的调用方重放，不产生第二次成功。
        await runtime.run(job_id)
        async with reader() as check:
            assert await check.scalar(select(func.count()).select_from(Fact)) == before
            assert (
                await check.scalar(
                    select(func.count())
                    .select_from(FactProductionEvent)
                    .where(
                        FactProductionEvent.job_id == job_id,
                        FactProductionEvent.event_type == "succeeded",
                    )
                )
                == 1
            )
        record("successful_job_replay", "passed")
        # 旧版本作业不能由新生产器重解释；仅在隔离 schema 中构造技术边界。
        async with factory() as session:
            old = FactProductionJob(
                job_id=uuid.uuid4(),
                doc_id=source["doc"],
                producer_version="upload-facts-v1",
                producer_sha256=code,
                source_file_sha256=job.source_file_sha256,
                source_snapshot=job.source_snapshot,
                source_snapshot_sha256=job.source_snapshot_sha256,
                issuer_evidence=job.issuer_evidence,
                status="pending",
                attempt=0,
                event_seq=0,
            )
            session.add(old)
            await session.commit()
            old_id = old.job_id
        await runtime.run(old_id)
        old = await get_job(factory, old_id)
        assert old.status == "failed" and old.reason == "source_or_producer_conflict"
        record("old_producer_refused", "passed")
    finally:
        await runtime.close()
        await competing.close()
    assert producer_digest() == code


@pytest.mark.parametrize("contract", [["wmt-2025"]], indirect=True)
async def test_failed_job_rolls_back_facts_and_resumes(contract, monkeypatch):
    from app.facts import production

    factory, reader, sources, schema = contract
    source = sources[0]
    runtime = FactProductionRuntime(factory)
    async with factory() as session:
        doc = await session.get(Document, source["doc"])
        job = await runtime.enqueue(session, doc, source["parsed"], source["raw"])
        await session.commit()
        job_id = job.job_id
    original = production.run_facts_pipeline

    async def before_commit(*args, **kwargs):
        await original(*args, **kwargs)
        raise RuntimeError("injected_after_fact_writes_before_job_commit")

    monkeypatch.setattr(production, "run_facts_pipeline", before_commit)
    try:
        await runtime.run(job_id)
        failed = await get_job(factory, job_id)
        assert failed.status == "failed" and failed.attempt == 1
        async with reader() as check:
            assert not await active(check, source["entity"])
            assert (
                await check.scalar(
                    select(func.count())
                    .select_from(FactGap)
                    .where(FactGap.entity_id == source["entity"])
                )
                == 0
            )
            assert (
                await check.scalar(
                    select(func.count())
                    .select_from(FactProductionEvent)
                    .where(
                        FactProductionEvent.job_id == job_id,
                        FactProductionEvent.event_type == "succeeded",
                    )
                )
                == 0
            )
        monkeypatch.setattr(production, "run_facts_pipeline", original)
        await runtime.retry(job_id)
        await asyncio.wait_for(runtime._tasks[job_id], 300)
        succeeded = await get_job(factory, job_id)
        assert succeeded.status == "succeeded" and succeeded.attempt == 2
        async with reader() as check:
            facts = await active(check, source["entity"])
            events = list(
                (
                    await check.scalars(
                        select(FactProductionEvent.event_type)
                        .where(FactProductionEvent.job_id == job_id)
                        .order_by(FactProductionEvent.event_id)
                    )
                ).all()
            )
        assert len(facts) == succeeded.result["commit"]["written"] > 0
        assert events.count("succeeded") == events.count("failed") == 1
        (OUT / "failed-job-resume.json").write_text(
            json.dumps(
                {
                    "app_sha256": producer_digest(),
                    "schema": schema,
                    "rollback_facts": 0,
                    "rollback_gaps": 0,
                    "final_facts": len(facts),
                    "attempt": succeeded.attempt,
                    "events": events,
                    "status": "passed",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    finally:
        await runtime.close()


async def test_commit_ack_loss_does_not_overwrite_success(contract, monkeypatch):
    factory, reader, sources, schema = contract
    source = sources[1]
    runtime = FactProductionRuntime(factory)
    async with factory() as session:
        doc = await session.get(Document, source["doc"])
        job = await runtime.enqueue(session, doc, source["parsed"], source["raw"])
        await session.commit()
        job_id = job.job_id
    original = runtime._execute
    injected = False

    async def lose_ack(job_id, token):
        nonlocal injected
        await original(job_id, token)
        injected = True
        raise ConnectionError("injected_after_durable_commit")

    monkeypatch.setattr(runtime, "_execute", lose_ack)
    try:
        await runtime.run(job_id)
        state = await get_job(factory, job_id)
        async with reader() as check:
            events = list(
                (
                    await check.scalars(
                        select(FactProductionEvent.event_type)
                        .where(FactProductionEvent.job_id == job_id)
                        .order_by(FactProductionEvent.event_id)
                    )
                ).all()
            )
        (OUT / "ack-loss-observed.json").write_text(
            json.dumps(
                {
                    "schema": schema,
                    "status": state.status,
                    "events": events,
                    "injection": "after_durable_commit",
                    "app_sha256": producer_digest(),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        assert injected and state.status == "succeeded"
        assert events.count("succeeded") == 1 and "failed" not in events
        await runtime.run(job_id)
        replay = await get_job(factory, job_id)
        assert replay.status == "succeeded" and replay.attempt == state.attempt == 1
        async with reader() as check:
            retried_events = list(
                (
                    await check.scalars(
                        select(FactProductionEvent.event_type)
                        .where(FactProductionEvent.job_id == job_id)
                        .order_by(FactProductionEvent.event_id)
                    )
                ).all()
            )
        assert retried_events == events
        (OUT / "ack-loss-replay.json").write_text(
            json.dumps(
                {
                    "app_sha256": producer_digest(),
                    "status": replay.status,
                    "attempt": replay.attempt,
                    "events": retried_events,
                    "after_response_loss_retry": "passed",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    finally:
        await runtime.close()


@pytest.mark.parametrize("contract", [()], indirect=True)
async def test_fixed_zero_original_row_has_writable_source_anchor(contract):
    from app.db.models.chunks import Chunk

    factory, reader, sources, schema = contract
    assert sources == []
    raw = (ROOT / "backend/var/samples/other-b22/clearone-2024.htm").read_bytes()
    parsed = parse_html_filing(raw)
    table = next(t for t in parsed.tables if t.ordinal == 144)
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    candidate = next(
        c
        for c in candidates
        if c.source_authority == "note"
        and c.source_table_ordinal == 144
        and c.source_cell == (6, 15)
        and c.metric_code == "marketable_securities_total"
    )
    assert candidate.value == 0
    async with factory() as session:
        outcome = await store_document(session, data=raw, result=parsed)
        entity = Entity(
            name="真实零值源格的隔离合同验证", cik=table.inline_source_evidence.scope_context["cik"]
        )
        session.add(entity)
        await session.flush()
        entity_id = entity.entity_id
        report = await commit_facts(
            session, entity_id=entity_id, document_id=outcome.doc_id, candidates=[candidate]
        )
        assert report.written == 1 and report.gaps == report.unresolved_cells == 0
        await session.commit()
    async with reader() as session:
        fact = (await session.scalars(select(Fact).where(Fact.entity_id == entity_id))).one()
        assert fact.value_num == 0 and fact.source_chunk_id is not None
        chunk = await session.get(Chunk, fact.source_chunk_id)
        assert chunk.row_idx == 6 and chunk.chunk_type == "row"
        assert chunk.text.endswith(" | ".join(c for c in table.grid[6] if c))
    (OUT / "fixed-zero-source-anchor.json").write_text(
        json.dumps(
            {
                "app_sha256": producer_digest(),
                "schema": schema,
                "source": "clearone-2024",
                "cell": [144, 6, 15],
                "written": 1,
                "active_value": "0",
                "literal_row_anchor_verified": True,
                "status": "passed",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

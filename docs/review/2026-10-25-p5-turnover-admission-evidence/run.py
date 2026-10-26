"""真实工程账户摄取十原件，再以独立只读角色导出三主体完整周转快照。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import (
    BASE,
    CIKS,
    OUT,
    PRIVATE,
    actor,
    case_spec,
    checked_url,
    database_network_only,
    encoded,
    engineering_actor,
    original,
    plan,
    selected,
    sha,
    spec,
    verify_runtime,
    write_new,
)
from sqlalchemy import func, select, table, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import IngestSection
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document, Table, TableCell
from app.diligence.contracts import AnalysisScope, DecimalPolicy
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.facts.committer import commit_facts, seed_metric_dict
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from app.ingest.parser import parse_document
from app.runs.isolation import EnvironmentBinding, snapshot_environment, verify_environment

PARSER_VERSION = "p2-oracle-revenues-4ec61ac-turnover-v1"


async def source_locations(session, facts):
    rows = (
        await session.execute(
            select(
                TableCell.cell_id, Table.ordinal, TableCell.row_idx, TableCell.col_idx, Table.doc_id
            )
            .join(Table, Table.table_id == TableCell.table_id)
            .where(TableCell.cell_id.in_([f.source_cell_id for f in facts]))
        )
    ).all()
    return {row[0]: (row[1], row[2], row[3], str(row[4])) for row in rows}


def fact_record(f, locations):
    location = locations.get(f.source_cell_id)
    if location is None or location[:3] != (f.source_table_ordinal, f.source_row, f.source_col):
        raise ValueError("实际落库事实的源格关联或坐标不符")
    return (
        f.metric_code,
        f.value_num,
        f.period_start,
        f.period_end,
        f.period_type,
        f.period_precision,
        f.currency,
        f.scale,
        f.scope,
        f.source_authority,
        f.source_table_ordinal,
        f.source_row,
        f.source_col,
        location[3],
    )


def verify_written(ticker, facts, documents, locations):
    wanted = set()
    for item in case_spec(ticker)["expected"]:
        c = item["candidate"]
        wanted.add(
            (
                c["metric_code"],
                Decimal(c["value"]),
                date.fromisoformat(c["period_start"]) if c["period_start"] else None,
                date.fromisoformat(c["period_end"]),
                c["period_type"],
                "exact",
                "USD",
                1_000_000,
                "consolidated",
                "statement",
                c["source_table_ordinal"],
                *c["source_cell"],
                documents[item["source_id"]]["doc_id"],
            )
        )
    if len(facts) != len(wanted) or {fact_record(f, locations) for f in facts} != wanted:
        raise ValueError("实际落库事实原值、期间、来源文档或源格不符")


async def ingest():
    identity = engineering_actor()
    if (OUT / "ingestion.json").exists():
        return
    engine = create_async_engine(checked_url("writer"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    cache = {}

    def parser(raw, **kwargs):
        parsed = parse_document(raw, **kwargs)
        cache[sha(raw)] = parsed
        return parsed

    runtime = IngestRuntime(factory, IngestSection(ocr_enabled=False), object(), parser=parser)
    documents, candidates = {}, {}
    try:
        async with factory() as session:
            actual = (await session.execute(text("SELECT current_database(),current_user"))).one()
            if tuple(actual) != (plan()["database"], plan()["writer_role"]):
                raise ValueError("实际写入身份不符")
            if await session.scalar(select(func.count()).select_from(Entity)):
                raise ValueError("主体已存在但无完成收据，须复核，禁止重新写入")
        for item in spec()["documents"]:
            source_id = item["source"]["source_id"]
            raw = original(source_id)
            checkpoint = PRIVATE / (source_id + "-job.json")
            if checkpoint.exists():
                saved = json.loads(checkpoint.read_bytes())
                if saved["source_sha256"] != sha(raw):
                    raise ValueError("原作业原件绑定变化")
                job_id = UUID(saved["job_id"])
            else:
                job = await submit_job(
                    factory,
                    data=raw,
                    filename=source_id + ".htm",
                    embed=False,
                    trace_id="p5-turnover-20261025-" + source_id,
                )
                job_id = job.job_id
                write_new(checkpoint, encoded({"job_id": str(job_id), "source_sha256": sha(raw)}))
            before = await get_job(factory, job_id)
            if str(before.status) == "pending":
                await runtime.run(job_id)
            elif str(before.status) != "succeeded":
                raise ValueError("失败或在途作业先复核，不自动重试")
            done = await get_job(factory, job_id)
            if (
                str(done.status) != "succeeded"
                or done.embed_requested
                or done.progress["embed"]["state"] != "skipped"
            ):
                raise ValueError("原生作业未成功或意外请求模型")
            parsed = cache.pop(sha(raw), None)
            if parsed is None:
                parsed = parse_document(raw, filename=source_id + ".htm")
            candidates[source_id] = selected(parsed, raw, source_id)
            record = {
                "source_id": source_id,
                "source_sha256": sha(raw),
                "original_bytes": len(raw),
                "doc_id": str(done.doc_id),
                "job_id": str(job_id),
                "candidate_count": len(candidates[source_id]),
                "embed_state": "skipped",
            }
            documents[source_id] = record
            write_new(OUT / "documents" / (source_id + ".json"), encoded(record))
            sys.stdout.write(encoded({"source_id": source_id, "native_job": "succeeded"}).decode())
            sys.stdout.flush()
        entities, commits = {}, []
        async with factory() as session, session.begin():
            await seed_metric_dict(session)
            for ticker, cik in CIKS.items():
                entity = Entity(
                    name=ticker + " turnover",
                    cik=cik,
                    ticker=ticker,
                    market="SEC",
                    reporting_currency="USD",
                )
                session.add(entity)
                await session.flush()
                entities[ticker] = str(entity.entity_id)
                for item in spec()["documents"]:
                    if item["ticker"] != ticker:
                        continue
                    source_id = item["source"]["source_id"]
                    report = await commit_facts(
                        session,
                        entity_id=entity.entity_id,
                        document_id=UUID(documents[source_id]["doc_id"]),
                        candidates=candidates[source_id],
                    )
                    if (
                        report.written,
                        report.duplicates,
                        report.gaps,
                        report.unresolved_cells,
                        report.rejected_conflicts,
                        report.superseded,
                    ) != (item["written"], item["duplicates"], 0, 0, 0, 0):
                        raise ValueError("实际 Committer 分母不符，事实事务回滚")
                    commits.append(
                        {"source_id": source_id, "ticker": ticker, "commit": asdict(report)}
                    )
                await session.flush()
                facts = (
                    await session.scalars(select(Fact).where(Fact.entity_id == entity.entity_id))
                ).all()
                verify_written(ticker, facts, documents, await source_locations(session, facts))
        write_new(
            OUT / "ingestion.json",
            encoded(
                {
                    "actor": identity,
                    "database": plan()["database"],
                    "database_role": plan()["writer_role"],
                    "documents": documents,
                    "entities": entities,
                    "commits": commits,
                    "model_send_attempts": 0,
                }
            ),
        )
    finally:
        await runtime.close()
        await engine.dispose()


async def export(check):
    receipt = json.loads((OUT / "ingestion.json").read_bytes())
    if (
        receipt["actor"]["sid"] != plan()["engineering_sid"]
        or receipt["database_role"] != plan()["writer_role"]
        or set(receipt["entities"]) != set(CIKS)
    ):
        raise ValueError("真实工程批次绑定不符")
    engine = create_async_engine(
        checked_url("reader"),
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        if check:
            binding = EnvironmentBinding.model_validate_json(
                (OUT / "reader-binding.json").read_bytes()
            )
            await verify_environment(factory, binding)
        else:
            forbidden = [
                "postgres",
                "fintrace",
                "fintrace_eval",
                "fintrace_eval_20261011_v4",
                "fintrace_p5_r06_meta_b60c38b811dc4cac",
                "fintrace_p5_r09_cvx_c3a9a1371a774af5",
                "fintrace_p5_r10_peers_76f4cd215851427e",
                "fintrace_p5_r10_ce20178df88b4a68",
            ]
            observed = await snapshot_environment(
                factory,
                schema_name="public",
                forbidden_databases=forbidden,
                max_rows_per_table=1000000,
            )
            binding = EnvironmentBinding(
                **observed, forbidden_databases=forbidden, max_rows_per_table=1000000
            )
            write_new(OUT / "reader-binding.json", encoded(binding.model_dump(mode="json")))
        async with factory() as session, session.begin():
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(identity) != (plan()["database"], plan()["reader_role"], "on"):
                raise ValueError("实际只读身份或事务不符")
            counts = {
                name: await session.scalar(select(func.count()).select_from(table(name)))
                for name in (
                    "documents",
                    "tables",
                    "table_cells",
                    "blocks",
                    "chunks",
                    "facts",
                    "chunk_embeddings",
                    "ingest_jobs",
                    "entities",
                )
            }
            if (
                counts["documents"],
                counts["facts"],
                counts["ingest_jobs"],
                counts["entities"],
                counts["chunk_embeddings"],
            ) != (10, 19, 10, 3, 0):
                raise ValueError("十作业／十九事实／三主体的实际分母不符")
            jobs = (
                await session.execute(
                    text("SELECT job_id,status,embed_requested,source_data FROM ingest_jobs")
                )
            ).all()
            if any(str(j[1]) != "succeeded" or j[2] for j in jobs):
                raise ValueError("有未成功作业或模型请求")
            job_bytes = {str(j[0]): bytes(j[3]) for j in jobs}
            for source_id, record in receipt["documents"].items():
                if job_bytes[record["job_id"]] != original(source_id):
                    raise ValueError("库内原件不逐字一致")
            if await session.scalar(
                text("SELECT has_table_privilege(current_user,'facts','INSERT')")
            ):
                raise ValueError("reader 具有意外写权限")
        for ticker in CIKS:
            group = case_spec(ticker)
            async with factory() as session, session.begin():
                facts = (
                    await session.scalars(
                        select(Fact).where(Fact.entity_id == UUID(receipt["entities"][ticker]))
                    )
                ).all()
                verify_written(
                    ticker, facts, receipt["documents"], await source_locations(session, facts)
                )
                documents = []
                for source_id in group["document_ids"]:
                    document = await session.get(
                        Document, UUID(receipt["documents"][source_id]["doc_id"])
                    )
                    if document is None or document.file_hash != sha(original(source_id)):
                        raise ValueError("文档摘要不符")
                    documents.append(
                        {
                            "doc_id": str(document.doc_id),
                            "file_sha256": document.file_hash,
                            "version": document.version,
                            "source_kind": str(document.source_kind),
                            "original_bytes": document.byte_size,
                            "parser_version": PARSER_VERSION,
                        }
                    )
                analysis = AnalysisScope.model_validate(
                    {
                        "entity_id": receipt["entities"][ticker],
                        "scope": "consolidated",
                        "currency": "USD",
                        "periods": group["periods"],
                        "documents": documents,
                    }
                )
            resources = json.loads((BASE / "resource-base.json").read_bytes())
            resources.update(
                profile="p5-turnover-input-admission-v1",
                max_documents=len(documents),
                max_facts=len(group["expected"]),
                max_original_bytes=sum(d["original_bytes"] for d in documents),
                max_text_bytes=4096,
                basis=["本批同一主体的完整原件、三时点余额及完整年度分母；不扩展业务阈值"],
            )
            resources = ResourcePolicy.model_validate(resources)
            result = await read_snapshot(
                factory,
                binding=binding,
                analysis=analysis,
                parser_version=PARSER_VERSION,
                decimal_policy=DecimalPolicy(
                    precision=28,
                    rounding="ROUND_HALF_EVEN",
                    version="p5-decimal-v1-p2-default-context",
                ),
                resources=resources,
            )
            if (
                result.artifact.snapshot.gaps
                or len(result.artifact.snapshot.facts) != len(group["expected"])
                or len(result.originals) != len(documents)
            ):
                raise ValueError("来源资格、事实或原件快照分母不符")
            for name, value in (
                ("snapshot.json", result.artifact.model_dump(mode="json")),
                ("resources.json", resources.model_dump(mode="json")),
            ):
                raw = encoded(value)
                path = OUT / ticker / name
                if check:
                    if path.read_bytes() != raw:
                        raise ValueError("负责人只读快照回查不逐字一致")
                else:
                    write_new(path, raw)
        await verify_environment(factory, binding)
        readback = {
            "database": plan()["database"],
            "role": plan()["reader_role"],
            "counts": counts,
            "transaction_read_only": "on",
            "reader_has_insert": False,
            "model_send_attempts": 0,
        }
        if check:
            if (OUT / "readback.json").read_bytes() != encoded(readback):
                raise ValueError("只读回查计数变化")
        else:
            write_new(OUT / "readback.json", encoded(readback))
    finally:
        await engine.dispose()


async def execute(write, check):
    with database_network_only():
        if write:
            await ingest()
        await export(check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--check-db", action="store_true")
    mode.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    verify_runtime()
    if args.preflight:
        sys.stdout.write(
            encoded({"runtime": "verified", "actor": actor(), "dependencies_only": True}).decode()
        )
    else:
        asyncio.run(execute(args.run, args.check_db))
        verify_runtime()
        sys.stdout.write(
            encoded(
                {
                    "qualified_facts": 19,
                    "snapshots": 3,
                    "readback": "passed",
                    "model_send_attempts": 0,
                }
            ).decode()
        )

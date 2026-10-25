"""真实工程令牌执行Meta 单案原生持久摄取，再由独立只读角色导出快照。"""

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
    primary_expected,
    selected,
    sha,
    verify_runtime,
    write_new,
)
from sqlalchemy import func, select, table, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import IngestSection
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document
from app.diligence.contracts import AnalysisScope, DecimalPolicy
from app.diligence.protocol import ResourcePolicy
from app.diligence.snapshot import read_snapshot
from app.facts.committer import commit_facts, seed_metric_dict
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from app.ingest.parser import parse_document
from app.runs.isolation import (
    EnvironmentBinding,
    snapshot_environment,
    verify_environment,
)

PARSER_VERSION = "p2-meta-html-revenue-d4b0903-r06-v1"


def verify_written(ticker, facts):
    expected = primary_expected(ticker)
    observed = {
        (
            f.metric_code,
            f.value_num,
            f.source_table_ordinal,
            f.source_row,
            f.source_col,
            f.source_authority,
            f.currency,
            f.scale,
            f.scope,
            f.period_start,
            f.period_end,
            f.period_type,
            f.period_precision,
        )
        for f in facts
    }
    wanted = {
        (
            code[0],
            Decimal(c["value"]),
            c["source_table_ordinal"],
            *c["source_cell"],
            "statement",
            "USD",
            c["scale"],
            "consolidated",
            date.fromisoformat(c["period_start"]),
            date.fromisoformat(c["period_end"]),
            "duration",
            "exact",
        )
        for code, c in expected.items()
    }
    if len(facts) != 4 or observed != wanted:
        raise ValueError("实际落库的双年度四项主表原值、期间或源格不符")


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
    records = []
    try:
        async with factory() as session:
            actual = (await session.execute(text("SELECT current_database(),current_user"))).one()
            if tuple(actual) != (plan()["database"], plan()["writer_role"]):
                raise ValueError("实际写入库或角色不符")
        for ticker, cik in CIKS.items():
            case_receipt = OUT / ticker / "ingestion.json"
            if case_receipt.exists():
                record = json.loads(case_receipt.read_bytes())
                if record["source_sha256"] != case_spec(ticker)["source"]["sha256"]:
                    raise ValueError("已有分案收据的原件绑定变化")
                records.append(record)
                continue
            raw = original(ticker)
            async with factory() as session:
                if await session.scalar(select(Entity).where(Entity.cik == cik)):
                    raise ValueError("已有主体但无完成收据，须先复核，禁止重写")
            checkpoint = PRIVATE / f"{ticker}-job.json"
            if checkpoint.exists():
                saved = json.loads(checkpoint.read_bytes())
                if saved["source_sha256"] != sha(raw):
                    raise ValueError("作业检查点原件不符")
                job_id = UUID(saved["job_id"])
            else:
                job = await submit_job(
                    factory,
                    data=raw,
                    filename=ticker.lower() + "-fy2025.htm",
                    embed=False,
                    trace_id="p5-r06-meta-admission-20261025-" + ticker,
                )
                job_id = job.job_id
                write_new(checkpoint, encoded({"job_id": str(job_id), "source_sha256": sha(raw)}))
            before = await get_job(factory, job_id)
            if str(before.status) == "pending":
                await runtime.run(job_id)
            elif str(before.status) != "succeeded":
                raise ValueError("未完成作业须先复核，不自动重试失败或在途作业")
            finished = await get_job(factory, job_id)
            if (
                str(finished.status) != "succeeded"
                or finished.embed_requested
                or finished.progress["embed"]["state"] != "skipped"
            ):
                raise ValueError("原生摄取未成功或意外请求模型")
            parsed = cache.pop(sha(raw), None)
            if parsed is None:
                parsed = parse_document(raw, filename=ticker.lower() + "-fy2025.htm")
            candidates = selected(parsed, raw, ticker)
            async with factory() as session, session.begin():
                await seed_metric_dict(session)
                entity = Entity(
                    name=ticker + " FY2025",
                    cik=cik,
                    ticker=ticker,
                    market="SEC",
                    reporting_currency="USD",
                )
                session.add(entity)
                await session.flush()
                report = await commit_facts(
                    session,
                    entity_id=entity.entity_id,
                    document_id=finished.doc_id,
                    candidates=candidates,
                )
                await session.flush()
                if (
                    report.written,
                    report.duplicates,
                    report.gaps,
                    report.unresolved_cells,
                    report.rejected_conflicts,
                    report.superseded,
                ) != (4, case_spec(ticker)["expected_duplicates"], 0, 0, 0, 0):
                    raise ValueError("Committer 写入、去重或拒收分母不符，事务回滚")
                facts = (
                    await session.scalars(select(Fact).where(Fact.entity_id == entity.entity_id))
                ).all()
                verify_written(ticker, facts)
                entity_id = str(entity.entity_id)
            record = {
                "ticker": ticker,
                "source_sha256": sha(raw),
                "original_bytes": len(raw),
                "entity_id": entity_id,
                "doc_id": str(finished.doc_id),
                "job_id": str(job_id),
                "candidate_count": len(candidates),
                "commit": asdict(report),
                "embed_state": "skipped",
            }
            write_new(case_receipt, encoded(record))
            records.append(record)
            sys.stdout.write(
                encoded({"ticker": ticker, "committer_written": report.written}).decode()
            )
            sys.stdout.flush()
        write_new(
            OUT / "ingestion.json",
            encoded(
                {
                    "actor": identity,
                    "database": plan()["database"],
                    "database_role": plan()["writer_role"],
                    "cases": records,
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
        or {c["ticker"] for c in receipt["cases"]} != set(CIKS)
    ):
        raise ValueError("缺少真实工程身份及同批Meta 单案收据")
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
                "fintrace_p5_r10_ce20178df88b4a68",
                "fintrace_p5_r10_peers_76f4cd215851427e",
                "fintrace_p5_r09_cvx_c3a9a1371a774af5",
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
            actual = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(actual) != (plan()["database"], plan()["reader_role"], "on"):
                raise ValueError("实际只读身份或事务不符")
            facts_count = await session.scalar(select(func.count()).select_from(Fact))
            jobs = (
                await session.execute(
                    text("SELECT job_id,status,embed_requested,source_data FROM ingest_jobs")
                )
            ).all()
            if (
                facts_count != 4
                or len(jobs) != 1
                or any(str(j[1]) != "succeeded" or j[2] for j in jobs)
            ):
                raise ValueError("实际作业或事实分母不符")
            job_bytes = {str(j[0]): bytes(j[3]) for j in jobs}
            for record in receipt["cases"]:
                if job_bytes[record["job_id"]] != original(record["ticker"]):
                    raise ValueError("持久作业原件不逐字一致")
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
                )
            }
            if counts["documents"] != 1 or counts["chunk_embeddings"]:
                raise ValueError("原件分母或零模型范围不符")
            insert_allowed = await session.scalar(
                text("SELECT has_table_privilege(current_user,'facts','INSERT')")
            )
            if insert_allowed:
                raise ValueError("reader 意外具有事实写权限")
        for record in receipt["cases"]:
            ticker = record["ticker"]
            async with factory() as session, session.begin():
                document = await session.get(Document, UUID(record["doc_id"]))
                facts = (
                    await session.scalars(
                        select(Fact).where(Fact.entity_id == UUID(record["entity_id"]))
                    )
                ).all()
                verify_written(ticker, facts)
                if document is None or document.file_hash != case_spec(ticker)["source"]["sha256"]:
                    raise ValueError("实际文档与登记原件不符")
                scope = AnalysisScope.model_validate(
                    {
                        "entity_id": record["entity_id"],
                        "scope": "consolidated",
                        "currency": "USD",
                        "periods": [
                            {"kind": "duration", "start": "2024-01-01", "end": "2024-12-31"},
                            {"kind": "duration", "start": "2025-01-01", "end": "2025-12-31"},
                        ],
                        "documents": [
                            {
                                "doc_id": str(document.doc_id),
                                "file_sha256": document.file_hash,
                                "version": document.version,
                                "source_kind": str(document.source_kind),
                                "original_bytes": document.byte_size,
                                "parser_version": PARSER_VERSION,
                            }
                        ],
                    }
                )
            resources = json.loads((BASE / "resource-base.json").read_bytes())
            resources.update(
                profile="p5-r06-meta-input-admission-v1",
                max_documents=1,
                max_facts=4,
                max_original_bytes=len(original(ticker)),
                max_text_bytes=4096,
                basis=["本批单原件及双年度四项主表事实；沿用开发快照资源边界"],
            )
            resources = ResourcePolicy.model_validate(resources)
            read = await read_snapshot(
                factory,
                binding=binding,
                analysis=scope,
                parser_version=PARSER_VERSION,
                decimal_policy=DecimalPolicy(
                    precision=28,
                    rounding="ROUND_HALF_EVEN",
                    version="p5-decimal-v1-p2-default-context",
                ),
                resources=resources,
            )
            if (
                read.artifact.snapshot.gaps
                or len(read.artifact.snapshot.facts) != 4
                or len(read.originals) != 1
                or read.originals[0][1] != original(ticker)
            ):
                raise ValueError("快照来源资格、事实分母或原件不符")
            for name, value in {
                "snapshot.json": read.artifact.model_dump(mode="json"),
                "resources.json": resources.model_dump(mode="json"),
            }.items():
                payload = encoded(value)
                target = OUT / ticker / name
                if check:
                    if target.read_bytes() != payload:
                        raise ValueError("只读回查与冻结快照不符")
                else:
                    write_new(target, payload)
        await verify_environment(factory, binding)
        readback = {
            "database": plan()["database"],
            "role": plan()["reader_role"],
            "transaction_read_only": "on",
            "counts": counts,
            "producer_sid": receipt["actor"]["sid"],
            "reader_has_insert": False,
            "model_send_attempts": 0,
        }
        if check:
            if (OUT / "readback.json").read_bytes() != encoded(readback):
                raise ValueError("实际只读回查分母与冻结结果不同")
        else:
            write_new(OUT / "readback.json", encoded(readback))
    finally:
        await engine.dispose()


async def execute(write, check):
    with database_network_only():
        if write:
            await ingest()
        await export(check)


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--run", action="store_true")
    modes.add_argument("--check-db", action="store_true")
    modes.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    verify_runtime()
    if args.preflight:
        sys.stdout.write(
            encoded({"runtime": "verified", "actor": actor(), "dependencies_only": True}).decode()
        )
        return
    asyncio.run(execute(args.run, args.check_db))
    verify_runtime()
    sys.stdout.write(
        encoded(
            {"qualified_facts": 4, "snapshots": 1, "readback": "passed", "model_send_attempts": 0}
        ).decode()
    )


if __name__ == "__main__":
    main()

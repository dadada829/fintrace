"""专用开发库真实摄取、P2 Committer 写入及只读快照导出；不调用模型。"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import secrets
import sys
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
import psycopg
from alembic import command
from alembic.config import Config
from app.config.models import IngestSection
from app.config.settings import EnvSettings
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
from dotenv import dotenv_values
from psycopg import sql
from source import (
    OUT,
    PRIVATE,
    ROOT,
    candidate,
    freeze_implementation,
    json_bytes,
    load,
    read_original,
    rows_for_source,
    sha,
    verify_implementation,
    write_new,
)
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def target():
    owned = json.loads((PRIVATE / "owned-target.json").read_bytes())
    if not re.fullmatch(r"fintrace_p5_r09_[0-9a-f]{16}", owned["database"]):
        raise ValueError("禁止写入非本批新建开发库")
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if admin.database != "postgres":
        raise ValueError("维护连接必须指向 postgres")
    return admin, admin.set(database=owned["database"]), owned


def initialize():
    if (OUT / "ingestion.json").exists():
        raise ValueError("冻结批次禁止重建目标")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    if (PRIVATE / "owned-target.json").exists():
        return
    token = uuid4().hex[:16]
    write_new(
        PRIVATE / "owned-target.json",
        json_bytes(
            {"database": "fintrace_p5_r09_" + token, "role": "p5_r09_ro_" + token}
        ),
    )
    admin, dest, owned = target()
    with psycopg.connect(
        admin.render_as_string(hide_password=False), autocommit=True
    ) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(owned["database"])
            )
        )
    engine = create_engine(dest.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as conn:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    password = secrets.token_urlsafe(40)
    reader = dest.set(
        drivername="postgresql+asyncpg", username=owned["role"], password=password
    )
    write_new(
        PRIVATE / "reader.env",
        (
            "FINTRACE_RUNS_RETRIEVAL_DATABASE_URL='"
            + reader.render_as_string(hide_password=False)
            + "'\n"
        ).encode(),
    )
    with psycopg.connect(dest.render_as_string(hide_password=False)) as conn:
        for stmt in (
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(owned["role"]), sql.Literal(password)
            ),
            sql.SQL("ALTER ROLE {} SET default_transaction_read_only='on'").format(
                sql.Identifier(owned["role"])
            ),
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(owned["database"])
            ),
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(owned["database"]), sql.Identifier(owned["role"])
            ),
            sql.SQL("REVOKE CREATE ON SCHEMA public FROM PUBLIC"),
            sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(
                sql.Identifier(owned["role"])
            ),
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                sql.Identifier(owned["role"])
            ),
        ):
            conn.execute(stmt)
    write_new(
        PRIVATE / "initialized.json",
        json_bytes({"database": owned["database"], "ready": True}),
    )


async def ingest(cases, specs):
    _, dest, owned = target()
    if not (PRIVATE / "initialized.json").exists():
        raise ValueError("建库未完成，需先核对原目标，不自动另建")
    engine = create_async_engine(dest.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    cache = {}

    def parser(raw, **kwargs):
        parsed = parse_document(raw, **kwargs)
        cache[sha(raw)] = parsed
        return parsed

    # embed=False 的原生摄取路径不会访问此对象；没有供应商客户端或伪造回执。
    runtime = IngestRuntime(
        factory, IngestSection(ocr_enabled=False), object(), parser=parser
    )
    result = []
    try:
        for key, spec in specs.items():
            checkpoint = PRIVATE / (key + ".json")
            if checkpoint.exists():
                result.append(json.loads(checkpoint.read_bytes()))
                continue
            raw = read_original(spec)
            job = await submit_job(
                factory,
                data=raw,
                filename=key + ".html",
                embed=False,
                trace_id="p5-r09-20261024",
            )
            await runtime.run(job.job_id)
            finished = await get_job(factory, job.job_id)
            if (
                str(finished.status) != "succeeded"
                or finished.embed_requested
                or finished.progress["embed"]["state"] != "skipped"
            ):
                raise ValueError("原生摄取任务未成功或意外请求模型")
            parsed = cache.pop(sha(raw), None)
            if parsed is None:
                parsed = parse_document(raw, filename=key + ".html")
            candidates = [
                candidate(parsed, raw, spec, role, cell)
                for role, cell in rows_for_source(cases, key)
            ]
            async with factory() as session, session.begin():
                if (
                    await session.scalar(text("SELECT current_database()"))
                    != owned["database"]
                ):
                    raise ValueError("实际写入目标不符")
                entity = await session.scalar(
                    select(Entity).where(Entity.cik == spec["entity_key"])
                )
                if entity is None:
                    entity = Entity(
                        name=key,
                        cik=spec["entity_key"],
                        market="SEC",
                        reporting_currency="USD",
                    )
                    session.add(entity)
                    await session.flush()
                await seed_metric_dict(session)
                report = await commit_facts(
                    session,
                    entity_id=entity.entity_id,
                    document_id=finished.doc_id,
                    candidates=candidates,
                )
                await session.flush()
                if report.gaps or report.unresolved_cells or report.rejected_conflicts:
                    raise ValueError("已复核候选未通过 P2 Committer，保留未决")
                facts = (
                    await session.scalars(
                        select(Fact).where(
                            Fact.entity_id == entity.entity_id,
                            Fact.source_table_ordinal.in_(
                                {c.source_table_ordinal for c in candidates}
                            ),
                            Fact.superseded_by.is_(None),
                        )
                    )
                ).all()
            record = {
                "source_id": key,
                "entity_id": str(entity.entity_id),
                "doc_id": str(finished.doc_id),
                "job_id": str(finished.job_id),
                "original_bytes": len(raw),
                "source_sha256": sha(raw),
                "candidate_count": len(candidates),
                "commit": asdict(report),
                "embed_state": "skipped",
                "source_concepts": sorted({c.source_concept for c in candidates}),
                "current_entity_facts_observed": len(facts),
            }
            write_new(checkpoint, json_bytes(record))
            result.append(record)
            sys.stdout.write(
                json.dumps(
                    {"ingested_source": key, "committer_written": report.written}
                )
                + "\n"
            )
    finally:
        await runtime.close()
        await engine.dispose()
    write_new(OUT / "ingestion.json", json_bytes(result))


def reader_url():
    url = make_url(
        dotenv_values(PRIVATE / "reader.env")["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"]
    )
    _, dest, owned = target()
    if (url.host, url.port, url.database, url.username) != (
        dest.host,
        dest.port,
        dest.database,
        owned["role"],
    ):
        raise ValueError("只读身份不属于本批专用库")
    return url


async def export(check=False):
    engine = create_async_engine(
        reader_url(),
        connect_args={
            "server_settings": {
                "search_path": "public,fts",
                "default_transaction_read_only": "on",
            }
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    sources = json.loads((OUT / "ingestion.json").read_bytes())
    if sum(s["candidate_count"] for s in sources) != 6 or len(sources) != 3:
        raise ValueError("只接受 N1/N3/N4 三案、三原件、六源格候选")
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
            write_new(
                OUT / "reader-binding.json", json_bytes(binding.model_dump(mode="json"))
            )
        for primary in ("N1", "N3", "N4"):
            current = next(s for s in sources if s["source_id"] == primary)
            group = [s for s in sources if s["entity_id"] == current["entity_id"]]
            async with factory() as session, session.begin():
                facts = (
                    await session.scalars(
                        select(Fact).where(
                            Fact.entity_id == current["entity_id"],
                            Fact.superseded_by.is_(None),
                        )
                    )
                ).all()
                documents = [await session.get(Document, s["doc_id"]) for s in group]
                missing_originals = await session.scalar(
                    text(
                        "SELECT count(*) FROM ingest_jobs WHERE status<>'succeeded' "
                        "OR embed_requested OR source_data IS NULL"
                    )
                )
                embeddings = await session.scalar(
                    text("SELECT count(*) FROM chunk_embeddings")
                )
                if missing_originals or embeddings:
                    raise ValueError("实际原件任务未结束或产生了模型向量")
            periods = {
                (
                    str(f.period_type),
                    str(f.period_start) if f.period_start else None,
                    str(f.period_end),
                )
                for f in facts
            }
            scope = AnalysisScope.model_validate(
                {
                    "entity_id": current["entity_id"],
                    "scope": "consolidated",
                    "currency": "USD",
                    "periods": [
                        {"kind": k, "start": a, "end": b}
                        for k, a, b in sorted(periods, key=str)
                    ],
                    "documents": [
                        {
                            "doc_id": str(d.doc_id),
                            "file_sha256": d.file_hash,
                            "version": d.version,
                            "source_kind": str(d.source_kind),
                            "original_bytes": d.byte_size,
                            "parser_version": "p5-r09-production-extraction-20261024-v1",
                        }
                        for d in documents
                    ],
                }
            )
            resources = json.loads(
                (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes()
            )
            resources.update(
                profile="p5-r09-development-admission-v1",
                max_documents=len(group),
                max_facts=len(facts),
                max_original_bytes=sum(d.byte_size for d in documents),
                max_text_bytes=4096,
                basis=[
                    "专用开发库实测文件/事实数量；源格文本最多4096字节；快照/报告1MiB及执行上界沿用既有开发配置"
                ],
            )
            resources = ResourcePolicy.model_validate(resources)
            read = await read_snapshot(
                factory,
                binding=binding,
                analysis=scope,
                parser_version="p5-r09-production-extraction-20261024-v1",
                decimal_policy=DecimalPolicy(
                    precision=28,
                    rounding="ROUND_HALF_EVEN",
                    version="p5-decimal-v1-p2-default-context",
                ),
                resources=resources,
            )
            if read.artifact.snapshot.gaps or len(read.artifact.snapshot.facts) != len(
                facts
            ):
                raise ValueError("实际源格/行片/事实未全部通过 P5 快照资格")
            by_hash = {s["source_sha256"]: s for s in group}
            for digest, raw in read.originals:
                if raw != read_original(load()[1][by_hash[digest]["source_id"]]):
                    raise ValueError("实库持久原件与已复核原件不同")
            for name, value in {
                "snapshot.json": read.artifact.model_dump(mode="json"),
                "resources.json": resources.model_dump(mode="json"),
            }.items():
                path, payload = OUT / primary / name, json_bytes(value)
                if check:
                    if path.read_bytes() != payload:
                        raise ValueError("实际只读快照与已保存版本不同")
                else:
                    write_new(path, payload)
        await verify_environment(factory, binding)
    finally:
        await engine.dispose()
    sys.stdout.write(
        json.dumps(
            {
                "sources": 3,
                "qualified_table_facts": 6,
                "snapshots": 3,
                "model_send_attempts": 0,
                "database_readback": "passed",
            }
        )
        + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", action="store_true")
    group.add_argument("--export", action="store_true")
    group.add_argument("--check-db", action="store_true")
    args = parser.parse_args()
    if args.check_db:
        verify_implementation()
    cases, specs, _ = load()
    if args.run:
        freeze_implementation()
        initialize()
        asyncio.run(ingest(cases, specs))
    asyncio.run(export(check=args.check_db))


if __name__ == "__main__":
    main()

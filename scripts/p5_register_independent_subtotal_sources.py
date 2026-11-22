"""仅登记两家发行人的真实L1来源并回读原格；不写L3或准入未签收标签。"""

import asyncio
import gzip
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import IngestSection
from app.db.models.facts import Entity
from app.db.models.jobs import IngestJob
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from scripts.p5_acquire_independent_subtotal_sources import BASE as SOURCES
from scripts.p5_acquire_independent_subtotal_sources import sha
from scripts.p5_prepare_independent_subtotal_review import BASE as REVIEW
from scripts.p5_register_lottery_fy2023_source import helper
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-independent-subtotal-runtime-evidence"
PRIVATE = ROOT / "backend/var/p5-independent-subtotals-20261029"


async def register(issuer, keys, name, currency):
    out = BASE / issuer
    out.mkdir(parents=True, exist_ok=True)
    if (out / "readback.json").exists():
        raise ValueError("已有成功回读，不重复摄取")
    specs = {r["key"]: r for r in json.loads((SOURCES / "sources.json").read_bytes())}
    helpers = helper()
    helpers.OUT, helpers.PRIVATE = out, PRIVATE / issuer
    if not (helpers.PRIVATE / "owned-target.json").exists():
        helpers.initialize()
    _, target, owned = helpers.urls()
    engine = create_async_engine(target.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    runtime = IngestRuntime(
        factory, IngestSection(auto_embed_enabled=False, auto_facts_enabled=False), None
    )
    docs = []
    try:
        async with factory() as session, session.begin():
            cik = specs[keys[0]]["entity_key"]
            entity = await session.scalar(select(Entity).where(Entity.cik == cik))
            if entity is None:
                entity = Entity(name=name, cik=cik, market="SEC", reporting_currency=currency)
                session.add(entity)
                await session.flush()
            entity_id = entity.entity_id
        for key in keys:
            spec = specs[key]
            raw = gzip.decompress((SOURCES / (key + ".html.gz")).read_bytes())
            if sha(raw) != spec["sha256"] or len(raw) != spec["bytes"]:
                raise ValueError("原件SHA或字节已变化")
            async with factory() as session:
                job = await session.scalar(
                    select(IngestJob).where(IngestJob.file_hash == spec["sha256"])
                )
            if job is None:
                job = await submit_job(
                    factory, data=raw, filename=key + ".html", embed=False, trace_id=None
                )
            await runtime.run(job.job_id)
            actual = await get_job(factory, job.job_id)
            if actual.status.value != "succeeded":
                raise ValueError("来源作业未成功")
            docs.append(
                {
                    "source_key": key,
                    "doc_id": actual.doc_id,
                    "job_id": job.job_id,
                    "source_sha256": spec["sha256"],
                    "bytes": len(raw),
                }
            )
        save(
            out / "ingestion.json",
            {
                "database": owned["database"],
                "entity_id": entity_id,
                "documents": docs,
                "l3_writes": 0,
                "model_calls": 0,
            },
        )
    finally:
        await engine.dispose()
    cases = [c for c in json.loads((REVIEW / "cases.json").read_bytes()) if c["source_key"] in keys]
    by_key = {d["source_key"]: d for d in docs}
    selected = []
    with psycopg.connect(
        helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options=(
            "-c default_transaction_read_only=on -c search_path=public,fts "
            "-c statement_timeout=60000"
        ),
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {"db": owned["database"], "role": owned["role"], "readonly": "on"}:
            raise ValueError("实际reader身份不符")
        for d in docs:
            row = conn.execute(
                "SELECT d.file_hash,d.byte_size,j.source_data,j.status FROM documents d "
                "JOIN ingest_jobs j ON j.doc_id=d.doc_id WHERE d.doc_id=%s AND j.job_id=%s",
                (d["doc_id"], d["job_id"]),
            ).fetchone()
            if (
                row["file_hash"] != d["source_sha256"]
                or row["byte_size"] != d["bytes"]
                or row["status"] != "succeeded"
                or sha(row["source_data"]) != d["source_sha256"]
            ):
                raise ValueError("真实作业原件身份不符")
        for case in cases:
            for cell in case["cells"]:
                d = by_key[case["source_key"]]
                row = conn.execute(
                    "SELECT t.table_id,t.statement_kind,t.unit,t.scale,t.currency,c.cell_id,"
                    "c.raw_text,c.value_num,c.header_path,k.chunk_id,k.text FROM tables t "
                    "JOIN table_cells c ON c.table_id=t.table_id JOIN chunks k "
                    "ON k.table_id=t.table_id AND k.row_idx=c.row_idx AND k.chunk_type='row' "
                    "WHERE t.doc_id=%s AND t.ordinal=%s AND c.row_idx=%s AND c.col_idx=%s",
                    (d["doc_id"], cell["table_ordinal"], cell["row"], cell["col"]),
                ).fetchone()
                if (
                    row is None
                    or row["raw_text"] != cell["raw_text"]
                    or row["value_num"] != Decimal(cell["value"])
                ):
                    raise ValueError("实际源格没有唯一行片或与复核清单不同")
                selected.append(
                    {
                        "case_id": case["case_id"],
                        "concept": cell["concept"],
                        "doc_id": d["doc_id"],
                        "source_sha256": d["source_sha256"],
                        "table_ordinal": cell["table_ordinal"],
                        "row": cell["row"],
                        "col": cell["col"],
                        **row,
                    }
                )
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM facts) AS facts,"
            "(SELECT count(*) FROM chunk_embeddings) AS embeddings,"
            "(SELECT count(*) FROM ingest_jobs WHERE status='succeeded') AS succeeded_jobs"
        ).fetchone()
        if counts != {"facts": 0, "embeddings": 0, "succeeded_jobs": len(keys)}:
            raise ValueError("来源阶段不应写事实或向量")
    save(
        out / "readback.json",
        {
            "entity_id": entity_id,
            "source_cells": selected,
            "identity": identity,
            "counts": counts,
            "l3_writes": 0,
            "model_calls": 0,
        },
    )
    await helpers.freeze_environment()
    await helpers.freeze_environment(check=True)
    return {
        "issuer": issuer,
        "documents": len(docs),
        "source_cells": len(selected),
        "jobs_succeeded": len(docs),
        "facts": 0,
        "embeddings": 0,
        "readonly_verified": True,
        "environment_frozen_verified": True,
    }


async def main():
    rows = [
        await register("nokia", ("nokia-2025",), "Nokia Corporation", "EUR"),
        await register(
            "ericsson",
            ("ericsson-2025-wrapper", "ericsson-2025"),
            "Telefonaktiebolaget LM Ericsson",
            "SEK",
        ),
    ]
    result = {
        "issuers": rows,
        "source_cells": sum(r["source_cells"] for r in rows),
        "jobs_succeeded": sum(r["jobs_succeeded"] for r in rows),
        "l3_writes": 0,
        "model_calls": 0,
        "human_labels_added": 0,
    }
    save(BASE / "summary.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    asyncio.run(main())

"""以原生成功摄取作业及唯一Committer登记Nokia R02两个已签收视图。"""

import asyncio
import gzip
import json
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg.rows import dict_row
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import IngestSection
from app.db.models.facts import Entity
from app.db.models.jobs import IngestJob
from app.facts.committer import commit_facts, seed_metric_dict
from app.facts.extractor import extract_facts
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from app.ingest.parser import parse_document
from scripts.p5_acquire_independent_subtotal_sources import BASE as PARENT
from scripts.p5_acquire_independent_subtotal_sources import sha
from scripts.p5_prepare_independent_subtotal_review import reviewed_cases
from scripts.p5_register_lottery_fy2023_source import helper
from scripts.p5_register_sap_subtotal_sources import save

BASE = ROOT / "docs/review/2026-10-29-p5-independent-nokia-r02-runtime-evidence"
PRIVATE = ROOT / "backend/var/p5-independent-nokia-r02-20261029"


def check_value(value, expected):
    metrics = {
        "Assets": "total_assets",
        "CurrentAssets": "total_current_assets",
        "NoncurrentAssets": "total_noncurrent_assets",
    }
    if value["metric_code"] != metrics[expected["concept"]]:
        raise ValueError("原生指标与签收概念不符")
    if (
        Decimal(str(value["value"])),
        str(value["period_end"]),
        value["currency"],
        value["scale"],
        str(value["scope"]),
    ) != (
        Decimal(expected["value"]),
        expected["period_end_start"][0],
        "EUR",
        1000000,
        "consolidated",
    ):
        raise ValueError("原生金额、期间、币种、倍率或合并范围不符")


async def register(source, cases, decision_sha):
    key = source["key"]
    out = BASE / key
    out.mkdir(parents=True, exist_ok=True)
    if (out / "readback.json").exists():
        raise ValueError("已有成功回读，不重复写入")
    raw = gzip.decompress((PARENT / (key + ".html.gz")).read_bytes())
    if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
        raise ValueError("正式原件身份不符")
    parsed = parse_document(raw, filename=key + ".html")
    expected = {
        (c["table_ordinal"], (c["row"], c["col"])): c
        for case in cases
        if case["source_key"] == key and case["case_id"].split(":")[2] == "R02"
        for c in case["cells"]
    }
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    selected = [c for c in candidates if (c.source_table_ordinal, c.source_cell) in expected]
    if len(selected) != 6 or len(expected) != 6:
        raise ValueError("六项原生候选缺失或重复")
    for candidate in selected:
        check_value(
            asdict(candidate), expected[candidate.source_table_ordinal, candidate.source_cell]
        )
    helpers = helper()
    helpers.OUT, helpers.PRIVATE = out, PRIVATE / key
    if not (helpers.PRIVATE / "owned-target.json").exists():
        helpers.initialize()
    _, target, owned = helpers.urls()
    engine = create_async_engine(target.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    runtime = IngestRuntime(
        factory, IngestSection(auto_embed_enabled=False, auto_facts_enabled=False), None
    )
    try:
        async with factory() as session:
            job = await session.scalar(
                select(IngestJob).where(IngestJob.file_hash == source["sha256"])
            )
        if job is None:
            job = await submit_job(
                factory, data=raw, filename=key + ".html", embed=False, trace_id=None
            )
        await runtime.run(job.job_id)
        actual = await get_job(factory, job.job_id)
        if actual.status.value != "succeeded":
            raise ValueError("原生持久摄取作业未成功")
        async with factory() as session, session.begin():
            retained = await session.scalar(
                text("SELECT source_data FROM ingest_jobs WHERE job_id=:job"), {"job": job.job_id}
            )
            if retained != raw:
                raise ValueError("持久原件字节不符")
            entity = await session.scalar(select(Entity).where(Entity.cik == "924613"))
            if entity is None:
                entity = Entity(
                    name="Nokia Corporation", cik="924613", market="SEC", reporting_currency="EUR"
                )
                session.add(entity)
                await session.flush()
            count = await session.scalar(text("SELECT count(*) FROM facts"))
            if count == 0:
                await seed_metric_dict(session)
                committed = asdict(
                    await commit_facts(
                        session,
                        entity_id=entity.entity_id,
                        document_id=actual.doc_id,
                        candidates=selected,
                    )
                )
            elif count == 6:
                committed = {"recovered_existing_facts": 6, "new_writes": 0}
            else:
                raise ValueError("恢复目标存在非预期事实数，拒绝重复提交")
            entity_id = entity.entity_id
        ingestion = {
            "source_key": key,
            "source_sha256": source["sha256"],
            "decision_sha256": decision_sha,
            "doc_id": actual.doc_id,
            "entity_id": entity_id,
            "database": owned["database"],
            "job_id": job.job_id,
            "job_status": actual.status.value,
            "retained_bytes": len(retained),
            "commit": committed,
        }
        save(out / "ingestion.json", ingestion)
    finally:
        await runtime.close()
        await engine.dispose()
    with psycopg.connect(
        helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        options="-c default_transaction_read_only=on",
    ) as connection:
        rows = connection.execute(
            "SELECT f.fact_id,f.metric_code,f.value_num AS value,f.period_end,f.currency, "
            "f.scale,f.scope,(f.superseded_by IS NULL) AS is_active,t.ordinal,c.row_idx,c.col_idx "
            "FROM facts f JOIN table_cells c ON c.cell_id=f.source_cell_id "
            "JOIN tables t ON t.table_id=c.table_id WHERE t.doc_id=%s "
            "ORDER BY f.metric_code,f.period_end",
            (actual.doc_id,),
        ).fetchall()
        readonly = connection.execute("SHOW transaction_read_only").fetchone()[
            "transaction_read_only"
        ]
        if len(rows) != 6 or readonly != "on" or any(not r["is_active"] for r in rows):
            raise ValueError("只读回读身份或事实状态不完整")
        for row in rows:
            check_value(row, expected[row["ordinal"], (row["row_idx"], row["col_idx"])])
    save(
        out / "readback.json", {"facts": rows, "transaction_read_only": readonly, "model_calls": 0}
    )
    await helpers.freeze_environment()
    await helpers.freeze_environment(check=True)
    print(json.dumps({"source": key, "facts": len(rows), "job_status": actual.status.value}))


async def main():
    cases, _, decision_sha = reviewed_cases()
    for source in json.loads((PARENT / "sources.json").read_bytes()):
        if source["key"] == "nokia-2025":
            await register(source, cases, decision_sha)


if __name__ == "__main__":
    asyncio.run(main())

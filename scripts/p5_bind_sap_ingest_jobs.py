"""用原生持久摄取作业保留原件及成功身份，冻结后继只读来源环境。"""

import asyncio
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import IngestSection
from app.db.models.jobs import IngestJob
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from scripts.p5_register_lottery_fy2023_source import helper

BASE = ROOT / "docs/review/2026-10-29-p5-subtotal-runtime-evidence"
SOURCE = ROOT / "docs/review/2026-10-28-p5-subtotal-source-evidence"


async def main():
    for spec in json.loads((SOURCE / "sources.json").read_bytes()):
        key = spec["key"]
        previous = json.loads((BASE / key / "ingestion.json").read_bytes())
        json.loads((BASE / key / "readback.json").read_bytes())
        out = BASE / key / "auditable-source"
        out.mkdir(exist_ok=True)
        if (out / "job.json").exists():
            raise ValueError("已有成功持久作业回执，不重复执行")
        helpers = helper()
        helpers.OUT = out
        helpers.PRIVATE = ROOT / ("backend/var/p5-sap-subtotals-20261029/" + key)
        _, target, owned = helpers.urls()
        if owned["database"] != previous["database"]:
            raise ValueError("实际来源环境不符")
        engine = create_async_engine(target.set(drivername="postgresql+asyncpg"))
        factory = async_sessionmaker(engine, expire_on_commit=False)
        runtime = IngestRuntime(
            factory, IngestSection(auto_embed_enabled=False, auto_facts_enabled=False), None
        )
        try:
            raw = gzip.decompress((SOURCE / (key + ".html.gz")).read_bytes())
            if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
                raise ValueError("原件变化")
            async with factory() as session:
                job = await session.scalar(
                    select(IngestJob)
                    .where(IngestJob.file_hash == spec["sha256"])
                    .order_by(IngestJob.created_at.desc())
                    .limit(1)
                )
            if job is None:
                job = await submit_job(
                    factory, data=raw, filename=key + ".html", embed=False, trace_id=None
                )
            await runtime.run(job.job_id)
            actual = await get_job(factory, job.job_id)
            if actual.status.value != "succeeded" or str(actual.doc_id) != previous["doc_id"]:
                raise ValueError("原生持久作业未成功或文档身份变化")
            async with factory() as session:
                from sqlalchemy import text

                retained = await session.scalar(
                    text("SELECT source_data FROM ingest_jobs WHERE job_id=:job"),
                    {"job": job.job_id},
                )
            if retained != raw:
                raise ValueError("持久原件字节不一致")
            result = {
                "job_id": str(job.job_id),
                "doc_id": str(actual.doc_id),
                "source_sha256": spec["sha256"],
                "retained_bytes": len(retained),
                "status": actual.status.value,
                "model_calls": 0,
            }
            (out / "job.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        finally:
            await runtime.close()
            await engine.dispose()
        await helpers.freeze_environment()
        await helpers.freeze_environment(check=True)
        print(json.dumps(result))


if __name__ == "__main__":
    asyncio.run(main())

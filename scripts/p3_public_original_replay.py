"""以真实生产任务复用公开既存文档，补齐 HTTP 原件存储；不重解析或重写语料。"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.db.models.ingest import Document
from app.db.models.jobs import IngestEvent, IngestJob, JobStatus
from app.embed.client import EmbeddingClient
from app.ingest.jobs import IngestRuntime, get_job, submit_job
from scripts.p3_build_corpus_manifest import public_connection, row_inventory
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_public_corpus import TABLES, inventory, runtime_dsn, verified_bytes
from scripts.p3_split_gold import write_new


def business_snapshot() -> dict[str, Any]:
    with public_connection() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return {name: row_inventory(conn, name).model_dump(mode="json") for name in TABLES}


def refuse_parse(*args: Any, **kwargs: Any) -> Any:
    raise ValueError("original_replay_must_reuse_existing_document")


async def replay(output: Path) -> list[dict[str, Any]]:
    sources, _ = inventory()
    engine = create_async_engine(runtime_dsn("writer"), connect_args={"timeout": 10})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    config = ConfigManager()
    e = config.file.embedding
    embedding = EmbeddingClient(
        base_url=config.embedding_base_url,
        api_key=config.embedding_api_key or "unused-original-replay-no-embedding",
        model=config.embedding_model,
        dim=e.dim,
        batch_size=e.batch_size,
        timeout_s=e.timeout_s,
        max_retries=e.max_retries,
    )
    runtime = IngestRuntime(factory, config.file.ingest, embedding, parser=refuse_parse)
    records = []
    try:
        async with factory() as session:
            docs = {
                r.file_hash: r.doc_id
                for r in (await session.execute(select(Document.file_hash, Document.doc_id))).all()
            }
        if set(docs) != {s.document.source_sha256 for s in sources}:
            raise ValueError("original_replay_document_population_changed")
        # 第一笔写入前验证全部原件；缺失或漂移不得开始部分回放。
        for source in sources:
            verified_bytes(source)
        write_new(
            output / "registration.json",
            {
                "operator": getpass.getuser(),
                "public_sources": [s.document.document_id for s in sources],
                "embed": False,
                "parser": "refuse_parse",
                "action": "production_submit_and_run_reuse",
                "formal_acceptance": False,
                "private_holdout_read": False,
            },
        )
        for i, source in enumerate(sources):
            data = verified_bytes(source)
            job = await submit_job(
                factory,
                data=data,
                filename=source.path.name,
                embed=False,
                trace_id="p3-public-original-replay",
            )
            await runtime.run(job.job_id)
            done = await get_job(factory, job.job_id)
            async with factory() as session:
                events = (
                    await session.execute(
                        select(IngestEvent.event_id, IngestEvent.event_type)
                        .where(IngestEvent.job_id == job.job_id)
                        .order_by(IngestEvent.event_id)
                    )
                ).all()
                stored = await session.scalar(
                    select(IngestJob.source_data).where(IngestJob.job_id == job.job_id)
                )
            record = {
                "document_id": source.document.document_id,
                "doc_id": str(done.doc_id),
                "job_id": str(done.job_id),
                "status": done.status.value,
                "source_sha256": content_sha256(stored) if stored is not None else None,
                "events": [[r.event_id, r.event_type] for r in events],
                "embed_requested": done.embed_requested,
            }
            write_new(output / "jobs" / f"{i:02d}.json", record)
            if (
                done.status != JobStatus.SUCCEEDED
                or done.doc_id != docs[source.document.source_sha256]
                or record["source_sha256"] != source.document.source_sha256
            ):
                raise ValueError("original_replay_production_job_not_verified")
            records.append(record)
            print(
                json.dumps(
                    {"completed": i + 1, "total": len(sources), "status": done.status.value}
                ),
                flush=True,
            )
        return records
    finally:
        await runtime.close()
        await embedding.close()
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    before = business_snapshot()
    write_new(args.output / "business-before.json", before)
    error = None
    records = []
    try:
        records = asyncio.run(replay(args.output))
    except Exception as exc:  # noqa: BLE001 保留真实任务失败，不回显凭证
        error = type(exc).__name__
    after = business_snapshot()
    write_new(args.output / "business-after.json", after)
    result = {
        "jobs": records,
        "error_type": error,
        "business_unchanged": before == after,
        "business_sha256": canonical_sha256(after),
        "formal_acceptance": False,
        "private_holdout_read": False,
    }
    write_new(args.output / "summary.json", result)
    return 0 if error is None and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""公开 Train 小试测：独立 pilot 库、真实生产摄入/模型/检索，不作业务验收。"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.routers.retrieve import RetrievalDeps, run_evidence_retrieval
from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest
from app.config.manager import ConfigManager
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity
from app.embed.client import EmbeddingClient
from app.embed.store import build_embedding_rows, upsert_embeddings
from app.facts.models import PeriodType, Scope
from app.facts.pipeline import run_facts_pipeline
from app.ingest.parser import parse_document
from app.ingest.store import store_document
from app.rag.vector import EvidenceSpace
from app.rerank.client import RerankClient
from scripts.p3_eval_roles import READER, TARGET, WRITE_TABLES, WRITER
from scripts.p3_gold_contract import canonical_sha256, content_sha256, load_gold
from scripts.p3_retrieval_trace import observe_production
from scripts.p3_ts_rank import retrieve_ts_rank

ROOT = Path(__file__).resolve().parents[1]
PILOT_DB = "fintrace_p3_public_pilot"
REVISION = "20261005_1200_p3_blocks_anchor"


def prepare_database() -> tuple[str, str]:
    private = ROOT / "backend/var/p3-eval"
    admin = make_url(dotenv_values(private / "instance.env")["FINTRACE_MIGRATION_DATABASE_URL"])
    if (admin.host, admin.port, admin.database) != TARGET:
        raise ValueError("拒绝非登记宿主/端口；pilot 只建独立库，不改共享开发或冻结评测库")
    with psycopg.connect(
        admin.set(drivername="postgresql").render_as_string(hide_password=False),
        autocommit=True,
        connect_timeout=10,
    ) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (PILOT_DB,)).fetchone():
            conn.execute(
                sql.SQL(
                    "CREATE DATABASE {} OWNER {} TEMPLATE template0 ENCODING 'UTF8' "
                    "LC_COLLATE 'C' LC_CTYPE 'C'"
                ).format(sql.Identifier(PILOT_DB), sql.Identifier(admin.username))
            )
    target = admin.set(database=PILOT_DB)
    env = dict(os.environ)
    env["FINTRACE_MIGRATION_DATABASE_URL"] = target.render_as_string(hide_password=False)
    env["FINTRACE_DATABASE_URL"] = target.set(drivername="postgresql+asyncpg").render_as_string(
        hide_password=False
    )
    run = subprocess.run(
        [str(ROOT / "backend/.venv/Scripts/python.exe"), "-m", "alembic", "upgrade", REVISION],
        cwd=ROOT / "backend",
        env=env,
        capture_output=True,
        check=False,
    )
    if run.returncode:
        raise ValueError("独立 pilot 库迁移失败；不输出含凭证的驱动错误")
    with psycopg.connect(
        target.set(drivername="postgresql").render_as_string(hide_password=False),
        connect_timeout=10,
    ) as conn:
        tables = {
            r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        }
        for role in (WRITER, READER):
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(PILOT_DB), sql.Identifier(role)
                )
            )
            conn.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(role))
            )
            conn.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                    sql.Identifier(role)
                )
            )
        for table in WRITE_TABLES:
            if table in tables:
                conn.execute(
                    sql.SQL("GRANT INSERT,UPDATE,DELETE ON public.{} TO {}").format(
                        sql.Identifier(table), sql.Identifier(WRITER)
                    )
                )
        conn.execute(
            sql.SQL("ALTER ROLE {} IN DATABASE {} SET default_transaction_read_only=on").format(
                sql.Identifier(READER), sql.Identifier(PILOT_DB)
            )
        )
    runtime = dotenv_values(private / "runtime.env")
    return tuple(
        make_url(runtime[key]).set(database=PILOT_DB).render_as_string(hide_password=False)
        for key in ("FINTRACE_P3_INGEST_DATABASE_URL", "FINTRACE_P3_READ_DATABASE_URL")
    )


def nearest_rank_p95(values: list[float]) -> float:
    if not values or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("p95 必须由非空、有限真实耗时计算")
    return sorted(values)[math.ceil(len(values) * 0.95) - 1]


async def measure(output: Path) -> dict:
    writer_dsn, reader_dsn = await asyncio.to_thread(prepare_database)
    config = ConfigManager()
    if not config.embedding_api_key or not config.rerank_api_key:
        raise ValueError("真实 embedding/rerank 凭证缺失；不以桩替代整链试测")
    embedding_config, rerank_config = config.file.embedding, config.file.rerank
    embedding = EmbeddingClient(
        base_url=config.embedding_base_url,
        api_key=config.embedding_api_key,
        model=config.embedding_model,
        dim=embedding_config.dim,
        batch_size=embedding_config.batch_size,
        timeout_s=embedding_config.timeout_s,
        max_retries=embedding_config.max_retries,
    )
    rerank = RerankClient(
        base_url=config.rerank_base_url,
        api_key=config.rerank_api_key,
        model=config.rerank_model,
        timeout_s=rerank_config.timeout_s,
        max_retries=rerank_config.max_retries,
    )
    writer_engine = create_async_engine(writer_dsn, connect_args={"timeout": 10})
    reader_engine = create_async_engine(reader_dsn, connect_args={"timeout": 10})
    writer = async_sessionmaker(writer_engine, expire_on_commit=False)
    reader = async_sessionmaker(reader_engine, expire_on_commit=False)
    fixture = ROOT / "backend/tests/fixtures/p3/public-gold-v1.json"
    gold, gold_hash = load_gold(fixture, fixture.with_suffix(".access.json"), operator="engineer")
    reference = json.loads((ROOT / "docs/reviews/p2-core-labels-v5/manifest.json").read_bytes())
    source = next(d for d in reference["documents"] if d["document_id"] == "aapl-2025")
    raw = (ROOT / source["artifact"]["path"]).read_bytes()
    if content_sha256(raw) != source["artifact"]["sha256"]:
        raise ValueError("公开训练源漂移")
    parsed = await asyncio.to_thread(
        parse_document, raw, filename=Path(source["artifact"]["path"]).name
    )
    try:
        async with writer() as session, session.begin():
            entity = await session.scalar(select(Entity).where(Entity.cik == source["entity_key"]))
            if entity is None:
                entity = Entity(
                    name="Apple", cik=source["entity_key"], market="SEC", reporting_currency="USD"
                )
                session.add(entity)
                await session.flush()
            stored = await store_document(
                session, data=raw, result=parsed, filename="aapl-public-pilot.htm"
            )
            report = await run_facts_pipeline(
                session,
                entity_id=entity.entity_id,
                document_id=stored.doc_id,
                parsed=parsed,
                entity_key=source["entity_key"],
            )
            entity_id, doc_id = entity.entity_id, stored.doc_id
        async with reader() as session:
            chunks = (
                await session.execute(
                    select(Chunk.chunk_id, Chunk.text)
                    .where(Chunk.doc_id == doc_id)
                    .order_by(Chunk.chunk_id)
                )
            ).all()
        async with reader() as session:
            existing = set(
                (
                    await session.execute(
                        select(ChunkEmbedding.chunk_id).where(
                            ChunkEmbedding.model == config.embedding_model
                        )
                    )
                ).scalars()
            )
        missing = [c for c in chunks if c.chunk_id not in existing]
        embedding_tokens = 0
        if missing:
            vectors = await embedding.embed_texts([c.text for c in missing])
            embedding_tokens = vectors.prompt_tokens
            async with writer() as session, session.begin():
                await upsert_embeddings(
                    session,
                    build_embedding_rows(
                        [c.chunk_id for c in missing], vectors.vectors, model=vectors.model
                    ),
                )
        deps = RetrievalDeps(session_factory=reader, rerank=rerank, embedding=embedding)
        requests = []
        for case in gold.cases:
            identity = case.financial_identities[0] if case.financial_identities else None
            requests.append(
                (
                    case.gold_id,
                    RetrieveRequest(
                        query=case.query,
                        allowed_doc_ids=[doc_id],
                        entity_id=entity_id,
                        metric_code=identity.metric_code if identity else None,
                        scope=Scope(identity.scope) if identity else None,
                        period_start=date.fromisoformat(identity.period_start)
                        if identity and identity.period_start
                        else None,
                        period_end=date.fromisoformat(identity.period_end) if identity else None,
                        period_type=PeriodType(identity.period_type) if identity else None,
                        currency=identity.currency if identity else None,
                        manifest=RetrieveManifest(
                            parser_version="p1@8886601-public-pilot", evaluation_schema_frozen=False
                        ),
                    ),
                )
            )

        async def lexical_one(space: EvidenceSpace, query: str) -> None:
            async with reader() as session:
                await retrieve_ts_rank(
                    session,
                    query,
                    allowed_doc_ids=[doc_id],
                    space=space,
                    limit=40 if space is EvidenceSpace.NARRATIVE else 30,
                )

        async def whole(body: RetrieveRequest) -> object:
            # This historical pilot pins a pre-BM25 schema and baseline.
            with observe_production(retrieve_ts_rank):
                return await asyncio.wait_for(
                    run_evidence_retrieval(
                        deps,
                        body=body,
                        deadline=time.monotonic() + config.file.http.request_timeout_s,
                    ),
                    timeout=config.file.http.request_timeout_s,
                )

        for _, body in requests * 2:
            await asyncio.gather(
                lexical_one(EvidenceSpace.NARRATIVE, body.query),
                lexical_one(EvidenceSpace.TABLE, body.query),
            )
            await whole(body)
        rounds = []
        all_measurements = []
        for index in range(3):
            durations, lexical_times, failed, degraded = [], [], 0, 0
            for case_id, body in requests * 2:
                start = time.perf_counter_ns()
                await asyncio.gather(
                    lexical_one(EvidenceSpace.NARRATIVE, body.query),
                    lexical_one(EvidenceSpace.TABLE, body.query),
                )
                lexical_ms = (time.perf_counter_ns() - start) / 1e6
                start = time.perf_counter_ns()
                error_type = None
                try:
                    bundle = await whole(body)
                    health = bundle.retrieval_health.value
                    route = bundle.route.value
                except Exception as exc:  # noqa: BLE001 — 试测边界保留失败样本，禁止记录异常中的凭证/正文
                    error_type, health, route = type(exc).__name__, "failed", None
                elapsed_ms = (time.perf_counter_ns() - start) / 1e6
                durations.append(elapsed_ms)
                lexical_times.append(lexical_ms)
                failed += health == "failed"
                degraded += health == "degraded"
                all_measurements.append(
                    {
                        "round": index + 1,
                        "gold_id": case_id,
                        "lexical_ms": lexical_ms,
                        "whole_retrieval_ms": elapsed_ms,
                        "health": health,
                        "route": route,
                        "error_type": error_type,
                    }
                )
            rounds.append(
                {
                    "round": index + 1,
                    "requests": len(durations),
                    "failed": failed,
                    "degraded": degraded,
                    "lexical_p95_ms": nearest_rank_p95(lexical_times),
                    "whole_retrieval_p95_ms": nearest_rank_p95(durations),
                }
            )
            print(json.dumps(rounds[-1]), flush=True)
        effective = {
            "embedding": {
                "model": config.embedding_model,
                "base_url": config.embedding_base_url,
                "timeout_s": embedding_config.timeout_s,
                "dim": embedding_config.dim,
            },
            "rerank": {
                "model": config.rerank_model,
                "base_url": config.rerank_base_url,
                "timeout_s": rerank_config.timeout_s,
            },
            "request_timeout_s": config.file.http.request_timeout_s,
        }
        result = {
            "status": "public_pilot_measured",
            "visibility": "public_train_dev",
            "formal_acceptance": False,
            "pilot_database": PILOT_DB,
            "gold_sha256": gold_hash,
            "source_sha256": source["artifact"]["sha256"],
            "documents": 1,
            "chunks": len(chunks),
            "production_facts_written": report.commit.written,
            "embedding_tokens": embedding_tokens,
            "pilot_load": {
                "warmup_requests": 10,
                "requests_per_round": 10,
                "concurrency": 1,
                "lexical_and_full_chain_both_warmed": True,
                "formal_minimum_100_not_run": True,
            },
            "effective_config": effective,
            "effective_config_sha256": canonical_sha256(effective),
            "rounds": rounds,
            "measurements": all_measurements,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(
            output.write_bytes, (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
        )
        return result
    finally:
        await writer_engine.dispose()
        await reader_engine.dispose()
        await embedding.close()
        await rerank.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = asyncio.run(measure(args.output))
    except Exception as exc:  # noqa: BLE001 — CLI 边界禁止把 DSN/供应商错误正文写进日志
        print(json.dumps({"status": "not_measured", "error_type": type(exc).__name__}))
        return 1
    print(
        json.dumps(
            {"status": result["status"], "chunks": result["chunks"], "formal_acceptance": False}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

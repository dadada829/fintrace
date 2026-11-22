"""PDF 候选空库上传及独立只读回查；关闭所有供应商调用，凭据仅保留 var。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import secrets
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

import httpx
import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, IngestSection, StorageSection
from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.facts.production import producer_digest
from app.main import create_app
from app.rag.evaluation import BUNDLE_SCHEMA_VERSION
from app.rag.hydration import HydrationContext, hydrate_narrative_chunk, load_hydration_snapshot
from app.rag.rerank_stage import RankedItem

PRIVATE = ROOT / "backend/var/pdf-text-recovery-20261030/final"
OUT = ROOT / "docs/implementation/2026-10-30-pdf-text-recovery-evidence/final"


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )


def prepare(source_root: Path, *, resume_missing_plan: bool = False) -> dict:
    resources_file = PRIVATE / "resources.json"
    if resources_file.exists():
        return json.loads(resources_file.read_bytes())
    admin = make_url(EnvSettings(_env_file=source_root / "backend/.env").database_url)
    if admin.database != "postgres":
        raise ValueError("维护连接必须显式指向 postgres，禁止借用旧业务库")
    suffix = uuid.uuid4().hex[:12]
    database = "fintrace_pdf_" + suffix
    if (PRIVATE / "plan.json").exists():
        plan = json.loads((PRIVATE / "plan.json").read_bytes())
        if not resume_missing_plan or (plan.get("host"), plan.get("port")) != (
            admin.host,
            admin.port,
        ):
            raise RuntimeError("初始化曾中断，须核对同一维护身份和资源计划")
        if not re.fullmatch(r"fintrace_pdf_[0-9a-f]{12}", plan.get("database", "")):
            raise ValueError("计划数据库身份无效")
        database = plan["database"]
        suffix = database.removeprefix("fintrace_pdf_")
    else:
        save(PRIVATE / "plan.json", {"database": database, "host": admin.host, "port": admin.port})
    with psycopg.connect(
        admin.set(drivername="postgresql").render_as_string(hide_password=False),
        autocommit=True,
        connect_timeout=5,
    ) as conn:
        if conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (database,)).fetchone():
            raise RuntimeError("计划数据库已存在但缺资源回执，拒绝覆盖或自动重建")
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database))
        )
    target = admin.set(database=database)
    engine = create_engine(target.set(drivername="postgresql+psycopg"), hide_parameters=True)
    try:
        with engine.begin() as conn:
            cfg = Config(str(ROOT / "backend/alembic.ini"))
            cfg.set_main_option("script_location", str(ROOT / "backend/migrations"))
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
    finally:
        engine.dispose()
    resources = {"database": database}
    with psycopg.connect(
        target.set(drivername="postgresql").render_as_string(hide_password=False)
    ) as conn:
        conn.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(database))
        )
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for kind in ("writer", "reader"):
            role = "ft_pdf_" + kind + "_" + suffix
            password = secrets.token_urlsafe(40)
            conn.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(database), sql.Identifier(role)
                )
            )
            conn.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(role))
            )
            rights = "SELECT,INSERT,UPDATE,DELETE" if kind == "writer" else "SELECT"
            conn.execute(
                sql.SQL("GRANT " + rights + " ON ALL TABLES IN SCHEMA public TO {}").format(
                    sql.Identifier(role)
                )
            )
            if kind == "reader":
                conn.execute(
                    sql.SQL("ALTER ROLE {} SET default_transaction_read_only=on").format(
                        sql.Identifier(role)
                    )
                )
            resources[kind + "_url"] = target.set(
                drivername="postgresql+asyncpg", username=role, password=password
            ).render_as_string(hide_password=False)
            resources[kind + "_role"] = role
    save(resources_file, resources)
    save(
        OUT / "database-plan.json",
        {
            "database": database,
            "migration": "head",
            "writer": resources["writer_role"],
            "reader": resources["reader_role"],
            "models_enabled": False,
            "old_databases_modified": False,
        },
    )
    return resources


def readback(resources: dict) -> dict:
    url = make_url(resources["reader_url"]).set(drivername="postgresql+psycopg")
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as conn:
            identity = conn.execute(
                text(
                    "SELECT current_database(), current_user, "
                    "current_setting('transaction_read_only')"
                )
            ).one()
            counts = {
                table: conn.execute(
                    text(
                        sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)).as_string()
                    )
                ).scalar_one()
                for table in (
                    "documents",
                    "pages",
                    "tables",
                    "table_cells",
                    "blocks",
                    "chunks",
                    "facts",
                    "fact_production_jobs",
                    "chunk_embeddings",
                    "product_model_calls",
                )
            }
            docs = [
                dict(r)
                for r in conn.execute(
                    text(
                        "SELECT d.doc_id, d.filename, d.file_hash, "
                        "(SELECT count(*) FROM chunks c WHERE c.doc_id=d.doc_id "
                        "AND c.chunk_type='text') AS text_chunks, "
                        "(SELECT count(*) FROM tables t WHERE t.doc_id=d.doc_id) AS tables "
                        "FROM documents d ORDER BY d.filename"
                    )
                ).mappings()
            ]
            return {"identity": list(identity), "counts": counts, "documents": docs}
    finally:
        engine.dispose()


async def run(source_root: Path, resources: dict) -> None:
    initial = readback(resources)
    if initial["counts"]["documents"]:
        raise RuntimeError("必须从真实空库开始；已有数据不冒充冷启动")
    code_digest = producer_digest()
    save(
        OUT / "candidate-identity.json",
        {
            "app_sha256": code_digest,
            "parser_binding": "probe-frozen-code:" + code_digest,
            "product_server_processing_identity": "未实现；本探针显式绑定源码，不追认旧数据",
        },
    )
    catalog = source_root / "backend/var/p5-r12-cvx-timing-20261026/company-tickers.json"
    cfg = ConfigFile(
        ingest=IngestSection(
            auto_facts_enabled=True,
            auto_embed_enabled=False,
            product_models_enabled=False,
            ocr_enabled=False,
            issuer_catalog_file=str(catalog),
            issuer_catalog_sha256=hashlib.sha256(catalog.read_bytes()).hexdigest(),
        ),
        storage=StorageSection(data_dir=str(PRIVATE / "data"), min_free_mb=0),
    )
    env = EnvSettings(
        _env_file=None,
        database_url=resources["writer_url"],
        redis_enabled=False,
        env="test",
        log_level="ERROR",
    )
    app = create_app(
        env,
        config=ConfigManager(env, file_config=cfg),
        configure_logging=False,
        load_db_overrides=False,
    )
    results = []
    fixtures = source_root / "backend/tests/fixtures/p3/complete-source-v1"
    files = sorted(fixtures.glob("*.pdf"))
    files.append(source_root / "backend/var/p5-r10-source-completion-20261024/rbrk-annual.pdf")
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://pdf-candidate"
        ) as client,
    ):

        async def upload(path: Path) -> dict:
            response = await client.post(
                "/api/v1/documents",
                files={"file": (path.name, await asyncio.to_thread(path.read_bytes))},
            )
            response.raise_for_status()
            job_id = response.json()["data"]["job_id"]
            async with asyncio.timeout(300):
                while True:
                    status = (await client.get(f"/api/v1/ingest-jobs/{job_id}")).json()["data"]
                    if status["status"] in {"succeeded", "failed"}:
                        break
                    await asyncio.sleep(0.2)
            if status["status"] != "succeeded":
                raise RuntimeError(f"上传失败：{path.name}；{status['error']}")
            async with asyncio.timeout(120):
                while True:
                    processing = (
                        await client.get(f"/api/v1/documents/{status['doc_id']}/processing")
                    ).json()["data"]
                    facts = processing.get("facts")
                    if facts and facts["status"] not in {"pending", "running"}:
                        break
                    await asyncio.sleep(0.2)
            return {"ingest": status, "processing": processing}

        for path in files:
            results.append({"path": str(path.relative_to(source_root)), **await upload(path)})
            save(OUT / "database-uploads.json", results)
        first = readback(resources)
        replay = await upload(files[-1])
        repeated = readback(resources)
        if first != repeated:
            raise RuntimeError("重复上传后业务行计数或身份发生变化")
        await verify_sources(resources, code_digest)
        if producer_digest() != code_digest:
            raise RuntimeError("实测期间产品代码发生变化，拒绝登记同候选验收")
        save(
            OUT / "database-result.json",
            {
                "initial": initial,
                "final": first,
                "replay": replay,
                "same_after_replay": True,
                "boundary": "完整原件上传/主体/事实与持久化；embedding/远程问答未执行",
            },
        )
        print(
            json.dumps(
                {
                    "database": resources["database"],
                    "counts": first["counts"],
                    "same_after_replay": True,
                }
            )
        )


async def verify_sources(resources: dict, code_digest: str) -> None:
    from sqlalchemy import select

    from app.api.product_quotes import local_quote_selection
    from app.api.routers.upload_product import render_answer
    from app.api.schemas.retrieve import EvidenceBundleModel, fragment_model

    engine = create_async_engine(resources["reader_url"])
    results = []
    try:
        async with async_sessionmaker(engine)() as session:
            for needle in ("控制措施", "CTB 技术", "公司主要业务", "additional reputational risks"):
                row = await session.scalar(
                    select(Chunk).where(Chunk.chunk_type == "text", Chunk.text.contains(needle))
                )
                if row is None:
                    raise RuntimeError(f"数据库缺少目标正文：{needle}")
                snapshot = await load_hydration_snapshot(
                    session, chunk_ids=[row.chunk_id], doc_ids=[row.doc_id]
                )
                loaded = snapshot.chunks[row.chunk_id]
                hydrated = hydrate_narrative_chunk(
                    loaded,
                    RankedItem(row.chunk_id, row.text, 1, 0.0),
                    snapshot,
                    HydrationContext(frozenset({row.doc_id}), "probe-frozen-code:" + code_digest),
                )
                if hydrated.item is None:
                    raise RuntimeError(f"目标正文回查失败：{needle}：{hydrated.failure}")
                item = hydrated.item
                body = EvidenceBundleModel.model_validate(
                    {
                        "schema_version": BUNDLE_SCHEMA_VERSION,
                        "bundle_id": "pdf-development-source-probe",
                        "query": needle,
                        "intent": "text_evidence",
                        "route": "narrative",
                        "probe_reason": "development",
                        "constraints": {},
                        "requirements": [],
                        "items": [
                            {
                                "evidence_id": str(row.chunk_id),
                                "source_type": "narrative",
                                "source_fragments": [fragment_model(item.fragment).model_dump()],
                            }
                        ],
                        "answer_slots": [],
                        "sufficiency": "insufficient",
                        "retrieval_health": "normal",
                        "reason_codes": ["score_uncalibrated"],
                        "gaps": ["score_uncalibrated"],
                        "warnings": ["按目标文本定位切片；未执行检索排名、远程模型和质量验收"],
                        "channel_diagnostics": [],
                    }
                )
                answer = render_answer(body, local_quote_selection(body))
                if needle not in answer["answer"] or not answer["citations"]:
                    raise RuntimeError(f"原文展示不一致：{needle}")
                results.append(
                    {
                        "needle": needle,
                        "chunk_id": str(row.chunk_id),
                        "chunk_type": row.chunk_type,
                        "hydration": "passed",
                        "answer": answer,
                    }
                )
        save(OUT / "source-readback.json", results)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    resources = prepare(args.source_root)
    asyncio.run(run(args.source_root, resources))


if __name__ == "__main__":
    main()

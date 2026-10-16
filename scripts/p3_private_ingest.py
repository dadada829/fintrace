"""负责人侧私有语料生产：6 份 Holdout 报告摄入 fintrace_p3_holdout 库。

工程侧只提供本锁定工具；执行、私有原件与收据都在 VM 负责人环境内完成。
stdout 与收据只含计数、哈希与标识，不含正文、问句或答案。
公开侧对应物：scripts/p3_public_corpus.py（摄入）+ scripts/p3_public_embeddings.py（向量）。
embedding 走云端（与公开语料同模型同维度，保证检索可比性）——暴露决策由负责人做出。
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg import sql
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity
from app.db.models.ingest import Document as StoredDocument
from app.embed.client import EmbeddingClient
from app.embed.store import build_embedding_rows, upsert_embeddings
from app.facts.pipeline import run_facts_pipeline
from app.ingest.parser import parse_document
from app.ingest.store import store_document
from scripts.p3_gold_contract import Document, GoldManifest, canonical_sha256, content_sha256
from scripts.p3_split_gold import write_new

#: 私有库名。DSN 指向别的库一律拒绝——防止误写公开库或开发库。
TARGET_DATABASE = "fintrace_p3_holdout"
#: 与公开侧同一张业务表清单；metric_dict 由迁移预置词典，不计入空库判据。
TABLES = (
    "documents",
    "pages",
    "blocks",
    "tables",
    "table_cells",
    "chunks",
    "chunk_embeddings",
    "entities",
    "metric_dict",
    "facts",
    "fact_gaps",
    "xbrl_facts",
    "concept_map",
)
#: 生产指纹覆盖的文件（工程侧锁定工具自身 + app 全量 + 依赖锁）。
PRODUCER_FILES = ("p3_private_ingest.py", "p3_gold_contract.py", "p3_split_gold.py")


class PrivateProductionError(ValueError):
    """固定安全错误码；CLI 只回显码，不回显凭证或私有内容。"""

    def __init__(self, code: str):
        if code not in {
            "private_inventory_duplicate_source",
            "private_inventory_gold_mismatch",
            "private_source_file_missing",
            "private_source_bytes_drift",
            "private_gold_documents_must_be_unseen_holdout",
            "private_gold_document_hash_duplicate",
            "private_gold_invalid",
            "private_database_url_missing",
            "private_database_target_mismatch",
            "private_preflight_identity_mismatch",
            "private_preflight_revision_mismatch",
            "private_production_target_not_empty",
            "private_document_appeared_after_preflight",
            "private_store_reused_document_not_produced",
            "private_producer_changed_during_ingestion",
            "private_embedding_credentials_missing",
            "private_embedding_unregistered_document_present",
            "private_embedding_model_mismatch_never_overwrite",
            "private_embedding_incomplete",
            "private_output_exists_never_overwrite",
            "private_document_source_missing",
            "private_workspace_documents_invalid",
            "private_part_file_outside_root",
            "private_inventory_unclaimed",
        }:
            raise ValueError("invalid_private_production_error_code")
        self.code = code
        super().__init__(code)


def load_inventory(path: Path) -> dict[str, str]:
    """私有来源清单：source_sha256 -> filename（来自 holdout-qualification-v1）。"""
    data = json.loads(path.read_bytes())
    entries = data["files"] if isinstance(data, dict) else data
    result: dict[str, str] = {}
    for entry in entries:
        digest = entry["source_sha256"]
        if digest in result:
            raise PrivateProductionError("private_inventory_duplicate_source")
        result[digest] = entry["filename"]
    return result


def load_gold_documents(path: Path) -> list[Document]:
    """只取 gold 的 documents[] 元数据；cases/negative_controls 内容不读取、不外泄。"""
    try:
        gold = GoldManifest.model_validate_json(path.read_bytes())
    except ValueError as exc:
        raise PrivateProductionError("private_gold_invalid") from exc
    docs = gold.documents
    if not docs or any(d.split != "holdout" or d.exposure != "unseen" for d in docs):
        raise PrivateProductionError("private_gold_documents_must_be_unseen_holdout")
    if len({d.source_sha256 for d in docs}) != len(docs):
        raise PrivateProductionError("private_gold_document_hash_duplicate")
    return docs


def load_workspace(path: Path, private_root: Path) -> tuple[list[Document], dict[str, Path]]:
    """从负责人标注工作区的 workspace.json 读文档元数据与附件选段文件路径。

    用于 gold 尚未组装的前置摄入：documents[] 与组装清单同源；附件选段
    （如 IBM 财务附件）不在 incoming 清单里，按 source_parts 的
    private_source_path 解析到私有目录下的实际文件。
    """
    try:
        data = json.loads(path.read_bytes())
        docs = [Document.model_validate(d) for d in data["documents"]]
    except (ValueError, KeyError, TypeError) as exc:
        raise PrivateProductionError("private_workspace_documents_invalid") from exc
    if not docs or any(d.split != "holdout" or d.exposure != "unseen" for d in docs):
        raise PrivateProductionError("private_gold_documents_must_be_unseen_holdout")
    if len({d.source_sha256 for d in docs}) != len(docs):
        raise PrivateProductionError("private_gold_document_hash_duplicate")
    root = private_root.resolve()
    extra: dict[str, Path] = {}
    for part in data.get("source_parts", []):
        digest = (part.get("document") or {}).get("source_sha256")
        relative = part.get("private_source_path")
        if not digest or not relative:
            continue
        candidate = (root / relative).resolve()
        if not candidate.is_relative_to(root) or any(p.is_symlink() for p in candidate.parents):
            raise PrivateProductionError("private_part_file_outside_root")
        if not candidate.is_file():
            raise PrivateProductionError("private_source_file_missing")
        extra[digest] = candidate
    return docs, extra


def load_documents(
    gold: Path | None, documents: Path | None, private_root: Path
) -> tuple[list[Document], dict[str, Path]]:
    """统一文档来源：--gold（组装清单）或 --documents（负责人工作区，未组装时用）。"""
    if gold is not None:
        return load_gold_documents(gold), {}
    if documents is not None:
        return load_workspace(documents, private_root)
    raise PrivateProductionError("private_document_source_missing")


def resolve_paths(
    documents: list[Document], inventory: dict[str, str], input_dir: Path, extra: dict[str, Path]
) -> dict[str, Path]:
    """document_id -> 原件路径；清单里的每个文件都必须被某个文档认领。"""
    paths: dict[str, Path] = {}
    claimed: set[str] = set()
    for document in documents:
        digest = document.source_sha256
        if digest in inventory:
            path = input_dir / inventory[digest]
        elif digest in extra:
            path = extra[digest]
        else:
            raise PrivateProductionError("private_source_file_missing")
        if not path.is_file() or path.is_symlink():
            raise PrivateProductionError("private_source_file_missing")
        paths[document.document_id] = path
        claimed.add(digest)
    if set(inventory) - claimed:
        raise PrivateProductionError("private_inventory_unclaimed")
    return paths


def verified_bytes(path: Path, expected_sha256: str) -> bytes:
    raw = path.read_bytes()
    if content_sha256(raw) != expected_sha256:
        raise PrivateProductionError("private_source_bytes_drift")
    return raw


def database_url() -> str:
    value = os.environ.get("FINTRACE_DATABASE_URL")
    if not value:
        raise PrivateProductionError("private_database_url_missing")
    url = make_url(value)
    if url.database != TARGET_DATABASE or not url.username:
        raise PrivateProductionError("private_database_target_mismatch")
    return url.render_as_string(hide_password=False)


def sync_dsn(dsn: str) -> str:
    return make_url(dsn).set(drivername="postgresql").render_as_string(hide_password=False)


def preflight(dsn: str, revision: str | None) -> dict[str, Any]:
    """只读预检先于一切写：身份、revision、业务表必须全空（metric_dict 除外）。"""
    with psycopg.connect(sync_dsn(dsn), connect_timeout=10) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database(), current_user, current_setting('transaction_read_only')"
        ).fetchone()
        if identity is None or identity[0] != TARGET_DATABASE or identity[2] != "on":
            raise PrivateProductionError("private_preflight_identity_mismatch")
        current = [row[0] for row in conn.execute("SELECT version_num FROM alembic_version")]
        if revision is not None and current != [revision]:
            raise PrivateProductionError("private_preflight_revision_mismatch")
        counts: dict[str, int] = {}
        for name in TABLES:
            if name == "metric_dict":
                continue  # 迁移预置词典允许保留；业务行须由本次生产产生。
            row = conn.execute(
                sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(name))
            ).fetchone()
            if row is None:
                raise PrivateProductionError("private_production_target_not_empty")
            counts[name] = int(row[0])
        if any(counts.values()):
            raise PrivateProductionError("private_production_target_not_empty")
    return {
        "status": "empty_private_production_target_verified",
        "database": TARGET_DATABASE,
        "database_role": identity[1],
        "revision": current[0] if current else None,
        "table_counts": counts,
        "engineering_read": False,
        "formal_acceptance": False,
    }


def producer() -> dict[str, Any]:
    files = sorted((ROOT / "backend/app").rglob("*.py"))
    files.extend(ROOT / "scripts" / name for name in PRODUCER_FILES)
    hashes = {p.relative_to(ROOT).as_posix(): content_sha256(p.read_bytes()) for p in files}
    lock = ROOT / "backend/uv.lock"
    return {
        "code_sha256": canonical_sha256(hashes),
        "code_files": hashes,
        "dependency_lock_sha256": content_sha256(lock.read_bytes()) if lock.exists() else None,
        "parser_version": "p3-private-production-" + canonical_sha256(hashes)[:16],
        "llm_enabled": False,
        "official_observations_provided": False,
    }


def snapshot(dsn: str) -> dict[str, Any]:
    """全表逐行内容指纹；与公开侧同一编码（jsonb 文本 UTF-8）。"""
    with psycopg.connect(sync_dsn(dsn), connect_timeout=10) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database(), current_user, current_setting('transaction_read_only')"
        ).fetchone()
        if identity is None or identity[0] != TARGET_DATABASE or identity[2] != "on":
            raise PrivateProductionError("private_preflight_identity_mismatch")
        docs = conn.execute(
            "SELECT doc_id::text,file_hash,version,source_kind FROM documents ORDER BY file_hash"
        ).fetchall()
        tables: dict[str, Any] = {}
        for name in TABLES:
            hashes: list[str] = []
            with conn.cursor(name="snapshot_" + name) as cursor:
                cursor.itersize = 10_000
                cursor.execute(
                    sql.SQL(
                        "SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') "
                        "FROM public.{} t"
                    ).format(sql.Identifier(name))
                )
                for row in cursor:
                    hashes.append(row[0])
            tables[name] = {
                "rows": len(hashes),
                "row_content_sha256": canonical_sha256(sorted(hashes)),
            }
        result = {
            "schema_version": "p3-private-live-corpus-v1",
            "row_hash_encoding": "postgresql-jsonb-text-utf8-v1",
            "database": TARGET_DATABASE,
            "documents": [
                {"doc_id": r[0], "source_sha256": r[1], "source_version": r[2], "source_kind": r[3]}
                for r in docs
            ],
            "tables": tables,
            "engineering_read": False,
            "formal_acceptance": False,
        }
        result["corpus_sha256"] = canonical_sha256(result)
        return result


async def ingest(
    output: Path,
    inventory_path: Path,
    gold: Path | None,
    documents_path: Path | None,
    input_dir: Path,
    private_root: Path,
    revision: str | None,
) -> dict[str, Any]:
    sources = load_inventory(inventory_path)
    documents, extra = load_documents(gold, documents_path, private_root)
    paths = resolve_paths(documents, sources, input_dir, extra)
    for document in documents:  # 所有原件先校验，任何漂移在写库之前失败。
        verified_bytes(paths[document.document_id], document.source_sha256)
    dsn = database_url()
    preflight_result = await asyncio.to_thread(preflight, dsn, revision)
    recipe = producer()
    write_new(output / "production-preflight.json", preflight_result)
    write_new(output / "producer.json", recipe)
    engine = create_async_engine(dsn, connect_args={"timeout": 10})
    writer = async_sessionmaker(engine, expire_on_commit=False)
    records: list[dict[str, Any]] = []
    try:
        for document in documents:
            doc_id = document.document_id
            async with writer() as session:
                existing = await session.scalar(
                    select(StoredDocument.doc_id).where(
                        StoredDocument.file_hash == document.source_sha256
                    )
                )
            if existing is not None:
                raise PrivateProductionError("private_document_appeared_after_preflight")
            started = time.monotonic()
            raw = verified_bytes(paths[doc_id], document.source_sha256)
            parsed = await asyncio.to_thread(parse_document, raw, filename=paths[doc_id].name)
            async with writer() as session, session.begin():
                entity = await session.scalar(
                    select(Entity).where(
                        Entity.cik == document.entity_key
                        if document.market == "SEC"
                        else (Entity.ticker == document.entity_key) & (Entity.market == "A_SHARE")
                    )
                )
                if entity is None:
                    entity = Entity(
                        name=doc_id,
                        cik=document.entity_key if document.market == "SEC" else None,
                        ticker=document.entity_key if document.market == "A_SHARE" else None,
                        market=document.market,
                        reporting_currency="USD" if document.market == "SEC" else "CNY",
                    )
                    session.add(entity)
                    await session.flush()
                stored = await store_document(
                    session, data=raw, result=parsed, filename=paths[doc_id].name
                )
                if not stored.created:
                    raise PrivateProductionError("private_store_reused_document_not_produced")
                facts = await run_facts_pipeline(
                    session,
                    entity_id=entity.entity_id,
                    document_id=stored.doc_id,
                    parsed=parsed,
                    entity_key=document.entity_key,
                )
                await session.flush()
            record = {
                "document_id": doc_id,
                "source_sha256": document.source_sha256,
                "entity_id": str(entity.entity_id),
                "status": "production_ingested",
                "store": {**asdict(stored), "doc_id": str(stored.doc_id)},
                "facts_commit": asdict(facts.commit),
                "extraction_gaps_written": facts.extraction_gaps_written,
                "pipeline_warnings": facts.warnings,
                "parse_warning_count": len(parsed.warnings),
                "elapsed_s": round(time.monotonic() - started, 3),
                "engineering_read": False,
            }
            del parsed, raw, facts
            gc.collect()
            write_new(output / (doc_id + "-ingest.json"), record)
            records.append(record)
            print(json.dumps({"document_id": doc_id, "status": "production_ingested"}), flush=True)
        if producer() != recipe:
            raise PrivateProductionError("private_producer_changed_during_ingestion")
        live = await asyncio.to_thread(snapshot, dsn)
        write_new(output / "corpus-before-embedding.json", live)
        result = {
            "status": "private_production_ingestion_complete",
            "documents": len(records),
            "producer_code_sha256": recipe["code_sha256"],
            "table_counts": {n: v["rows"] for n, v in live["tables"].items()},
            "corpus_sha256": live["corpus_sha256"],
            "fact_independent_validation": "not_run_no_official_observations",
            "engineering_read": False,
            "formal_acceptance": False,
        }
        write_new(output / "ingestion.json", result)
        return result
    finally:
        await engine.dispose()


async def embed(
    output: Path, gold: Path | None, documents_path: Path | None, private_root: Path
) -> dict[str, Any]:
    documents, _ = load_documents(gold, documents_path, private_root)
    hashes = [d.source_sha256 for d in documents]
    config = ConfigManager()
    if not config.embedding_api_key:
        raise PrivateProductionError("private_embedding_credentials_missing")
    options = config.file.embedding
    client = EmbeddingClient(
        base_url=config.embedding_base_url,
        api_key=config.embedding_api_key,
        model=config.embedding_model,
        dim=options.dim,
        batch_size=options.batch_size,
        timeout_s=options.timeout_s,
        max_retries=options.max_retries,
    )
    dsn = database_url()
    engine = create_async_engine(dsn, connect_args={"timeout": 10})
    writer = async_sessionmaker(engine, expire_on_commit=False)
    descriptor = {
        "model": config.embedding_model,
        "dimension": options.dim,
        "endpoint_sha256": content_sha256((config.embedding_base_url or "").encode()),
        "config_file_sha256": content_sha256((ROOT / "backend/config.yaml").read_bytes()),
        "batch_size": options.batch_size,
        "route": "cloud_same_as_public_corpus",
        "engineering_read": False,
    }
    write_new(output / "embedding-config.json", descriptor)
    produced = tokens = retries = batches = 0
    began = time.monotonic()
    try:
        while True:
            async with writer() as session:
                actual = set((await session.execute(select(StoredDocument.file_hash))).scalars())
                if not actual <= set(hashes):
                    raise PrivateProductionError("private_embedding_unregistered_document_present")
                models = set(
                    (await session.execute(select(ChunkEmbedding.model).distinct())).scalars()
                )
                if models - {config.embedding_model}:
                    raise PrivateProductionError("private_embedding_model_mismatch_never_overwrite")
                missing = (
                    await session.execute(
                        select(Chunk.chunk_id, Chunk.text)
                        .join(StoredDocument, Chunk.doc_id == StoredDocument.doc_id)
                        .outerjoin(ChunkEmbedding, Chunk.chunk_id == ChunkEmbedding.chunk_id)
                        .where(
                            StoredDocument.file_hash.in_(hashes),
                            ChunkEmbedding.chunk_id.is_(None),
                        )
                        .order_by(Chunk.chunk_id)
                        .limit(options.batch_size * 3)
                    )
                ).all()
                total = await session.scalar(select(func.count()).select_from(Chunk)) or 0
                covered = await session.scalar(select(func.count()).select_from(ChunkEmbedding))
            if not missing:
                if len(actual) == len(documents) and total == covered and total > 0:
                    break
                raise PrivateProductionError("private_embedding_incomplete")
            groups = [
                missing[i : i + options.batch_size]
                for i in range(0, len(missing), options.batch_size)
            ]
            results = await asyncio.gather(
                *(client.embed_texts([c.text for c in group]) for group in groups)
            )
            for group, vectors in zip(groups, results, strict=True):
                if vectors.model != config.embedding_model:
                    raise PrivateProductionError("private_embedding_model_mismatch_never_overwrite")
                async with writer() as session, session.begin():
                    await upsert_embeddings(
                        session,
                        build_embedding_rows(
                            [c.chunk_id for c in group], vectors.vectors, model=vectors.model
                        ),
                    )
                produced += len(group)
                tokens += vectors.prompt_tokens
                retries += vectors.retries
                batches += 1
                with (output / "batch-meter.jsonl").open("a", encoding="utf-8") as stream:
                    stream.write(
                        json.dumps(
                            {
                                "batch": batches,
                                "texts": len(group),
                                "tokens": vectors.prompt_tokens,
                                "retries": vectors.retries,
                                "model": vectors.model,
                            }
                        )
                        + "\n"
                    )
        result = {
            "status": "private_embedding_complete",
            "documents": len(actual),
            "chunks": total,
            "embedded": covered,
            "new_vectors": produced,
            "prompt_tokens": tokens,
            "retry_count": retries,
            "batches": batches,
            "elapsed_s": round(time.monotonic() - began, 3),
            "embedding_config_sha256": canonical_sha256(descriptor),
            "model": config.embedding_model,
            "engineering_read": False,
            "formal_acceptance": False,
        }
        write_new(output / "embedding.json", result)
        return result
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inventory", "ingest", "embed", "snapshot"))
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--gold", type=Path)
    parser.add_argument(
        "--documents", type=Path, help="负责人工作区 workspace.json（gold 未组装时用）"
    )
    parser.add_argument("--private-root", type=Path, default=Path("/holdout"))
    parser.add_argument("--input", type=Path)
    parser.add_argument("--revision")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise PrivateProductionError("private_output_exists_never_overwrite")
        args.output.mkdir(parents=True)
        if args.gold is not None and args.documents is not None:
            raise PrivateProductionError("private_document_source_missing")
        if args.gold is None and args.documents is None and args.command != "snapshot":
            raise PrivateProductionError("private_document_source_missing")
        if args.command in {"inventory", "ingest"} and (
            args.inventory is None or args.input is None
        ):
            raise PrivateProductionError("private_source_file_missing")
        if args.command == "inventory":
            sources = load_inventory(args.inventory)
            documents, extra = load_documents(args.gold, args.documents, args.private_root)
            paths = resolve_paths(documents, sources, args.input, extra)
            for document in documents:
                verified_bytes(paths[document.document_id], document.source_sha256)
            result = {
                "status": "private_inventory_verified",
                "documents": len(documents),
                "engineering_read": False,
            }
        elif args.command == "ingest":
            result = asyncio.run(
                ingest(
                    args.output,
                    args.inventory,
                    args.gold,
                    args.documents,
                    args.input,
                    args.private_root,
                    args.revision,
                )
            )
        elif args.command == "embed":
            result = asyncio.run(embed(args.output, args.gold, args.documents, args.private_root))
        else:
            result = snapshot(database_url())
            write_new(args.output / "corpus.json", result)
    except Exception as exc:  # noqa: BLE001 — 数据库/模型驱动异常不能回显凭证或内容。
        print(
            json.dumps(
                {
                    "status": "private_stage_failed",
                    "error_type": type(exc).__name__,
                    "error_code": exc.code
                    if isinstance(exc, PrivateProductionError)
                    else "unclassified",
                    "engineering_read": False,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

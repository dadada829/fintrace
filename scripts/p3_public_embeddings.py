"""公开评测库向量化：真实配置、分批提交、可续跑，等待公开生产摄入完成。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.ingest import Document
from app.embed.client import EmbeddingClient
from app.embed.store import build_embedding_rows, upsert_embeddings
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_public_corpus import inventory, runtime_dsn
from scripts.p3_split_gold import write_new


async def embed(output: Path, ingestion: Path) -> dict:
    sources, _ = inventory()
    hashes = [s.document.source_sha256 for s in sources]
    config = ConfigManager()
    if not config.embedding_api_key:
        raise ValueError("real_embedding_credentials_missing")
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
    writer_engine = create_async_engine(runtime_dsn("writer"), connect_args={"timeout": 10})
    reader_engine = create_async_engine(runtime_dsn("reader"), connect_args={"timeout": 10})
    writer = async_sessionmaker(writer_engine, expire_on_commit=False)
    reader = async_sessionmaker(reader_engine, expire_on_commit=False)
    descriptor = {
        "model": config.embedding_model,
        "dimension": options.dim,
        "endpoint_sha256": content_sha256(config.embedding_base_url.encode()),
        "config_file_sha256": content_sha256((ROOT / "backend/config.yaml").read_bytes()),
        "batch_size": options.batch_size,
        "parallel_batches": 3,
        "private_holdout_read": False,
        "previous_development_vectors_copied": False,
    }
    write_new(output / "embedding-config.json", descriptor)
    produced = tokens = retries = batches = 0
    began = last_progress = time.monotonic()
    last_commit = began
    try:
        while True:
            async with reader() as session:
                actual = set((await session.execute(select(Document.file_hash))).scalars())
                if not actual <= set(hashes):
                    raise ValueError("embedding_unregistered_document_present")
                models = set(
                    (await session.execute(select(ChunkEmbedding.model).distinct())).scalars()
                )
                if models - {config.embedding_model}:
                    raise ValueError("embedding_existing_model_mismatch_never_overwrite")
                missing = (
                    await session.execute(
                        select(Chunk.chunk_id, Chunk.text)
                        .join(Document, Chunk.doc_id == Document.doc_id)
                        .outerjoin(ChunkEmbedding, Chunk.chunk_id == ChunkEmbedding.chunk_id)
                        .where(Document.file_hash.in_(hashes), ChunkEmbedding.chunk_id.is_(None))
                        .order_by(Chunk.chunk_id)
                        .limit(options.batch_size * 3)
                    )
                ).all()
                total = await session.scalar(select(func.count()).select_from(Chunk))
                covered = await session.scalar(select(func.count()).select_from(ChunkEmbedding))
            if not missing:
                if (
                    (ingestion / "ingestion.json").exists()
                    and len(actual) == 24
                    and total == covered
                ):
                    break
                if time.monotonic() - last_commit > 1800:
                    raise TimeoutError("public_ingestion_did_not_complete")
                if time.monotonic() - last_progress > 45:
                    print(
                        json.dumps(
                            {
                                "status": "waiting_public_ingestion",
                                "documents": len(actual),
                                "chunks": total,
                                "embedded": covered,
                            }
                        ),
                        flush=True,
                    )
                    last_progress = time.monotonic()
                await asyncio.sleep(5)
                continue
            groups = [
                missing[i : i + options.batch_size]
                for i in range(0, len(missing), options.batch_size)
            ]
            results = await asyncio.gather(
                *(client.embed_texts([c.text for c in group]) for group in groups)
            )
            for group, vectors in zip(groups, results, strict=True):
                if vectors.model != config.embedding_model:
                    raise ValueError("embedding_response_model_mismatch")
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
                last_commit = time.monotonic()
            if time.monotonic() - last_progress > 30:
                print(
                    json.dumps(
                        {
                            "status": "public_embedding_progress",
                            "documents": len(actual),
                            "chunks": total,
                            "new_vectors": produced,
                            "prompt_tokens": tokens,
                        }
                    ),
                    flush=True,
                )
                last_progress = time.monotonic()
        result = {
            "status": "public_embedding_complete",
            "documents": 24,
            "chunks": total,
            "embedded": covered,
            "new_vectors": produced,
            "prompt_tokens": tokens,
            "retry_count": retries,
            "batches": batches,
            "elapsed_s": round(time.monotonic() - began, 3),
            "embedding_config_sha256": canonical_sha256(descriptor),
            "model": config.embedding_model,
            "private_holdout_read": False,
            "formal_acceptance": False,
        }
        write_new(output / "embedding.json", result)
        return result
    finally:
        await client.close()
        await writer_engine.dispose()
        await reader_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ingestion", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = asyncio.run(embed(args.output, args.ingestion))
    except Exception as exc:  # noqa: BLE001 — 外部模型/数据库异常仅输出类型，避免凭证泄漏。
        print(
            json.dumps(
                {
                    "status": "public_embedding_failed",
                    "error_type": type(exc).__name__,
                    "formal_acceptance": False,
                }
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

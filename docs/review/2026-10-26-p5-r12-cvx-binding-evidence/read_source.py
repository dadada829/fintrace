"""复用冻结 Chevron 工程运行，只读回查三个完整原块及实际覆盖切片。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
OLD = ROOT / "docs/review/2026-10-25-p5-r09-chevron-admission-evidence"
sys.path[:0] = [str(OLD), str(ROOT / "backend"), str(ROOT)]
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity
from app.db.models.ingest import Block, Document
from app.runs.isolation import EnvironmentBinding, verify_environment
from source import (
    STAGE,
    actor,
    checked_url,
    database_network_only,
    encoded,
    plan,
    sha,
    verify_runtime,
    write_new,
)
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def verify_block(block, expected):
    for key in (
        "order_index",
        "text",
        "source_anchor",
        "page_no",
        "source_table_ordinal",
    ):
        if getattr(block, key) != expected[key]:
            raise ValueError(f"真实段落字段不符：{key}")
    if (
        str(block.block_type) != expected["block_type"]
        or block.bbox != expected["bbox"]
    ):
        raise ValueError("真实段落类型或坐标不符")


async def read_source():
    if ROOT != STAGE:
        raise ValueError("必须复用冻结 D 盘工程运行；不覆盖旧代码或旧原件")
    verify_runtime()
    event = json.loads((BASE / "event-proposal.json").read_bytes())
    prior = json.loads((OLD / "artifacts/CVX/ingestion.json").read_bytes())
    binding = EnvironmentBinding.model_validate_json(
        (OLD / "artifacts/reader-binding.json").read_bytes()
    )
    identity = actor()
    if identity["sid"] not in {
        plan()["engineering_sid"],
        plan()["engineering_sid"][:-4] + "1003",
    }:
        raise ValueError("未登记的实际 Windows 身份")
    engine = create_async_engine(
        checked_url("reader"),
        echo=False,
        connect_args={
            "server_settings": {
                "search_path": "public,fts",
                "default_transaction_read_only": "on",
            }
        },
    )
    factory = async_sessionmaker(engine)
    records = []
    try:
        await verify_environment(factory, binding)
        async with factory() as session:
            await session.execute(
                text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            )
            actual = (
                await session.execute(text("SELECT current_database(),current_user"))
            ).one()
            if tuple(actual) != (plan()["database"], plan()["reader_role"]):
                raise ValueError("只读角色或数据库不符")
            doc_id = UUID(prior["doc_id"])
            doc = await session.get(Document, doc_id)
            entity = await session.get(Entity, UUID(prior["entity_id"]))
            if doc is None or doc.file_hash != event["source_sha256"]:
                raise ValueError("真实原件身份或冻结字节摘要不符")
            if entity is None or entity.cik != "93410":
                raise ValueError("真实主体身份不符")
            for expected in [event["source_block"], *event["supporting_blocks"]]:
                block = (
                    await session.scalars(
                        select(Block).where(
                            Block.doc_id == doc_id,
                            Block.order_index == expected["order_index"],
                        )
                    )
                ).one()
                verify_block(block, expected)
                chunks = list(
                    await session.scalars(
                        select(Chunk)
                        .where(
                            Chunk.doc_id == doc_id,
                            Chunk.chunk_type == "text",
                            Chunk.min_block_order <= block.order_index,
                            Chunk.max_block_order >= block.order_index,
                        )
                        .order_by(Chunk.chunk_id)
                    )
                )
                if not chunks or any(c.text.count(block.text) != 1 for c in chunks):
                    raise ValueError("覆盖切片缺失或未逐字包含一次完整原块")
                chosen = chunks[0]
                records.append(
                    {
                        "block_id": str(block.block_id),
                        "doc_id": str(doc_id),
                        "order_index": block.order_index,
                        "raw_text": block.text,
                        "raw_sha256": sha(block.text.encode()),
                        "source_anchor": block.source_anchor,
                        "page": block.page_no,
                        "chunk_id": str(chosen.chunk_id),
                        "covering_chunk_count": len(chunks),
                        "covering_chunk_ids": [str(c.chunk_id) for c in chunks],
                        "chunk_min_block_order": chosen.min_block_order,
                        "chunk_max_block_order": chosen.max_block_order,
                        "chunk_text_sha256": sha(chosen.text.encode()),
                        "chunk_quote_start": chosen.text.index(block.text),
                        "chunk_quote_end": chosen.text.index(block.text)
                        + len(block.text),
                    }
                )
        await verify_environment(factory, binding)
    finally:
        await engine.dispose()
    return {
        "actor": identity,
        "probe_sha256": sha(Path(__file__).read_bytes()),
        "frozen_runtime_manifest_sha256": sha(
            (OLD / "runtime-manifest.json").read_bytes()
        ),
        "database": plan()["database"],
        "role": plan()["reader_role"],
        "read_only_transaction": True,
        "environment_verified_before_and_after": True,
        "binding_sha256": binding.fingerprint,
        "entity_id": prior["entity_id"],
        "doc_id": prior["doc_id"],
        "file_sha256": event["source_sha256"],
        "event_proposal_sha256": sha((BASE / "event-proposal.json").read_bytes()),
        "source_records": records,
        "database_writes": 0,
        "model_send_attempts": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    loop = asyncio.new_event_loop()
    try:
        with database_network_only():
            result = loop.run_until_complete(
                asyncio.wait_for(read_source(), timeout=90)
            )
        write_new(args.output, encoded(result))
        print("三个真实原块及切片只读回查通过；数据库写入、模型发送均为 0")
    finally:
        loop.close()

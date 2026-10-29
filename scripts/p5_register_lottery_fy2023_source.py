"""在独立新开发库摄取已签收Lottery原件，并以只读reader回读。"""

import argparse
import asyncio
import gzip
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.facts import Entity
from app.diligence.contracts import NarrativeSource
from app.ingest.parser import parse_document
from app.ingest.store import store_document

BASE = ROOT / "docs/review/2026-10-29-p5-r11-lottery-runtime-evidence"
REVIEW = ROOT / "docs/review/2026-10-29-p5-r11-lottery-fy2023-review"
PRIVATE = ROOT / "backend/var/p5-r11-lottery-fy2023-20261029"


def helper():
    path = ROOT / "docs/review/2026-10-23-p5-r11-admission-evidence/register.py"
    spec = importlib.util.spec_from_file_location("lottery_runtime_helpers", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUT, module.PRIVATE = BASE, PRIVATE
    return module


def save(name, value):
    path = BASE / name
    raw = (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("不得覆盖冻结运行回执")
    path.write_bytes(raw)


async def main():
    if (BASE / "readback.json").exists():
        raise ValueError("已有成功回读，不重复摄取")
    prepared = json.loads((REVIEW / "runtime-preparation.json").read_bytes())
    decision_raw = (REVIEW / "user-decision.json").read_bytes()
    if hashlib.sha256(decision_raw).hexdigest() != prepared["decision_sha256"]:
        raise ValueError("原签收答复变化")
    original = ROOT / "docs/review/2026-10-28-p5-r11-lottery-source-evidence/annual-fy2023.html.gz"
    raw = gzip.decompress(original.read_bytes())
    if hashlib.sha256(raw).hexdigest() != prepared["source_sha256"]:
        raise ValueError("原件SHA不符")
    parsed = parse_document(raw, filename="lottery-fy2023.html")
    for actual, expected in zip(parsed.blocks[798:814], prepared["blocks"], strict=True):
        if actual.text != expected["text"] or actual.source_anchor != expected["source_anchor"]:
            raise ValueError("摄取前完整区段变化")
    BASE.mkdir(exist_ok=True)
    helpers = helper()
    if not (PRIVATE / "owned-target.json").exists():
        helpers.initialize()
    _, target, owned = helpers.urls()
    if (BASE / "ingestion.json").exists():
        from uuid import UUID

        previous = json.loads((BASE / "ingestion.json").read_bytes())
        if (
            previous["database"] != owned["database"]
            or previous["source_sha256"] != prepared["source_sha256"]
        ):
            raise ValueError("恢复目标与原件不符")
        doc_id, entity_id = UUID(previous["doc_id"]), UUID(previous["entity_id"])
    else:
        engine = create_async_engine(target.set(drivername="postgresql+asyncpg"))
        try:
            factory = async_sessionmaker(engine, expire_on_commit=False)
            async with factory() as session, session.begin():
                entity = Entity(
                    name="Lottery.com Inc.", cik="1673481", market="SEC", reporting_currency="USD"
                )
                session.add(entity)
                await session.flush()
                stored = await store_document(
                    session, data=raw, result=parsed, filename="lottery-fy2023.html"
                )
                entity_id, doc_id = entity.entity_id, stored.doc_id
        finally:
            await engine.dispose()
        save(
            "ingestion.json",
            {
                "database": owned["database"],
                "doc_id": doc_id,
                "entity_id": entity_id,
                "source_sha256": prepared["source_sha256"],
                "original_bytes": len(raw),
            },
        )
    with psycopg.connect(
        helpers.reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options=(
            "-c search_path=public,fts -c default_transaction_read_only=on "
            "-c statement_timeout=30000"
        ),
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        readonly = conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"]
        doc = conn.execute(
            "SELECT file_hash,byte_size FROM documents WHERE doc_id=%s", (doc_id,)
        ).fetchone()
        if readonly != "on" or doc != {
            "file_hash": prepared["source_sha256"],
            "byte_size": len(raw),
        }:
            raise ValueError("只读环境或原件身份不符")
        context = conn.execute(
            "SELECT block_id,order_index,text,source_anchor,source_table_ordinal "
            "FROM blocks WHERE doc_id=%s AND order_index>=798 AND order_index<814 "
            "ORDER BY order_index",
            (doc_id,),
        ).fetchall()
        for actual, expected in zip(context, prepared["blocks"], strict=True):
            if (actual["text"] or "", actual["source_anchor"]) != (
                expected["text"],
                expected["source_anchor"],
            ):
                raise ValueError("完整原文回读不符")
        opinion = next(b for b in context if b["order_index"] == 803)
        chunks = conn.execute(
            "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
            "AND min_block_order<=803 AND max_block_order>=803",
            (doc_id,),
        ).fetchall()
        containing = [c for c in chunks if opinion["text"] in c["text"]]
        if len(containing) != 1:
            raise ValueError("无唯一包含完整意见段落的生产chunk")
        chunk = containing[0]
        start = chunk["text"].index(opinion["text"])
        source = NarrativeSource(
            doc_id=doc_id,
            file_sha256=prepared["source_sha256"],
            chunk_id=chunk["chunk_id"],
            block_ids=(opinion["block_id"],),
            start=start,
            end=start + len(opinion["text"]),
            raw_text=opinion["text"],
            raw_sha256=hashlib.sha256(opinion["text"].encode()).hexdigest(),
            source_anchor=opinion["source_anchor"],
        )
        counts = {
            table: conn.execute(
                sql.SQL("SELECT count(*) AS n FROM {}").format(sql.Identifier(table))
            ).fetchone()["n"]
            for table in ("documents", "blocks", "tables", "chunks", "facts", "chunk_embeddings")
        }
    if counts["facts"] or counts["chunk_embeddings"]:
        raise ValueError("本批不应生产事实或向量")
    save(
        "readback.json",
        {
            "transaction_read_only": True,
            "database": owned["database"],
            "doc_id": doc_id,
            "entity_id": entity_id,
            "context_blocks": context,
            "source": source.model_dump(mode="json"),
            "counts": counts,
            "original_layout_tables": prepared["layout_tables"],
            "layout_tables_status": "original_only_not_assumed_persisted",
            "new_gold": 0,
            "model_calls": 0,
        },
    )
    print(json.dumps(counts))


async def freeze():
    if not (BASE / "readback.json").exists():
        raise ValueError("必须先有实际摄取回读")
    helpers = helper()
    if not (BASE / "reader-binding.json").exists():
        await helpers.freeze_environment()
    await helpers.freeze_environment(check=True)
    save(
        "environment-verification.json",
        {
            "binding_file_sha256": hashlib.sha256(
                (BASE / "reader-binding.json").read_bytes()
            ).hexdigest(),
            "verified_by_independent_reader": True,
            "new_gold": 0,
            "model_calls": 0,
        },
    )
    print("实际来源环境已冻结并复核")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-environment", action="store_true")
    args = parser.parse_args()
    asyncio.run(freeze() if args.freeze_environment else main())

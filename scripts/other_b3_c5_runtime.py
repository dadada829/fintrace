"""B3 C5：在已登记的自有 P7 schema 中登记真实输入及原件来源副本。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.models.jobs import IngestJob
from app.diligence.input_access import set_input_grant
from app.diligence.inputs import DiligenceInputs
from app.diligence.store import load_inputs, register_inputs
from scripts.p7_frontend_dev_stack import _engine, _load_manifest


def row_digest(rows: list[dict]) -> str:
    digest = hashlib.sha256()
    for row in rows:
        for key, value in sorted(row.items()):
            digest.update(key.encode() + b"\0")
            if isinstance(value, bytes):
                digest.update(hashlib.sha256(value).digest())
            else:
                digest.update(json.dumps(value, sort_keys=True, default=str).encode())
            digest.update(b"\0")
    return digest.hexdigest()


def block_layers(rows: list[dict]) -> list[list[dict]]:
    """保留原始父引用，分层插入，避免随机 UUID 排序破坏自引用外键。"""
    pending = {row["block_id"]: row for row in rows}
    inserted = set()
    layers = []
    while pending:
        ready = [
            row
            for row in pending.values()
            if row["parent_block_id"] is None or row["parent_block_id"] in inserted
        ]
        if not ready:
            raise ValueError("来源块父链缺失或存在环，不能建立完整副本")
        layers.append(ready)
        for row in ready:
            inserted.add(row["block_id"])
            del pending[row["block_id"]]
    return layers


async def register(args: argparse.Namespace) -> None:
    manifest = _load_manifest(str(args.manifest))
    plan = json.loads(args.plan.read_bytes())
    if plan["schema"] != manifest["schema"] or plan["owned_by"] != "B3 C5 acceptance":
        raise ValueError("目标 schema 未绑定本任务的先登记资源计划")
    receipt_path = args.evidence / "runtime-input.json"
    if receipt_path.exists():
        raise ValueError("保留已有登记收据")
    inputs = DiligenceInputs.model_validate_json((args.private / "inputs.json").read_bytes())
    document = inputs.target.snapshot.analysis.documents[0]
    table_ids = {f.source.table_id for f in inputs.target.snapshot.facts}
    chunk_ids = {f.source.chunk_id for f in inputs.target.snapshot.facts}
    resources = json.loads(args.resources.read_bytes())
    if resources["database"] != "fintrace_pdf_e54b466c4c1c":
        raise ValueError("来源必须是已登记 B3 QA 原库")
    source = create_async_engine(resources["reader_url"], hide_parameters=True)
    target = _engine(manifest["schema"])
    try:
        specifications = [
            (Document, Document.doc_id == document.doc_id),
            (Page, Page.doc_id == document.doc_id),
            (Block, Block.doc_id == document.doc_id),
            (Table, Table.table_id.in_(table_ids)),
            (TableCell, TableCell.table_id.in_(table_ids)),
            (Chunk, Chunk.chunk_id.in_(chunk_ids)),
            (IngestJob, (IngestJob.doc_id == document.doc_id) & IngestJob.source_data.is_not(None)),
        ]
        exported = []
        async with async_sessionmaker(source)() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(),current_user,"
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(identity) != (resources["database"], resources["reader_role"], "on"):
                raise ValueError("来源只读身份不符")
            for model, condition in specifications:
                table = model.__table__
                query = select(table).where(condition).order_by(*table.primary_key.columns)
                rows = [dict(row) for row in (await session.execute(query)).mappings()]
                if model is Document and (
                    len(rows) != 1 or rows[0]["file_hash"] != document.file_sha256
                ):
                    raise ValueError("原件与冻结输入不一致")
                exported.append((model, condition, rows))
        factory = async_sessionmaker(target, expire_on_commit=False, autoflush=False)
        checks = []
        async with factory() as session:
            actual_schema = await session.scalar(text("SELECT current_schema()"))
            if actual_schema != manifest["schema"]:
                raise ValueError("实际写入 schema 与计划不符")
            for model, condition, rows in exported:
                table = model.__table__
                if rows:
                    writable = {c.name for c in table.columns if c.computed is None}
                    layers = block_layers(rows) if model is Block else [rows]
                    for layer in layers:
                        for start in range(0, len(layer), 500):
                            await session.execute(
                                table.insert(),
                                [
                                    {key: value for key, value in row.items() if key in writable}
                                    for row in layer[start : start + 500]
                                ],
                            )
                actual = [
                    dict(row)
                    for row in (
                        await session.execute(
                            select(table).where(condition).order_by(*table.primary_key.columns)
                        )
                    ).mappings()
                ]
                if len(actual) != len(rows) or row_digest(actual) != row_digest(rows):
                    raise ValueError(f"来源副本字节/字段复核失败：{table.name}")
                checks.append({"table": table.name, "rows": len(rows), "sha256": row_digest(rows)})
            await register_inputs(session, inputs, prepared_by="B3-C5-real-QA-source")
            await set_input_grant(
                session,
                input_sha256=inputs.sha256,
                principal_id="fe-owner",
                budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
                granted_by="B3-C5-owned-runtime",
            )
            await session.commit()
        async with factory() as session:
            replay = await load_inputs(session, inputs.sha256)
            if replay != inputs:
                raise ValueError("运行库中的完整输入回放不一致")
        manifest["b3_input_sha256"] = inputs.sha256
        args.manifest.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        args.evidence.mkdir(parents=True, exist_ok=True)
        with receipt_path.open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    "schema": manifest["schema"],
                    "input_sha256": inputs.sha256,
                    "source_database": resources["database"],
                    "original_database_read_only": True,
                    "copy_scope": (
                        "Exact persisted document, required tables/cells/chunks "
                        "and supporting blocks; not a new ingestion or producer run"
                    ),
                    "source_rows_verified": checks,
                    "input_replay_equal": True,
                    "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
                },
                stream,
                ensure_ascii=False,
                indent=2,
            )
            stream.write("\n")
        print("Registered exact real B3 input and source rows in owned schema", manifest["schema"])
    finally:
        await source.dispose()
        await target.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resources", required=True, type=Path)
    parser.add_argument("--private", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    asyncio.run(register(parser.parse_args()))


if __name__ == "__main__":
    main()

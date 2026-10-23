"""在新建的专用开发库按既有流程摄取五份原件；回读真实段落与切片。"""
# ruff: noqa: E402

from __future__ import annotations

import argparse
import asyncio
import json
import re
import secrets
import socket
import sys
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-r11-admission-20261023"
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from psycopg import sql
from psycopg.rows import dict_row
from scripts import p5_record_positive_audit_review as reviewed
from scripts.p5_development_data import json_bytes, write_new
from scripts.p5_record_assisted_direction_review import frozen_files, sha
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models.facts import Entity
from app.db.models.ingest import Document
from app.diligence.contracts import NarrativeSource
from app.ingest.parser import parse_document
from app.ingest.store import store_document
from app.runs.isolation import (
    EnvironmentBinding,
    snapshot_environment,
    verify_environment,
)

PREPARATION = reviewed.preparation
PATTERN = re.compile(
    r"These (?:conditions|matters) raise substantial doubt about "
    r"(?:its|the Company's) ability to continue as a going concern\."
)


def reviewed_cases():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("复核重放禁止网络")):
        payloads = reviewed.build_payloads()
    for name, raw in payloads.items():
        if (reviewed.OUT / name).read_bytes() != raw:
            raise ValueError("既有本人意见或标签无法从已展示材料重放")
    frozen_files(PREPARATION.OUT)
    return json.loads((PREPARATION.OUT / "cases.json").read_bytes())


def require_owned(database):
    if not re.fullmatch(r"fintrace_p5_r11_[0-9a-f]{16}", database):
        raise ValueError("目标不是本批次新建的专用开发库")


def urls():
    owned = json.loads((PRIVATE / "owned-target.json").read_bytes())
    require_owned(owned["database"])
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if admin.database != "postgres":
        raise ValueError("维护连接必须明确指向 postgres，不连接评测或业务库")
    return admin, admin.set(database=owned["database"]), owned


def initialize():
    PRIVATE.mkdir(parents=True, exist_ok=True)
    if (OUT / "ingestion.json").exists():
        raise ValueError("已存在冻结摄取记录，禁止为旧记录新建不同目标")
    if (PRIVATE / "owned-target.json").exists():
        raise ValueError("已有批次禁止再次初始化；失败恢复需核对原目标")
    token = uuid4().hex[:16]
    owned = {"database": "fintrace_p5_r11_" + token, "role": "p5_r11_ro_" + token}
    write_new(PRIVATE / "owned-target.json", json_bytes(owned))
    admin, target, _ = urls()
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(owned["database"])
            )
        )
    engine = create_engine(target.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as conn:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    password = secrets.token_urlsafe(40)
    reader = target.set(drivername="postgresql+asyncpg", username=owned["role"], password=password)
    write_new(
        PRIVATE / "reader.env",
        (
            "FINTRACE_RUNS_RETRIEVAL_DATABASE_URL='"
            + reader.render_as_string(hide_password=False)
            + "'\n"
        ).encode(),
    )
    with psycopg.connect(target.render_as_string(hide_password=False)) as conn:
        for statement in (
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(owned["role"]), sql.Literal(password)
            ),
            sql.SQL("ALTER ROLE {} SET default_transaction_read_only='on'").format(
                sql.Identifier(owned["role"])
            ),
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(owned["database"])
            ),
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(owned["database"]), sql.Identifier(owned["role"])
            ),
            sql.SQL("REVOKE CREATE ON SCHEMA public FROM PUBLIC"),
            sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(owned["role"])),
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                sql.Identifier(owned["role"])
            ),
        ):
            conn.execute(statement)


async def ingest(cases):
    _, target, owned = urls()
    engine = create_async_engine(target.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    specs = {s["source_id"]: s for s in json.loads((PREPARATION.OUT / "sources.json").read_bytes())}
    protected = PREPARATION.protected_entities()
    result = []
    try:
        for case in cases[:5]:
            spec = specs[case["source_id"]]
            raw = PREPARATION.read_source(spec, protected)
            parsed = await asyncio.to_thread(
                parse_document, raw, filename=case["source_id"] + ".html"
            )
            currencies = {
                t.currency
                for t in parsed.tables
                if t.source_authority == "statement" and t.currency
            }
            proof = [
                {
                    "table_ordinal": t.ordinal,
                    "currency": t.currency,
                    "title": t.title,
                    "grid_sha256": sha(json_bytes(t.grid)),
                }
                for t in parsed.tables
                if t.source_authority == "statement" and t.currency
            ]
            if not currencies and case["source_id"] == "goev-2023":
                # Canoo 的资产负债表标题独立排版，现有解析器未提升其 authority。
                # 核对真实报告下一边界及紧邻主表，只用于披露分析范围币种，不准入数值事实。
                boundary = case["report_scope"]["end_exclusive"]
                heading = parsed.blocks[boundary]
                following = parsed.blocks[boundary + 1]
                tables = {t.ordinal: t for t in parsed.tables}
                title_table = tables.get(heading.source_table_ordinal)
                data_table = tables.get(following.source_table_ordinal)
                if (
                    title_table is not None
                    and data_table is not None
                    and "Consolidated Balance Sheets" in (title_table.title or "")
                    and any("Total assets" in str(row) for row in data_table.grid)
                    and title_table.currency == data_table.currency == "USD"
                ):
                    currencies = {"USD"}
                    proof = [
                        {
                            "table_ordinal": t.ordinal,
                            "currency": t.currency,
                            "title": t.title,
                            "grid_sha256": sha(json_bytes(t.grid)),
                            "authority_not_promoted": True,
                        }
                        for t in (title_table, data_table)
                    ]
            if currencies != {"USD"}:
                raise ValueError("未从实际主表确定唯一 USD 口径，不猜测报告币种")
            async with factory() as session, session.begin():
                actual_db = await session.scalar(text("SELECT current_database()"))
                if actual_db != owned["database"]:
                    raise ValueError("实际摄取目标不符")
                entity = await session.scalar(
                    select(Entity).where(Entity.cik == spec["entity_key"])
                )
                existing = await session.scalar(
                    select(Document).where(Document.file_hash == sha(raw))
                )
                if existing is not None and (
                    existing.filename != case["source_id"] + ".html"
                    or existing.byte_size != len(raw)
                    or entity is None
                ):
                    raise ValueError("中断恢复遇到非本批次文档")
                if entity is None:
                    entity = Entity(
                        name=case["source_id"],
                        cik=spec["entity_key"],
                        market="SEC",
                        reporting_currency="USD",
                    )
                    session.add(entity)
                    await session.flush()
                stored = await store_document(
                    session,
                    data=raw,
                    result=parsed,
                    filename=case["source_id"] + ".html",
                )
                counts = {}
                for key, query in {
                    "n_pages": "SELECT count(*) FROM pages WHERE doc_id=:doc",
                    "n_tables": "SELECT count(*) FROM tables WHERE doc_id=:doc",
                    "n_cells": (
                        "SELECT count(*) FROM table_cells c JOIN tables t "
                        "ON t.table_id=c.table_id WHERE t.doc_id=:doc"
                    ),
                    "n_chunks": "SELECT count(*) FROM chunks WHERE doc_id=:doc",
                    "n_blocks": "SELECT count(*) FROM blocks WHERE doc_id=:doc",
                }.items():
                    counts[key] = await session.scalar(text(query), {"doc": stored.doc_id})
            result.append(
                {
                    "source_id": case["source_id"],
                    "case_id": case["case_id"],
                    "entity_id": str(entity.entity_id),
                    "currency": "USD",
                    "source_sha256": sha(raw),
                    "original_bytes": len(raw),
                    "store": asdict(stored) | counts | {"doc_id": str(stored.doc_id)},
                    "currency_source_tables": proof,
                    "parse_warnings": parsed.warnings,
                }
            )
            sys.stdout.write(
                json.dumps(
                    {
                        "ingested": case["display_id"],
                        "blocks": counts["n_blocks"],
                        "chunks": counts["n_chunks"],
                    }
                )
                + "\n"
            )
    finally:
        await engine.dispose()
    write_new(
        OUT / "ingestion.json",
        json_bytes({"database": owned["database"], "sources": result}),
    )


def reader_url():
    url = make_url(dotenv_values(PRIVATE / "reader.env")["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"])
    _, target, owned = urls()
    if (url.host, url.port, url.database, url.username) != (
        target.host,
        target.port,
        target.database,
        owned["role"],
    ):
        raise ValueError("只读凭证不属于本批目标")
    return url


def freeze_implementation():
    paths = sorted((ROOT / "backend/app/ingest").glob("*.py"))
    paths += sorted((ROOT / "backend/app/chunking").glob("*.py"))
    paths += sorted((ROOT / "backend/migrations/versions").glob("*.py"))
    hashes = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths}
    review_path = reviewed.OUT / "review.json"
    write_new(
        OUT / "input-manifest.json",
        json_bytes(
            {
                "production_implementation": hashes,
                "production_implementation_sha256": sha(json_bytes(hashes)),
                "preparation_manifest_sha256": sha(
                    (PREPARATION.OUT / "manifest.json").read_bytes()
                ),
                "human_review_sha256": sha(review_path.read_bytes()),
                "case_id_and_gold_unchanged": True,
            }
        ),
    )


def readback(cases):
    ingestion = json.loads((OUT / "ingestion.json").read_bytes())
    records = {r["case_id"]: r for r in ingestion["sources"]}
    result = []
    gold = {
        g["case_id"]: g for g in json.loads((reviewed.OUT / "development-gold.json").read_bytes())
    }
    with psycopg.connect(
        reader_url().set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        connect_timeout=5,
        options=(
            "-c search_path=public,fts -c default_transaction_read_only=on "
            "-c statement_timeout=30000"
        ),
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        for case in cases[:5]:
            record = records[case["case_id"]]
            doc_id = record["store"]["doc_id"]
            doc = conn.execute(
                "SELECT file_hash,byte_size,version FROM documents WHERE doc_id=%s",
                (doc_id,),
            ).fetchone()
            if doc != {
                "file_hash": case["source_sha256"],
                "byte_size": record["original_bytes"],
                "version": 1,
            }:
                raise ValueError("实际文档与冻结原件不符")
            scope = case["report_scope"]
            context = conn.execute(
                "SELECT block_id,order_index,text,source_anchor,source_table_ordinal "
                "FROM blocks WHERE doc_id=%s AND order_index >= %s AND order_index < %s "
                "ORDER BY order_index",
                (doc_id, scope["start"], scope["end_exclusive"]),
            ).fetchall()
            context = json.loads(json.dumps(context, default=str))
            if len(context) != len(scope["blocks"]):
                raise ValueError("实际审计报告边界不完整")
            for actual, expected in zip(context, scope["blocks"], strict=True):
                if (
                    actual["order_index"],
                    actual["text"] or "",
                    actual["source_anchor"],
                ) != (
                    expected["block_ordinal"],
                    expected["text"],
                    expected["source_anchor"],
                ):
                    raise ValueError("生产解析的完整报告与本人展示上下文不同")
                if "table_grid" in expected:
                    cells = conn.execute(
                        "SELECT c.row_idx,c.col_idx,c.norm_text FROM table_cells c "
                        "JOIN tables t ON t.table_id=c.table_id WHERE t.doc_id=%s AND t.ordinal=%s "
                        "ORDER BY c.row_idx,c.col_idx",
                        (doc_id, expected["table_ordinal"]),
                    ).fetchall()
                    expected_cells = [
                        (i, j, v)
                        for i, row in enumerate(expected["table_grid"])
                        for j, v in enumerate(row)
                    ]
                    # 原生产入口过滤小型排版表；原件完整网格仍从已回放原件保留，
                    # 不把没有写入的排版表冒充 L1 表，不改变生产过滤政策。
                    actual["original_layout_table"] = {
                        "grid": expected["table_grid"],
                        "grid_sha256": expected["table_grid_sha256"],
                        "persisted_in_l1": bool(cells),
                    }
                    if (
                        cells
                        and [(c["row_idx"], c["col_idx"], c["norm_text"]) for c in cells]
                        != expected_cells
                    ):
                        raise ValueError("审计报告内表格未完整保留")
            para = next(
                c for c in context if c["order_index"] == case["going_concern"]["block_ordinal"]
            )
            matches = list(PATTERN.finditer(para["text"]))
            if len(matches) > 1:
                raise ValueError("直接持续经营结论不唯一")
            # P5 没有本批支持的完整无数字结论句，保留整段并登记附注数字缺口。
            start, end = matches[0].span() if matches else (0, len(para["text"]))
            chunks = conn.execute(
                "SELECT chunk_id,text FROM chunks WHERE doc_id=%s AND chunk_type='text' "
                "AND min_block_order<=%s AND max_block_order>=%s ORDER BY chunk_id",
                (doc_id, para["order_index"], para["order_index"]),
            ).fetchall()
            containing = [c for c in chunks if para["text"] in c["text"]]
            if len(containing) != 1:
                raise ValueError("没有唯一包含完整段落的生产 chunk")
            chunk = containing[0]
            source = NarrativeSource(
                doc_id=doc_id,
                file_sha256=case["source_sha256"],
                chunk_id=chunk["chunk_id"],
                block_ids=(para["block_id"],),
                start=start,
                end=end,
                raw_text=para["text"][start:end],
                raw_sha256=sha(para["text"][start:end].encode()),
                source_anchor=para["source_anchor"],
            )
            result.append(
                record
                | {
                    "display_id": case["display_id"],
                    "period": case["period"],
                    "source": source.model_dump(mode="json"),
                    "context_blocks": context,
                    "context_sha256": sha(json_bytes(context)),
                    "chunk_text": chunk["text"],
                    "chunk_sha256": sha(chunk["text"].encode()),
                    "quote_start_in_chunk": chunk["text"].index(para["text"]) + start,
                    "whole_paragraph_runtime_qualified": False,
                    "transaction_read_only": True,
                    "annotation_doc_id": gold[case["case_id"]]["doc_id"],
                    "annotation_review_receipt_sha256": gold[case["case_id"]][
                        "review_receipt_sha256"
                    ],
                }
            )
    # 数据库 UUID 是实际生产身份；只在 JSON 序列化边界转字符串。
    return json.loads(json.dumps(result, default=str))


async def freeze_environment(check=False):
    engine = create_async_engine(
        reader_url(),
        connect_args={
            "server_settings": {
                "search_path": "public,fts",
                "default_transaction_read_only": "on",
            }
        },
    )
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False)
        if check:
            binding = EnvironmentBinding.model_validate_json(
                (OUT / "reader-binding.json").read_bytes()
            )
            await verify_environment(factory, binding)
        else:
            forbidden = [
                "postgres",
                "fintrace",
                "fintrace_eval",
                "fintrace_eval_20261011_v4",
            ]
            observed = await snapshot_environment(
                factory,
                schema_name="public",
                forbidden_databases=forbidden,
                max_rows_per_table=1000000,
            )
            binding = EnvironmentBinding(
                **observed, forbidden_databases=forbidden, max_rows_per_table=1000000
            )
            write_new(OUT / "reader-binding.json", json_bytes(binding.model_dump(mode="json")))
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--initialize", action="store_true")
    mode.add_argument("--check-db", action="store_true")
    mode.add_argument("--resume-ingest", action="store_true")
    mode.add_argument("--export-sources", action="store_true")
    args = parser.parse_args()
    cases = reviewed_cases()
    if args.initialize or args.resume_ingest:
        if args.initialize:
            initialize()
        elif (OUT / "ingestion.json").exists():
            raise ValueError("摄取已有完整快照，禁止重复写入；使用 --check-db")
        asyncio.run(ingest(cases))
    if args.initialize or args.resume_ingest or args.export_sources:
        asyncio.run(freeze_environment())
        freeze_implementation()
        write_new(OUT / "sources.json", json_bytes(readback(cases)))
    elif args.check_db:
        asyncio.run(freeze_environment(check=True))
        if json_bytes(readback(cases)) != (OUT / "sources.json").read_bytes():
            raise ValueError("实际只读回读与来源快照不同")
    else:
        parser.error("必须指定 --initialize、--resume-ingest 或 --check-db")
    sys.stdout.write(
        json.dumps(
            {
                "registered_html_sources": 5,
                "real_document_block_chunk_readback": "passed",
                "model_send_attempts": 0,
            }
        )
        + "\n"
    )


if __name__ == "__main__":
    main()

"""从最新 P3 v4 的已见公开文档建立独立只读副本；默认 Train，可显式启用 Dev。"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import secrets
import sys
import uuid
from pathlib import Path
from typing import Any

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from psycopg import sql
from psycopg.rows import dict_row
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.runs.isolation import EnvironmentBinding, snapshot_environment
from app.runs.usage import ProviderProfile
from scripts.p3_public_corpus import PublicSource, inventory
from scripts.p3_public_runtime import REGISTRATIONS
from scripts.p4_oq9_p3_protection import RUNTIME, digest_rows, historical_manifest, write_new

MAX_ROWS = 1_000_000
SAMPLE = "aapl-2025"


def selection(name: str, doc_id: uuid.UUID) -> sql.Composable:
    """文档及其全部关联行；全局字典/主体保留，未知表拒绝，不猜外键。"""
    tables = sql.SQL("SELECT table_id FROM public.tables WHERE doc_id={}").format(
        sql.Literal(doc_id)
    )
    cells = sql.SQL("SELECT cell_id FROM public.table_cells WHERE table_id IN ({})").format(tables)
    filters: dict[str, sql.Composable] = {
        "documents": sql.SQL("doc_id={}").format(sql.Literal(doc_id)),
        "pages": sql.SQL("doc_id={}").format(sql.Literal(doc_id)),
        "blocks": sql.SQL("doc_id={}").format(sql.Literal(doc_id)),
        "tables": sql.SQL("doc_id={}").format(sql.Literal(doc_id)),
        "chunks": sql.SQL("doc_id={}").format(sql.Literal(doc_id)),
        "table_cells": sql.SQL("table_id IN ({})").format(tables),
        "facts": sql.SQL("source_cell_id IN ({})").format(cells),
        "fact_gaps": sql.SQL("document_id={}").format(sql.Literal(doc_id)),
        "chunk_embeddings": sql.SQL(
            "chunk_id IN (SELECT chunk_id FROM public.chunks WHERE doc_id={})"
        ).format(sql.Literal(doc_id)),
        "ingest_jobs": sql.SQL("doc_id={}").format(sql.Literal(doc_id)),
        "ingest_events": sql.SQL(
            "job_id IN (SELECT job_id FROM public.ingest_jobs WHERE doc_id={})"
        ).format(sql.Literal(doc_id)),
        "entities": sql.SQL("true"),
        "metric_dict": sql.SQL("true"),
        "concept_map": sql.SQL("true"),
        # 当前冻结清单中为空；拒绝静默纳入以后出现的跨文档内容/动态配置。
        "xbrl_facts": sql.SQL("false"),
        "dynamic_config": sql.SQL("false"),
        "alembic_version": sql.SQL("true"),
    }
    if name not in filters:
        raise ValueError("unregistered_copy_table")
    return sql.SQL("SELECT * FROM public.{} WHERE {}").format(sql.Identifier(name), filters[name])


def fingerprint(conn: psycopg.Connection[dict[str, Any]], query: sql.Composable) -> dict[str, Any]:
    statement = sql.SQL(
        "SELECT digest FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') "
        'AS digest FROM ({}) t LIMIT {}) h ORDER BY digest COLLATE "C"'
    ).format(query, sql.Literal(MAX_ROWS + 1))
    with conn.cursor(name="p4_reader_fingerprint") as cursor:
        cursor.itersize = 10000
        cursor.execute(statement)
        return digest_rows((r["digest"] for r in cursor), MAX_ROWS)


def ordered_tables(conn: psycopg.Connection[dict[str, Any]]) -> list[str]:
    names = {
        r["tablename"]
        for r in conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"
        ).fetchall()
    }
    # 与显式选择器对照，避免新增业务表被忽略或未经批准复制。
    for name in names:
        selection(name, uuid.UUID(int=1))
    edges = conn.execute(
        "SELECT child.relname AS child,parent.relname AS parent FROM pg_constraint k "
        "JOIN pg_class child ON child.oid=k.conrelid "
        "JOIN pg_class parent ON parent.oid=k.confrelid "
        "JOIN pg_namespace n ON n.oid=child.relnamespace WHERE k.contype='f' AND n.nspname='public'"
    ).fetchall()
    result = []
    while names:
        ready = sorted(
            name
            for name in names
            if not any(
                e["child"] == name and e["parent"] in names and e["parent"] != name for e in edges
            )
        )
        if not ready:
            raise ValueError("copy_foreign_key_cycle")
        result.extend(ready)
        names.difference_update(ready)
    return result


def require_new_target(url: URL, database: str) -> None:
    if (
        not re.fullmatch(r"fintrace_p4_reader_[0-9a-f]{16}", database)
        or database in {r.target[2] for r in REGISTRATIONS.values()}
        or (url.host, url.port, url.database) != (*RUNTIME.target[:2], database)
    ):
        raise ValueError("copy_target_outside_owned_database")


def migrate(target: URL, database: str) -> None:
    require_new_target(target, database)
    engine = create_engine(target.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as conn:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, RUNTIME.revision)
    finally:
        engine.dispose()


async def reader_binding(dsn: str) -> EnvironmentBinding:
    engine = create_async_engine(
        dsn,
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    try:
        observed = await snapshot_environment(
            async_sessionmaker(engine, expire_on_commit=False),
            schema_name="public",
            forbidden_databases=[r.target[2] for r in REGISTRATIONS.values()],
            max_rows_per_table=MAX_ROWS,
        )
        return EnvironmentBinding(
            **observed,
            forbidden_databases=[r.target[2] for r in REGISTRATIONS.values()],
            max_rows_per_table=MAX_ROWS,
        )
    finally:
        await engine.dispose()


def copy_data(
    source: psycopg.Connection[dict[str, Any]],
    target: URL,
    database: str,
    doc_id: uuid.UUID,
    out: Path,
) -> dict[str, Any]:
    require_new_target(target, database)
    names = ordered_tables(source)
    observations = {}
    with psycopg.connect(
        target.render_as_string(hide_password=False), row_factory=dict_row
    ) as dest:
        if dest.execute("SELECT current_database() AS name").fetchone() != {"name": database}:
            raise ValueError("copy_actual_target_mismatch")
        # 仅新建库的迁移种子；源连接从不运行 DML，复制不修改已存在的目标。
        dest.execute(
            sql.SQL("TRUNCATE {} CASCADE").format(
                sql.SQL(",").join(
                    sql.Identifier("public", name) for name in names if name != "alembic_version"
                )
            )
        )
        for name in names:
            query = selection(name, doc_id)
            expected = fingerprint(source, query)
            if name != "alembic_version":
                columns = [
                    r["attname"]
                    for r in source.execute(
                        "SELECT a.attname FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid "
                        "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' "
                        "AND c.relname=%s AND a.attnum>0 AND NOT a.attisdropped "
                        "AND a.attgenerated='' ORDER BY a.attnum",
                        (name,),
                    ).fetchall()
                ]
                column_sql = sql.SQL(",").join(map(sql.Identifier, columns))
                export = sql.SQL(
                    "COPY (SELECT {} FROM ({}) selected) TO STDOUT (FORMAT BINARY)"
                ).format(column_sql, query)
                load = sql.SQL("COPY public.{} ({}) FROM STDIN (FORMAT BINARY)").format(
                    sql.Identifier(name), column_sql
                )
                with source.cursor().copy(export) as src, dest.cursor().copy(load) as dst:
                    for data in src:
                        dst.write(data)
            actual = fingerprint(
                dest, sql.SQL("SELECT * FROM public.{}").format(sql.Identifier(name))
            )
            observations[name] = {
                "source": expected,
                "target": actual,
                "matched": actual == expected,
            }
            if actual != expected:
                write_new(out / "copy-mismatch.json", observations)
                raise ValueError("copied_rows_or_generated_fts_changed")
            print(f"copied {name}: {actual['rows']}", flush=True)
    return observations


def development_source(sample: str, *, include_dev: bool = False) -> PublicSource:
    """仅选择已登记且已消费的公开来源；Dev 需显式启用，不读取 Holdout 正文。"""
    sources, _ = inventory()
    allowed = {"train", "dev"} if include_dev else {"train"}
    candidates = [
        s
        for s in sources
        if s.document.document_id == sample
        and s.document.split in allowed
        and s.document.exposure == "seen"
    ]
    if len(candidates) != 1:
        raise ValueError("approved_public_train_source_missing")
    return candidates[0]


def prepare(out: Path, sample: str = SAMPLE, *, include_dev: bool = False) -> dict[str, Any]:
    chosen = development_source(sample, include_dev=include_dev).document
    history = historical_manifest()
    read_dsn = dotenv_values(ROOT / RUNTIME.private_directory / "runtime.env").get(
        "FINTRACE_P3_READ_DATABASE_URL"
    )
    if not read_dsn:
        raise ValueError("registered_source_reader_missing")
    RUNTIME.validate(read_dsn, "reader")
    raw_admin = dotenv_values(ROOT / RUNTIME.private_directory / "instance.env").get(
        "FINTRACE_MIGRATION_DATABASE_URL"
    )
    if not raw_admin:
        raise ValueError("registered_copy_admin_missing")
    admin = make_url(raw_admin).set(drivername="postgresql")
    if (admin.host, admin.port, admin.database, admin.username) != (
        *RUNTIME.target,
        "fintrace_eval",
    ):
        raise ValueError("registered_copy_admin_identity_mismatch")
    maintenance = admin.set(database="postgres")
    token = uuid.uuid4().hex[:16]
    database = "fintrace_p4_reader_" + token
    role = "p4_reader_ro_" + token
    target = admin.set(database=database)
    require_new_target(target, database)
    out.mkdir(parents=True, exist_ok=False)
    private = ROOT / "backend/var/p4-reader" / token
    private.mkdir(parents=True, exist_ok=False)
    write_new(
        out / "owned-target.json",
        {"database": database, "role": role, "host": admin.host, "port": admin.port},
    )
    with psycopg.connect(
        make_url(read_dsn).set(drivername="postgresql").render_as_string(hide_password=False),
        row_factory=dict_row,
        options="-c default_transaction_read_only=on -c statement_timeout=180000",
    ) as source:
        source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        actual_identity = source.execute(
            "SELECT current_database() AS db,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if actual_identity != {"db": RUNTIME.target[2], "role": RUNTIME.reader, "readonly": "on"}:
            raise ValueError("source_actual_identity_mismatch")
        row = source.execute(
            "SELECT doc_id FROM public.documents WHERE file_hash=%s", (chosen.source_sha256,)
        ).fetchone()
        if not row:
            raise ValueError("registered_source_bytes_not_in_v4")
        doc_id = row["doc_id"]
        for name in ("xbrl_facts", "dynamic_config"):
            count_row = source.execute(
                sql.SQL("SELECT count(*) AS count FROM public.{}").format(sql.Identifier(name))
            ).fetchone()
            if count_row is None or count_row["count"]:
                raise ValueError("unsupported_nonempty_global_copy_table")
        locale = source.execute(
            "SELECT datcollate,datctype FROM pg_database WHERE datname=current_database()"
        ).fetchone()
        if locale is None:
            raise ValueError("source_locale_missing")
        with psycopg.connect(
            maintenance.render_as_string(hide_password=False), autocommit=True
        ) as admin_conn:
            if (
                admin_conn.execute(
                    "SELECT 1 FROM pg_database WHERE datname=%s", (database,)
                ).fetchone()
                or admin_conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone()
            ):
                raise ValueError("copy_target_already_exists")
            admin_conn.execute(
                sql.SQL(
                    "CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8' "
                    "LC_COLLATE {} LC_CTYPE {}"
                ).format(
                    sql.Identifier(database),
                    sql.Literal(locale["datcollate"]),
                    sql.Literal(locale["datctype"]),
                )
            )
        migrate(target, database)
        observations = copy_data(source, target, database, doc_id, out)
    password = secrets.token_urlsafe(40)
    reader = target.set(drivername="postgresql+asyncpg", username=role, password=password)
    (private / "runtime.pending.env").write_text(
        "FINTRACE_RUNS_RETRIEVAL_DATABASE_URL='"
        + reader.render_as_string(hide_password=False)
        + "'\n",
        encoding="utf-8",
    )
    with psycopg.connect(target.render_as_string(hide_password=False)) as conn:
        require_new_target(target, database)
        grants: list[sql.SQL | sql.Composed] = [
            sql.SQL(
                "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            ).format(sql.Identifier(role), sql.Literal(password)),
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(database)),
            sql.SQL("REVOKE ALL ON SCHEMA public,fts FROM PUBLIC"),
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database), sql.Identifier(role)
            ),
            sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(role)),
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(
                sql.Identifier(role)
            ),
            sql.SQL("GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA fts TO {}").format(
                sql.Identifier(role)
            ),
            sql.SQL("ALTER ROLE {} SET default_transaction_read_only=on").format(
                sql.Identifier(role)
            ),
        ]
        for statement in grants:
            conn.execute(statement)
    binding = asyncio.run(reader_binding(reader.render_as_string(hide_password=False)))
    write_new(out / "reader-binding.json", binding.model_dump(mode="json"))
    (private / "runtime.pending.env").rename(private / "runtime.env")
    profiles = {}
    evidence = json.loads(
        (
            ROOT / "docs/implementation/2026-10-17-p4-supplier-audit-evidence-v2/audit.json"
        ).read_bytes()
    )
    for kind, model, usage in [
        ("embedding", "BAAI/bge-m3", "embedding-usage-v1"),
        ("rerank", "Qwen/Qwen3-Reranker-8B", "rerank-meta-v1"),
    ]:
        profiles[kind] = ProviderProfile.model_validate(
            {
                "provider": "siliconflow",
                "base_url": "https://api.siliconflow.cn/v1",
                "kind": kind,
                "model": model,
                "usage_schema": usage,
                "tokens_per_input": 8192 if kind == "embedding" else 0,
                "max_attempts": 1,
                "verified": False,
                "evidence_url": evidence["sources"][kind]["url"],
                "evidence_sha256": evidence["sources"][kind]["sha256"],
            }
        )
    profile_drafts = {name: profile.model_dump(mode="json") for name, profile in profiles.items()}
    # 未知上界保留 null；草案使用独立 schema，不生成可执行的零上界能力。
    profile_drafts["rerank"]["tokens_per_input"] = None
    manifest = {
        "schema_version": "p4-retrieval-draft-v1",
        "is_runtime_manifest": False,
        "parser_version": history["corpus"]["production_versions"]["parser_version"],
        "allowed_doc_ids": [str(doc_id)],
        "reader": binding.model_dump(mode="json"),
        **profile_drafts,
    }
    write_new(out / "retrieval-manifest.draft.json", manifest)
    result = {
        "schema_version": "p4-reader-copy-v1",
        "source_runtime": RUNTIME.describe(),
        "source_document": sample,
        "source_split": chosen.split,
        "source_sha256": chosen.source_sha256,
        "doc_id": str(doc_id),
        "database": database,
        "reader_role": role,
        "credentials_file": (private / "runtime.env").relative_to(ROOT).as_posix(),
        "tables": observations,
        "copy_matches": all(x["matched"] for x in observations.values()),
        "ready_for_readonly_preflight": True,
        "real_provider_enabled": False,
        "model_api_calls": 0,
        "private_holdout_read": False,
    }
    write_new(out / "copy.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sample", default=SAMPLE)
    parser.add_argument("--include-dev", action="store_true", help="允许已登记且已消费的公开 Dev")
    args = parser.parse_args()
    try:
        result = prepare(args.out, args.sample, include_dev=args.include_dev)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (psycopg.Error, OSError, ValueError, KeyError) as exc:
        reason = str(exc) if re.fullmatch(r"[a-z_]+", str(exc)) else None
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "reason": reason,
                    "sqlstate": getattr(exc, "sqlstate", None),
                }
            )
        )
        raise SystemExit(1) from None

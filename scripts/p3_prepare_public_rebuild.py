"""建立已批准的新公开数据库和独立角色；仅迁移新空库，不接管已有目标。"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from scripts.p3_gold_contract import content_sha256
from scripts.p3_public_corpus import TABLES
from scripts.p3_public_runtime import PublicRuntime, rebuild_runtime, registered
from scripts.p3_split_gold import write_new

REBUILD = rebuild_runtime(os.environ.get("FINTRACE_P3_REBUILD_RUNTIME", "public-v2-20261011"))
LEGACY = registered("legacy-v1")
WRITE_TABLES = {*TABLES, "ingest_jobs", "ingest_events"}


def validate_admin(dsn: str, *, new: bool, runtime: PublicRuntime = REBUILD) -> None:
    url = make_url(dsn)
    rebuild_runtime(runtime.name)
    if (url.host, url.port, url.database) != (runtime.target if new else LEGACY.target):
        raise ValueError("rebuild_admin_target_not_registered")
    if url.username != "fintrace_eval":
        raise ValueError("rebuild_admin_role_not_registered")


def migration_hashes() -> dict[str, str]:
    directory = ROOT / "backend/migrations"
    return {
        p.relative_to(ROOT).as_posix(): content_sha256(p.read_bytes())
        for p in sorted(directory.rglob("*.py"))
    }


def prepare(output: Path, *, apply: bool) -> dict[str, Any]:
    values = dotenv_values(ROOT / LEGACY.private_directory / "instance.env")
    dsn = values["FINTRACE_MIGRATION_DATABASE_URL"]
    if not dsn:
        raise ValueError("rebuild_admin_credentials_missing")
    validate_admin(dsn, new=False)
    admin = make_url(dsn).set(drivername="postgresql")
    with psycopg.connect(
        admin.render_as_string(hide_password=False), autocommit=True, connect_timeout=10
    ) as conn:
        identity = conn.execute(
            "SELECT current_database(),current_user,rolsuper,rolcreatedb,rolcreaterole "
            "FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if identity != (LEGACY.target[2], "fintrace_eval", True, True, True):
            raise ValueError("rebuild_admin_capability_mismatch")
        existing = conn.execute(
            "SELECT datname FROM pg_database WHERE datname=%s", (REBUILD.target[2],)
        ).fetchall()
        roles = conn.execute(
            "SELECT rolname FROM pg_roles WHERE rolname IN (%s,%s)",
            (REBUILD.writer, REBUILD.reader),
        ).fetchall()
        if existing or roles:
            raise ValueError("rebuild_target_already_exists_never_take_over")
        result: dict[str, Any] = {
            "status": "public_rebuild_target_planned",
            "runtime": REBUILD.describe(),
            "legacy_target_preserved": list(LEGACY.target),
            "shared_development_database_migrated": False,
            "private_holdout_read": False,
            "formal_acceptance": False,
        }
        if not apply:
            write_new(output / "plan.json", result)
            return result
        private = ROOT / REBUILD.private_directory
        private.mkdir(parents=True, exist_ok=False)
        new_admin = admin.set(database=REBUILD.target[2])
        validate_admin(new_admin.render_as_string(hide_password=False), new=True)
        credentials = {
            "FINTRACE_P3_INGEST_DATABASE_URL": new_admin.set(
                drivername="postgresql+asyncpg",
                username=REBUILD.writer,
                password=secrets.token_urlsafe(40),
            ).render_as_string(hide_password=False),
            "FINTRACE_P3_READ_DATABASE_URL": new_admin.set(
                drivername="postgresql+asyncpg",
                username=REBUILD.reader,
                password=secrets.token_urlsafe(40),
            ).render_as_string(hide_password=False),
        }
        pending = private / "runtime.pending.env"
        pending.write_bytes("".join(f"{k}='{v}'\n" for k, v in credentials.items()).encode())
        hashes = migration_hashes()
        conn.execute(
            sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0 ENCODING 'UTF8'").format(
                sql.Identifier(REBUILD.target[2]), sql.Identifier("fintrace_eval")
            )
        )
    engine = create_engine(new_admin.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as connection:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = connection
            command.upgrade(config, REBUILD.revision)
    finally:
        engine.dispose()
    if migration_hashes() != hashes:
        raise ValueError("rebuild_migration_code_changed")
    with psycopg.connect(
        new_admin.render_as_string(hide_password=False), connect_timeout=10
    ) as conn:
        conn.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(REBUILD.target[2])
            )
        )
        conn.execute("REVOKE ALL ON SCHEMA public,fts FROM PUBLIC")
        privileges = []
        for role, key in (
            (REBUILD.writer, "FINTRACE_P3_INGEST_DATABASE_URL"),
            (REBUILD.reader, "FINTRACE_P3_READ_DATABASE_URL"),
        ):
            conn.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(role), sql.Literal(make_url(credentials[key]).password))
            )
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(REBUILD.target[2]), sql.Identifier(role)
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
            conn.execute(
                sql.SQL("GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA fts TO {}").format(
                    sql.Identifier(role)
                )
            )
            if role == REBUILD.reader:
                conn.execute(
                    sql.SQL(
                        "ALTER ROLE {} IN DATABASE {} SET default_transaction_read_only=on"
                    ).format(sql.Identifier(role), sql.Identifier(REBUILD.target[2]))
                )
            else:
                tables = conn.execute(
                    "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                    "AND tablename <> 'alembic_version' ORDER BY tablename"
                ).fetchall()
                for (table,) in tables:
                    if table not in WRITE_TABLES:
                        continue
                    conn.execute(
                        sql.SQL("GRANT INSERT,UPDATE,DELETE ON public.{} TO {}").format(
                            sql.Identifier(table), sql.Identifier(role)
                        )
                    )
                conn.execute(
                    sql.SQL("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                        sql.Identifier(role)
                    )
                )
            privileges.append(role)
        revision = conn.execute("SELECT version_num FROM alembic_version").fetchall()
        if revision != [(REBUILD.revision,)]:
            raise ValueError("rebuild_actual_revision_mismatch")
        conn.commit()
    pending.rename(private / "runtime.env")
    instance = {
        "FINTRACE_MIGRATION_DATABASE_URL": new_admin.set(
            drivername="postgresql+psycopg"
        ).render_as_string(hide_password=False)
    }
    (private / "instance.env").write_bytes(
        "".join(f"{k}='{v}'\n" for k, v in instance.items()).encode()
    )
    states = []
    for role, key in zip(privileges, credentials, strict=True):
        REBUILD.validate(credentials[key], "writer" if role == REBUILD.writer else "reader")
        url = make_url(credentials[key]).set(drivername="postgresql")
        with psycopg.connect(url.render_as_string(hide_password=False), connect_timeout=10) as conn:
            row = conn.execute(
                "SELECT current_database(),current_user,current_setting('transaction_read_only'),"
                "rolsuper,rolcreatedb,rolcreaterole,rolbypassrls "
                "FROM pg_roles WHERE rolname=current_user"
            ).fetchone()
            rights = conn.execute(
                "SELECT has_table_privilege(current_user,'documents','INSERT'),"
                "has_table_privilege(current_user,'alembic_version','UPDATE'),"
                "has_schema_privilege(current_user,'public','CREATE')"
            ).fetchone()
            readonly = "on" if role == REBUILD.reader else "off"
            if row != (REBUILD.target[2], role, readonly, False, False, False, False):
                raise ValueError("rebuild_actual_role_state_mismatch")
            if rights != (role == REBUILD.writer, False, False):
                raise ValueError("rebuild_actual_role_privileges_mismatch")
            states.append({"role": role, "state": list(row), "privileges": list(rights)})
    result.update(
        status="public_rebuild_target_ready",
        roles=states,
        migration_code_files=hashes,
        migrated_database=REBUILD.target[2],
    )
    write_new(output / "setup.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        result = prepare(args.output, apply=args.apply)
    except Exception as exc:  # noqa: BLE001 — 数据库异常仅回显类型，凭证保留在忽略目录。
        print(
            json.dumps({"status": "public_rebuild_setup_failed", "error_type": type(exc).__name__})
        )
        return 1
    print(json.dumps({"status": result["status"], "runtime": result["runtime"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

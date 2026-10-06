"""为已登记 Train/Dev 评测库建立非超级用户运行角色，凭证只进忽略目录。"""

from __future__ import annotations

import argparse
import json
import secrets
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
TARGET = ("192.168.100.128", 15432, "fintrace_eval")
WRITER = "fintrace_eval_ingest"
READER = "fintrace_eval_readonly"
WRITE_TABLES = (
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
    "ingest_jobs",
    "ingest_events",
)


def validate_target(dsn: str) -> None:
    url = make_url(dsn)
    if (url.host, url.port, url.database) != TARGET:
        raise ValueError("拒绝非登记 Train/Dev 目标；不回落开发库")


def prepare_roles(*, apply: bool, output: Path) -> dict:
    private = ROOT / "backend/var/p3-eval"
    values = dotenv_values(private / "instance.env")
    url = make_url(values["FINTRACE_MIGRATION_DATABASE_URL"])
    validate_target(str(url))
    admin_dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
    credentials_path = private / "runtime.env"
    saved = dotenv_values(credentials_path) if credentials_path.exists() else {}
    with psycopg.connect(admin_dsn, connect_timeout=10) as conn:
        existing = {
            row[0]
            for row in conn.execute(
                "SELECT rolname FROM pg_roles WHERE rolname IN (%s,%s)", (WRITER, READER)
            )
        }
        if not apply:
            return {
                "status": "plan",
                "existing": sorted(existing),
                "roles": [WRITER, READER],
                "holdout_isolation_complete": False,
            }
        if existing and not saved:
            raise ValueError("同名角色已有且无本阶段凭证记录；不接管或轮换既有角色")
        role_urls = {}
        for role, key in (
            (WRITER, "FINTRACE_P3_INGEST_DATABASE_URL"),
            (READER, "FINTRACE_P3_READ_DATABASE_URL"),
        ):
            if role in existing:
                if key not in saved:
                    raise ValueError("运行凭证缺失；不自动重置密码")
                role_urls[key] = saved[key]
                continue
            password = secrets.token_urlsafe(40)
            conn.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            role_urls[key] = url.set(
                drivername="postgresql+asyncpg", username=role, password=password
            ).render_as_string(hide_password=False)
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(TARGET[2]), sql.Identifier(role)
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
            if role == READER:
                conn.execute(
                    sql.SQL(
                        "ALTER ROLE {} IN DATABASE {} SET default_transaction_read_only=on"
                    ).format(sql.Identifier(role), sql.Identifier(TARGET[2]))
                )
            else:
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public'"
                    )
                }
                for table in WRITE_TABLES:
                    if table in tables:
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
        credentials_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = credentials_path.with_suffix(".pending")
        temporary.write_bytes(
            "".join(f"{key}='{value}'\n" for key, value in role_urls.items()).encode()
        )
        conn.commit()
        temporary.replace(credentials_path)
    results = []
    for role, key in (
        (WRITER, "FINTRACE_P3_INGEST_DATABASE_URL"),
        (READER, "FINTRACE_P3_READ_DATABASE_URL"),
    ):
        dsn = (
            make_url(role_urls[key])
            .set(drivername="postgresql")
            .render_as_string(hide_password=False)
        )
        with psycopg.connect(dsn, connect_timeout=10) as conn:
            state = conn.execute(
                "SELECT current_user, current_database(), "
                "current_setting('transaction_read_only'), "
                "rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user"
            ).fetchone()
            privileges = conn.execute(
                "SELECT has_table_privilege(current_user,'documents','SELECT'),"
                "has_table_privilege(current_user,'documents','INSERT'),"
                "has_table_privilege(current_user,'alembic_version','UPDATE'),"
                "has_schema_privilege(current_user,'public','CREATE')"
            ).fetchone()
            results.append(
                {
                    "role": role,
                    "identity": list(state),
                    "privileges": {
                        "documents_select": privileges[0],
                        "documents_insert": privileges[1],
                        "migration_update": privileges[2],
                        "schema_create": privileges[3],
                    },
                }
            )
            if (
                state[0] != role
                or state[1] != TARGET[2]
                or any(state[3:])
                or privileges[2]
                or privileges[3]
            ):
                raise ValueError("运行角色拥有越界权限")
            if privileges[1] != (role == WRITER):
                raise ValueError("读写权限与登记角色不符")
            if role == READER:
                conn.rollback()
                conn.execute("SET TRANSACTION READ WRITE")
                try:
                    conn.execute("INSERT INTO documents DEFAULT VALUES")
                except psycopg.errors.InsufficientPrivilege:
                    conn.rollback()
                    results[-1]["write_denied_with_readonly_disabled"] = True
                else:
                    conn.rollback()
                    raise ValueError("只读角色实际写入未被拒绝")
    result = {
        "status": "runtime_roles_ready",
        "roles": results,
        "credentials": "backend/var/p3-eval/runtime.env (git ignored)",
        "holdout_owner": "project_owner",
        "holdout_host": TARGET[0],
        "holdout_isolation_complete": False,
        "holdout_boundary": "separate_owner_only_container_and_volume;not_same_database_superuser",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = prepare_roles(apply=args.apply, output=args.output)
    except (OSError, ValueError, psycopg.Error) as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

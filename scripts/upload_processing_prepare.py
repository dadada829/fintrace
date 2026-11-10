"""为上传产品化验收登记新库及独立 writer/reader，凭据仅写 backend/var。"""

from __future__ import annotations

import json
import secrets
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings


def main() -> None:
    private = ROOT / "backend/var/upload-processing-20261027/final"
    private.mkdir(exist_ok=True, parents=True)
    if (private / "resources.json").exists():
        raise ValueError("本批资源已登记，不重建；后续测试复用显式登记目标")
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if admin.database != "postgres":
        raise ValueError("维护连接必须显式指向 postgres，不借用冻结业务库")
    suffix = uuid.uuid4().hex[:12]
    database = "fintrace_upload_index_" + suffix
    target = admin.set(database=database)
    # 先保存计划，初始化中断不悄悄换库。
    plan = private / "plan.json"
    with plan.open("x", encoding="utf-8") as stream:
        json.dump({"database": database, "host": admin.host, "port": admin.port}, stream)
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database))
        )
    engine = create_engine(target.set(drivername="postgresql+psycopg"), hide_parameters=True)
    try:
        with engine.begin() as conn:
            cfg = Config(str(ROOT / "backend/alembic.ini"))
            cfg.set_main_option("script_location", str(ROOT / "backend/migrations"))
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
    finally:
        engine.dispose()
    resources = {
        "database": database,
        "admin_url": target.set(drivername="postgresql+psycopg").render_as_string(
            hide_password=False
        ),
    }
    with psycopg.connect(target.render_as_string(hide_password=False)) as conn:
        conn.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(database))
        )
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for kind in ("app", "reader"):
            role = "ft_index_" + kind + "_" + suffix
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
            rights = "SELECT,INSERT,UPDATE,DELETE" if kind == "app" else "SELECT"
            conn.execute(
                sql.SQL("GRANT " + rights + " ON ALL TABLES IN SCHEMA public TO {}").format(
                    sql.Identifier(role)
                )
            )
            conn.execute(
                sql.SQL("GRANT SELECT ON fts.bm25_stats_v1, fts.bm25_chunk_v1 TO {}").format(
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
    with (private / "resources.json").open("x", encoding="utf-8") as stream:
        json.dump(resources, stream)
    print(json.dumps({"database": database, "migration": "head", "roles": 2}))


if __name__ == "__main__":
    main()

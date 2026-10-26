"""准备独立业务登记库及有限角色；维护凭证不进入工程目录。"""

# 固定代码根须先进入模块路径；标准输出仅报告不含凭证的阶段状态。
# ruff: noqa: E402, T201

from __future__ import annotations

import secrets
import sys
from pathlib import Path
from uuid import uuid4

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[3] / "backend"),
    str(Path(__file__).resolve().parents[3]),
]
import psycopg
from alembic import command
from alembic.config import Config
from common import BASE, OWNER_SID, PRIVATE, ROOT, actor, load, plan, save
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings


def prepare():
    if actor()["sid"] != OWNER_SID:
        raise ValueError("仅负责人准备维护资源")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if (admin.host, admin.port, admin.database) != ("192.168.100.128", 5432, "postgres"):
        raise ValueError("维护连接不是已登记 postgres")
    if (BASE / "database-ready.json").exists():
        if not (PRIVATE / "ready.json").exists():
            raise ValueError("准备完成记录不完整，先核对资源")
        return
    if (PRIVATE / "created.json").exists():
        raise ValueError("初始化曾中断，须核对原库，禁止重建或另换目标")
    if not (BASE / "environment-plan.json").exists():
        token = uuid4().hex[:16]
        save(
            BASE / "environment-plan.json",
            {
                "host": admin.host,
                "port": admin.port,
                "database": "fintrace_p5_r12_run_" + token,
                "writer_role": "p5_r12_wr_" + token,
                "reader_role": "p5_r12_ro_" + token,
                "purpose": "Chevron R12 frozen-input registration and deterministic rule only",
            },
        )
    expected = plan()
    with psycopg.connect(
        admin.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        if connection.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (expected["database"],)
        ).fetchone():
            raise ValueError("目标已存在但未签收，不覆盖")
        connection.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(expected["database"])
            )
        )
    save(PRIVATE / "created.json", {"database": expected["database"]})
    destination = admin.set(database=expected["database"])
    engine = create_engine(destination.set(drivername="postgresql+psycopg"), hide_parameters=True)
    try:
        with engine.begin() as connection:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    credentials = {}
    with psycopg.connect(destination.render_as_string(hide_password=False)) as connection:
        connection.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(expected["database"])
            )
        )
        connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for kind in ("writer", "reader"):
            role, password = expected[f"{kind}_role"], secrets.token_urlsafe(40)
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION PASSWORD {}"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            connection.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(expected["database"]), sql.Identifier(role)
                )
            )
            connection.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role))
            )
            privileges = "SELECT,INSERT" if kind == "writer" else "SELECT"
            connection.execute(
                sql.SQL("GRANT " + privileges + " ON public.diligence_inputs TO {}").format(
                    sql.Identifier(role)
                )
            )
            if kind == "reader":
                connection.execute(
                    sql.SQL("ALTER ROLE {} SET default_transaction_read_only='on'").format(
                        sql.Identifier(role)
                    )
                )
            credentials[kind] = destination.set(
                drivername="postgresql+asyncpg", username=role, password=password
            )
        revisions = [r[0] for r in connection.execute("SELECT version_num FROM alembic_version")]
    for kind, value in credentials.items():
        with (PRIVATE / f"{kind}.env").open("xb") as stream:
            stream.write(
                ("DATABASE_URL='" + value.render_as_string(hide_password=False) + "'\n").encode()
            )
    source_private = ROOT / "backend/var/p5-r09-chevron-admission-20261025/reader.env"
    with (PRIVATE / "source.env").open("xb") as stream:
        stream.write(source_private.read_bytes())
    save(
        BASE / "database-ready.json",
        {
            "database": expected["database"],
            "migration_revisions": revisions,
            "source_database_preserved": True,
            "source_writer_copied": False,
            "maintenance_credentials_copied": False,
            "writer_table_privileges": {"diligence_inputs": ["SELECT", "INSERT"]},
            "reader_table_privileges": {"diligence_inputs": ["SELECT"]},
        },
    )
    save(PRIVATE / "ready.json", load(BASE / "database-ready.json"))
    print("独立 R12 登记库及限权角色准备完成；维护凭证未复制")


if __name__ == "__main__":
    prepare()

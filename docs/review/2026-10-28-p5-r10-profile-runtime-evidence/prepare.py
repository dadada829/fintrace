"""负责人为画像来源登记新库及执行包；维护凭证不进入工程包。"""

# ruff: noqa: E402, T201
from __future__ import annotations

import hashlib
import json
import secrets
import sys
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/p5-r10-profile-runtime-20261028"
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("本批登记文件变化，先复核已有目标")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)


def initialize():
    if (PRIVATE / "runtime-resources.json").exists():
        return
    if (BASE / "environment-plan.json").exists():
        raise ValueError("本批已部分准备，不自动创建其他目标")
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if (admin.host, admin.port, admin.database) != ("192.168.100.128", 5432, "postgres"):
        raise ValueError("维护连接不是登记的postgres入口")
    suffix = uuid.uuid4().hex[:12]
    database = "fintrace_p5_profile_sources_" + suffix
    target = admin.set(database=database)
    roles = {kind: "p5_ps_" + kind + "_" + suffix for kind in ("app", "reader")}
    plan = {
        "database": database,
        "host": admin.host,
        "port": admin.port,
        **roles,
        "purpose": "new_development_profile_source_registry_no_fact_production",
    }
    save(BASE / "environment-plan.json", plan)
    with psycopg.connect(
        admin.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        connection.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(database))
        )
    engine = create_engine(target.set(drivername="postgresql+psycopg"), hide_parameters=True)
    try:
        with engine.begin() as connection:
            cfg = Config(str(ROOT / "backend/alembic.ini"))
            cfg.set_main_option("script_location", str(ROOT / "backend/migrations"))
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
    finally:
        engine.dispose()
    resources = {"database": database}
    with psycopg.connect(target.render_as_string(hide_password=False)) as connection:
        connection.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(database))
        )
        connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for kind, role in roles.items():
            password = secrets.token_urlsafe(40)
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            connection.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(database), sql.Identifier(role)
                )
            )
            connection.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(role))
            )
            rights = "SELECT,INSERT,UPDATE,DELETE" if kind == "app" else "SELECT"
            connection.execute(
                sql.SQL("GRANT " + rights + " ON ALL TABLES IN SCHEMA public TO {}").format(
                    sql.Identifier(role)
                )
            )
            if kind == "reader":
                connection.execute(
                    sql.SQL("ALTER ROLE {} SET default_transaction_read_only=on").format(
                        sql.Identifier(role)
                    )
                )
            resources[kind + "_role"] = role
            resources[kind + "_url"] = target.set(
                drivername="postgresql+asyncpg", username=role, password=password
            ).render_as_string(hide_password=False)
    save(PRIVATE / "runtime-resources.json", resources)


def package():
    plan = json.loads((BASE / "source-plan.json").read_bytes())
    files = set((ROOT / "backend/app").rglob("*.py"))
    files.update(
        (BASE / name)
        for name in (
            "runtime.py",
            "source-plan.json",
            "environment-plan.json",
            "launch-engineering.ps1",
            "bootstrap-engineering.ps1",
        )
    )
    files.update((ROOT / row["archive"]) for row in plan["sources"])
    files.add(ROOT / "backend/pyproject.toml")
    files.add(ROOT / "backend/uv.lock")
    manifest = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(files)
    }
    save(BASE / "package-manifest.json", manifest)
    archive = PRIVATE / "runtime-package.zip"
    if not archive.exists():
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as target:
            for relative in manifest:
                target.write(ROOT / relative, relative)
    print(
        json.dumps(
            {
                "database": json.loads((BASE / "environment-plan.json").read_bytes())["database"],
                "package_files": len(manifest),
                "source_count": len(plan["sources"]),
                "engineering_execution_started": False,
            }
        )
    )


if __name__ == "__main__":
    initialize()
    package()

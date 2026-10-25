"""负责人侧建立专用开发库和独立代码包；维护连接不会复制到工程目录。"""

# 固定项目目录须先加入模块路径，再导入应用。
# ruff: noqa: E402

from __future__ import annotations

import argparse
import json
import runpy
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
STAGE = Path("D:/fintrace-engineering/p5-r10-admission-20261025/execution")
PYTHON = Path("D:/fintrace-engineering/backend/.venv/Scripts/python.exe")
sys.path[:0] = [str(BASE), str(ROOT), str(ROOT / "backend")]

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from scripts.p3_public_corpus import inventory
from source import PRIVATE, actor, encoded, plan, sha, write_new
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings


def initialize():
    if actor()["sid"].endswith("-1011"):
        raise ValueError("工程账户不接触维护连接")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    sources = json.loads(
        (ROOT / "docs/review/2026-10-24-p5-r10-source-completion/sources.json").read_bytes()
    )
    source = next(s for s in sources if s["source_id"] == "rbrk-annual")
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    if source["entity_key"] in protected:
        raise ValueError("保护主体禁止读取或摄取")
    native = json.loads(
        (ROOT / "docs/review/2026-10-24-p2-pdf-monetary-input/results.json").read_bytes()
    )
    prior = runpy.run_path(str(ROOT / "docs/review/2026-10-24-p2-pdf-monetary-input/verify.py"))
    if native["bindings"] != prior["bindings"]():
        raise ValueError("已验原件候选与当前运行实现不一致")
    prior["validate"](native)
    expected = next(r for r in native["records"] if r["ticker"] == "RBRK")[
        "exact_current_candidates"
    ]
    write_new(
        BASE / "source-spec.json",
        encoded(
            {
                "source": source,
                "expected": expected,
                "native_probe_sha256": sha(encoded(native)),
                "protected_overlap": 0,
                "producer_commit": "6197615",
            }
        ),
    )
    write_new(
        BASE / "resource-base.json",
        (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes(),
    )
    if not (BASE / "environment-plan.json").exists():
        admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
        if admin.database != "postgres" or not admin.host:
            raise ValueError("维护连接必须指向明确登记的 postgres 数据库")
        token = uuid4().hex[:16]
        environment = {
            "database": "fintrace_p5_r10_" + token,
            "writer_role": "p5_r10_wr_" + token,
            "reader_role": "p5_r10_ro_" + token,
            "host": admin.host,
            "port": admin.port,
            "engineering_sid": "S-1-5-21-209110835-2573414607-402027490-1011",
            "engineering_root": str(STAGE),
            "engineering_python": str(PYTHON),
        }
        write_new(BASE / "environment-plan.json", encoded(environment))
    else:
        environment = json.loads((BASE / "environment-plan.json").read_bytes())
        admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    environment = plan()
    if (admin.host, admin.port, admin.database) != (
        environment["host"],
        environment["port"],
        "postgres",
    ):
        raise ValueError("维护目标变化，不自动改换专用库")
    if (PRIVATE / "ready.json").exists():
        return
    if (PRIVATE / "created.json").exists():
        raise ValueError("准备已部分完成，须核对原目标，不自动重建")
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(environment["database"])
            )
        )
    write_new(PRIVATE / "created.json", encoded({"database": environment["database"]}))
    dest = admin.set(database=environment["database"])
    engine = create_engine(dest.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as conn:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    with psycopg.connect(dest.render_as_string(hide_password=False)) as conn:
        conn.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(environment["database"])
            )
        )
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for kind in ("writer", "reader"):
            role, password = environment[f"{kind}_role"], secrets.token_urlsafe(40)
            conn.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION PASSWORD {}"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(environment["database"]), sql.Identifier(role)
                )
            )
            conn.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(role))
            )
            privileges = "SELECT,INSERT,UPDATE,DELETE" if kind == "writer" else "SELECT"
            conn.execute(
                sql.SQL("GRANT " + privileges + " ON ALL TABLES IN SCHEMA public TO {}").format(
                    sql.Identifier(role)
                )
            )
            if kind == "writer":
                conn.execute(
                    sql.SQL(
                        "GRANT USAGE,SELECT,UPDATE ON ALL SEQUENCES IN SCHEMA public TO {}"
                    ).format(sql.Identifier(role))
                )
            else:
                conn.execute(
                    sql.SQL("ALTER ROLE {} SET default_transaction_read_only='on'").format(
                        sql.Identifier(role)
                    )
                )
            url = dest.set(drivername="postgresql+asyncpg", username=role, password=password)
            write_new(
                PRIVATE / f"{kind}.env",
                ("DATABASE_URL='" + url.render_as_string(hide_password=False) + "'\n").encode(),
            )
    write_new(
        PRIVATE / "ready.json", encoded({"database": environment["database"], "roles_ready": True})
    )


def package():
    if not (PRIVATE / "ready.json").exists():
        raise ValueError("专用库尚未准备完成")
    # 受限执行进程不改 ACL；真实工程令牌先创建并封存本批子目录。
    receipt_path = STAGE / PRIVATE.relative_to(ROOT) / "bootstrap-receipt.json"
    if not receipt_path.exists():
        raise ValueError("等待真实工程账户创建安全执行目录")
    receipt = json.loads(receipt_path.read_bytes())
    if receipt["sid"] != plan()["engineering_sid"] or receipt["root"] != str(STAGE):
        raise ValueError("工程目录身份收据不符")
    tracked = subprocess.check_output(  # noqa: S603 -- 已安装 Git，仅固定只读参数
        [
            shutil.which("git"),
            "ls-files",
            "backend/app",
            "backend/migrations",
            "backend/alembic.ini",
        ],
        cwd=ROOT,
        text=True,
    ).splitlines()
    files = {p: (ROOT / p).read_bytes() for p in tracked}
    for name in (
        "source.py",
        "run.py",
        "launch-engineering.ps1",
        "source-spec.json",
        "environment-plan.json",
        "resource-base.json",
    ):
        files[(BASE / name).relative_to(ROOT).as_posix()] = (BASE / name).read_bytes()
    original_spec = json.loads((BASE / "source-spec.json").read_bytes())["source"]
    raw = (ROOT / original_spec["local_path"]).read_bytes()
    if sha(raw) != original_spec["sha256"] or len(raw) != original_spec["bytes"]:
        raise ValueError("原件漂移")
    files[original_spec["local_path"]] = raw
    query = (
        "import sys,json; sys.path.insert(0,sys.argv[1]); "
        "from source import dependencies; print(json.dumps(dependencies()))"
    )
    deps = json.loads(
        subprocess.check_output(  # noqa: S603 -- 固定工程解释器与本批只读代码
            [str(PYTHON), "-c", query, str(BASE)], text=True
        )
    )
    manifest = {
        "producer_commit": "6197615",
        "allowed_roots": [str(ROOT), str(STAGE)],
        "dependencies": deps,
        "files": {p: sha(body) for p, body in files.items()},
    }
    write_new(BASE / "runtime-manifest.json", encoded(manifest))
    files[(BASE / "runtime-manifest.json").relative_to(ROOT).as_posix()] = encoded(manifest)
    transfer = PRIVATE / "transfer"
    for relative, body in files.items():
        path = (transfer / relative).resolve()
        if not path.is_relative_to(transfer.resolve()):
            raise ValueError("代码包路径越界")
        write_new(path, body)
    for name in ("writer.env", "reader.env"):
        write_new(transfer / PRIVATE.relative_to(ROOT) / name, (PRIVATE / name).read_bytes())
    write_new(
        PRIVATE / "package.json",
        encoded(
            {
                "root": str(STAGE),
                "files": len(files),
                "original_files": 1,
                "runtime_manifest_sha256": sha(encoded(manifest)),
                "maintenance_credentials_copied": False,
            }
        ),
    )
    sys.stdout.write(
        encoded({"transfer_prepared": True, "source_files": 1, "models_enabled": False}).decode()
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true", required=True)
    parser.parse_args()
    initialize()
    package()


if __name__ == "__main__":
    main()

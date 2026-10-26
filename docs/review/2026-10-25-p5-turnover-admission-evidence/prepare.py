"""负责人侧准备固定周转三主体专用开发库及逐文件绑定包；不代替工程账户摄取。"""

# 固定项目路径先进入模块搜索目录。
# ruff: noqa: E402

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE), str(ROOT), str(ROOT / "backend")]

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from source import (
    BASE,
    CIKS,
    ENGINEERING_SID,
    PRIVATE,
    PYTHON,
    STAGE,
    actor,
    encoded,
    plan,
    sha,
    write_new,
)
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.config.settings import EnvSettings


def inputs():
    if actor()["sid"] == ENGINEERING_SID:
        raise ValueError("工程账户不接触维护准备")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    # 先核验前批实际意见、原件曝光及产品全部绑定，再固定新批次。
    from scripts.p3_public_corpus import inventory

    prior = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence"
    previous = json.loads((prior / "summary.json").read_bytes())
    for name, digest in previous["files_sha256"].items():
        if sha((prior / name).read_bytes()) != digest:
            raise ValueError("来源复核证据变化")
    binding = json.loads((BASE / "bindings.json").read_bytes()) | json.loads(
        (BASE / "oracle-product-binding.json").read_bytes()
    )
    for relative, digest in binding.items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError("产品绑定变化")
    _, registry = inventory()
    protected = {
        d.entity_key
        for d in registry.roster.documents
        if registry.index()[d.document_id].split == "holdout"
    }
    after = json.loads((BASE / "oracle-after.json").read_bytes())
    documents, groups, seen = [], {}, {}
    for record in sorted(after["documents"], key=lambda d: d["source"]["source_id"]):
        source = record["source"] | {"sha256": record["source"]["source_sha256"]}
        ticker = next(t for t, cik in CIKS.items() if cik == source["entity_key"])
        if source["entity_key"] in protected:
            raise ValueError("保护主体重合，不读取原件")
        raw = (ROOT / source["local_path"]).read_bytes()
        if sha(raw) != source["sha256"] or len(raw) != source["bytes"]:
            raise ValueError("原件变化")
        selected = {}
        for ref in record["references"]:
            c = ref["candidate"]
            selected[(c["source_table_ordinal"], tuple(c["source_cell"]))] = c
        expected = sorted(
            selected.values(), key=lambda c: (c["source_table_ordinal"], c["source_cell"])
        )
        written = duplicates = 0
        group = groups.setdefault(
            ticker, {"ticker": ticker, "cik": CIKS[ticker], "document_ids": [], "expected": []}
        )
        group["document_ids"].append(source["source_id"])
        for c in expected:
            key = (
                ticker,
                c["metric_code"],
                c["period_start"],
                c["period_end"],
                c["period_type"],
                c["currency"],
                c["scale"],
                c["scope"],
            )
            if key in seen:
                left = seen[key]["candidate"]
                if left["value"] != c["value"]:
                    raise ValueError("跨原件同身份值冲突")
                duplicates += 1
            else:
                item = {"source_id": source["source_id"], "candidate": c}
                seen[key] = item
                group["expected"].append(item)
                written += 1
        documents.append(
            {
                "source": source,
                "ticker": ticker,
                "expected": expected,
                "written": written,
                "duplicates": duplicates,
            }
        )
    if (
        len(seen) != 19
        or sum(d["duplicates"] for d in documents) != 1
        or sum(len(d["expected"]) for d in documents) != 20
    ):
        raise ValueError("十九事实／二十候选／一次同值重复的冻结分母不符")
    for group in groups.values():
        periods = {
            (
                c["candidate"]["period_type"],
                c["candidate"]["period_start"],
                c["candidate"]["period_end"],
            )
            for c in group["expected"]
        }
        group["periods"] = [
            {"kind": kind, "start": start, "end": end}
            for kind, start, end in sorted(periods, key=lambda v: (v[2], v[0]))
        ]
    write_new(
        BASE / "source-spec.json",
        encoded(
            {
                "producer_commit": "4ec61ac",
                "cases": list(groups.values()),
                "documents": documents,
                "protected_overlap": 0,
            }
        ),
    )
    for name, target in (
        ("candidates.json", "review-cases.json"),
        ("notice-records.json", "review-notices.json"),
        ("review-response.json", "review-response.json"),
    ):
        write_new(BASE / target, (prior / name).read_bytes())
    write_new(
        BASE / "resource-base.json",
        (ROOT / "docs/evaluation/p5/aapl-2025-resources.json").read_bytes(),
    )
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if (admin.host, admin.port, admin.database) != ("192.168.100.128", 5432, "postgres"):
        raise ValueError("维护连接与登记环境不一致")
    if not (BASE / "environment-plan.json").exists():
        token = uuid4().hex[:16]
        write_new(
            BASE / "environment-plan.json",
            encoded(
                {
                    "database": "fintrace_p5_turnover_" + token,
                    "writer_role": "p5_turn_wr_" + token,
                    "reader_role": "p5_turn_ro_" + token,
                    "host": admin.host,
                    "port": admin.port,
                    "engineering_sid": ENGINEERING_SID,
                    "engineering_root": str(STAGE),
                    "engineering_python": str(PYTHON),
                }
            ),
        )
    return admin, plan()


def initialize():
    admin, environment = inputs()
    if (PRIVATE / "ready.json").exists():
        return
    if (PRIVATE / "created.json").exists():
        raise ValueError("准备部分完成，先复核原目标，禁止自动重建")
    with psycopg.connect(
        admin.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        if connection.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (environment["database"],)
        ).fetchone():
            raise ValueError("目标已存在但没有本批完成记录，禁止覆盖")
        connection.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(environment["database"])
            )
        )
    write_new(PRIVATE / "created.json", encoded({"database": environment["database"]}))
    dest = admin.set(database=environment["database"])
    engine = create_engine(dest.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as connection:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    with psycopg.connect(dest.render_as_string(hide_password=False)) as connection:
        connection.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(environment["database"])
            )
        )
        connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for kind in ("writer", "reader"):
            role, password = environment[f"{kind}_role"], secrets.token_urlsafe(40)
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION PASSWORD {}"
                ).format(sql.Identifier(role), sql.Literal(password))
            )
            connection.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(environment["database"]), sql.Identifier(role)
                )
            )
            connection.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public,fts TO {}").format(sql.Identifier(role))
            )
            privileges = "SELECT,INSERT,UPDATE,DELETE" if kind == "writer" else "SELECT"
            connection.execute(
                sql.SQL("GRANT " + privileges + " ON ALL TABLES IN SCHEMA public TO {}").format(
                    sql.Identifier(role)
                )
            )
            if kind == "writer":
                connection.execute(
                    sql.SQL(
                        "GRANT USAGE,SELECT,UPDATE ON ALL SEQUENCES IN SCHEMA public TO {}"
                    ).format(sql.Identifier(role))
                )
            else:
                connection.execute(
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
        raise ValueError("专用库未准备完成")
    tracked = subprocess.check_output(  # noqa: S603 -- 固定 Git 只读参数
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
        "replay.py",
        "launch-engineering.ps1",
        "bootstrap-engineering.ps1",
        "review-cases.json",
        "review-notices.json",
        "review-response.json",
        "source-spec.json",
        "environment-plan.json",
        "resource-base.json",
    ):
        files[(BASE / name).relative_to(ROOT).as_posix()] = (BASE / name).read_bytes()
    for case in json.loads((BASE / "source-spec.json").read_bytes())["documents"]:
        source = case["source"]
        raw = (ROOT / source["local_path"]).read_bytes()
        if sha(raw) != source["sha256"]:
            raise ValueError("打包时原件漂移")
        files[source["local_path"]] = raw
    query = (
        "import sys,json;sys.path.insert(0,sys.argv[1]);"
        "from source import dependencies;print(json.dumps(dependencies()))"
    )
    dependencies = json.loads(
        subprocess.check_output(  # noqa: S603 -- 登记解释器及固定依赖查询
            [str(PYTHON), "-B", "-c", query, str(BASE)], text=True
        )
    )
    manifest = {
        "producer_commit": "4ec61ac",
        "allowed_roots": [str(ROOT), str(STAGE)],
        "dependencies": dependencies,
        "files": {p: sha(raw) for p, raw in files.items()},
    }
    write_new(BASE / "runtime-manifest.json", encoded(manifest))
    files[(BASE / "runtime-manifest.json").relative_to(ROOT).as_posix()] = encoded(manifest)
    transfer = PRIVATE / "transfer"
    for relative, raw in files.items():
        target = (transfer / relative).resolve()
        if not target.is_relative_to(transfer.resolve()):
            raise ValueError("传输包路径越界")
        write_new(target, raw)
    for name in ("writer.env", "reader.env"):
        write_new(transfer / PRIVATE.relative_to(ROOT) / name, (PRIVATE / name).read_bytes())
    write_new(
        PRIVATE / "package.json",
        encoded(
            {
                "files": len(files),
                "original_files": 10,
                "runtime_manifest_sha256": sha(encoded(manifest)),
                "maintenance_credentials_copied": False,
            }
        ),
    )
    sys.stdout.write(
        encoded({"transfer_prepared": True, "source_files": 10, "models_enabled": False}).decode()
    )


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--inputs", action="store_true")
    modes.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.inputs:
        inputs()
        sys.stdout.write(encoded({"inputs_frozen": True, "database_created": False}).decode())
    else:
        initialize()
        package()


if __name__ == "__main__":
    main()

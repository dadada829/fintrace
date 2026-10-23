"""已采纳 ADR-0062 的独立业务库运行与只读回读；保留数据库，不发送模型请求。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy import create_engine, func, select, table, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.models.workflow import PromptTemplate
from app.diligence.action import DiligenceAction
from app.diligence.analysis import DiligenceAnalysis, verify_diligence
from app.diligence.creation import create_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.receivables_source import ReceivableSourceContext
from app.diligence.store import published_report, register_inputs
from app.prompts.registry import DEFAULT_TEMPLATE, DEFAULT_TEMPLATE_ID
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version
from app.runs.isolation import EnvironmentBinding, verify_environment
from app.runs.worker import RunWorker
from app.workflow import repository

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
ADMISSION = OUT.parent / "2026-10-23-p5-r07-admission-evidence"
PRIVATE = ROOT / "backend/var/p5-r07-publication-20261024"
SOURCE_PRIVATE = ROOT / "backend/var/p5-r07-admission-20261023"
GIT = shutil.which("git")


def git_output(*args):
    # 本机 Git 与脚本固定的只读命令，不使用 shell 或外部请求参数。
    return subprocess.check_output([GIT, *args], cwd=ROOT)  # noqa: S603


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode()


def write_new(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("禁止覆盖已有证据: " + path.name)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def owned_target():
    owned = json.loads((PRIVATE / "owned-target.json").read_bytes())
    if not re.fullmatch(r"fintrace_p5_r07_run_[0-9a-f]{16}", owned["database"]):
        raise ValueError("只允许本次独立业务库")
    if owned["role"] != "p5_r07_run_ro_" + owned["database"][-16:]:
        raise ValueError("只读账户身份不匹配")
    admin = make_url(EnvSettings().database_url).set(drivername="postgresql")
    if admin.database != "postgres":
        raise ValueError("维护连接必须为 postgres")
    return admin, admin.set(database=owned["database"]), owned


def initialize():
    if (PRIVATE / "initialized.json").exists():
        return
    if (PRIVATE / "owned-target.json").exists():
        raise ValueError("初始化中断，先核查原目标；禁止另建或覆盖")
    token = uuid4().hex[:16]
    owned = {
        "database": "fintrace_p5_r07_run_" + token,
        "role": "p5_r07_run_ro_" + token,
        "request_id": str(uuid4()),
        "implementation_commit": git_output("rev-parse", "HEAD").decode().strip(),
    }
    write_new(PRIVATE / "owned-target.json", encoded(owned))
    admin, dest, _ = owned_target()
    with psycopg.connect(admin.render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                sql.Identifier(owned["database"])
            )
        )
    engine = create_engine(dest.set(drivername="postgresql+psycopg"))
    try:
        with engine.begin() as conn:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.set_main_option("script_location", str(ROOT / "backend/migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    password = secrets.token_urlsafe(40)
    reader = dest.set(drivername="postgresql+asyncpg", username=owned["role"], password=password)
    write_new(
        PRIVATE / "reader.env",
        (
            "FINTRACE_R07_BUSINESS_READER_URL='"
            + reader.render_as_string(hide_password=False)
            + "'\n"
        ).encode(),
    )
    with psycopg.connect(dest.render_as_string(hide_password=False)) as conn:
        for stmt in (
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
            conn.execute(stmt)
    write_new(PRIVATE / "initialized.json", encoded({"ready": True, "database": owned["database"]}))


def source_context(bundle):
    binding = EnvironmentBinding.model_validate_json(
        (ADMISSION / "reader-binding.json").read_bytes()
    )
    url = make_url(
        dotenv_values(SOURCE_PRIVATE / "reader.env")["FINTRACE_RUNS_RETRIEVAL_DATABASE_URL"]
    )
    if (url.database, url.username, url.host, url.port) != (
        binding.database,
        binding.role,
        binding.host,
        binding.port,
    ):
        raise ValueError("私有来源连接与冻结绑定不一致")
    engine = create_async_engine(
        url,
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    review = (ROOT / "docs/review/2026-10-23-p5-balance-scope-evidence/review.json").read_bytes()
    return engine, ReceivableSourceContext(
        async_sessionmaker(engine, expire_on_commit=False),
        binding,
        frozenset(s.comparison_review_sha256 for s in bundle.receivable_statements),
        {sha(review): review},
    )


async def execute(bundle, sources):
    _, dest, owned = owned_target()
    if dest.database == sources.binding.database:
        raise ValueError("业务写入不得使用来源库")
    engine = create_async_engine(dest.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            if await session.scalar(text("SELECT current_database()")) != owned["database"]:
                raise ValueError("业务目标不符")
            if await session.get(PromptTemplate, (DEFAULT_TEMPLATE_ID, 1)) is None:
                session.add(
                    PromptTemplate(
                        template_id=DEFAULT_TEMPLATE_ID,
                        version=1,
                        content=DEFAULT_TEMPLATE,
                        content_sha256=sha(DEFAULT_TEMPLATE.encode()),
                        variables=["task", "subject", "periods", "documents"],
                        active=True,
                    )
                )
            await register_inputs(
                session,
                bundle,
                prepared_by="p5-r07-retained-development",
                receivable_sources=sources,
            )
            await session.commit()
        registry = ActionRegistry([DiligenceAction()])
        run = await create_diligence(
            factory,
            input_sha256=bundle.sha256,
            request_id=UUID(owned["request_id"]),
            namespace="p5-r07-retained-development",
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "2"},
            execution_config={"action_registry_version": registry_version(registry)},
        )
        write_new(PRIVATE / "run.json", encoded({"run_id": str(run.run_id)}))
        if run.status.value == "succeeded":
            return
        if run.status.value != "pending":
            raise ValueError("已有非 pending 运行，需核查中断状态，禁止自动重跑")
        worker = RunWorker(
            factory,
            registry=registry,
            provider_root=str(PRIVATE / "provider"),
            workflow_enabled=True,
        )
        claimed = await core.claim_run(
            factory,
            run.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=60,
            include_workflows=True,
        )
        if claimed is None:
            raise ValueError("领取失败")
        await worker.execute_run(run.run_id, claimed[0])
        final = await core.get_run(factory, run.run_id)
        if final.status.value != "succeeded":
            raise ValueError("真实运行未成功: " + final.status.value)
    finally:
        await engine.dispose()


async def read_back(bundle, sources, *, freeze):
    owned = json.loads((PRIVATE / "owned-target.json").read_bytes())
    run_id = UUID(json.loads((PRIVATE / "run.json").read_bytes())["run_id"])
    url = make_url(dotenv_values(PRIVATE / "reader.env")["FINTRACE_R07_BUSINESS_READER_URL"])
    if (url.database, url.username) != (owned["database"], owned["role"]):
        raise ValueError("业务只读身份不符")
    engine = create_async_engine(
        url,
        connect_args={
            "server_settings": {"search_path": "public,fts", "default_transaction_read_only": "on"}
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        final = await core.get_run(factory, run_id)
        progress = await repository.load_progress(factory, run_id)
        if (
            final.status.value != "succeeded"
            or len(progress["states"]) != 8
            or not all(s["status"] == "passed" for s in progress["states"])
        ):
            raise ValueError("未完成八阶段")
        async with factory() as session:
            identity = (
                await session.execute(
                    text(
                        "SELECT current_database(), current_user, "
                        "current_setting('transaction_read_only')"
                    )
                )
            ).one()
            if tuple(identity) != (owned["database"], owned["role"], "on"):
                raise ValueError("回读连接没有使用实际只读角色")
            writable = await session.scalar(
                text(
                    "SELECT count(*) FROM pg_tables WHERE schemaname='public' AND "
                    "has_table_privilege(current_user,quote_ident(schemaname)||'.'||quote_ident(tablename),"
                    "'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')"
                )
            )
            if writable:
                raise ValueError("只读账户存在写权限")
            result = await published_report(session, run_id)
            report = DiligenceAnalysis.model_validate(result["report"])
            verify_diligence(report, bundle)
            expected = DiligenceAnalysis.model_validate_json(
                (ADMISSION / "report.json").read_bytes()
            )
            if (
                report != expected
                or result["markdown"].encode() != (ADMISSION / "report.md").read_bytes()
            ):
                raise ValueError("实际发布结果与冻结报告不一致")
            counts = {}
            for name in (
                "runs",
                "run_states",
                "run_steps",
                "run_events",
                "diligence_inputs",
                "diligence_bindings",
                "diligence_publications",
                "diligence_artifacts",
                "citations",
                "evidence",
                "findings",
                "hypotheses",
                "budget_ledger",
            ):
                counts[name] = await session.scalar(select(func.count()).select_from(table(name)))
            counts["supplier_receipts"] = await session.scalar(
                text("SELECT count(*) FROM run_steps WHERE receipt IS NOT NULL")
            )
            if (
                counts["runs"],
                counts["run_states"],
                counts["diligence_inputs"],
                counts["diligence_bindings"],
                counts["diligence_publications"],
                counts["budget_ledger"],
                counts["supplier_receipts"],
            ) != (1, 8, 1, 1, 1, 0, 0):
                raise ValueError("业务/发送账册分母不符")
        events = await core.list_events(factory, run_id, after=0, limit=4096)
        if [e.event_id for e in events] != list(range(1, final.event_seq + 1)) or sum(
            e.type == "diligence_report_published" for e in events
        ) != 1:
            raise ValueError("事件断档或重复发布")
        await verify_environment(sources.factory, sources.binding)
        publication = {
            **owned,
            "run_id": str(run_id),
            "status": final.status.value,
            "input_sha256": bundle.sha256,
            "artifact_id": result["artifact_id"],
            "artifact_sha256": result["sha256"],
            "report_sha256": sha((ADMISSION / "report.json").read_bytes()),
            "markdown_sha256": sha(result["markdown"].encode()),
            "counts": counts,
            "source_environment_unchanged": True,
            "states_passed": 8,
            "read_only_role_verified": True,
            "model_sends": 0,
            "production_enabled": False,
            "content_approved": False,
            "exported": False,
        }
        artifacts = {
            "publication.json": encoded(publication),
            "progress.json": encoded(progress),
            "events.json": encoded(
                [{"event_id": e.event_id, "type": e.type, "payload": e.payload} for e in events]
            ),
            "published-report.json": report.model_dump_json().encode(),
            "published-report.md": result["markdown"].encode(),
        }
        for name, raw in artifacts.items():
            if freeze:
                write_new(OUT / name, raw)
            elif (OUT / name).read_bytes() != raw:
                raise ValueError("已冻结实际回读发生变化: " + name)
        sys.stdout.write(
            json.dumps(
                {
                    "status": "passed",
                    "run_id": str(run_id),
                    "states_passed": 8,
                    "publication_count": 1,
                    "source_unchanged": True,
                    "model_sends": 0,
                }
            )
            + "\n"
        )
    finally:
        await engine.dispose()


def verify_frozen():
    manifest = json.loads((ADMISSION / "SHA256SUMS.json").read_bytes())
    for name, digest in manifest["files"].items():
        if sha((ADMISSION / name).read_bytes()) != digest:
            raise ValueError("来源工件变化: " + name)
    for name, digest in manifest["product_implementation"].items():
        committed = git_output("show", "HEAD:" + name)
        if sha((ROOT / name).read_bytes()) != digest or sha(committed) != digest:
            raise ValueError("实现尚未提交或资格变化: " + name)


async def main(run):
    bundle = DiligenceInputs.model_validate_json((ADMISSION / "inputs.json").read_bytes())
    source_engine, sources = source_context(bundle)
    try:
        if run:
            if (OUT / "publication.json").exists():
                raise ValueError("已冻结，请使用 --check")
            initialize()
            await execute(bundle, sources)
        await read_back(bundle, sources, freeze=run)
    finally:
        await source_engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    verify_frozen()
    asyncio.run(main(args.run))

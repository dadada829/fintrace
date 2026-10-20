"""仅在 P6 自有随机 schema 内运行零模型 worker 的独立进程探针。"""

import argparse
import asyncio
import re
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.models import GovernanceSection, RunsSection
from app.config.settings import EnvSettings
from app.db.base import Base
from app.diligence.action import DiligenceAction
from app.diligence.store import load_inputs
from app.gating.runtime import GovernanceRuntime
from app.runs import repository
from app.runs.actions import ActionRegistry
from app.runs.worker import RunWorker


async def require_owned_schema(factory, schema):
    """只查询命名空间元数据；缺 schema/任何业务表/审计函数都拒绝执行。"""
    async with factory() as session:
        if await session.scalar(text("SELECT current_schema()")) != schema:
            raise ValueError("测试 schema 不存在或未成为当前命名空间")
        tables = set(
            (
                await session.execute(
                    text("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname=:schema"),
                    {"schema": schema},
                )
            ).scalars()
        )
        if {table.name for table in Base.metadata.tables.values()} - tables:
            raise ValueError("测试 schema 缺少业务表，禁止回落共享表")
        functions = set(
            (
                await session.execute(
                    text(
                        "SELECT p.proname,p.pronargs FROM pg_catalog.pg_proc p "
                        "JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname=:schema"
                    ),
                    {"schema": schema},
                )
            ).all()
        )
        if not {("ft_audit_genesis", 1), ("ft_audit_append", 8)} <= functions:
            raise ValueError("测试 schema 缺少自有审计函数")


async def execute(args):
    if re.fullmatch(r"p6_test_[0-9a-f]{32}", args.schema) is None:
        raise ValueError("仅接受 P6 随机测试 schema")
    engine = create_async_engine(
        EnvSettings().database_url,
        # pgcrypto 的 digest 位于 public；业务表与审计函数必须先完整验证属于自有 schema。
        connect_args={"server_settings": {"search_path": args.schema + ",public"}},
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    runtime = GovernanceRuntime(
        factory,
        GovernanceSection(enabled=True, expiry_scan_enabled=False),
        RunsSection(lease_ttl_s=6, heartbeat_interval_s=1),
    )
    registry = ActionRegistry([DiligenceAction(), runtime.action])
    runtime.bind_action_registry(registry)
    try:
        await require_owned_schema(factory, args.schema)
        run = await repository.get_run(factory, args.run_id)
        if run.execution_config.get("workflow_business_mode") != "diligence-v2":
            raise ValueError("探针只接受 P5 来源流程")
        if not run.execution_config.get("workflow_governance"):
            raise ValueError("来源流程没有冻结 P6 意图")
        async with factory() as session:
            inputs = await load_inputs(session, run.execution_config["diligence_input_sha256"])
            if inputs.attribution is not None or any(
                revision.retrieval_requests for revision in inputs.evidence_revisions
            ):
                raise ValueError("探针拒绝所有模型/检索发送能力")
        await runtime.start()
        worker = RunWorker(
            factory,
            registry=registry,
            provider_root=str(args.provider_root),
            workflow_enabled=True,
        )
        claimed = await repository.claim_run(
            factory,
            run.run_id,
            worker_instance=worker.instance_id,
            lease_ttl_s=6,
            include_workflows=True,
        )
        if claimed is None:
            raise ValueError("探针没有取得自然 lease")
        await worker.execute_run(run.run_id, claimed[0])
    finally:
        await runtime.close()
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--run-id", required=True, type=UUID)
    parser.add_argument("--provider-root", required=True, type=Path)
    asyncio.run(execute(parser.parse_args()))


if __name__ == "__main__":
    main()

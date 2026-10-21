"""在自有受限测试 schema 启动完整应用生命周期，仅运行自动到期扫描。"""

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import ConfigFile, GovernanceSection, RunsSection
from app.config.settings import EnvSettings
from app.main import create_app
from scripts.p6_workflow_probe import require_owned_schema


async def execute(args):
    if re.fullmatch(r"p6_acl_[0-9a-f]{32}", args.schema) is None:
        raise ValueError("只接受自有 P6 ACL 测试 schema")
    # 密码只经子进程环境传递，不出现在命令、配置文件或证据里。
    url = os.environ.pop("P6_EXPIRY_TEST_DATABASE_URL")
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": args.schema + ",public"}}
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        await require_owned_schema(factory, args.schema)
        async with factory() as session:
            role = (
                await session.execute(
                    text(
                        "SELECT current_user,session_user,rolsuper,rolbypassrls,rolcreaterole "
                        "FROM pg_roles WHERE rolname=current_user"
                    )
                )
            ).one()
            if (
                role[0] != "p6_application_" + args.schema.removeprefix("p6_acl_")
                or role[0] != role[1]
                or any(role[2:])
            ):
                raise ValueError("只接受夹具真实受限应用登录")
        settings = EnvSettings(database_url=url)
        config = ConfigFile(
            governance=GovernanceSection(
                enabled=True, mcp_enabled=False, expiry_scan_enabled=True, expiry_scan_poll_s=0.1
            ),
            runs=RunsSection(inline_worker=False),
        )
        app = create_app(
            settings,
            config=ConfigManager(settings, file_config=config),
            configure_logging=False,
            load_db_overrides=False,
            runs_session_factory=factory,
        )
        async with app.router.lifespan_context(app):
            runtime = app.state.governance
            if runtime._expiry_task is None or runtime._expiry_task.done():
                raise RuntimeError("应用到期扫描器未启动")
            args.ready_file.write_text(
                json.dumps(
                    {
                        "pid": os.getpid(),
                        "role": role[0],
                        "schema": args.schema,
                        "scanner_running": True,
                        "mcp_enabled": False,
                        "http_requests": 0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            await asyncio.Event().wait()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--ready-file", type=Path, required=True)
    asyncio.run(execute(parser.parse_args()))

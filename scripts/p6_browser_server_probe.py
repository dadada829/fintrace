"""在自有受限测试 schema 启动完整应用生命周期，为真实浏览器提供 loopback 测试服务。"""

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

import uvicorn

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
    url = os.environ.pop("P6_BROWSER_TEST_DATABASE_URL")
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
                enabled=True,
                expiry_scan_enabled=False,
                mcp_call_timeout_s=5,
                audit_anchor_dir=str(args.workspace / "anchor"),
                audit_public_key_file=str(args.workspace / "anchor/public_key.json"),
            ),
            runs=RunsSection(
                inline_worker=True,
                scanner_poll_s=0.05,
                fake_provider_dir=str(args.workspace / "provider"),
            ),
        )
        app = create_app(
            settings,
            config=ConfigManager(settings, file_config=config),
            configure_logging=False,
            load_db_overrides=False,
            runs_session_factory=factory,
        )
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
        task = asyncio.create_task(server.serve())
        try:
            async with asyncio.timeout(20):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("浏览器测试服务未启动")
                    await asyncio.sleep(0.02)
            port = server.servers[0].sockets[0].getsockname()[1]
            args.ready_file.write_text(
                json.dumps(
                    {
                        "pid": os.getpid(),
                        "role": role[0],
                        "schema": args.schema,
                        "base_url": f"http://127.0.0.1:{port}",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            await task
        finally:
            server.should_exit = True
            await task
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--ready-file", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    asyncio.run(execute(parser.parse_args()))

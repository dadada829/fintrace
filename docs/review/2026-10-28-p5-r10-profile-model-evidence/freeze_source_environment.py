"""固定本批来源库的真实只读环境；只写本地证据，不写数据库。"""

# ruff: noqa: E402, T201
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.runs.isolation import EnvironmentBinding, snapshot_environment, verify_environment


async def freeze():
    public = ROOT / "docs/review/2026-10-28-p5-r10-profile-runtime-evidence/environment-plan.json"
    expected = json.loads(public.read_bytes())
    private = ROOT / "backend/var/p5-r10-profile-runtime-20261028/runtime-resources.json"
    settings = json.loads(private.read_bytes())
    url = make_url(settings["reader_url"])
    if (url.host, url.port, url.database, url.username) != (
        expected["host"],
        expected["port"],
        expected["database"],
        expected["reader"],
    ):
        raise ValueError("连接身份超出本批来源库；不回退维护账户")
    engine = create_async_engine(url.set(drivername="postgresql+asyncpg"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with asyncio.timeout(180):
            observed = await snapshot_environment(
                factory,
                schema_name="public",
                forbidden_databases=["postgres"],
                max_rows_per_table=200000,
            )
            binding = EnvironmentBinding(
                **observed, forbidden_databases=["postgres"], max_rows_per_table=200000
            )
            await verify_environment(factory, binding)
        raw = (
            json.dumps(binding.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode()
        output = Path(__file__).with_name("source-environment.json")
        if output.exists() and output.read_bytes() != raw:
            raise ValueError("环境已变化，不能覆盖冻结证据")
        output.write_bytes(raw)
        print(
            json.dumps(
                {
                    "binding_sha256": binding.fingerprint,
                    "tables": len(binding.tables),
                    "database_writes": 0,
                    "model_calls": 0,
                }
            )
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(freeze())

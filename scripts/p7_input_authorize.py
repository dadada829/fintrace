"""受信任 CLI：为当前主体登记已登记输入的创建授权与服务端预算天花板。

不是 Web API。输入内容仍由 `diligence_inputs.sha256` 固定；这里只写授权行。
用法示例（隔离 schema）：

    python scripts/p7_input_authorize.py --schema p7_fe_dev_<hex> \
      --input-sha <sha256> --principal fe-owner \
      --tokens 0 --tool-calls 0 --replans 2 --granted-by ops

没有授权行的输入对 P7 创建入口 fail-closed。
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.diligence.input_access import set_input_grant


async def _run(args: argparse.Namespace) -> None:
    connect_args = {}
    if args.schema:
        connect_args["server_settings"] = {"search_path": f"{args.schema},public"}
    engine = create_async_engine(EnvSettings().database_url, connect_args=connect_args)
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            grant = await set_input_grant(
                session,
                input_sha256=args.input_sha,
                principal_id=args.principal,
                budget_limits={
                    "tokens": args.tokens,
                    "tool_calls": args.tool_calls,
                    "replans": args.replans,
                },
                granted_by=args.granted_by,
            )
            await session.commit()
            print(
                f"granted input={grant.input_sha256} principal={grant.principal_id} "
                f"version={grant.version} budget={grant.budget_limits}"
            )
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--schema", default=None, help="隔离 schema；默认 public")
    parser.add_argument("--input-sha", required=True)
    parser.add_argument("--principal", required=True)
    parser.add_argument("--tokens", default="0")
    parser.add_argument("--tool-calls", default="0")
    parser.add_argument("--replans", default="2")
    parser.add_argument("--granted-by", required=True)
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()

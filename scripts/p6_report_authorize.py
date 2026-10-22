"""受信任运维 CLI：显式登记已发布报告权限；不允许 Web/模型调用。"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.gating.identity import load_current_principal
from app.gating.reports import decide_signoff, set_report_grant, signoff_view, verified_publication
from app.gating.repository import ensure_chain


async def run(args: argparse.Namespace) -> None:
    engine = create_async_engine(EnvSettings().database_url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await ensure_chain(session, args.chain)
            if args.withdraw:
                principal = await load_current_principal(session, args.principal)
                report = await verified_publication(session, args.run)
                decision = await decide_signoff(
                    session,
                    principal,
                    source_run_id=args.run,
                    request_id=args.request_id or uuid4(),
                    expected_version=args.expected_version,
                    published_sha256=report.published_sha256,
                    bytes_sha256=report.bytes_sha256,
                    decision="withdraw",
                    reason=args.reason,
                    chain_id=args.chain,
                    operator_withdraw=True,
                )
                result = signoff_view(decision)
            else:
                row = await set_report_grant(
                    session,
                    source_run_id=args.run,
                    principal_id=args.principal,
                    rights=args.rights,
                    expected_version=args.expected_version,
                    reason=args.reason,
                    chain_id=args.chain,
                )
                result = {
                    "report_key": row.report_key,
                    "principal_id": row.principal_id,
                    "version": row.version,
                    "rights": row.rights,
                }
            await session.commit()
            print(json.dumps(result, ensure_ascii=False))
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=UUID)
    parser.add_argument("--principal", required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--rights", nargs="*", choices=["read", "signoff", "export"])
    action.add_argument("--withdraw", action="store_true")
    parser.add_argument("--request-id", type=UUID)
    parser.add_argument("--expected-version", required=True, type=int)
    parser.add_argument("--reason", required=True)
    parser.add_argument("--chain", default="governance")
    try:
        asyncio.run(run(parser.parse_args()))
    except Exception as exc:  # noqa: BLE001 - 不把部署 DSN/驱动参数写入终端
        print(f"报告授权失败：{type(exc).__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

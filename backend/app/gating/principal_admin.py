"""受信任部署/运维 CLI：登记 P6 操作者主体（ADR-0057 D4）。

模型与审批 API 不能调用本入口。明文令牌只出现在操作者的终端一次；数据库
只保存 SHA-256 摘要。示例：

    python -m app.gating.principal_admin --principal-id local-operator \
        --permissions view,submit_intent,decide_approval,approve_destructive,verify_audit

默认从 stdin 读取令牌；`--generate` 生成一个并只打印一次。
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.gating.identity import new_token, upsert_principal


async def _run(args: argparse.Namespace) -> None:
    settings = EnvSettings()
    settings.validate_for_env()
    permissions = [value.strip() for value in args.permissions.split(",") if value.strip()]
    if args.generate:
        token = new_token()
        print(  # noqa: T201 - 明文令牌只在运维终端显示一次
            "TOKEN (只显示一次，请立即保存到操作者本地):", token, flush=True
        )
    else:
        token = sys.stdin.readline().strip()
        if not token:
            raise SystemExit("stdin 未提供令牌")
    engine = create_async_engine(settings.database_url)
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            principal = await upsert_principal(
                session,
                principal_id=args.principal_id,
                display_name=args.display_name or args.principal_id,
                token=token,
                permissions=permissions,
                enabled=not args.disable,
            )
            await session.commit()
            print(  # noqa: T201 - 运维 CLI 的状态回执
                f"principal_id={principal.principal_id} "
                f"enabled={principal.enabled} "
                f"authorization_version={principal.authorization_version} "
                f"permissions={','.join(sorted(principal.permissions))}",
                flush=True,
            )
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="FinTrace P6 principal bootstrap")
    parser.add_argument("--principal-id", required=True)
    parser.add_argument("--display-name", default=None)
    parser.add_argument(
        "--permissions",
        default="view,submit_intent,decide_approval,approve_destructive,verify_audit,reconcile_decide",
    )
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--disable", action="store_true")
    asyncio.run(_run(parser.parse_args(argv)))


if __name__ == "__main__":  # pragma: no cover - 运维 CLI
    main()

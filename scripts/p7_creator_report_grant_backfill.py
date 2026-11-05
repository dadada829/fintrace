"""历史报告的创建者 read 授权回填（P7 F2 闭环，受信任运维 CLI）。

只处理**能证明创建者身份**的已发布报告：

- 创建者取 `runs.principal_id` 或创建事务冻结的 `execution_config.run_creator_id`；
- 已有 `report_grants` 行（包括 `rights=[]` 的显式撤权）一律跳过，绝不恢复已撤销权限；
- 无授权行的记录按“从未授予”处理；无法证明创建者的记录明确登记为 `creator_unknown`；
- 默认只输出计划，`--apply` 才写入；写入复用 `gating.reports.set_report_grant`，
  保留版本与审计链；
- 只登记 `read`，不推导签核、导出、审批或工具执行。

用法（隔离 schema 通过 manifest 指定）：

    python scripts/p7_creator_report_grant_backfill.py --manifest <manifest>
    python scripts/p7_creator_report_grant_backfill.py --manifest <manifest> --apply
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import select

from app.config.loader import load_config_file
from app.db.models.diligence import DiligencePublication
from app.db.models.report_exports import ReportGrant
from app.db.models.runs import Run
from app.diligence.report_access import creator_of
from app.gating.reports import set_report_grant
from app.gating.repository import ensure_chain

sys.path.insert(0, str(ROOT / "scripts"))


def _load_manifest(path: str) -> dict[str, Any]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = manifest.get("schema", "")
    if not isinstance(schema, str) or not schema.startswith("p7_fe_dev_"):
        raise SystemExit(f"拒绝操作非本工具自有的 schema：{schema!r}")
    return manifest


async def _plan(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.config.settings import EnvSettings

    engine = create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{manifest['schema']},public"}},
    )
    rows: list[dict[str, Any]] = []
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            publications = (
                await session.scalars(
                    select(DiligencePublication).order_by(DiligencePublication.run_id)
                )
            ).all()
            for publication in publications:
                run = await session.get(Run, publication.run_id)
                creator = creator_of(run) if run is not None else None
                grant = (
                    await session.scalar(
                        select(ReportGrant).where(
                            ReportGrant.report_key
                            == f"{publication.run_id}/{publication.artifact_id}",
                            ReportGrant.principal_id == creator,
                        )
                    )
                    if creator is not None
                    else None
                )
                if creator is None:
                    status = "creator_unknown"
                elif grant is None:
                    status = "never_granted"
                elif "read" in set(grant.rights or ()):
                    status = "already_granted"
                else:
                    status = "revoked"
                rows.append(
                    {
                        "run_id": str(publication.run_id),
                        "artifact_id": str(publication.artifact_id),
                        "creator": creator,
                        "status": status,
                        "grant_version": grant.version if grant is not None else None,
                    }
                )
    finally:
        await engine.dispose()
    return rows


async def _apply(manifest: dict[str, Any], rows: list[dict[str, Any]], reason: str) -> None:
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.config.settings import EnvSettings

    chain_id = load_config_file(BACKEND / "config.yaml").governance.audit_chain_id
    engine = create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{manifest['schema']},public"}},
    )
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
        async with factory() as session:
            await ensure_chain(session, chain_id)
            for row in rows:
                if row["status"] != "never_granted":
                    continue
                await set_report_grant(
                    session,
                    source_run_id=uuid.UUID(row["run_id"]),
                    principal_id=row["creator"],
                    rights=["read"],
                    expected_version=0,
                    reason=reason,
                    chain_id=chain_id,
                )
            await session.commit()
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--reason",
        default="P7 F2 历史回填：服务端可证明创建者的报告 read 授权",
    )
    args = parser.parse_args()
    manifest = _load_manifest(args.manifest)
    rows = asyncio.run(_plan(manifest))
    summary = {
        "schema": manifest["schema"],
        "applied": bool(args.apply),
        "counts": {
            status: sum(1 for row in rows if row["status"] == status)
            for status in (
                "never_granted",
                "already_granted",
                "revoked",
                "creator_unknown",
            )
        },
        "rows": rows,
    }
    if args.apply:
        asyncio.run(_apply(manifest, rows, args.reason))
        summary["applied_rows"] = [row for row in rows if row["status"] == "never_granted"]
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

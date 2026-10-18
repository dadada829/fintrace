"""按预登记 manifest 独立只读核对 P3 保护库；不连接 P4 写库，不创建或修改数据。"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.runs.isolation import EnvironmentBinding, snapshot_environment


async def snapshot(manifest_path: Path, out: Path, compare: Path | None) -> None:
    manifest = EnvironmentBinding.model_validate_json(
        await asyncio.to_thread(manifest_path.read_bytes)
    )
    if manifest.purpose != "p3-protected-audit":
        raise ValueError("独立保护库审计只接受 purpose=p3-protected-audit")
    dsn = os.environ.get("FINTRACE_P3_PROTECTED_AUDIT_DATABASE_URL")
    if not dsn:
        raise ValueError("必须显式提供独立审计 DSN，禁止回落其他数据库")
    engine = create_async_engine(
        dsn,
        connect_args={
            "timeout": 10,
            "server_settings": {
                "search_path": ",".join(manifest.search_path),
                "default_transaction_read_only": "on",
                "statement_timeout": "60000",
            },
        },
    )
    try:
        actual = await snapshot_environment(
            async_sessionmaker(engine, expire_on_commit=False),
            schema_name=manifest.schema_name,
            forbidden_databases=manifest.forbidden_databases,
            max_rows_per_table=manifest.max_rows_per_table,
            audit_only=True,
        )
        result = {
            "schema_version": "p4-p3-protected-snapshot-v1",
            "manifest_sha256": manifest.fingerprint,
            "snapshot": actual,
        }
        # 独占创建，保留历史证据；比较失败也留下本次真实只读观测。
        with out.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)
        drift = [name for name, value in actual.items() if value != getattr(manifest, name)]
        if drift:
            raise ValueError(f"保护库冻结项变化：{drift}")
        if compare is not None:
            before = json.loads(await asyncio.to_thread(compare.read_text, encoding="utf-8"))
            if before != result:
                raise ValueError("P3 保护库前后身份/schema/全表内容或 manifest 不一致")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    asyncio.run(snapshot(args.manifest, args.out, args.compare))

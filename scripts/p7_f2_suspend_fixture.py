"""F2 挂起/恢复工程夹具（仅限本任务自有的隔离 schema）。

用途：在隔离环境里构造一个**由真实引擎版本检查产生**的挂起 run，以便用真实
HTTP 命令验收恢复交互。做法分两步，都不修改数据库：

1. 后端以 `serve --no-inline-worker` 运行时创建 run → 停在 pending，并记录当前
   `workflow_engine_version`（ENGINE_VERSION）；
2. 换用 `serve --engine-version <旧版本>` 覆盖进程内引擎常量的后端推进该 run →
   `workflow.advance()` 发现持久版本与当前进程不一致，真实进入
   `Phase.SUSPENDED / engine_version_unavailable`，并释放执行租约。

恢复验收时再切回正常后端：`resume` 命令把阶段恢复后，同一进程的 worker 继续
执行到终态。数据库业务事实、报告与事件序号均不由本夹具写入。

用法：
    python scripts/p7_f2_suspend_fixture.py create --manifest <m> --base-url http://127.0.0.1:8000
    python scripts/p7_f2_suspend_fixture.py status --manifest <m> --run-id <uuid>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.config.settings import EnvSettings

SCHEMA_RE = re.compile(r"^p7_fe_dev_[0-9a-f]{32}$")


def _manifest(path: str) -> dict[str, Any]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = manifest.get("schema", "")
    if not SCHEMA_RE.fullmatch(schema):
        raise SystemExit(f"拒绝操作非本任务隔离 schema：{schema!r}")
    return manifest


def _engine(schema: str):
    return create_async_engine(
        EnvSettings().database_url,
        connect_args={"server_settings": {"search_path": f"{schema},public"}},
    )


async def _principal(schema: str, principal_id: str) -> dict[str, Any]:
    engine = _engine(schema)
    try:
        async with engine.connect() as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """
                        SELECT principal_id, permissions, authorization_version, enabled
                          FROM governance_principals
                         WHERE principal_id = :principal_id
                        """
                        ),
                        {"principal_id": principal_id},
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                raise SystemExit(f"主体不存在：{principal_id}")
            return dict(row)
    finally:
        await engine.dispose()


async def _set_permissions(
    schema: str, principal_id: str, permissions: list[str]
) -> dict[str, Any]:
    engine = _engine(schema)
    try:
        async with engine.begin() as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """
                        UPDATE governance_principals
                           SET permissions = CAST(:permissions AS jsonb),
                               authorization_version = authorization_version + 1
                         WHERE principal_id = :principal_id
                     RETURNING principal_id, permissions, authorization_version
                        """
                        ),
                        {
                            "principal_id": principal_id,
                            "permissions": json.dumps(sorted(permissions)),
                        },
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                raise SystemExit(f"主体不存在：{principal_id}")
            return dict(row)
    finally:
        await engine.dispose()


def _revoke(manifest_path: str) -> None:
    manifest = _manifest(manifest_path)
    principal_id = "fe-owner"
    current = asyncio.run(_principal(manifest["schema"], principal_id))
    permissions = list(current["permissions"] or [])
    if "view_run" not in permissions:
        raise SystemExit("fe-owner 当前没有 view_run；无需撤权或环境不一致")
    manifest["f2_revoke_backup"] = {
        "principal_id": principal_id,
        "permissions": permissions,
        "authorization_version": current["authorization_version"],
    }
    Path(manifest_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    updated = asyncio.run(
        _set_permissions(
            manifest["schema"], principal_id, [p for p in permissions if p != "view_run"]
        )
    )
    print(json.dumps({"revoked": updated}, default=str))


def _restore(manifest_path: str) -> None:
    manifest = _manifest(manifest_path)
    backup = manifest.get("f2_revoke_backup")
    if not isinstance(backup, dict):
        print(json.dumps({"restored": False, "reason": "no backup"}))
        return
    updated = asyncio.run(
        _set_permissions(manifest["schema"], backup["principal_id"], list(backup["permissions"]))
    )
    manifest.pop("f2_revoke_backup", None)
    Path(manifest_path).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"restored": updated}, default=str))


async def _status(schema: str, run_id: uuid.UUID) -> dict[str, Any]:
    engine = _engine(schema)
    try:
        async with engine.connect() as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            """
                        SELECT r.run_id::text, r.status,
                               r.execution_config->>'workflow_engine_version' AS engine_version,
                               w.phase, w.block_reason, w.resume_phase, w.version,
                               r.lease_owner IS NOT NULL AS lease_held
                          FROM runs r
                          JOIN run_workflows w ON w.run_id = r.run_id
                         WHERE r.run_id = :run_id
                        """
                        ),
                        {"run_id": run_id},
                    )
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                raise SystemExit(f"run 不存在：{run_id}")
            return dict(row)
    finally:
        await engine.dispose()


def _create(manifest_path: str, base_url: str) -> None:
    manifest = _manifest(manifest_path)
    token = manifest["principals"]["fe-owner"]["token"]
    body = {
        "kind": "due_diligence",
        "diligence": {
            "input_sha256": manifest["input_sha256"],
            "create_request_id": str(uuid.uuid4()),
        },
        "budget_limits": {"tokens": "0", "tool_calls": "0", "replans": "2"},
    }
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        response = client.post(
            "/api/v1/p7/runs",
            json=body,
            headers={"Authorization": f"Bearer {token}", "Origin": base_url},
        )
        if response.status_code != 202:
            raise SystemExit(f"创建失败：{response.status_code} {response.text[:300]}")
        run_id = uuid.UUID(response.json()["data"]["run_id"])
        print(f"created pending run {run_id}")
    state = asyncio.run(_status(manifest["schema"], run_id))
    print(json.dumps(state, default=str))
    if state["status"] != "pending":
        raise SystemExit("run 已被 worker 领取；请以 --no-inline-worker 启动创建用后端")
    print(f"用 --engine-version 启动旧引擎后，run {run_id} 会被真实挂起")


def _show(manifest_path: str, run_id: str) -> None:
    manifest = _manifest(manifest_path)
    print(json.dumps(asyncio.run(_status(manifest["schema"], uuid.UUID(run_id))), default=str))


def main() -> None:
    parser = argparse.ArgumentParser(description="F2 挂起/恢复工程夹具")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--manifest", required=True)
    create.add_argument("--base-url", default="http://127.0.0.1:8000")
    status = sub.add_parser("status")
    status.add_argument("--manifest", required=True)
    status.add_argument("--run-id", required=True)
    revoke = sub.add_parser("revoke")
    revoke.add_argument("--manifest", required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("--manifest", required=True)
    args = parser.parse_args()

    if args.command == "create":
        _create(args.manifest, args.base_url)
    elif args.command == "revoke":
        _revoke(args.manifest)
    elif args.command == "restore":
        _restore(args.manifest)
    else:
        _show(args.manifest, args.run_id)


if __name__ == "__main__":
    main()

"""P7 F3 隔离环境审批夹具（不触发外部发送/付费工具/导出）。

只通过既有治理请求入口创建真实 `import_document` L2 待办，并用数据库把指定审批
的 `expires_at` 推到过去以复现“过期”状态。审批决定仍由浏览器/真实 API 提交，
夹具不写决定、不伪造审批结果。

用法：
    python scripts/p7_f3_approval_fixture.py create --manifest M --base-url URL --count 3
    python scripts/p7_f3_approval_fixture.py expire --manifest M --approval-id ID
    python scripts/p7_f3_approval_fixture.py status --manifest M --base-url URL
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine, text, update

from app.config.settings import EnvSettings
from app.db.models.governance import Approval


def _manifest(path: str) -> dict[str, Any]:
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = manifest.get("schema", "")
    if not isinstance(schema, str) or not schema.startswith("p7_fe_dev_"):
        raise SystemExit(f"拒绝操作非本工具自有的 schema：{schema!r}")
    return manifest


def _client(base_url: str, token: str):
    import httpx

    return httpx.Client(
        base_url=base_url,
        timeout=30.0,
        headers={"Authorization": f"Bearer {token}"},
    )


def _create(manifest_path: str, base_url: str, count: int) -> None:
    manifest = _manifest(manifest_path)
    token = manifest["principals"]["fe-owner"]["token"]
    created: list[dict[str, str]] = []
    with _client(base_url, token) as client:
        for index in range(count):
            nonce = uuid.uuid4().hex
            response = client.post(
                "/api/v1/governance/requests",
                json={
                    "create_request_id": str(uuid.uuid4()),
                    "tool": "import_document",
                    "input": {
                        "document_ref": f"fixture://p7-f3/{nonce}",
                        "title": f"P7 F3 审批夹具 {index + 1}",
                        "content_sha256": nonce * 2,
                    },
                },
            )
            if response.status_code != 202:
                raise SystemExit(f"创建审批失败：{response.status_code} {response.text[:300]}")
            data = response.json()["data"]
            approvals = client.get(
                "/api/v1/p7/approvals",
                params={"statuses": "pending", "run_id": data["run_id"]},
            )
            if approvals.status_code != 200:
                raise SystemExit(f"读取审批失败：{approvals.status_code} {approvals.text[:300]}")
            items = approvals.json()["data"]["items"]
            if not items:
                raise SystemExit("治理请求已创建但没有可见审批")
            created.append(
                {
                    "run_id": data["run_id"],
                    "approval_id": items[0]["approval_id"],
                    "tool": items[0]["tool"],
                }
            )
    print(json.dumps({"created": created}, ensure_ascii=False, indent=2))


def _status(manifest_path: str, base_url: str) -> None:
    manifest = _manifest(manifest_path)
    token = manifest["principals"]["fe-owner"]["token"]
    with _client(base_url, token) as client:
        response = client.get(
            "/api/v1/p7/approvals",
            params={"statuses": "pending,approved,denied,expired,invalidated"},
        )
        response.raise_for_status()
        print(json.dumps(response.json()["data"], ensure_ascii=False, indent=2))


async def _expire(manifest: dict[str, Any], approval_id: str) -> None:
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    try:
        with engine.begin() as connection:
            connection.execute(text(f'SET search_path TO "{manifest["schema"]}",public'))
            result = connection.execute(
                update(Approval)
                .where(Approval.approval_id == uuid.UUID(approval_id))
                .values(expires_at=datetime(2000, 1, 1, tzinfo=UTC))
            )
            if result.rowcount != 1:
                raise SystemExit(f"未找到审批 {approval_id}")
        print(f"expired approval {approval_id}")
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--manifest", required=True)
    create.add_argument("--base-url", default="http://127.0.0.1:8003")
    create.add_argument("--count", type=int, default=3)
    status = sub.add_parser("status")
    status.add_argument("--manifest", required=True)
    status.add_argument("--base-url", default="http://127.0.0.1:8003")
    expire = sub.add_parser("expire")
    expire.add_argument("--manifest", required=True)
    expire.add_argument("--approval-id", required=True)
    args = parser.parse_args()
    if args.command == "create":
        _create(args.manifest, args.base_url, args.count)
    elif args.command == "status":
        _status(args.manifest, args.base_url)
    else:
        asyncio.run(_expire(_manifest(args.manifest), args.approval_id))


if __name__ == "__main__":
    main()

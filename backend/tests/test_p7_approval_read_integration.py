"""P7 F3 审批读模型与决定的真实 PostgreSQL 集成测试。

覆盖：既有 `import_document` L2 治理请求 → 真实审批行 → P7 列表/详情/历史 →
正常批准、同请求幂等、不同请求冲突、过期状态、拒绝。测试只驱动本地假 MCP
工具，不触发外部发送、付费调用或报告导出。
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import update

from app.db.models.governance import Approval
from app.gating.approval_read import _is_expired
from tests.p6_support import (
    P6_PERMISSIONS,
    P6_TOKEN,
    make_p6_app,
    make_p6_config,
    seed_principal,
)

pytestmark = pytest.mark.integration

INPUT = {
    "document_ref": "fixture://p7-f3/import-1",
    "title": "P7 F3 approval fixture document",
    "content_sha256": "a" * 64,
}


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {P6_TOKEN}"}


def test_terminal_expired_approval_is_flagged_expired():
    """状态已收敛为 expired 时，列表/详情必须仍标记已过期并禁止决定。"""
    from types import SimpleNamespace

    approval = SimpleNamespace(
        status=SimpleNamespace(value="expired"),
        expires_at=datetime(2000, 1, 1, tzinfo=UTC),
    )
    call = SimpleNamespace(status=None, deadline_at=None)
    assert _is_expired(approval, call, datetime.now(UTC)) is True


async def _create(client: httpx.AsyncClient, *, title: str) -> dict:
    nonce = uuid.uuid4().hex
    response = await client.post(
        "/api/v1/governance/requests",
        json={
            "create_request_id": str(uuid.uuid4()),
            "tool": "import_document",
            "input": {
                **INPUT,
                "document_ref": f"fixture://p7-f3/{nonce}",
                "title": title,
                "content_sha256": nonce * 2,
            },
        },
        headers=_headers(),
    )
    assert response.status_code == 202, response.text
    return response.json()["data"]


async def _approval(client: httpx.AsyncClient, run_id: str) -> dict:
    response = await client.get(
        f"/api/v1/p7/approvals?statuses=pending&run_id={run_id}", headers=_headers()
    )
    assert response.status_code == 200, response.text
    items = response.json()["data"]["items"]
    assert len(items) == 1, items
    return items[0]


async def test_approval_read_decision_history_and_expiry(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory, permissions=[*P6_PERMISSIONS, "view_run"])
    app = make_p6_app(
        p6_factory,
        make_p6_config(tmp_path, inline_worker=True, p7={"enabled": True}),
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client,
    ):
        created = await _create(client, title="approve fixture")
        approval = await _approval(client, created["run_id"])
        assert approval["risk"] == "L2"
        assert approval["tool"] == "import_document"
        assert approval["status"] == "pending"
        assert approval["can_decide"] is True
        assert approval["is_expired"] is False
        assert approval["impact_summary"]
        assert approval["budget_scope"]
        assert approval["call_deadline_at"]

        response = await client.get(
            f"/api/v1/p7/approvals/{approval['approval_id']}", headers=_headers()
        )
        assert response.status_code == 200, response.text
        detail = response.json()["data"]
        assert detail["call"]["args_preview"]["title"] == "approve fixture"
        assert detail["history"][0]["status"] == "pending"
        assert detail["decision_blockers"] == []
        assert detail["approval"]["report"] is None

        decision_request_id = str(uuid.uuid4())
        body = {
            "decision_request_id": decision_request_id,
            "expected_version": approval["expected_version"],
            "intent_sha256": approval["intent_sha256"],
            "decision": "approve",
            "reason": "P7 F3 fixture approve",
        }
        response = await client.post(
            f"/api/v1/approvals/{approval['approval_id']}/decisions",
            json=body,
            headers=_headers(),
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["status"] == "approved"

        # 同请求身份重放返回同一决定；不同请求身份对新终态返回冲突。
        response = await client.post(
            f"/api/v1/approvals/{approval['approval_id']}/decisions",
            json=body,
            headers=_headers(),
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["status"] == "approved"
        response = await client.post(
            f"/api/v1/approvals/{approval['approval_id']}/decisions",
            json={**body, "decision_request_id": str(uuid.uuid4())},
            headers=_headers(),
        )
        assert response.status_code == 409

        response = await client.get(
            f"/api/v1/p7/approvals/{approval['approval_id']}", headers=_headers()
        )
        decided = response.json()["data"]
        assert decided["approval"]["status"] == "approved"
        assert decided["approval"]["can_decide"] is False
        assert decided["approval"]["decided_by"] == "local-operator"
        assert decided["approval"]["reason"] == "P7 F3 fixture approve"
        assert [item["status"] for item in decided["history"]] == ["approved"]
        assert any("终态" in item for item in decided["decision_blockers"])

        # 拒绝路径：新调用 → 待办 → deny，历史保留原因。
        denied_created = await _create(client, title="deny fixture")
        denied = await _approval(client, denied_created["run_id"])
        response = await client.post(
            f"/api/v1/approvals/{denied['approval_id']}/decisions",
            json={
                "decision_request_id": str(uuid.uuid4()),
                "expected_version": denied["expected_version"],
                "intent_sha256": denied["intent_sha256"],
                "decision": "deny",
                "reason": "P7 F3 fixture deny",
            },
            headers=_headers(),
        )
        assert response.status_code == 200, response.text
        assert response.json()["data"]["status"] == "denied"
        response = await client.get(
            f"/api/v1/p7/approvals/{denied['approval_id']}", headers=_headers()
        )
        assert response.json()["data"]["approval"]["reason"] == "P7 F3 fixture deny"

        # 过期：夹具推进 expires_at，读取必须如实标记且拒绝新决定。
        expired_created = await _create(client, title="expire fixture")
        expired = await _approval(client, expired_created["run_id"])
        async with p6_factory() as session:
            await session.execute(
                update(Approval)
                .where(Approval.approval_id == uuid.UUID(expired["approval_id"]))
                .values(expires_at=datetime(2000, 1, 1, tzinfo=UTC))
            )
            await session.commit()
        response = await client.get(
            f"/api/v1/p7/approvals/{expired['approval_id']}", headers=_headers()
        )
        expired_detail = response.json()["data"]
        assert expired_detail["approval"]["is_expired"] is True
        assert expired_detail["approval"]["can_decide"] is False
        assert any("过期" in item for item in expired_detail["decision_blockers"])
        response = await client.post(
            f"/api/v1/approvals/{expired['approval_id']}/decisions",
            json={
                "decision_request_id": str(uuid.uuid4()),
                "expected_version": expired["expected_version"],
                "intent_sha256": expired["intent_sha256"],
                "decision": "approve",
                "reason": "should not be accepted",
            },
            headers=_headers(),
        )
        assert response.status_code == 409

        # 让本地假工具的 worker 收敛，避免测试结束时仍有在途写事务。
        for run_id in (created["run_id"], denied_created["run_id"], expired_created["run_id"]):
            async with asyncio.timeout(20):
                while True:
                    response = await client.get(f"/api/v1/p7/runs/{run_id}", headers=_headers())
                    if response.json()["data"]["status"] in ("succeeded", "failed", "canceled"):
                        break
                    await asyncio.sleep(0.05)

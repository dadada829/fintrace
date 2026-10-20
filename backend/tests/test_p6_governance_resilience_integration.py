"""P6 续批、资源 pin 竞态、脱敏、审计锚定与 unknown 对账集成测试。"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import text

from app.db.models.governance import (
    Approval,
    ApprovalStatus,
    GovernanceResource,
    ResourceStatus,
)
from app.gating.audit import generate_keypair, sign_anchor, write_json_atomic
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config, seed_principal

pytestmark = pytest.mark.integration

EXPORT_INPUT = {
    "report_id": "report-renew",
    "report_sha256": "a" * 64,
    "target": "exports/renew.pdf",
    "format": "pdf",
}
IMPORT_INPUT = {
    "document_ref": "doc-pin",
    "title": "fixture import",
    "content_sha256": "b" * 64,
}
DELETE_INPUT = {"document_id": "doc-pin", "confirm_name": "doc-pin"}


async def _create(client: httpx.AsyncClient, tool: str, tool_input: dict, *, budget_limits=None):
    return await client.post(
        "/api/v1/governance/requests",
        json={
            "create_request_id": str(uuid.uuid4()),
            "tool": tool,
            "input": tool_input,
            **({"budget_limits": budget_limits} if budget_limits is not None else {}),
        },
    )


async def _approve(client: httpx.AsyncClient, approval: dict, *, confirm: str | None = None):
    return await client.post(
        f"/api/v1/approvals/{approval['approval_id']}/decisions",
        json={
            "decision_request_id": str(uuid.uuid4()),
            "expected_version": approval["expected_version"],
            "intent_sha256": approval["intent_sha256"],
            "decision": "approve",
            "reason": "fixture approve",
            "confirm_target": confirm,
        },
    )


async def _wait_tool_call(
    client: httpx.AsyncClient, run_id: str, status: str, *, timeout_s: float = 20.0
) -> dict:
    async with asyncio.timeout(timeout_s):
        while True:
            calls = cast(
                list[dict[str, Any]],
                (await client.get(f"/api/v1/runs/{run_id}/tool-calls")).json()["data"]["items"],
            )
            if calls and calls[0]["status"] == status:
                return calls[0]
            await asyncio.sleep(0.05)


async def _wait_run(client: httpx.AsyncClient, run_id: str, *, timeout_s: float = 20.0) -> dict:
    async with asyncio.timeout(timeout_s):
        while True:
            body = cast(
                dict[str, Any],
                (await client.get(f"/api/v1/runs/{run_id}")).json()["data"],
            )
            if body["status"] in ("succeeded", "failed", "canceled"):
                return body
            await asyncio.sleep(0.05)


async def test_renewal_invalidates_old_grant_without_resetting_deadline(
    p6_factory, tmp_path
) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        created = await _create(client, "export_report", EXPORT_INPUT)
        approval = (await client.get("/api/v1/approvals")).json()["data"][0]
        assert (await _approve(client, approval)).status_code == 200
        call = (
            await client.get(f"/api/v1/runs/{created.json()['data']['run_id']}/tool-calls")
        ).json()["data"]["items"][0]
        assert call["version"] == 2
        renewal_id = uuid.uuid4()
        renewed = await client.post(
            f"/api/v1/tool-calls/{call['call_id']}/approval-requests",
            json={"renewal_request_id": str(renewal_id), "expected_call_version": 2},
        )
        assert renewed.status_code == 202, renewed.text
        new_approval = renewed.json()["data"]
        assert new_approval["approval_id"] != approval["approval_id"]
        assert new_approval["status"] == "pending"
        assert new_approval["renewal_count"] == 1
        replay = await client.post(
            f"/api/v1/tool-calls/{call['call_id']}/approval-requests",
            json={"renewal_request_id": str(renewal_id), "expected_call_version": 2},
        )
        assert replay.status_code == 202
        assert replay.json()["data"]["approval_id"] == new_approval["approval_id"]
        async with p6_factory() as session:
            grants = (
                await session.execute(
                    text("SELECT status FROM approval_grants WHERE call_id = :call"),
                    {"call": uuid.UUID(call["call_id"])},
                )
            ).all()
            assert sorted(row[0] for row in grants) == ["invalidated"]
            old = await session.get(Approval, uuid.UUID(approval["approval_id"]))
            assert old is not None and old.status is ApprovalStatus.APPROVED


async def test_resource_pin_blocks_delete_and_tombstone_survives(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=True))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        imported = await _create(client, "import_document", IMPORT_INPUT)
        assert imported.status_code == 202, imported.text
        blocked = await _create(client, "delete_document", DELETE_INPUT)
        assert blocked.status_code in (403, 409), blocked.text
        import_approval = (await client.get("/api/v1/approvals")).json()["data"][0]
        denied = await client.post(
            f"/api/v1/approvals/{import_approval['approval_id']}/decisions",
            json={
                "decision_request_id": str(uuid.uuid4()),
                "expected_version": import_approval["expected_version"],
                "intent_sha256": import_approval["intent_sha256"],
                "decision": "deny",
                "reason": "release pin",
            },
        )
        assert denied.status_code == 200
        # pin 释放后，删除请求可以创建并执行；成功后保留墓碑。
        deleted = await _create(client, "delete_document", DELETE_INPUT)
        assert deleted.status_code == 202, deleted.text
        delete_approval = (await client.get("/api/v1/approvals")).json()["data"][0]
        assert delete_approval["risk"] == "L3"
        approved = await _approve(client, delete_approval, confirm="doc-pin")
        assert approved.status_code == 200, approved.text
        final = await _wait_run(client, deleted.json()["data"]["run_id"])
        assert final["status"] == "succeeded", final
        async with p6_factory() as session:
            resource = await session.get(GovernanceResource, ("document", "doc-pin"))
            assert resource is not None
            assert resource.status is ResourceStatus.DELETED
            assert resource.tombstoned_at is not None
        rejected = await _create(client, "import_document", IMPORT_INPUT)
        assert rejected.status_code in (403, 409), rejected.text


async def test_cross_run_import_delete_race_has_only_legal_outcome(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        import_input = {
            "document_ref": "doc-race",
            "title": "race import",
            "content_sha256": "c" * 64,
        }
        delete_input = {"document_id": "doc-race", "confirm_name": "doc-race"}
        responses = await asyncio.gather(
            _create(client, "import_document", import_input),
            _create(client, "delete_document", delete_input),
        )
        assert sum(response.status_code == 202 for response in responses) == 1
        async with p6_factory() as session:
            pins = (
                await session.execute(
                    text(
                        "SELECT p.status, r.status FROM governance_resource_pins p "
                        "JOIN governance_resources r ON r.resource_kind=p.resource_kind "
                        "AND r.resource_id=p.resource_id "
                        "WHERE p.resource_id='doc-race' AND p.status='active'"
                    )
                )
            ).all()
            # 要么有活动 pin 且资源未删，要么没有活动 pin；不能出现“有 pin 且资源已删”。
            for pin_status, resource_status in pins:
                assert pin_status != "active" or resource_status != "deleted"


async def test_secret_values_are_not_retained_in_governance_records(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    secret = "sk-fixture-0123456789abcdefghijklmn"
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        created = await _create(
            client,
            "import_document",
            {
                "document_ref": "doc-secret",
                "title": f"import with {secret}",
                "content_sha256": "d" * 64,
            },
        )
        assert created.status_code == 202
        calls = (
            await client.get(f"/api/v1/runs/{created.json()['data']['run_id']}/tool-calls")
        ).json()["data"]["items"]
        assert secret not in json.dumps(calls, ensure_ascii=False)
        async with p6_factory() as session:
            payloads = (
                await session.execute(text("SELECT payload::text FROM audit_logs"))
            ).scalars()
            assert all(secret not in payload for payload in payloads)


async def test_audit_anchor_complete_and_tamper_detected(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    config = make_p6_config(tmp_path, inline_worker=True)
    app = make_p6_app(p6_factory, config)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        created = await _create(client, "export_report", EXPORT_INPUT)
        approval = (await client.get("/api/v1/approvals")).json()["data"][0]
        assert (await _approve(client, approval)).status_code == 200
        assert (await _wait_run(client, created.json()["data"]["run_id"]))["status"] == "succeeded"

        async with p6_factory() as session:
            head = (
                await session.execute(
                    text("SELECT seq, hash FROM audit_heads WHERE chain_id='governance'")
                )
            ).one()
            genesis = await session.scalar(
                text("SELECT hash FROM audit_logs WHERE chain_id='governance' AND seq=0")
            )
        private, public = generate_keypair()
        receipt = sign_anchor(
            chain_id="governance",
            chain_seq=int(head[0]),
            chain_hash=str(head[1]),
            prev_chain_hash=str(genesis),
            prev_receipt_hash=None,
            key_id="fixture-key",
            private_key_b64=private,
            signed_at="2026-10-19T00:00:00+00:00",
        )
        anchor_dir = tmp_path / "anchor"
        write_json_atomic(
            anchor_dir / "genesis.json", {"chain_id": "governance", "genesis_hash": str(genesis)}
        )
        write_json_atomic(anchor_dir / "public_key.json", {"public_key_b64": public})
        write_json_atomic(anchor_dir / "latest.json", dict(receipt.__dict__))
        verified = await client.post("/api/v1/audit/verify", json={})
        assert verified.status_code == 200
        assert verified.json()["data"]["status"] == "complete"

        async with p6_factory() as session:
            await session.execute(
                text("ALTER TABLE audit_logs DISABLE TRIGGER tr_audit_logs_append_only")
            )
            await session.execute(
                text(
                    "UPDATE audit_logs SET payload = '{\"tampered\": true}'::jsonb "
                    "WHERE chain_id='governance' AND seq=1"
                )
            )
            await session.execute(
                text("ALTER TABLE audit_logs ENABLE TRIGGER tr_audit_logs_append_only")
            )
            await session.commit()
        tampered = await client.post("/api/v1/audit/verify", json={})
        assert tampered.status_code == 200
        assert tampered.json()["data"]["status"] == "failed"
        assert tampered.json()["data"]["errors"]


async def test_unknown_is_reconciled_from_receipt_without_resend(
    p6_factory, tmp_path, monkeypatch
) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    monkeypatch.setenv("P6_FAKE_DROP_RESPONSE", "1")
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=True))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        created = await _create(
            client,
            "export_report",
            EXPORT_INPUT,
            budget_limits={"tokens": "0", "tool_calls": "2", "replans": "0"},
        )
        run_id = created.json()["data"]["run_id"]
        approval = (await client.get("/api/v1/approvals")).json()["data"][0]
        assert (await _approve(client, approval)).status_code == 200
        call = await _wait_tool_call(client, run_id, "unknown")
        assert call["status"] == "unknown"
        assert len([line for line in journal.read_text(encoding="utf-8").splitlines() if line]) == 1

        # 模拟重启/新 owner：清除 lease 并把挂起 run 放回可领取，回执查询应结算而不是重发。
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE run_workflows SET phase='governed_pending', block_reason=NULL, "
                    "version=version+1 WHERE run_id = :run"
                ),
                {"run": uuid.UUID(run_id)},
            )
            await session.execute(
                text("UPDATE runs SET lease_owner=NULL, lease_expires_at=NULL WHERE run_id = :run"),
                {"run": uuid.UUID(run_id)},
            )
            await session.commit()
        app.state.runs.wake_worker(uuid.UUID(run_id))
        final = await _wait_run(client, run_id)
        assert final["status"] == "succeeded", final
        assert final["budget_snapshot"]["tool_calls"]["spent"] == "2"
        calls = (await client.get(f"/api/v1/runs/{run_id}/tool-calls")).json()["data"]["items"]
        assert calls[0]["status"] == "succeeded"
        records = [line for line in journal.read_text(encoding="utf-8").splitlines() if line]
        assert len(records) == 1


async def test_unknown_stays_unknown_when_receipt_query_disabled(
    p6_factory, tmp_path, monkeypatch
) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    monkeypatch.setenv("P6_FAKE_DROP_RESPONSE", "1")
    monkeypatch.setenv("P6_FAKE_RECEIPT_QUERY", "disabled")
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=True))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        created = await _create(client, "export_report", EXPORT_INPUT)
        run_id = created.json()["data"]["run_id"]
        approval = (await client.get("/api/v1/approvals")).json()["data"][0]
        assert (await _approve(client, approval)).status_code == 200
        await _wait_tool_call(client, run_id, "unknown")
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE run_workflows SET phase='governed_pending', block_reason=NULL, "
                    "version=version+1 WHERE run_id = :run"
                ),
                {"run": uuid.UUID(run_id)},
            )
            await session.execute(
                text("UPDATE runs SET lease_owner=NULL, lease_expires_at=NULL WHERE run_id = :run"),
                {"run": uuid.UUID(run_id)},
            )
            await session.commit()
        app.state.runs.wake_worker(uuid.UUID(run_id))
        await asyncio.sleep(1.0)
        calls = (await client.get(f"/api/v1/runs/{run_id}/tool-calls")).json()["data"]["items"]
        assert calls[0]["status"] == "unknown"
        records = [line for line in journal.read_text(encoding="utf-8").splitlines() if line]
        assert len(records) == 1

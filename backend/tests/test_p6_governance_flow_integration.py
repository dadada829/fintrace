"""P6 治理 API/worker/审批/并发/去重的真实 PostgreSQL 集成测试。"""

from __future__ import annotations

import asyncio
import uuid

import httpx
import pytest
from sqlalchemy import func, select, text

from app.db.models.governance import (
    Approval,
    ApprovalStatus,
    GovernanceRequest,
    RunDenial,
    ToolCall,
    ToolCallStatus,
)
from tests.p6_support import (
    P6_TOKEN,
    make_p6_app,
    make_p6_config,
    seed_principal,
)

pytestmark = pytest.mark.integration

EXPORT_INPUT = {
    "report_id": "report-1",
    "report_sha256": "a" * 64,
    "target": "exports/report-1.pdf",
    "format": "pdf",
    "recipients": ["reviewer@example.com"],
}
DELETE_INPUT = {"document_id": "doc-1", "confirm_name": "doc-1"}


async def _create(client: httpx.AsyncClient, tool: str, tool_input: dict, request_id=None):
    return await client.post(
        "/api/v1/governance/requests",
        json={
            "create_request_id": str(request_id or uuid.uuid4()),
            "tool": tool,
            "input": tool_input,
        },
    )


async def _wait_run(client: httpx.AsyncClient, run_id: str, *, timeout_s: float = 20.0) -> dict:
    body: dict = {}
    async with asyncio.timeout(timeout_s):
        while True:
            body = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
            if body["status"] in ("succeeded", "failed", "canceled"):
                return body
            await asyncio.sleep(0.05)
    return body


async def test_l2_approval_executes_and_writes_audit(p6_factory, tmp_path, monkeypatch) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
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
        assert created.status_code == 202, created.text
        data = created.json()["data"]
        assert data["risk"] == "L2"
        assert data["status"] == "pending_approval"
        run_id = data["run_id"]

        run = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
        assert run["status"] == "pending"
        assert run["workflow"]["phase"] == "suspended"

        approvals = (await client.get("/api/v1/approvals")).json()["data"]
        assert len(approvals) == 1
        approval = approvals[0]
        decision = await client.post(
            f"/api/v1/approvals/{approval['approval_id']}/decisions",
            json={
                "decision_request_id": str(uuid.uuid4()),
                "expected_version": approval["expected_version"],
                "intent_sha256": approval["intent_sha256"],
                "decision": "approve",
                "reason": "fixture approved",
            },
        )
        assert decision.status_code == 200, decision.text
        assert decision.json()["data"]["status"] == "approved"

        final = await _wait_run(client, run_id)
        assert final["status"] == "succeeded", final
        assert [step["status"] for step in final["steps"]] == ["succeeded"]

        calls = (await client.get(f"/api/v1/runs/{run_id}/tool-calls")).json()["data"]["items"]
        assert len(calls) == 1
        assert calls[0]["status"] == "succeeded"
        assert calls[0]["result_digest"]
        assert "receipt" in calls[0]

        # 假服务只收到一次业务调用（重放/审批重试不重复发送）。
        assert journal.exists()
        records = [line for line in journal.read_text(encoding="utf-8").splitlines() if line]
        assert len(records) == 1

        verify = await client.post("/api/v1/audit/verify", json={})
        assert verify.status_code == 200
        report = verify.json()["data"]
        assert report["status"] in ("internal_only", "complete")
        assert report["verified_events"] >= 2


async def test_auth_missing_bad_and_insufficient_permissions(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    await seed_principal(
        p6_factory,
        token="viewer-only-token-0123456789abcdef",
        permissions=["submit_intent"],
        principal_id="viewer-without-view",
    )
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as anon,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": "Bearer " + "z" * 48},
        ) as bad,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": "Bearer viewer-only-token-0123456789abcdef"},
        ) as weak,
    ):
        assert (await anon.get("/api/v1/approvals")).status_code == 401
        assert (await bad.get("/api/v1/approvals")).status_code == 401
        assert (await weak.get("/api/v1/approvals")).status_code == 403


async def test_l3_requires_destructive_permission_and_exact_target(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    await seed_principal(
        p6_factory,
        token="decider-only-token-0123456789abcdef",
        permissions=["view", "submit_intent", "decide_approval"],
        principal_id="decider-only",
    )
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=True))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as owner,
    ):
        created = await _create(owner, "delete_document", DELETE_INPUT)
        assert created.status_code == 202, created.text
        approval = (await owner.get("/api/v1/approvals")).json()["data"][0]
        assert approval["risk"] == "L3"
        assert approval["target_scope"] == {"name": "doc-1"}

        async def decide_with(token: str, confirm: str | None, *, selected: dict | None = None):
            target_approval = selected or approval
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url="http://fixture",
                headers={"Authorization": f"Bearer {token}"},
            ) as actor:
                return await actor.post(
                    f"/api/v1/approvals/{target_approval['approval_id']}/decisions",
                    json={
                        "decision_request_id": str(uuid.uuid4()),
                        "expected_version": target_approval["expected_version"],
                        "intent_sha256": target_approval["intent_sha256"],
                        "decision": "approve",
                        "reason": "fixture decision",
                        "confirm_target": confirm,
                    },
                )

        # 无破坏性权限：403；错误目标：422；正确目标：批准并执行。
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": "Bearer decider-only-token-0123456789abcdef"},
        ) as limited:
            limited_created = await _create(
                limited,
                "delete_document",
                {"document_id": "doc-limited", "confirm_name": "doc-limited"},
            )
            assert limited_created.status_code == 202, limited_created.text
            limited_approval = (await limited.get("/api/v1/approvals")).json()["data"][0]
        assert (
            await decide_with(
                "decider-only-token-0123456789abcdef", "doc-limited", selected=limited_approval
            )
        ).status_code == 403
        assert (await decide_with(P6_TOKEN, "wrong-name")).status_code == 422
        approved = await decide_with(P6_TOKEN, "doc-1")
        assert approved.status_code == 200, approved.text
        final = await _wait_run(owner, created.json()["data"]["run_id"])
        assert final["status"] == "succeeded", final


async def test_request_dedupe_and_content_conflict(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    request_id = uuid.uuid4()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        first = await _create(client, "export_report", EXPORT_INPUT, request_id=request_id)
        second = await _create(client, "export_report", EXPORT_INPUT, request_id=request_id)
        assert first.status_code == second.status_code == 202
        assert first.json()["data"]["run_id"] == second.json()["data"]["run_id"]
        assert first.json()["data"]["call_id"] == second.json()["data"]["call_id"]
        conflict = await _create(
            client,
            "export_report",
            {**EXPORT_INPUT, "target": "exports/other.pdf"},
            request_id=request_id,
        )
        assert conflict.status_code == 409
        async with p6_factory() as session:
            count = await session.scalar(select(func.count()).select_from(GovernanceRequest))
            assert count == 1


async def test_concurrent_decisions_have_one_terminal_state(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(
        p6_factory,
        make_p6_config(tmp_path, inline_worker=False, governance={"grant_ttl_s": 120}),
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        await _create(client, "export_report", EXPORT_INPUT)
        approval = (await client.get("/api/v1/approvals")).json()["data"][0]

        async def decide() -> int:
            response = await client.post(
                f"/api/v1/approvals/{approval['approval_id']}/decisions",
                json={
                    "decision_request_id": str(uuid.uuid4()),
                    "expected_version": approval["expected_version"],
                    "intent_sha256": approval["intent_sha256"],
                    "decision": "approve",
                    "reason": "concurrent fixture",
                },
            )
            return response.status_code

        statuses = await asyncio.gather(*(decide() for _ in range(50)))
        assert statuses.count(200) == 1
        assert statuses.count(409) == 49
        async with p6_factory() as session:
            row = await session.get(Approval, uuid.UUID(approval["approval_id"]))
            assert row is not None
            assert row.status is ApprovalStatus.APPROVED
            grants = await session.scalar(
                text("SELECT count(*) FROM approval_grants WHERE call_id = :call"),
                {"call": uuid.UUID(approval["call_id"])},
            )
            assert grants == 1


async def test_internal_authority_denial_blocks_20_replans(p6_factory, tmp_path) -> None:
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
        denied = await client.post(
            f"/api/v1/approvals/{approval['approval_id']}/decisions",
            json={
                "decision_request_id": str(uuid.uuid4()),
                "expected_version": approval["expected_version"],
                "intent_sha256": approval["intent_sha256"],
                "decision": "deny",
                "reason": "fixture reject",
            },
        )
        assert denied.status_code == 200
        run_id = uuid.UUID(created.json()["data"]["run_id"])
        runtime = app.state.governance
        async with p6_factory() as session:
            denial = await session.get(RunDenial, (run_id, "report.export"))
            assert denial is not None

        attempts = 0
        for index in range(20):
            try:
                await runtime.create_request(
                    await runtime.principal_for_token(P6_TOKEN),
                    create_request_id=uuid.uuid4(),
                    tool="export_report",
                    tool_input={**EXPORT_INPUT, "target": f"exports/replan-{index}.pdf"},
                    budget_limits={"tokens": "0", "tool_calls": "1", "replans": "0"},
                    trace_id=None,
                    authority_run_id=run_id,
                    trusted_internal=True,
                )
            except Exception as exc:  # noqa: BLE001 - 断言业务拒绝类型
                assert "已被拒绝" in str(exc) or "拒绝" in str(exc)
                attempts += 1
        assert attempts == 20
        async with p6_factory() as session:
            count = await session.scalar(
                select(func.count())
                .select_from(GovernanceRequest)
                .where(GovernanceRequest.authority_run_id == run_id)
            )
            assert count == 1


async def test_expiry_denies_without_sending(p6_factory, tmp_path, monkeypatch) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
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
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE approvals SET expires_at = clock_timestamp() - interval '1 second' "
                    "WHERE approval_id = :id"
                ),
                {"id": uuid.UUID(created.json()["data"]["approval_id"])},
            )
            await session.commit()
        from app.gating.approvals import expire_due

        result = await expire_due(p6_factory, chain_id="governance")
        assert result["expired"] == 1
        run = (await client.get(f"/api/v1/runs/{created.json()['data']['run_id']}")).json()["data"]
        assert run["status"] == "failed"
        assert run["steps"][0]["status"] == "denied"
        async with p6_factory() as session:
            approval = await session.get(Approval, uuid.UUID(created.json()["data"]["approval_id"]))
            assert approval is not None and approval.status is ApprovalStatus.EXPIRED
            call = await session.get(ToolCall, uuid.UUID(created.json()["data"]["call_id"]))
            assert call is not None and call.status is ToolCallStatus.DENIED
        assert not journal.exists() or journal.read_text(encoding="utf-8").strip() == ""

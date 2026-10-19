"""P6 治理回归：路径、来源、过期、拒绝传播与跨主体隔离。"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import text

from app.errors import RunStateConflictError
from app.gating.approvals import expire_due
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config, seed_principal

pytestmark = pytest.mark.integration

EXPORT_INPUT = {
    "report_id": "report-reg",
    "report_sha256": "a" * 64,
    "target": "exports/report-reg.pdf",
    "format": "pdf",
}

BUDGET = {"tokens": "0", "tool_calls": "1", "replans": "0"}


async def _create(client: httpx.AsyncClient, tool: str, tool_input: dict) -> httpx.Response:
    return await client.post(
        "/api/v1/governance/requests",
        json={
            "create_request_id": str(uuid.uuid4()),
            "tool": tool,
            "input": tool_input,
            "budget_limits": BUDGET,
        },
    )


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


async def _approvals(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], (await client.get("/api/v1/approvals")).json()["data"])


async def _decide(
    client: httpx.AsyncClient,
    approval: dict,
    decision: str,
    *,
    request_id: uuid.UUID | None = None,
    confirm_target: str | None = None,
) -> httpx.Response:
    return await client.post(
        f"/api/v1/approvals/{approval['approval_id']}/decisions",
        json={
            "decision_request_id": str(request_id or uuid.uuid4()),
            "expected_version": approval["expected_version"],
            "intent_sha256": approval["intent_sha256"],
            "decision": decision,
            "reason": "regression fixture",
            "confirm_target": confirm_target,
        },
    )


def _client(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://fixture",
        headers={"Authorization": f"Bearer {P6_TOKEN}"},
    )


async def test_export_target_traversal_is_rejected(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        response = await _create(
            client,
            "export_report",
            {**EXPORT_INPUT, "target": "exports/../secret.pdf"},
        )
        assert response.status_code == 422, response.text


async def test_cross_origin_mutation_is_rejected(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        body = {
            "create_request_id": str(uuid.uuid4()),
            "tool": "query_facts",
            "input": {"subject": "ACME", "period": "2025"},
            "budget_limits": BUDGET,
        }
        evil = await client.post(
            "/api/v1/governance/requests",
            json=body,
            headers={"Origin": "https://evil.example"},
        )
        assert evil.status_code == 403, evil.text
        body["create_request_id"] = str(uuid.uuid4())
        same = await client.post(
            "/api/v1/governance/requests",
            json=body,
            headers={"Origin": "http://fixture"},
        )
        assert same.status_code == 202, same.text


async def test_grant_expiry_is_scanned_even_when_approval_is_future(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        approval = (await _approvals(client))[0]
        assert (await _decide(client, approval, "approve")).status_code == 200
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE approval_grants SET expires_at = clock_timestamp() "
                    "- interval '1 second' WHERE call_id = :call"
                ),
                {"call": uuid.UUID(created["call_id"])},
            )
            await session.execute(
                text(
                    "UPDATE approvals SET expires_at = clock_timestamp() "
                    "+ interval '1 hour' WHERE approval_id = :approval"
                ),
                {"approval": uuid.UUID(approval["approval_id"])},
            )
            await session.commit()
        result = await expire_due(p6_factory, chain_id="governance")
        assert result["expired"] == 1
        final = await _wait_run(client, created["run_id"])
        assert final["status"] == "failed"
        assert final["steps"][0]["status"] == "denied"


async def test_call_deadline_is_scanned_for_approved_pending_call(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        approval = (await _approvals(client))[0]
        assert (await _decide(client, approval, "approve")).status_code == 200
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE tool_calls SET deadline_at = clock_timestamp() "
                    "- interval '1 second' WHERE call_id = :call"
                ),
                {"call": uuid.UUID(created["call_id"])},
            )
            await session.commit()
        result = await expire_due(p6_factory, chain_id="governance")
        assert result["expired"] == 1
        final = await _wait_run(client, created["run_id"])
        assert final["status"] == "failed"
        assert final["steps"][0]["status"] == "denied"


async def test_duplicate_decision_request_cannot_leak_other_principal(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    await seed_principal(
        p6_factory,
        token="other-decider-token-0123456789abcdef",
        principal_id="other-decider",
        permissions=["view", "decide_approval"],
    )
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        approval = (await _approvals(client))[0]
        request_id = uuid.uuid4()
        first_decision = await _decide(client, approval, "approve", request_id=request_id)
        assert first_decision.status_code == 200
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": "Bearer other-decider-token-0123456789abcdef"},
        ) as other:
            replay = await _decide(other, approval, "approve", request_id=request_id)
            assert replay.status_code == 404, replay.text
        # 没有 inline worker 时审批后 run 保持 pending；这里只验证跨主体回读被阻断。
        assert created["run_id"]


async def test_duplicate_renewal_request_cannot_leak_other_principal(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    await seed_principal(
        p6_factory,
        token="other-submitter-token-0123456789abcdef",
        principal_id="other-submitter",
        permissions=["view", "submit_intent"],
    )
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        approval = (await _approvals(client))[0]
        assert (await _decide(client, approval, "approve")).status_code == 200
        call = (await client.get(f"/api/v1/runs/{created['run_id']}/tool-calls")).json()["data"][
            "items"
        ][0]
        renewal_id = uuid.uuid4()
        first = await client.post(
            f"/api/v1/tool-calls/{created['call_id']}/approval-requests",
            json={
                "renewal_request_id": str(renewal_id),
                "expected_call_version": call["version"],
            },
        )
        assert first.status_code == 202, first.text
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": "Bearer other-submitter-token-0123456789abcdef"},
        ) as other:
            replay = await other.post(
                f"/api/v1/tool-calls/{created['call_id']}/approval-requests",
                json={
                    "renewal_request_id": str(renewal_id),
                    "expected_call_version": call["version"] + 1,
                },
            )
            assert replay.status_code == 404, replay.text


async def test_effect_key_blocks_same_effect_across_authorities(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app):
        runtime = app.state.governance
        principal = await runtime.principal_for_token(P6_TOKEN)
        parent_one = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="query_facts",
            tool_input={"subject": "ONE", "period": "2025"},
            budget_limits=BUDGET,
            trace_id=None,
        )
        parent_two = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="query_facts",
            tool_input={"subject": "TWO", "period": "2025"},
            budget_limits=BUDGET,
            trace_id=None,
        )
        first = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="export_report",
            tool_input=EXPORT_INPUT,
            budget_limits=BUDGET,
            trace_id=None,
            authority_run_id=parent_one.run.run_id,
            trusted_internal=True,
        )
        assert first.request.effect_key
        with pytest.raises(RunStateConflictError, match="未决占位"):
            await runtime.create_request(
                principal,
                create_request_id=uuid.uuid4(),
                tool="export_report",
                tool_input=EXPORT_INPUT,
                budget_limits=BUDGET,
                trace_id=None,
                authority_run_id=parent_two.run.run_id,
                trusted_internal=True,
            )


async def test_workflow_invoke_derives_child_run_with_shared_authority(
    p6_factory, tmp_path
) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app):
        runtime = app.state.governance
        principal = await runtime.principal_for_token(P6_TOKEN)
        parent = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="query_facts",
            tool_input={"subject": "WORKFLOW", "period": "2025"},
            budget_limits=BUDGET,
            trace_id=None,
        )
        request_id = uuid.uuid4()
        first = await runtime.invoke(
            principal,
            run_id=parent.run.run_id,
            create_request_id=request_id,
            tool="export_report",
            tool_input=EXPORT_INPUT,
            budget_limits=BUDGET,
            trace_id=None,
        )
        assert first.run.authority_run_id == parent.run.run_id
        assert first.approval is not None
        replay = await runtime.invoke(
            principal,
            run_id=parent.run.run_id,
            create_request_id=request_id,
            tool="export_report",
            tool_input=EXPORT_INPUT,
            budget_limits=BUDGET,
            trace_id=None,
        )
        assert replay.run.run_id == first.run.run_id
        assert replay.call.call_id == first.call.call_id


async def test_denial_in_sibling_run_blocks_send(p6_factory, tmp_path, monkeypatch) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        runtime = app.state.governance
        principal = await runtime.principal_for_token(P6_TOKEN)
        parent = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="query_facts",
            tool_input={"subject": "PARENT", "period": "2025"},
            budget_limits=BUDGET,
            trace_id=None,
        )
        authority = parent.run.run_id
        first = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="export_report",
            tool_input={**EXPORT_INPUT, "report_id": "report-a", "target": "exports/a.pdf"},
            budget_limits=BUDGET,
            trace_id=None,
            authority_run_id=authority,
            trusted_internal=True,
        )
        second = await runtime.create_request(
            principal,
            create_request_id=uuid.uuid4(),
            tool="export_report",
            tool_input={**EXPORT_INPUT, "report_id": "report-b", "target": "exports/b.pdf"},
            budget_limits=BUDGET,
            trace_id=None,
            authority_run_id=authority,
            trusted_internal=True,
        )
        approvals = {item["approval_id"]: item for item in await _approvals(client)}
        assert str(second.approval.approval_id) in approvals
        denied = await _decide(client, approvals[str(second.approval.approval_id)], "deny")
        assert denied.status_code == 200, denied.text
        approved = await _decide(client, approvals[str(first.approval.approval_id)], "approve")
        assert approved.status_code == 200
        app.state.runs.start_inline_worker()
        final = await _wait_run(client, str(first.run.run_id))
        assert final["status"] == "failed", final
        assert final["steps"][0]["status"] == "denied"
        exports = (
            [
                line
                for line in journal.read_text(encoding="utf-8").splitlines()
                if line and '"tool": "export_report"' in line
            ]
            if journal.exists()
            else []
        )
        assert exports == []


async def test_policy_version_change_stops_before_send(p6_factory, tmp_path, monkeypatch) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        approval = (await _approvals(client))[0]
        assert (await _decide(client, approval, "approve")).status_code == 200
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE tool_calls SET policy_version = 'p6-gateway-v1#changed' "
                    "WHERE call_id = :call"
                ),
                {"call": uuid.UUID(created["call_id"])},
            )
            await session.commit()
        app.state.runs.start_inline_worker()
        final = await _wait_run(client, created["run_id"])
        assert final["status"] == "failed", final
        assert final["steps"][0]["status"] == "denied"
        assert not journal.exists() or journal.read_text(encoding="utf-8").strip() == ""


async def test_mcp_disabled_denies_without_send(p6_factory, tmp_path, monkeypatch) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    await seed_principal(p6_factory)
    config = make_p6_config(
        tmp_path,
        inline_worker=True,
        governance={"mcp_enabled": False},
    )
    app = make_p6_app(p6_factory, config)
    async with app.router.lifespan_context(app), _client(app) as client:
        created = await _create(
            client,
            "query_facts",
            {"subject": "DISABLED", "period": "2025"},
        )
        assert created.status_code == 202, created.text
        final = await _wait_run(client, created.json()["data"]["run_id"])
        assert final["status"] == "failed", final
        assert final["steps"][0]["status"] == "denied"
        assert not journal.exists() or journal.read_text(encoding="utf-8").strip() == ""


async def test_invalidated_filter_is_supported(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        response = await client.get("/api/v1/approvals?statuses=invalidated")
        assert response.status_code == 200, response.text
        assert response.json()["data"] == []


async def test_other_principal_cannot_read_tool_calls(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    await seed_principal(
        p6_factory,
        token="other-viewer-token-0123456789abcdef",
        principal_id="other-viewer",
        permissions=["view"],
    )
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": "Bearer other-viewer-token-0123456789abcdef"},
        ) as other:
            response = await other.get(f"/api/v1/runs/{created['run_id']}/tool-calls")
            assert response.status_code == 404, response.text

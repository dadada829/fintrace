"""P6 代码审查反例：主体范围、撤权、重试和工具响应绑定。"""

from __future__ import annotations

import asyncio
import copy
import uuid
from dataclasses import replace

import httpx
import pytest
from sqlalchemy import text

from app.errors import ForbiddenError
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.executor import ActionExecutor
from app.runs.fake_provider import FakeProvider
from tests.p6_support import make_p6_app, make_p6_config, seed_principal
from tests.test_p6_governance_regressions import (
    BUDGET,
    EXPORT_INPUT,
    _approvals,
    _client,
    _create,
    _decide,
    _wait_run,
)

pytestmark = pytest.mark.integration
OTHER_TOKEN = "other-reviewer-token-0123456789abcdef"


@pytest.mark.parametrize("decision", ["approve", "deny"])
async def test_other_principal_cannot_decide_pending_approval(
    p6_factory, tmp_path, decision
) -> None:
    await seed_principal(p6_factory)
    await seed_principal(p6_factory, token=OTHER_TOKEN, principal_id="other-reviewer")
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        await _create(client, "export_report", EXPORT_INPUT)
        approval = (await _approvals(client))[0]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {OTHER_TOKEN}"},
        ) as other:
            response = await _decide(other, approval, decision)
        assert response.status_code == 404, response.text
        assert (await _approvals(client))[0]["status"] == "pending"


async def test_other_principal_cannot_reconcile_unknown_call(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    await seed_principal(p6_factory, token=OTHER_TOKEN, principal_id="other-reviewer")
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        async with p6_factory() as session:
            await session.execute(
                text("UPDATE tool_calls SET status='unknown' WHERE call_id=:call"),
                {"call": uuid.UUID(created["call_id"])},
            )
            await session.commit()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {OTHER_TOKEN}"},
        ) as other:
            response = await other.post(
                f"/api/v1/tool-calls/{created['call_id']}/reconciliations",
                json={
                    "decision": "not_executed",
                    "evidence_digest": "b" * 64,
                    "evidence_scope": {
                        "authoritative_final_not_executed": True,
                        "sender_stopped": True,
                    },
                    "reason": "cross-principal probe",
                },
            )
        assert response.status_code == 404, response.text
        async with p6_factory() as session:
            assert (
                await session.scalar(text("SELECT count(*) FROM governance_reconciliations")) == 0
            )


@pytest.mark.parametrize("stale", [False, True])
async def test_internal_creation_requires_current_submit_permission(
    p6_factory, tmp_path, stale
) -> None:
    principal = await seed_principal(p6_factory, permissions=None if stale else ["view"])
    if stale:
        await seed_principal(p6_factory, permissions=["view"])
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app):
        with pytest.raises(ForbiddenError):
            await app.state.governance.create_request(
                principal,
                create_request_id=uuid.uuid4(),
                tool="query_facts",
                tool_input={"subject": "ACME", "period": "2025"},
                budget_limits=BUDGET,
                trace_id=None,
            )


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("query_facts", {"subject": "ACME", "period": "2025"}),
        ("fetch_sec_xbrl", {"cik": "1", "concept": "Assets", "period": "2025"}),
    ],
)
async def test_revoked_requester_cannot_dispatch_low_risk_tool(
    p6_factory, tmp_path, monkeypatch, tool, tool_input
) -> None:
    journal = tmp_path / "journal.jsonl"
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(journal))
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, tool, tool_input)).json()["data"]
        await seed_principal(p6_factory, permissions=["view"])
        app.state.runs.start_inline_worker()
        final = await _wait_run(client, created["run_id"])
        assert final["steps"][0]["status"] == "denied", final
        assert not journal.exists() or not journal.read_text(encoding="utf-8").strip()


async def test_pending_limit_does_not_block_idempotent_retry_or_reads(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(
        p6_factory,
        make_p6_config(tmp_path, inline_worker=False, governance={"approval_max_pending": 1}),
    )
    async with app.router.lifespan_context(app), _client(app) as client:
        payload = {
            "create_request_id": str(uuid.uuid4()),
            "tool": "export_report",
            "input": EXPORT_INPUT,
        }
        first = await client.post("/api/v1/governance/requests", json=payload)
        assert first.status_code == 202, first.text
        retry = await client.post("/api/v1/governance/requests", json=payload)
        assert retry.status_code == 202, retry.text
        assert retry.json()["data"]["call_id"] == first.json()["data"]["call_id"]
        read = await _create(client, "query_facts", {"subject": "ACME", "period": "2025"})
        assert read.status_code == 202, read.text
        blocked = await _create(
            client, "export_report", {**EXPORT_INPUT, "target": "exports/another.pdf"}
        )
        assert blocked.status_code == 409, blocked.text


@pytest.mark.parametrize("fault", ["ok", "tool", "fingerprint", "receipt", "usage"])
async def test_unverified_tool_response_cannot_settle_success(
    p6_factory, tmp_path, monkeypatch, fault
) -> None:
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(tmp_path / "journal.jsonl"))
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        pool = app.state.governance.client
        original_call = pool.call_tool

        async def corrupt_response(name, arguments, **kwargs):
            result = await original_call(name, arguments, **kwargs)
            body = copy.deepcopy(result.structured)
            if fault == "ok":
                body["ok"] = False
            elif fault == "tool":
                body["tool"] = "delete_document"
            elif fault == "fingerprint":
                body["request_fingerprint"] = "f" * 64
            elif fault == "receipt":
                body["receipt"]["call_id"] = str(uuid.uuid4())
            else:
                del body["usage"]
            return replace(result, structured=body)

        monkeypatch.setattr(pool, "call_tool", corrupt_response)
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        assert (await _decide(client, (await _approvals(client))[0], "approve")).status_code == 200
        app.state.runs.start_inline_worker()
        async with asyncio.timeout(20):
            while True:
                calls = (await client.get(f"/api/v1/runs/{created['run_id']}/tool-calls")).json()[
                    "data"
                ]["items"]
                if calls and calls[0]["status"] in ("succeeded", "unknown"):
                    break
                await asyncio.sleep(0.05)
        assert calls[0]["status"] == "unknown", calls
        async with p6_factory() as session:
            assert await session.scalar(text("SELECT status FROM governance_effects")) == "unknown"
            assert (
                await session.scalar(text("SELECT status FROM governance_resource_pins"))
                == "active"
            )


@pytest.mark.parametrize("field", ["principal_id", "run_id", "call_id", "approval_id"])
async def test_database_audit_detects_changed_identity(p6_factory, tmp_path, field) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        await _create(client, "export_report", EXPORT_INPUT)
        clean = (await client.post("/api/v1/audit/verify", json={})).json()["data"]
        assert clean["status"] == "internal_only", clean
        async with p6_factory() as session:
            await session.execute(
                text("ALTER TABLE audit_logs DISABLE TRIGGER tr_audit_logs_append_only")
            )
            replacement = "'forged-principal'" if field == "principal_id" else "NULL"
            # field 仅来自本测试的固定四项参数，非用户输入。
            await session.execute(
                text(
                    f"UPDATE audit_logs SET {field} = {replacement} "  # noqa: S608 - 固定参数化测试列
                    f"WHERE {field} IS NOT NULL AND seq > 0"
                )
            )
            await session.execute(
                text("ALTER TABLE audit_logs ENABLE TRIGGER tr_audit_logs_append_only")
            )
            await session.commit()
        tampered = (await client.post("/api/v1/audit/verify", json={})).json()["data"]
        assert tampered["status"] == "failed", tampered
        assert any("归属" in error for error in tampered["errors"])


async def test_registry_recovery_block_updates_governance_atomically(p6_factory, tmp_path) -> None:
    await seed_principal(p6_factory)
    app = make_p6_app(p6_factory, make_p6_config(tmp_path, inline_worker=False))
    async with app.router.lifespan_context(app), _client(app) as client:
        created = (await _create(client, "export_report", EXPORT_INPUT)).json()["data"]
        assert (await _decide(client, (await _approvals(client))[0], "approve")).status_code == 200
        run_id = uuid.UUID(created["run_id"])
        claim = await core.claim_run(
            p6_factory, run_id, worker_instance="review", lease_ttl_s=60, include_workflows=True
        )
        assert claim is not None
        step = (await core.list_steps(p6_factory, run_id))[0]
        step = await core.start_step(
            p6_factory, run_id, step.step_id, worker_instance="review", fencing_token=claim[0]
        )
        async with p6_factory() as session:
            await session.execute(
                text(
                    "UPDATE runs SET execution_config=jsonb_set(execution_config, "
                    "'{action_registry_version}', '\"previous-registry\"'::jsonb) WHERE run_id=:run"
                ),
                {"run": run_id},
            )
            await session.commit()
        executor = ActionExecutor(
            p6_factory,
            ActionRegistry([app.state.governance.action]),
            instance_id="review",
            provider_factory=lambda _run: FakeProvider(tmp_path / "unused"),
        )
        await executor.execute(
            run_id, claim[0], step, max_attempts=3, lease_uncertain=asyncio.Event()
        )
        calls = (await client.get(f"/api/v1/runs/{run_id}/tool-calls")).json()["data"]["items"]
        assert calls[0]["status"] == "unknown"
        assert (await core.list_steps(p6_factory, run_id))[0].status.value == "unknown"
        async with p6_factory() as session:
            assert await session.scalar(text("SELECT status FROM governance_effects")) == "unknown"
            assert await session.scalar(text("SELECT status FROM governance_requests")) == "unknown"
            assert await session.scalar(text("SELECT phase FROM run_workflows")) == "suspended"
            assert (
                await session.scalar(text("SELECT status FROM governance_resource_pins"))
                == "active"
            )

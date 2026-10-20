"""治理恢复与事件流的审查回归，不调用外部服务。"""

from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from app.db.models.governance import ToolCall
from app.db.models.runs import Run, RunStatus, RunStep, StepStatus
from app.errors import UnauthorizedError
from app.gating import api
from app.gating.gateway import Gateway, GovernedToolAction
from app.mcp.client import McpCallResult, McpError
from app.mcp.types import build_default_registry
from app.runs.actions import ActionRegistry
from app.runs.executor import ActionExecutor
from app.runs.worker import RunWorker


@pytest.mark.parametrize("status", [StepStatus.UNKNOWN, StepStatus.RUNNING])
async def test_policy_change_preserves_inflight_reconciliation(monkeypatch, status) -> None:
    registry = build_default_registry()
    gateway = Gateway(Mock(), registry=registry, client=AsyncMock())
    run = Run(run_id=uuid.uuid4())
    step = RunStep(step_id=uuid.uuid4(), status=status)
    call = SimpleNamespace(
        call_id=uuid.uuid4(), policy_version="previous-policy", schema_sha256="previous-schema"
    )
    monkeypatch.setattr(
        gateway, "_spec_and_args", AsyncMock(return_value=(registry.get("export_report"), {}))
    )
    monkeypatch.setattr(gateway, "_call_for_step_read", AsyncMock(return_value=call))
    reconcile = AsyncMock()
    deny = AsyncMock()
    mark_unknown = AsyncMock()
    monkeypatch.setattr(gateway, "_reconcile_call", reconcile)
    monkeypatch.setattr(gateway, "deny_step", deny)
    monkeypatch.setattr(gateway, "_attempt_has_intent", AsyncMock(return_value=True))
    monkeypatch.setattr("app.gating.gateway.core.mark_step_unknown", mark_unknown)
    await gateway.execute_step(
        run,
        step,
        owner={"worker_instance": "review", "fencing_token": 1},
        lease_uncertain=asyncio.Event(),
        max_attempts=3,
    )
    deny.assert_not_awaited()
    if status is StepStatus.UNKNOWN:
        reconcile.assert_awaited_once()
    else:
        mark_unknown.assert_awaited_once()


async def test_governance_event_stream_closes_after_revocation(monkeypatch) -> None:
    principal = Mock()
    runtime = SimpleNamespace(
        principal_for_token=AsyncMock(side_effect=UnauthorizedError("revoked")),
        approvals=AsyncMock(
            side_effect=[
                [{"approval_id": str(uuid.uuid4()), "status": "pending", "expires_at": "future"}]
            ]
        ),
    )
    request = Mock()
    request.headers = {"authorization": "Bearer fixture-token"}
    request.is_disconnected = AsyncMock(side_effect=[False, True])
    monkeypatch.setattr(api, "_runtime", lambda _request: runtime)
    response = await api.governance_events(request, principal)
    messages = [message async for message in response.body_iterator]
    assert messages == []
    runtime.approvals.assert_not_awaited()


@pytest.mark.parametrize(
    "fault",
    [
        "query_error",
        "original_error",
        "missing_fingerprint",
        "missing_call",
        "missing_usage",
        "invalid_usage",
        "negative_usage",
        "found_string",
    ],
)
async def test_unverified_reconciliation_keeps_unknown(monkeypatch, fault) -> None:
    call_id = uuid.uuid4()
    fingerprint = "a" * 64
    payload: dict[str, Any] = {
        "ok": True,
        "tool": "get_tool_receipt",
        "request_fingerprint": fingerprint,
        "usage": {"tokens": 0, "tool_calls": 1},
        "receipt": {"call_id": str(call_id), "request_fingerprint": fingerprint},
        "result": {
            "found": True,
            "is_error": False,
            "request_fingerprint": fingerprint,
            "receipt": {"call_id": str(call_id), "request_fingerprint": fingerprint},
            "original_result": {"exported_bytes": 2048},
            "usage": {"tokens": 0, "tool_calls": 1},
        },
    }
    body = payload["result"]
    if fault == "original_error":
        body["is_error"] = True
    elif fault == "missing_fingerprint":
        del body["request_fingerprint"]
    elif fault == "missing_call":
        del body["receipt"]["call_id"]
    elif fault == "missing_usage":
        del body["usage"]
    elif fault == "invalid_usage":
        body["usage"]["tokens"] = "NaN"
    elif fault == "negative_usage":
        body["usage"]["tokens"] = -1
    elif fault == "found_string":
        body["found"] = "true"
    result = McpCallResult(
        structured=payload, content_text="", is_error=fault == "query_error", raw={}
    )
    client = AsyncMock()
    client.call_tool.return_value = result
    gateway = Gateway(Mock(), registry=build_default_registry(), client=client)
    query = AsyncMock(return_value=body)
    if fault == "query_error":
        query.side_effect = McpError("fixture query error")
    monkeypatch.setattr("app.gating.gateway.query_receipt", query)
    mark_unknown = AsyncMock()
    settle = AsyncMock()
    monkeypatch.setattr("app.gating.gateway.core.record_recovery_blocked", mark_unknown)
    monkeypatch.setattr("app.gating.gateway.core.settle_and_succeed", settle)
    await gateway._reconcile_call(
        Run(run_id=uuid.uuid4()),
        RunStep(step_id=uuid.uuid4()),
        ToolCall(
            call_id=call_id,
            reconcile_attempts=0,
            action_fingerprint=fingerprint,
            receipt={"ref": "original-reservation"},
        ),
        owner={"worker_instance": "review", "fencing_token": 1},
    )
    mark_unknown.assert_awaited_once()
    settle.assert_not_awaited()


@pytest.mark.parametrize("entrypoint", ["worker", "executor"])
@pytest.mark.parametrize("status", [StepStatus.RUNNING, StepStatus.UNKNOWN])
async def test_registry_change_preserves_governance_recovery(
    monkeypatch, entrypoint, status
) -> None:
    gateway = Gateway(Mock(), registry=build_default_registry(), client=AsyncMock())
    action = GovernedToolAction(gateway)
    registry = ActionRegistry([action])
    run = Run(
        run_id=uuid.uuid4(),
        status=RunStatus.RUNNING,
        execution_config={"action_registry_version": "previous-registry"},
    )
    step = RunStep(
        step_id=uuid.uuid4(), operation=action.operation, status=status, run_id=run.run_id
    )
    get_run = AsyncMock(return_value=run)
    blocked = AsyncMock()
    fail = AsyncMock()
    deny = AsyncMock()
    monkeypatch.setattr("app.runs.repository.get_run", get_run)
    monkeypatch.setattr(gateway, "block_recovery", blocked)
    monkeypatch.setattr("app.runs.repository.fail_step", fail)
    monkeypatch.setattr("app.runs.repository.deny_step", deny)
    if entrypoint == "worker":
        monkeypatch.setattr("app.runs.repository.list_steps", AsyncMock(return_value=[step]))
        get_run.side_effect = [run, Run(status=RunStatus.FAILED)]
        worker = RunWorker(Mock(), registry=registry, instance_id="review")
        await worker._reconcile(run.run_id, 1)
    else:
        executor = ActionExecutor(Mock(), registry, instance_id="review", provider_factory=Mock())
        await executor.execute(run.run_id, 1, step, max_attempts=3, lease_uncertain=asyncio.Event())
    blocked.assert_awaited_once()
    fail.assert_not_awaited()
    deny.assert_not_awaited()

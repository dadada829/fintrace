"""P7 运行读模型集成测试（真实 PostgreSQL）。

覆盖：可见范围隔离、快照/事件/回放、键集游标、取消命令授权、终态 SSE。
报告正文的完整发布夹具不在本文件构造（需要 P5 全套快照/规则输入），
报告授权边界用“无发布记录/缺全局权限”两个受控失败覆盖。
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.db.models.runs import (
    BudgetDimension,
    BudgetLedger,
    LedgerOp,
    Run,
    RunStatus,
    RunStep,
    StepStatus,
)
from app.diligence.context_audit import (
    ContextSection,
    compress_sections,
    record_attribution_audit,
    save_context_audit,
)
from app.runs import repository
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config, seed_principal

pytestmark = pytest.mark.integration

TOKEN_B = "p7-fixture-principal-b-token-0123456789"
TOKEN_C = "p7-fixture-principal-c-token-0123456789"
A_PERMS = [
    "view",
    "view_run",
    "view_all_runs",
    "operate_run",
    "operate_all_runs",
    "view_report_content",
    "create_run",
]
B_PERMS = ["view", "view_run", "operate_run"]
LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}


@pytest_asyncio.fixture
async def p7(p6_factory, tmp_path) -> Any:
    await seed_principal(
        p6_factory, token=P6_TOKEN, permissions=A_PERMS, principal_id="principal-a"
    )
    await seed_principal(p6_factory, token=TOKEN_B, permissions=B_PERMS, principal_id="principal-b")
    await seed_principal(
        p6_factory, token=TOKEN_C, permissions=["view"], principal_id="principal-c"
    )
    app = make_p6_app(
        p6_factory,
        make_p6_config(tmp_path, inline_worker=False, p7={"enabled": True}),
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://fixture"
        ) as client,
    ):
        yield SimpleNamespace(client=client, factory=p6_factory, app=app)


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_run(factory, *, kind: str = "linear_audit") -> uuid.UUID:
    run = await repository.create_run(
        factory,
        kind=kind,
        plan=[
            repository.PlanStep(
                logical_step_id="s0",
                operation="fake.noop@1",
                canonical_args={"x": 1},
            )
        ],
        budget_limits=LIMITS,
        execution_config={"action_registry_version": "p7-test-v1"},
    )
    return run.run_id


async def _step(factory, run_id: uuid.UUID) -> RunStep:
    async with factory() as session:
        step = await session.scalar(
            select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_seq)
        )
        assert step is not None
        return cast(RunStep, step)


async def _append(
    factory,
    run_id: uuid.UUID,
    type_: str,
    payload: dict[str, Any],
    *,
    status: RunStatus | None = None,
) -> None:
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        assert run is not None
        if status is not None:
            run.status = status
            if status is RunStatus.SUCCEEDED:
                run.finished_at = datetime.now(UTC)
        repository.append_event(session, run, type_, payload)
        await session.commit()


async def _set_owner(factory, run_id: uuid.UUID, principal_id: str) -> None:
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        assert run is not None
        run.principal_id = principal_id
        await session.commit()


async def _finish_step(factory, run_id: uuid.UUID, *, attempt: int) -> None:
    async with factory() as session:
        step = await session.scalar(
            select(RunStep).where(RunStep.run_id == run_id).with_for_update()
        )
        assert step is not None
        step.status = StepStatus.SUCCEEDED
        step.attempt = attempt
        await session.commit()


async def _build_retry_history(factory, run_id: uuid.UUID) -> None:
    step = await _step(factory, run_id)
    payload = {
        "step_id": str(step.step_id),
        "step_seq": step.step_seq,
        "logical_step_id": step.logical_step_id,
    }
    await _append(factory, run_id, "step_started", {**payload, "attempt": 1})
    await _append(
        factory,
        run_id,
        "dispatch_intent",
        {"step_id": str(step.step_id), "attempt": 1, "ref": "ref-1"},
    )
    await _append(
        factory,
        run_id,
        "step_retry_scheduled",
        {**payload, "attempt": 2, "error": "temporary"},
    )
    await _append(factory, run_id, "step_started", {**payload, "attempt": 2})
    await _append(
        factory,
        run_id,
        "step_succeeded",
        {**payload, "attempt": 2},
        status=RunStatus.SUCCEEDED,
    )
    await _finish_step(factory, run_id, attempt=2)


async def test_visibility_isolation_and_snapshot(p7) -> None:
    owned = await _create_run(p7.factory, kind="governed_tools")
    await _set_owner(p7.factory, owned, "principal-a")
    unowned = await _create_run(p7.factory)

    response = await p7.client.get("/api/v1/p7/runs", headers=_headers(P6_TOKEN))
    assert response.status_code == 200
    items = response.json()["data"]["items"]
    assert {item["run_id"] for item in items} == {str(owned), str(unowned)}

    response = await p7.client.get("/api/v1/p7/runs", headers=_headers(TOKEN_B))
    assert response.status_code == 200
    assert response.json()["data"]["items"] == []

    response = await p7.client.get("/api/v1/p7/runs", headers=_headers(TOKEN_C))
    assert response.status_code == 403
    assert response.json()["code"] == "SYS_1005"

    response = await p7.client.get(f"/api/v1/p7/runs/{owned}", headers=_headers(P6_TOKEN))
    assert response.status_code == 200
    snapshot = response.json()["data"]
    assert snapshot["status"] == "pending"
    assert snapshot["event_watermark"] >= 2
    assert len(snapshot["steps"]) == 1
    assert snapshot["report"]["state"] == "not_published"

    response = await p7.client.get(f"/api/v1/p7/runs/{owned}", headers=_headers(TOKEN_B))
    assert response.status_code == 404
    assert response.json()["code"] == "SYS_1002"


async def test_events_paging_and_cursor_binding(p7) -> None:
    first = await _create_run(p7.factory)
    second = await _create_run(p7.factory)

    response = await p7.client.get("/api/v1/p7/runs?limit=1", headers=_headers(P6_TOKEN))
    page = response.json()["data"]
    assert len(page["items"]) == 1
    assert page["next_cursor"] is not None
    cursor = page["next_cursor"]

    response = await p7.client.get(
        f"/api/v1/p7/runs?limit=1&cursor={cursor}", headers=_headers(P6_TOKEN)
    )
    assert response.status_code == 200
    assert len(response.json()["data"]["items"]) == 1

    response = await p7.client.get(
        f"/api/v1/p7/runs?kind=linear_audit&cursor={cursor}", headers=_headers(P6_TOKEN)
    )
    assert response.status_code == 422
    assert "过滤条件" in response.json()["message"]

    target = first
    response = await p7.client.get(
        f"/api/v1/p7/runs/{target}/events?after=0&limit=2", headers=_headers(P6_TOKEN)
    )
    events = response.json()["data"]
    assert [item["event_id"] for item in events["events"]] == [1, 2]
    assert events["next_after"] == 2
    assert events["terminal"] is False

    response = await p7.client.get(
        f"/api/v1/p7/runs/{target}/events?after={events['watermark'] + 1}",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 422

    assert second != first


async def test_replay_marks_missing_attempt_fields_and_rebuilds_retry(p7) -> None:
    run_id = await _create_run(p7.factory, kind="governed_tools")
    await _set_owner(p7.factory, run_id, "principal-a")
    await _build_retry_history(p7.factory, run_id)

    response = await p7.client.get(f"/api/v1/p7/runs/{run_id}/replay", headers=_headers(P6_TOKEN))
    assert response.status_code == 200
    replay = response.json()["data"]
    assert replay["incomplete"] is False
    assert [(item["attempt"], item["status"]) for item in replay["attempts"]] == [
        (1, "failed"),
        (2, "succeeded"),
    ]
    assert replay["attempts"][0]["refs"] == ["ref-1"]
    assert replay["current_state"]["status"] == "succeeded"
    assert replay["timeline"][-1]["type"] == "step_succeeded"

    broken = await _create_run(p7.factory)
    step = await _step(p7.factory, broken)
    await _append(
        p7.factory,
        broken,
        "step_denied",
        {
            "step_id": str(step.step_id),
            "step_seq": step.step_seq,
            "reason": "bad args",
        },
        status=RunStatus.FAILED,
    )
    response = await p7.client.get(f"/api/v1/p7/runs/{broken}/replay", headers=_headers(P6_TOKEN))
    assert response.status_code == 200
    broken_replay = response.json()["data"]
    assert broken_replay["incomplete"] is True
    assert any("缺少合法 attempt" in reason for reason in broken_replay["incomplete_reasons"])
    assert broken_replay["attempts"] == []


async def _append_many(
    factory, run_id: uuid.UUID, type_: str, payload: dict[str, Any], count: int
) -> None:
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        assert run is not None
        for index in range(count):
            repository.append_event(session, run, type_, {**payload, "index": index})
        await session.commit()


async def test_replay_page_freezes_watermark_and_bounds_large_history(p7) -> None:
    run_id = await _create_run(p7.factory, kind="governed_tools")
    await _set_owner(p7.factory, run_id, "principal-a")
    await _build_retry_history(p7.factory, run_id)
    await _append_many(p7.factory, run_id, "workflow_progress", {"marker": "bulk"}, 2100)

    response = await p7.client.get(f"/api/v1/p7/runs/{run_id}", headers=_headers(P6_TOKEN))
    frozen = response.json()["data"]["event_watermark"]
    assert frozen > 2000

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/replay/page?limit=200",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 200, response.text
    first = response.json()["data"]
    assert first["schema_version"] == "p7-replay-paged-v1"
    assert first["watermark"] == frozen
    assert first["event_total"] == frozen
    assert len(first["timeline"]) == 200
    assert first["has_more"] is True
    assert first["next_cursor"]
    assert "step_started" in first["event_types"]

    # 第一页之后追加事件：冻结水位页不能包含它们，也不能造成重复/漏项。
    await _append_many(p7.factory, run_id, "workflow_progress", {"marker": "late"}, 7)

    seen: list[int] = [item["event_id"] for item in first["timeline"]]
    cursor = first["next_cursor"]
    pages = 1
    while cursor is not None:
        response = await p7.client.get(
            f"/api/v1/p7/runs/{run_id}/replay/page?cursor={cursor}",
            headers=_headers(P6_TOKEN),
        )
        assert response.status_code == 200, response.text
        page = response.json()["data"]
        assert page["watermark"] == frozen
        assert page["event_total"] == frozen
        seen.extend(item["event_id"] for item in page["timeline"])
        cursor = page["next_cursor"]
        pages += 1
        assert pages < 30

    assert seen == list(range(1, frozen + 1))
    assert len(seen) == len(set(seen))
    assert max(seen) == frozen

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/replay/attempts?watermark={frozen}",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 200, response.text
    attempts = response.json()["data"]
    assert attempts["event_total"] == frozen
    assert [(item["attempt"], item["status"]) for item in attempts["attempts"]] == [
        (1, "failed"),
        (2, "succeeded"),
    ]
    assert attempts["incomplete"] is False

    # 过滤条件与游标绑定：换过滤或换水位必须重新查询。
    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/replay/page?cursor={first['next_cursor']}&type=step_started",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 422
    assert "过滤条件" in response.json()["message"]

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/replay/page?type=step_started&limit=200",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 200
    assert all(item["type"] == "step_started" for item in response.json()["data"]["timeline"])


async def test_cancel_scope_and_duplicate_command(p7) -> None:
    run_id = await _create_run(p7.factory)

    response = await p7.client.post(f"/api/v1/p7/runs/{run_id}/cancel", headers=_headers(TOKEN_B))
    assert response.status_code == 404

    response = await p7.client.post(f"/api/v1/p7/runs/{run_id}/cancel", headers=_headers(P6_TOKEN))
    assert response.status_code == 202
    data = response.json()["data"]
    assert data["accepted"] is True
    assert data["cancel_requested_at"] is not None
    assert data["duplicate"] is False

    response = await p7.client.post(f"/api/v1/p7/runs/{run_id}/cancel", headers=_headers(P6_TOKEN))
    assert response.status_code == 202
    assert response.json()["data"]["duplicate"] is True


async def test_terminal_stream_replays_and_closes(p7) -> None:
    run_id = await _create_run(p7.factory)
    await _append(
        p7.factory,
        run_id,
        "run_succeeded",
        {},
        status=RunStatus.SUCCEEDED,
    )
    async with p7.client.stream(
        "GET",
        f"/api/v1/p7/runs/{run_id}/stream?after=0",
        headers=_headers(P6_TOKEN),
    ) as response:
        assert response.status_code == 200
        body = (await response.aread()).decode()
    assert "event: run_created" in body
    assert "event: run_succeeded" in body
    assert "id: 3" in body
    assert ": terminal" in body


async def test_report_and_claim_require_global_content_permission(p7) -> None:
    run_id = await _create_run(p7.factory)

    response = await p7.client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(P6_TOKEN))
    assert response.status_code == 404
    assert response.json()["code"] == "SYS_1002"

    response = await p7.client.get(f"/api/v1/p7/runs/{run_id}/report", headers=_headers(TOKEN_B))
    assert response.status_code == 403
    assert response.json()["code"] == "SYS_1005"

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/claims/not-a-uuid", headers=_headers(P6_TOKEN)
    )
    assert response.status_code == 422


async def test_legacy_run_endpoints_are_not_an_anonymous_bypass(p7) -> None:
    run_id = await _create_run(p7.factory)

    response = await p7.client.get(f"/api/v1/runs/{run_id}")
    assert response.status_code == 401

    response = await p7.client.get(f"/api/v1/runs/{run_id}", headers=_headers(TOKEN_B))
    assert response.status_code == 404

    response = await p7.client.get(f"/api/v1/runs/{run_id}", headers=_headers(P6_TOKEN))
    assert response.status_code == 200
    assert response.json()["data"]["run_id"] == str(run_id)


async def test_legacy_report_endpoint_uses_p7_read_authority(p7) -> None:
    run_id = await _create_run(p7.factory)

    response = await p7.client.get(f"/api/v1/runs/{run_id}/report")
    assert response.status_code == 401

    response = await p7.client.get(f"/api/v1/runs/{run_id}/report", headers=_headers(TOKEN_B))
    assert response.status_code == 403

    response = await p7.client.get(f"/api/v1/runs/{run_id}/report", headers=_headers(P6_TOKEN))
    assert response.status_code == 404


async def test_legacy_create_rejects_anonymous_linear_and_unregistered_input(p7) -> None:
    linear = {
        "kind": "linear_audit",
        "plan": [
            {
                "logical_step_id": "s0",
                "operation": "fake.noop@1",
                "canonical_args": {"x": 1},
            }
        ],
        "budget_limits": LIMITS,
    }
    response = await p7.client.post("/api/v1/runs", json=linear)
    assert response.status_code == 401

    response = await p7.client.post("/api/v1/runs", json=linear, headers=_headers(TOKEN_B))
    assert response.status_code == 403
    assert response.json()["code"] == "SYS_1005"

    response = await p7.client.post("/api/v1/runs", json=linear, headers=_headers(P6_TOKEN))
    assert response.status_code == 422

    diligence = {
        "kind": "due_diligence",
        "diligence": {
            "create_request_id": str(uuid.uuid4()),
            "input_sha256": "f" * 64,
        },
        "budget_limits": LIMITS,
    }
    response = await p7.client.post("/api/v1/runs", json=diligence, headers=_headers(P6_TOKEN))
    assert response.status_code == 404


async def test_context_audit_persists_and_is_readable(p7) -> None:
    run_id = await _create_run(p7.factory)
    step = await _step(p7.factory, run_id)

    class CountingTokens:
        id = "test-counter"
        version = "1"

        def count(self, text: str) -> int:
            return len(text.split())

    audit = compress_sections(
        [
            ContextSection("facts:1", "facts", "Revenue 100."),
            ContextSection("narrative:1", "narrative", "Repeated sentence."),
            ContextSection("narrative:2", "narrative", "Repeated sentence."),
        ],
        run_id=run_id,
        step_id=step.step_id,
        counter=CountingTokens(),
    )
    async with p7.factory() as session:
        artifact = await save_context_audit(session, run_id, step.step_id, audit)
        await session.commit()
        assert artifact.business_key.startswith(f"p7-context/{step.step_id}/")

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/contexts/{step.step_id}",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 200, response.text
    page = response.json()["data"]
    assert page["step_id"] == str(step.step_id)
    assert page["items"][0]["input_sha256"] == audit.input_sha256
    assert page["items"][0]["token_counter_id"] == "test-counter"
    assert page["items"][0]["after_bytes"] < page["items"][0]["before_bytes"]

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/contexts/{step.step_id}",
        headers=_headers(TOKEN_B),
    )
    assert response.status_code == 404

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/contexts/{uuid.uuid4()}",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 404


async def test_fenced_context_audit_write_blocks_on_lease(p7) -> None:
    run_id = await _create_run(p7.factory)
    step = await _step(p7.factory, run_id)
    worker_instance = "p7-context-writer"
    claimed = await repository.claim_run(
        p7.factory,
        run_id,
        worker_instance=worker_instance,
        lease_ttl_s=60,
    )
    assert claimed is not None
    body = {
        "model": "m",
        "messages": [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "{}"},
        ],
        "max_tokens": 1,
        "temperature": 0,
        "stream": False,
    }
    audit = await record_attribution_audit(
        p7.factory,
        run_id=run_id,
        step_id=step.step_id,
        body=body,
        policy_version="p7-context-v1",
        worker_instance=worker_instance,
        fencing_token=claimed[0],
    )
    assert audit.before_bytes == audit.after_bytes
    assert audit.status == "unchanged"

    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/contexts/{step.step_id}",
        headers=_headers(P6_TOKEN),
    )
    assert response.status_code == 200
    assert response.json()["data"]["items"][0]["input_sha256"] == audit.input_sha256

    # 同一 body/policy 幂等；再次写入不应产生第二个审计产物。
    await record_attribution_audit(
        p7.factory,
        run_id=run_id,
        step_id=step.step_id,
        body=body,
        policy_version="p7-context-v1",
        worker_instance=worker_instance,
        fencing_token=claimed[0],
    )
    response = await p7.client.get(
        f"/api/v1/p7/runs/{run_id}/contexts/{step.step_id}",
        headers=_headers(P6_TOKEN),
    )
    assert len(response.json()["data"]["items"]) == 1


async def test_cost_projection_separates_computed_usage_and_budget(p7) -> None:
    run_id = await _create_run(p7.factory)
    step = await _step(p7.factory, run_id)
    receipt = {
        "metered_retrieval": {
            "version": 1,
            "calls": {
                "key-1": {
                    "profile_hash": "p" * 64,
                    "attempts": [
                        {
                            "ref": "ref-cost-1",
                            "state": "settled",
                            "attempt_index": 0,
                            "usage": {"tokens": "100", "tool_calls": "1"},
                            "response": {
                                "status_code": 200,
                                "payload": {
                                    "model": "gpt-test",
                                    "usage": {
                                        "prompt_tokens": 60,
                                        "completion_tokens": 40,
                                        "total_tokens": 100,
                                    },
                                },
                            },
                        }
                    ],
                }
            },
        }
    }
    async with p7.factory() as session:
        current = await session.get(RunStep, step.step_id, with_for_update=True)
        assert current is not None
        current.receipt = receipt
        current.result = {
            "actual_cost": "0.0012",
            "cost_currency": "USD",
            "price_basis_sha256": "a" * 64,
        }
        session.add_all(
            [
                BudgetLedger(
                    run_id=run_id,
                    dimension=BudgetDimension.TOKENS,
                    op=LedgerOp.RESERVE,
                    amount=Decimal("100"),
                    ref="ref-cost-1",
                    detail={"model": "gpt-test", "provider": "fixture"},
                ),
                BudgetLedger(
                    run_id=run_id,
                    dimension=BudgetDimension.TOOL_CALLS,
                    op=LedgerOp.RESERVE,
                    amount=Decimal("1"),
                    ref="ref-cost-1",
                    detail={"model": "gpt-test", "provider": "fixture"},
                ),
                BudgetLedger(
                    run_id=run_id,
                    dimension=BudgetDimension.TOKENS,
                    op=LedgerOp.SETTLE,
                    amount=Decimal("100"),
                    ref="ref-cost-1",
                    detail={"model": "gpt-test", "provider": "fixture"},
                ),
                BudgetLedger(
                    run_id=run_id,
                    dimension=BudgetDimension.TOOL_CALLS,
                    op=LedgerOp.SETTLE,
                    amount=Decimal("1"),
                    ref="ref-cost-1",
                    detail={"model": "gpt-test", "provider": "fixture"},
                ),
            ]
        )
        await session.commit()

    response = await p7.client.get(f"/api/v1/p7/runs/{run_id}/cost", headers=_headers(P6_TOKEN))
    assert response.status_code == 200, response.text
    cost = response.json()["data"]
    assert cost["calls"][0]["computed_cost"] == "0.0012"
    assert cost["calls"][0]["currency"] == "USD"
    assert cost["calls"][0]["cost_status"] == "computed"
    assert cost["calls"][0]["usage"]["billable_tokens"] == "100"
    assert cost["calls"][0]["model"] == "gpt-test"
    assert cost["budget"]["spent"]["tokens"] == "100"
    assert cost["budget"]["reserved"]["tokens"] == "0"
    assert cost["budget"]["available"]["tokens"] == "900"
    assert cost["unknown_calls"] == 0
    assert cost["zero_model_confirmed"] is False
    assert cost["unallocated"]["call_count"] == 1

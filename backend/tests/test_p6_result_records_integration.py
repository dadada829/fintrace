"""真实 PG + 独立 MCP：100 组结果/凭据持久化及缓存恢复夹具。"""

from __future__ import annotations

import json
import uuid

import pytest
from sqlalchemy import select, text

from app.db.models.diligence import DiligenceArtifact
from app.db.models.runs import RunStep
from app.runs import repository as core
from app.workflow import repository as workflow
from tests.p6_acceptance_support import acceptance as acceptance
from tests.p6_acceptance_support import (
    approval_for,
    call_for,
    create_workflow,
    decide,
    evidence,
    execute,
    journal,
)
from tests.p6_record_fixtures import ROUTES, SHAPES, record_fixture

pytestmark = pytest.mark.integration


async def resume(ctx, run):
    progress = await workflow.load_progress(ctx.factory, run.run_id)
    await workflow.resume(
        ctx.factory, run.run_id, request_id=uuid.uuid4(), expected_version=progress["version"]
    )
    await execute(ctx, run)


@pytest.mark.parametrize("route", ROUTES)
async def test_25_result_fixtures_on_persisted_path(acceptance, tmp_path, monkeypatch, route):
    ctx = acceptance
    fixture_path = tmp_path / "output.json"
    monkeypatch.setenv("P6_FAKE_OUTPUT_FILE", str(fixture_path))
    await ctx.runtime.client.close()  # 新子进程显式继承受控夹具路径。
    tool = (
        "query_facts"
        if route == "direct-L0"
        else ("delete_document" if route == "receipt-L3" else "export_report")
    )
    queried = []
    actual = ctx.runtime.client.call_tool

    async def track(*args, **kwargs):
        queried.append(args[0])
        return await actual(*args, **kwargs)

    monkeypatch.setattr(ctx.runtime.client, "call_tool", track)
    for index in range(len(SHAPES)):
        name, secret, payload = record_fixture(index, route)
        fixture_path.write_text(
            json.dumps(
                {
                    "result": payload,
                    "receipt_extra": {"credentials": {"value": secret}, "padding": "r" * 16000},
                    "drop_response": route.startswith(("receipt", "cached")),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        run = await create_workflow(ctx, tool, suffix=name)
        await execute(ctx, run)
        approval = await approval_for(ctx, run)
        if approval:
            await decide(ctx, approval)
            await execute(ctx, run)
        original = await call_for(ctx, run)
        if route.startswith(("receipt", "cached")):
            assert original.status.value == "unknown"
            if route.startswith("cached"):
                settle = core.settle_and_succeed

                async def reject_parent(*args, **kwargs):
                    raise RuntimeError("fixture parent settlement interrupted")

                with monkeypatch.context() as patch:
                    patch.setattr(core, "settle_and_succeed", reject_parent)
                    await resume(ctx, run)
                assert core.settle_and_succeed is settle
                assert (await call_for(ctx, run)).status.value == "unknown"
                await ctx.runtime.client.close()  # 只凭 PG 缓存恢复，不依赖进程内对象。
            await resume(ctx, run)
        final = await core.get_run(ctx.factory, run.run_id)
        call = await call_for(ctx, run)
        assert final.status.value == "succeeded", (name, call.error)
        assert call.status.value == "succeeded"
        assert call.call_id == original.call_id and call.step_id == original.step_id
        assert final.budget_snapshot["tool_calls"]["spent"] == (
            "2" if route.startswith(("receipt", "cached")) else "1"
        )
        assert final.budget_snapshot["tool_calls"]["reserved"] == "0"
        async with ctx.factory() as session:
            step = await session.get(RunStep, call.step_id)
            rows = (
                await session.scalars(
                    select(DiligenceArtifact).where(
                        DiligenceArtifact.run_id == run.run_id,
                        DiligenceArtifact.kind == "p6-tool-result",
                    )
                )
            ).all()
            stored = rows[0].payload if rows else step.result
            assert stored["fixture_id"] == name
            assert stored["amount"] == "123.45" and stored["tokens_in"] == 7
            assert stored["confidence"] == 0.875
            assert stored["business_nested"] == payload["business_nested"]
            if index % 2:
                assert len(rows) == 1
                assert stored["large_business_text"] == payload["large_business_text"]
            assert len(json.dumps(step.result).encode()) <= 8192
            assert len(json.dumps(call.result_summary).encode()) <= 8192
            assert len(json.dumps(call.receipt).encode()) <= 1024
            # 扫原始 DB 行，不依赖 HTTP 再脱敏；涵盖结果、产物、查询缓存、审计、SSE 事件。
            for table in (
                "run_steps",
                "tool_calls",
                "diligence_artifacts",
                "audit_logs",
                "run_events",
            ):
                values = (
                    await session.scalars(
                        # table 来自上面的固定白名单。
                        text(f'SELECT row_to_json(t)::text FROM "{table}" t WHERE run_id=:run'),  # noqa: S608
                        {"run": run.run_id},
                    )
                ).all()
                assert secret not in "\n".join(values), (name, table)
        response = await ctx.client.get(f"/api/v1/runs/{run.run_id}/tool-calls")
        assert response.status_code == 200 and secret not in response.text
        assert "metered_retrieval" not in response.text and "padding" not in response.text
        replay = await ctx.runtime.tool_calls(run.run_id)
        assert replay[0]["call_id"] == str(call.call_id)
        assert len([r for r in journal(ctx) if r["call_id"] == str(call.call_id)]) == 1
        evidence(
            f"records-{name}",
            {
                "fixture": name,
                "shape": SHAPES[index],
                "route": route,
                "status": "passed",
                "run_id": str(run.run_id),
                "call_id": str(call.call_id),
                "managed_artifacts": len(rows),
                "large_text": bool(index % 2),
                "secret_leaks": 0,
                "budget": final.budget_snapshot,
            },
        )
    assert queried.count(tool) == 25
    assert queried.count("get_tool_receipt") == (
        25 if route.startswith(("receipt", "cached")) else 0
    )


async def test_result_artifact_and_settlement_roll_back_with_audit(
    acceptance, tmp_path, monkeypatch
):
    from app.gating import constants, gateway

    ctx = acceptance
    name, secret, payload = record_fixture(3, "atomic-rollback")
    path = tmp_path / "atomic-output.json"
    path.write_text(json.dumps({"result": payload}), encoding="utf-8")
    monkeypatch.setenv("P6_FAKE_OUTPUT_FILE", str(path))
    await ctx.runtime.client.close()
    original = gateway.append_audit

    async def reject_success(*args, **kwargs):
        if kwargs.get("event_type") == constants.AUDIT_EVENT_SUCCEEDED:
            raise RuntimeError("fixture success audit rejected")
        return await original(*args, **kwargs)

    run = await create_workflow(ctx, "query_facts", suffix=name)
    with monkeypatch.context() as patch:
        patch.setattr(gateway, "append_audit", reject_success)
        await execute(ctx, run)
    call = await call_for(ctx, run)
    assert call.status.value == "unknown"
    pending = await core.get_run(ctx.factory, run.run_id)
    assert pending.budget_snapshot["tool_calls"]["reserved"] == "1"
    assert pending.budget_snapshot["tool_calls"]["spent"] == "0"
    async with ctx.factory() as session:
        assert not (
            await session.scalars(
                select(DiligenceArtifact).where(
                    DiligenceArtifact.run_id == run.run_id,
                    DiligenceArtifact.kind == "p6-tool-result",
                )
            )
        ).all()
        step = await session.get(RunStep, call.step_id)
        assert step.result is None and secret not in json.dumps(step.receipt)
    await resume(ctx, run)
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.status.value == "succeeded" and len(journal(ctx)) == 1
    assert final.budget_snapshot["tool_calls"]["spent"] == "2"
    evidence(
        "artifact-atomic-rollback",
        {
            "status": "passed",
            "run_id": str(run.run_id),
            "call_id": str(call.call_id),
            "artifact_after_failed_commit": 0,
            "business_sends": len(journal(ctx)),
            "budget": final.budget_snapshot,
        },
    )


async def test_invalid_original_usage_cannot_persist_arbitrary_query_metadata(
    acceptance, tmp_path, monkeypatch
):
    ctx = acceptance
    secret = "fixture-invalid-original-usage-secret"
    path = tmp_path / "invalid-query.json"
    path.write_text(json.dumps({"drop_response": True}), encoding="utf-8")
    monkeypatch.setenv("P6_FAKE_OUTPUT_FILE", str(path))
    await ctx.runtime.client.close()
    actual = ctx.runtime.client.call_tool

    async def inject(*args, **kwargs):
        response = await actual(*args, **kwargs)
        if args[0] == "get_tool_receipt":
            response.structured["result"]["usage"]["tokens"] = secret
        return response

    monkeypatch.setattr(ctx.runtime.client, "call_tool", inject)
    run = await create_workflow(ctx, "query_facts")
    await execute(ctx, run)
    assert (await call_for(ctx, run)).status.value == "unknown"
    await resume(ctx, run)
    call = await call_for(ctx, run)
    assert call.status.value == "unknown" and len(journal(ctx)) == 1
    final = await core.get_run(ctx.factory, run.run_id)
    assert final.budget_snapshot["tool_calls"]["spent"] == "1"
    assert final.budget_snapshot["tool_calls"]["reserved"] == "1"
    async with ctx.factory() as session:
        step = await session.get(RunStep, call.step_id)
        assert secret not in json.dumps(step.receipt)
        attempt = step.receipt["metered_retrieval"]["calls"][f"p6-receipt:{call.call_id}"][
            "attempts"
        ][0]
        body = attempt["response"]["result"]
        assert attempt["state"] == "settled"
        assert body["found"] is False and body["invalid_receipt"] is True
        assert "usage" not in body and "original_result" not in body
    evidence(
        "invalid-original-usage",
        {
            "status": "passed",
            "run_id": str(run.run_id),
            "call_id": str(call.call_id),
            "secret_leaks": 0,
            "business_sends": len(journal(ctx)),
            "budget": final.budget_snapshot,
        },
    )


@pytest.mark.parametrize("route", ["direct", "receipt"])
async def test_deep_business_content_is_preserved_or_explicitly_blocked(
    acceptance, tmp_path, monkeypatch, route
):
    ctx = acceptance
    path = tmp_path / "deep-output.json"
    monkeypatch.setenv("P6_FAKE_OUTPUT_FILE", str(path))
    await ctx.runtime.client.close()
    deep = {"value": "keep-deep-business-value"}
    for _ in range(29):
        deep = {"nested": deep}
    for too_deep in (False, True):
        value = {"nested": deep} if too_deep else deep
        path.write_text(
            json.dumps({"result": {"depth_tree": value}, "drop_response": route == "receipt"}),
            encoding="utf-8",
        )
        run = await create_workflow(ctx, "query_facts")
        await execute(ctx, run)
        if route == "receipt":
            await resume(ctx, run)
        call = await call_for(ctx, run)
        final = await core.get_run(ctx.factory, run.run_id)
        async with ctx.factory() as session:
            step = await session.get(RunStep, call.step_id)
            if too_deep:
                assert call.status.value == "unknown" and step.result is None
                assert final.budget_snapshot["tool_calls"]["reserved"] == "1"
                assert final.budget_snapshot["tool_calls"]["spent"] == (
                    "1" if route == "receipt" else "0"
                )
            else:
                assert final.status.value == "succeeded" and call.status.value == "succeeded"
                assert step.result["depth_tree"] == value
                assert final.budget_snapshot["tool_calls"]["reserved"] == "0"
    evidence(
        f"deep-business-{route}",
        {
            "status": "passed",
            "allowed_tree_preserved": True,
            "over_depth_call": call.status.value,
            "budget": final.budget_snapshot,
            "business_sends": len(journal(ctx)),
        },
    )

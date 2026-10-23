"""真实 P5 发布 → 内容签核 → L2 审批 → 独立 MCP/SQLite 导出；受控业务输入。"""

import asyncio
import copy
import hashlib
import json
import os
import uuid
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import func, select, text

from app.config.models import GovernanceSection, RunsSection
from app.db.models.governance import (
    Approval,
    AuditLog,
    EffectStatus,
    GovernanceEffect,
    GovernanceResourcePin,
    PinStatus,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.runs import BudgetDimension, BudgetLedger, LedgerOp, RunEvent, RunStep
from app.gating.reports import set_report_grant
from app.gating.runtime import GovernanceRuntime
from app.mcp.client import McpError
from app.mcp.report_store import ReportStore, initialize_store
from app.mcp.report_types import ReportExportIntent
from app.runs import repository as core
from app.runs.actions import ActionRegistry
from app.runs.canonical import canonical_json
from app.runs.worker import RunWorker
from tests.p6_support import P6_PERMISSIONS, P6_TOKEN, make_p6_app, make_p6_config, seed_principal
from tests.test_p6_report_authority_integration import decide, grant
from tests.test_p6_report_authority_integration import report_context as report_context
from tests.test_p6_report_store import manifest

pytestmark = pytest.mark.integration


async def setup_export(ctx, tmp_path, **limits):
    await grant(ctx)
    signed = await decide(ctx)
    config = manifest(tmp_path, **limits)
    initialize_store(config)
    runtime = GovernanceRuntime(
        ctx.factory,
        GovernanceSection(enabled=True, expiry_scan_enabled=False, report_export=config),
        RunsSection(lease_ttl_s=60, heartbeat_interval_s=20),
    )
    registry = ActionRegistry([runtime.action])
    runtime.bind_action_registry(registry)
    await runtime.start()
    worker = RunWorker(
        ctx.factory,
        registry=registry,
        provider_root=str(tmp_path / "provider"),
        workflow_enabled=True,
    )
    intent = {
        "source_run_id": str(ctx.run.run_id),
        "artifact_id": str(ctx.report.artifact_id),
        "report_sha256": ctx.report.published_sha256,
        "bytes_sha256": ctx.report.bytes_sha256,
        "signoff_id": str(signed.decision_id),
        "signoff_version": signed.version,
        "target": "exports/report.json",
        "format": "json",
        "recipients": [],
    }
    return SimpleNamespace(ctx=ctx, runtime=runtime, worker=worker, intent=intent, manifest=config)


async def create_approved(value):
    result = await value.runtime.create_request(
        value.ctx.principal,
        create_request_id=uuid.uuid4(),
        tool="export_report",
        tool_input=value.intent,
        budget_limits={"tokens": "0", "tool_calls": "6", "replans": "0"},
        trace_id=None,
    )
    approval = result.approval
    await value.runtime.decide(
        value.ctx.principal,
        approval_id=approval.approval_id,
        decision="approve",
        reason="受控流程导出到本地",
        expected_version=approval.expected_version,
        intent_sha256=approval.intent_sha256,
        decision_request_id=uuid.uuid4(),
        confirm_target=None,
    )
    return result


async def run_worker(value, result):
    claim = await core.claim_run(
        value.ctx.factory,
        result.run.run_id,
        worker_instance=value.worker.instance_id,
        lease_ttl_s=60,
        include_workflows=True,
    )
    assert claim is not None
    await value.worker.execute_run(result.run.run_id, claim[0])


async def recover_worker(value, result):
    # 受控恢复队列与既有治理韧性夹具一致：仅解除 unknown 的核验挂起。
    # 原 execute_run 已退出，接管仍走真实 CAS，执行器只能查询原调用的持久回执。
    async with value.ctx.factory() as session:
        await session.execute(
            text(
                "UPDATE run_workflows SET phase='governed_pending', block_reason=NULL, "
                "version=version+1 WHERE run_id=:id "
                "AND phase='suspended' AND block_reason='unconfirmed_calls'"
            ),
            {"id": result.run.run_id},
        )
        await session.execute(
            text(
                "UPDATE runs SET lease_expires_at=clock_timestamp()-interval '1 second' "
                "WHERE run_id=:id AND lease_owner IS NOT NULL"
            ),
            {"id": result.run.run_id},
        )
        await session.commit()
    await run_worker(value, result)


async def check_metadata_boundary(value, run_ids, log_text):
    markdown = json.loads(value.ctx.report.data)["markdown"]
    marker = markdown[len(markdown) // 3 : len(markdown) // 3 + 200]
    assert len(marker) == 200
    encoded_marker = canonical_json(marker)[1:-1]
    async with value.ctx.factory() as session:
        fields = {
            "run_step_args": (RunStep.canonical_args, RunStep.run_id),
            "call_preview": (ToolCall.args_preview, ToolCall.run_id),
            "approval_impact": (Approval.impact_summary, Approval.run_id),
            "audit_payload": (AuditLog.payload, AuditLog.run_id),
            "run_events": (RunEvent.payload, RunEvent.run_id),
        }
        categories = {}
        for name, (column, run_column) in fields.items():
            rows = list(
                (await session.scalars(select(column).where(run_column.in_(run_ids)))).all()
            )
            assert rows, name
            categories[name] = rows
    for name, rows in categories.items():
        serialized = canonical_json(rows)
        assert "body_base64" not in serialized, name
        assert marker not in serialized and encoded_marker not in serialized, name
    assert "body_base64" not in log_text
    assert marker not in log_text and encoded_marker not in log_text
    evidence = {
        "published_bytes": len(value.ctx.report.data),
        "metadata_row_counts": {name: len(rows) for name, rows in categories.items()},
        "captured_log_characters": len(log_text),
        "body_marker_characters": len(marker),
        "body_base64_absent": True,
        "report_body_marker_absent": True,
    }
    await asyncio.to_thread(write_boundary_evidence, evidence)


def write_boundary_evidence(evidence):
    directory = os.environ.get("P6_REPORT_EXPORT_EVIDENCE_DIR")
    if directory:
        evidence_dir = Path(directory)
        evidence_dir.mkdir(parents=True, exist_ok=True)
        (evidence_dir / f"body-boundary-{uuid.uuid4().hex}.json").write_text(
            json.dumps(
                {
                    **evidence,
                    "candidate_sha256": os.environ.get("P6_CANDIDATE_SHA256"),
                    "candidate_nonce": os.environ.get("P6_CANDIDATE_NONCE"),
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


async def test_real_created_then_reused_with_current_call_receipts(
    report_context, tmp_path, caplog
):
    value = await setup_export(report_context, tmp_path)
    try:
        assert len(value.ctx.report.data) >= 70_000
        a = await create_approved(value)
        await run_worker(value, a)
        b = await create_approved(value)
        await run_worker(value, b)
        async with value.ctx.factory() as session:
            a_call = await session.get(ToolCall, a.call.call_id)
            b_call = await session.get(ToolCall, b.call.call_id)
            assert a_call.status is ToolCallStatus.SUCCEEDED
            assert b_call.status is ToolCallStatus.SUCCEEDED
            expected_preview = ReportExportIntent.model_validate(value.intent).model_dump(
                mode="json"
            )
            assert a_call.args_preview == b_call.args_preview == expected_preview
            expected_impact = (
                f"导出已发布报告 {value.ctx.report.report_key} 到 exports/report.json（json）；"
                f"内容签核 {value.intent['signoff_id']} 版本 {value.intent['signoff_version']}；"
                f"字节摘要 {value.ctx.report.bytes_sha256}"
            )
            for created in (a, b):
                approval = await session.get(Approval, created.approval.approval_id)
                assert approval.impact_summary == expected_impact
            assert a_call.result_summary["outcome"] == "created"
            assert b_call.result_summary["outcome"] == "reused"
            assert b_call.result_summary["call_id"] == str(b.call.call_id)
            assert b_call.result_summary["created_call_id"] == str(a.call.call_id)
            settled = await session.scalar(
                select(func.sum(BudgetLedger.amount)).where(
                    BudgetLedger.run_id.in_([a.run.run_id, b.run.run_id]),
                    BudgetLedger.op == LedgerOp.SETTLE,
                    BudgetLedger.dimension == BudgetDimension.TOOL_CALLS,
                )
            )
            assert settled == 2
        store = ReportStore(value.manifest)
        result = store.lookup(str(b.call.call_id), b.call.action_fingerprint)
        assert (
            store.read(
                result["result"]["artifact_ref"],
                value.ctx.principal.principal_id,
                value.ctx.report.report_key,
            )
            == value.ctx.report.data
        )
        with store.connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 2
        await check_metadata_boundary(value, [a.run.run_id, b.run.run_id], caplog.text)
    finally:
        await value.runtime.close()


@pytest.mark.parametrize("lost_response", [False, True])
async def test_real_quota_rejection_settles_and_releases_only_original_call(
    report_context, tmp_path, lost_response
):
    value = await setup_export(report_context, tmp_path, max_storage_bytes=1)
    original = value.runtime.client.call_tool
    dropped = False

    async def drop(name, args, **kwargs):
        nonlocal dropped
        result = await original(name, args, **kwargs)
        if lost_response and name == "export_report" and not dropped:
            dropped = True
            raise McpError("受控丢响应：执行端已提交拒绝")
        return result

    value.runtime.client.call_tool = drop
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        if lost_response:
            async with value.ctx.factory() as session:
                assert (
                    await session.get(ToolCall, created.call.call_id)
                ).status is ToolCallStatus.UNKNOWN
            await recover_worker(value, created)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is ToolCallStatus.FAILED
            assert call.result_summary["outcome"] == "rejected_not_executed"
            assert (await session.get(RunStep, call.step_id)).status.value == "failed"
            effect = await session.scalar(
                select(GovernanceEffect).where(GovernanceEffect.call_id == call.call_id)
            )
            assert effect.status is EffectStatus.NOT_EXECUTED
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(GovernanceResourcePin)
                    .where(
                        GovernanceResourcePin.call_id == call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
                == 0
            )
            settled = await session.scalar(
                select(func.sum(BudgetLedger.amount)).where(
                    BudgetLedger.run_id == created.run.run_id,
                    BudgetLedger.op == LedgerOp.SETTLE,
                    BudgetLedger.dimension == BudgetDimension.TOOL_CALLS,
                )
            )
            assert settled == (2 if lost_response else 1)
        assert (await core.get_run(value.ctx.factory, created.run.run_id)).status.value == "failed"
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 0
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    finally:
        await value.runtime.close()


async def test_real_success_lost_response_recovers_without_second_export(report_context, tmp_path):
    value = await setup_export(report_context, tmp_path)
    original = value.runtime.client.call_tool
    dropped = False

    async def drop(name, args, **kwargs):
        nonlocal dropped
        response = await original(name, args, **kwargs)
        if name == "export_report" and not dropped:
            dropped = True
            raise McpError("受控丢响应：执行端已提交成功")
        return response

    value.runtime.client.call_tool = drop
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        await recover_worker(value, created)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is ToolCallStatus.SUCCEEDED
            assert call.receipt["source"] == "mcp_receipt_lookup"
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    finally:
        await value.runtime.close()


async def test_reused_call_rejects_previous_call_receipt_then_queries_own_receipt(
    report_context, tmp_path
):
    value = await setup_export(report_context, tmp_path)
    original = value.runtime.client.call_tool
    first_response = None
    substituted = False

    async def substitute(name, args, **kwargs):
        nonlocal first_response, substituted
        response = await original(name, args, **kwargs)
        if name == "export_report":
            if first_response is None:
                first_response = copy.deepcopy(response.structured)
            elif not substituted:
                substituted = True
                # B 的真实复用已提交，故意以 A 的结果、外层指纹和回执冒充 B。
                return replace(response, structured=copy.deepcopy(first_response))
        return response

    value.runtime.client.call_tool = substitute
    try:
        a = await create_approved(value)
        await run_worker(value, a)
        b = await create_approved(value)
        await run_worker(value, b)
        assert substituted
        async with value.ctx.factory() as session:
            assert (await session.get(ToolCall, a.call.call_id)).status is ToolCallStatus.SUCCEEDED
            assert (await session.get(ToolCall, b.call.call_id)).status is ToolCallStatus.UNKNOWN
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(GovernanceResourcePin)
                    .where(
                        GovernanceResourcePin.call_id == b.call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
                > 0
            )
        stored = ReportStore(value.manifest).lookup(str(b.call.call_id), b.call.action_fingerprint)
        assert stored["result"]["outcome"] == "reused"
        assert stored["result"]["call_id"] == str(b.call.call_id)
        assert stored["result"]["created_call_id"] == str(a.call.call_id)

        await recover_worker(value, b)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, b.call.call_id)
            assert call.status is ToolCallStatus.SUCCEEDED
            assert call.receipt["source"] == "mcp_receipt_lookup"
            assert call.result_summary["outcome"] == "reused"
            assert call.result_summary["call_id"] == str(b.call.call_id)
            assert call.result_summary["created_call_id"] == str(a.call.call_id)
            for result, expected in ((a, 1), (b, 2)):
                assert (
                    await session.scalar(
                        select(func.sum(BudgetLedger.amount)).where(
                            BudgetLedger.run_id == result.run.run_id,
                            BudgetLedger.op == LedgerOp.SETTLE,
                            BudgetLedger.dimension == BudgetDimension.TOOL_CALLS,
                        )
                    )
                    == expected
                )
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 2
    finally:
        await value.runtime.close()


async def test_export_http_returns_published_bytes_and_rechecks_report_and_artifact_scope(
    report_context, tmp_path
):
    value = await setup_export(report_context, tmp_path)
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        stored = ReportStore(value.manifest).lookup(
            str(created.call.call_id), created.call.action_fingerprint
        )
        assert stored is not None
        artifact_ref = stored["result"]["artifact_ref"]
    finally:
        await value.runtime.close()

    other_token = "other-export-fixture-token-0123456789abcdef"
    other = await seed_principal(
        value.ctx.factory,
        principal_id="other-export-reviewer",
        token=other_token,
        permissions=[*P6_PERMISSIONS, "view_report_content", "sign_report_content"],
    )
    async with value.ctx.factory() as session:
        await set_report_grant(
            session,
            source_run_id=value.ctx.run.run_id,
            principal_id=other.principal_id,
            rights=["read"],
            expected_version=0,
            reason="仅允许读取来源报告，不转移导出产物归属",
            chain_id="governance",
        )
        await session.commit()
    config = make_p6_config(
        tmp_path,
        inline_worker=False,
        governance={"report_export": value.manifest, "expiry_scan_enabled": False},
    )
    app = make_p6_app(value.ctx.factory, config)
    path = f"/api/v1/governance/reports/{value.ctx.run.run_id}/exports/{artifact_ref}"
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        headers = {"Authorization": f"Bearer {P6_TOKEN}"}
        response = await client.get(path, headers=headers)
        assert response.status_code == 200, response.text
        assert response.content == value.ctx.report.data
        assert hashlib.sha256(response.content).hexdigest() == value.ctx.report.bytes_sha256
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Content-Type"] == "application/json"
        assert response.headers["Content-Disposition"].startswith("attachment;")

        # 同一来源报告的有效读取资格也不能取得另一主体导出的副本。
        other_headers = {"Authorization": f"Bearer {other_token}"}
        source = await client.get(
            f"/api/v1/governance/reports/{value.ctx.run.run_id}", headers=other_headers
        )
        assert source.status_code == 200, source.text
        denied = await client.get(path, headers=other_headers)
        assert denied.status_code == 404, denied.text
        assert value.ctx.report.data not in denied.content
        assert (await client.get(path)).status_code == 401
        assert (await client.get(path[:-64] + "0" * 64, headers=headers)).status_code == 404

        await grant(value.ctx, [], expected_version=1)
        revoked = await client.get(path, headers=headers)
        assert revoked.status_code == 404, revoked.text
        assert value.ctx.report.data not in revoked.content

        await grant(value.ctx, expected_version=2)
        assert (await client.get(path, headers=headers)).status_code == 200
        await seed_principal(
            value.ctx.factory,
            permissions=[*P6_PERMISSIONS, "sign_report_content"],
        )
        globally_revoked = await client.get(path, headers=headers)
        assert globally_revoked.status_code == 404, globally_revoked.text
        assert value.ctx.report.data not in globally_revoked.content
        assert (
            await client.get(f"/api/v1/governance/reports/{value.ctx.run.run_id}", headers=headers)
        ).status_code == 404


@pytest.mark.parametrize(
    "field,replacement",
    [
        ("deployment_id", "f" * 32),
        ("storage_id", "f" * 32),
        ("principal_id", "unrelated-reviewer"),
        ("request_sha256", "f" * 64),
        ("bytes_sha256", "f" * 64),
        ("final", False),
        ("final", None),
        ("artifact_ref", None),
        ("created_call_id", None),
    ],
    ids=[
        "wrong-deployment",
        "wrong-storage",
        "wrong-principal",
        "wrong-request-digest",
        "wrong-report-bytes",
        "nonfinal",
        "missing-final",
        "missing-artifact",
        "missing-creator",
    ],
)
async def test_untrusted_export_result_keeps_unknown_until_authoritative_receipt(
    report_context, tmp_path, field, replacement
):
    value = await setup_export(report_context, tmp_path)
    original = value.runtime.client.call_tool
    modified = False

    async def tamper(name, args, **kwargs):
        nonlocal modified
        response = await original(name, args, **kwargs)
        if name == "export_report" and not modified:
            modified = True
            payload = copy.deepcopy(response.structured)
            if replacement is None:
                payload["result"].pop(field)
            else:
                payload["result"][field] = replacement
            return replace(response, structured=payload)
        return response

    value.runtime.client.call_tool = tamper
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        assert modified
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is ToolCallStatus.UNKNOWN
            effect = await session.scalar(
                select(GovernanceEffect).where(GovernanceEffect.call_id == call.call_id)
            )
            assert effect.status is EffectStatus.UNKNOWN
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(GovernanceResourcePin)
                    .where(
                        GovernanceResourcePin.call_id == call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
                > 0
            )

        # 执行端已经持久提交真实效果；恢复只能按原调用查询，不能再次导出。
        await recover_worker(value, created)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is ToolCallStatus.SUCCEEDED
            assert call.receipt["source"] == "mcp_receipt_lookup"
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    finally:
        await value.runtime.close()


async def test_invalid_business_receipt_settles_query_then_valid_second_query_recovers(
    report_context, tmp_path
):
    value = await setup_export(report_context, tmp_path)
    original = value.runtime.client.call_tool
    business_sends = 0
    receipt_queries = 0

    async def with_invalid_first_query(name, args, **kwargs):
        nonlocal business_sends, receipt_queries
        response = await original(name, args, **kwargs)
        if name == "export_report":
            business_sends += 1
            raise McpError("受控丢响应：执行端成功已提交，后续只查询回执")
        if name == "get_tool_receipt":
            receipt_queries += 1
            if receipt_queries == 1:
                payload = copy.deepcopy(response.structured)
                payload["result"]["original_result"].pop("final")
                return replace(response, structured=payload)
        return response

    value.runtime.client.call_tool = with_invalid_first_query
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        await recover_worker(value, created)
        assert (business_sends, receipt_queries) == (1, 1)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is ToolCallStatus.UNKNOWN
            assert call.result_summary is None and call.result_digest is None
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(GovernanceResourcePin)
                    .where(
                        GovernanceResourcePin.call_id == call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
                > 0
            )
            effect = await session.scalar(
                select(GovernanceEffect).where(GovernanceEffect.call_id == call.call_id)
            )
            assert effect.status is EffectStatus.UNKNOWN
            settled = await session.scalar(
                select(func.sum(BudgetLedger.amount)).where(
                    BudgetLedger.run_id == created.run.run_id,
                    BudgetLedger.op == LedgerOp.SETTLE,
                    BudgetLedger.dimension == BudgetDimension.TOOL_CALLS,
                )
            )
            assert settled == 1
            step = await session.get(RunStep, call.step_id)
            queries = core._model_receipts(step)["metered_retrieval"]["calls"]
            attempts = queries[f"p6-receipt:{call.call_id}"]["attempts"]
            assert len(attempts) == 1 and attempts[0]["state"] == "settled"
            cached = attempts[0]["response"]["result"]
            assert cached["found"] is False and cached["invalid_receipt"] is True
            assert "original_result" not in cached

        await recover_worker(value, created)
        assert (business_sends, receipt_queries) == (1, 2)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is ToolCallStatus.SUCCEEDED
            assert call.receipt["source"] == "mcp_receipt_lookup"
            assert call.result_summary["outcome"] == "created"
            settled = await session.scalar(
                select(func.sum(BudgetLedger.amount)).where(
                    BudgetLedger.run_id == created.run.run_id,
                    BudgetLedger.op == LedgerOp.SETTLE,
                    BudgetLedger.dimension == BudgetDimension.TOOL_CALLS,
                )
            )
            assert settled == 3
            step = await session.get(RunStep, call.step_id)
            attempts = core._model_receipts(step)["metered_retrieval"]["calls"][
                f"p6-receipt:{call.call_id}"
            ]["attempts"]
            assert len(attempts) == 2 and all(item["state"] == "settled" for item in attempts)
        with ReportStore(value.manifest).connection(readonly=True) as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    finally:
        await value.runtime.close()

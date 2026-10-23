"""真实备份/恢复与独立 PG 历史核对；仅改 pytest 自有 SQLite 和随机 schema。"""

import asyncio
import json
import os
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.config.models import GovernanceSection, RunsSection
from app.db.models.governance import GovernanceResourcePin, PinStatus, ToolCall, ToolCallStatus
from app.errors import ConfigError
from app.gating.report_recovery import verify_recovery_history
from app.gating.runtime import GovernanceRuntime
from app.mcp.client import McpError
from app.mcp.report_store import ReportStore, initialize_store
from tests.test_p6_report_authority_integration import report_context as report_context
from tests.test_p6_report_export_integration import create_approved, run_worker, setup_export
from tests.test_p6_report_store import manifest

pytestmark = pytest.mark.integration


def evidence(scenario, **material):
    directory = os.environ.get("P6_REPORT_RECOVERY_EVIDENCE_DIR")
    if directory:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        with (path / f"{scenario}.json").open("x", encoding="utf-8") as output:
            json.dump(
                {
                    "scenario": scenario,
                    **material,
                    "candidate_sha256": os.environ.get("P6_CANDIDATE_SHA256"),
                    "candidate_nonce": os.environ.get("P6_CANDIDATE_NONCE"),
                },
                output,
                ensure_ascii=False,
                indent=2,
            )
            output.write("\n")


def backup(source: Path, destination: Path) -> None:
    # 原生 backup API 复制完整一致快照；不用直接复制可能仍有 WAL 的主文件。
    with (
        closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as reader,
        closing(sqlite3.connect(destination)) as writer,
    ):
        reader.backup(writer)


def restart(value):
    return GovernanceRuntime(
        value.ctx.factory,
        GovernanceSection(enabled=True, expiry_scan_enabled=False, report_export=value.manifest),
        RunsSection(lease_ttl_s=60, heartbeat_interval_s=20),
    )


@pytest.mark.parametrize("outcome", ["created", "rejected_not_executed"])
@pytest.mark.parametrize("snapshot", ["old", "current"])
async def test_offline_restore_requires_all_known_terminal_receipts(
    report_context, tmp_path, outcome, snapshot
):
    limits = {"max_storage_bytes": 1} if outcome == "rejected_not_executed" else {}
    value = await setup_export(report_context, tmp_path, **limits)
    database = Path(value.manifest["database_file"])
    old = tmp_path / "before-call.sqlite3"
    current = tmp_path / "after-call.sqlite3"
    await asyncio.to_thread(backup, database, old)
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        assert await verify_recovery_history(value.ctx.factory, value.manifest) == 1
        await asyncio.to_thread(backup, database, current)
    finally:
        await value.runtime.close()
    # 发送方和连接均已退出后，把快照还原到同一个冻结路径/存储身份。
    await asyncio.to_thread(backup, old if snapshot == "old" else current, database)
    restored = restart(value)
    try:
        if snapshot == "old":
            with pytest.raises(ConfigError, match="停止接入"):
                await restored.start()
            assert restored.client._client is None  # 启动失败发生在 MCP 新发送进程之前。
        else:
            await restored.start()
            persisted = await asyncio.to_thread(
                ReportStore(value.manifest, readonly=True).lookup,
                str(created.call.call_id),
                created.call.action_fingerprint,
            )
            assert persisted["result"]["outcome"] == outcome
            assert persisted["result"]["call_id"] == str(created.call.call_id)
        async with value.ctx.factory() as session:
            call = await session.get(ToolCall, created.call.call_id)
            assert call.status is (
                ToolCallStatus.SUCCEEDED if outcome == "created" else ToolCallStatus.FAILED
            )
        evidence(
            f"restore-{outcome}-{snapshot}",
            startup_ready=snapshot == "current",
            known_receipts=1,
            original_status=call.status.value,
        )
    finally:
        await restored.close()


async def test_rollback_of_unconfirmed_call_stops_startup_and_keeps_pin(report_context, tmp_path):
    value = await setup_export(report_context, tmp_path)
    database = Path(value.manifest["database_file"])
    old = tmp_path / "before-unconfirmed.sqlite3"
    current = tmp_path / "committed-but-unconfirmed.sqlite3"
    await asyncio.to_thread(backup, database, old)
    send = value.runtime.client.call_tool

    async def lose_response(name, args, **kwargs):
        result = await send(name, args, **kwargs)
        if name == "export_report":
            raise McpError("受控已提交后丢响应")
        return result

    value.runtime.client.call_tool = lose_response
    try:
        created = await create_approved(value)
        await run_worker(value, created)
        await asyncio.to_thread(backup, database, current)
    finally:
        await value.runtime.close()
    await asyncio.to_thread(backup, old, database)
    rejected = restart(value)
    try:
        with pytest.raises(ConfigError):
            await rejected.start()
        assert rejected.client._client is None
        async with value.ctx.factory() as session:
            assert (
                await session.get(ToolCall, created.call.call_id)
            ).status is ToolCallStatus.UNKNOWN
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(GovernanceResourcePin)
                    .where(
                        GovernanceResourcePin.call_id == created.call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
                == 1
            )
    finally:
        await rejected.close()
    await asyncio.to_thread(backup, current, database)
    repaired = restart(value)
    try:
        await repaired.start()
        assert await verify_recovery_history(value.ctx.factory, value.manifest) == 1
        async with value.ctx.factory() as session:
            # 启动核验只读：不会把存在回执的 unknown 擅自结算或解挂。
            assert (
                await session.get(ToolCall, created.call.call_id)
            ).status is ToolCallStatus.UNKNOWN
        evidence(
            "unconfirmed-rollback-repair",
            startup_blocked=True,
            repaired_ready=True,
            pin_preserved=True,
            original_status="unknown",
        )
    finally:
        await repaired.close()


async def test_approved_but_not_dispatched_call_does_not_require_a_receipt(
    report_context, tmp_path
):
    value = await setup_export(report_context, tmp_path)
    try:
        created = await create_approved(value)
    finally:
        await value.runtime.close()
    restored = restart(value)
    try:
        await restored.start()
        assert await verify_recovery_history(value.ctx.factory, value.manifest) == 0
        assert (
            ReportStore(value.manifest).lookup(
                str(created.call.call_id), created.call.action_fingerprint
            )
            is None
        )
        evidence("approved-unsent", ready=True, checked_receipts=0)
    finally:
        await restored.close()


async def test_history_from_another_explicit_deployment_is_not_imported(report_context, tmp_path):
    value = await setup_export(report_context, tmp_path)
    try:
        created = await create_approved(value)
        await run_worker(value, created)
    finally:
        await value.runtime.close()
    other_dir = tmp_path / "other-deployment"
    await asyncio.to_thread(other_dir.mkdir)
    other = manifest(other_dir, deployment_id=uuid.uuid4().hex, storage_id=uuid.uuid4().hex)
    await asyncio.to_thread(initialize_store, other)
    assert other["deployment_id"] != value.manifest["deployment_id"]
    assert await verify_recovery_history(value.ctx.factory, other) == 0
    evidence("foreign-deployment", ready=True, checked_receipts=0)

"""真实 Chrome 内容签核、L2 审批与导出读回；AAPL 受控报告不代表人工认可。"""

import asyncio
import hashlib
import json
import os
import shutil
import socket
import uuid
from pathlib import Path

import pytest
import uvicorn
from sqlalchemy import select

from app.db.models.governance import Approval, ToolCall, ToolCallStatus
from app.db.models.report_exports import ReportAuthority, ReportSignoff
from app.mcp.report_store import ReportStore, initialize_store
from app.mcp.report_types import ReportExportIntent, effect_key
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config
from tests.test_p6_report_authority_integration import grant
from tests.test_p6_report_authority_integration import report_context as report_context
from tests.test_p6_report_store import manifest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration


async def test_real_chrome_report_signoff_approval_and_authorized_export(report_context, tmp_path):
    node = shutil.which("node")
    browser = Path(
        os.environ.get(
            "P6_BROWSER_EXECUTABLE", "C:/Program Files/Google/Chrome/Application/chrome.exe"
        )
    )
    assert node and await asyncio.to_thread(browser.is_file), (
        "真实 Chrome/Node 不可用，不能跳过内容签核和真实导出验收"
    )
    ctx = report_context
    await grant(ctx)
    config = manifest(tmp_path)
    initialize_store(config)
    target = "exports/browser-report-" + uuid.uuid4().hex + ".json"
    expected_intent = ReportExportIntent(
        source_run_id=str(ctx.run.run_id),
        artifact_id=str(ctx.report.artifact_id),
        report_sha256=ctx.report.published_sha256,
        bytes_sha256=ctx.report.bytes_sha256,
        signoff_id=str(uuid.UUID(int=0)),
        signoff_version=1,
        target=target,
    )
    expected_ref = effect_key(config["deployment_id"], ctx.principal.principal_id, expected_intent)
    app = make_p6_app(
        ctx.factory,
        make_p6_config(
            tmp_path,
            inline_worker=True,
            governance={"report_export": config, "expiry_scan_enabled": False},
        ),
    )
    evidence = Path(os.environ.get("P6_ACCEPTANCE_EVIDENCE_DIR", str(tmp_path / "evidence")))
    await asyncio.to_thread(evidence.mkdir, parents=True, exist_ok=True)
    output = evidence / "report-signoff-export-browser.json"
    assert not await asyncio.to_thread(output.exists), "不能覆盖已有浏览器证据"
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="error",
            access_log=False,
            log_config=None,
            timeout_graceful_shutdown=2,
        )
    )
    task = asyncio.create_task(server.serve(sockets=[listener]))
    try:
        async with asyncio.timeout(25):
            while not server.started:
                if task.done():
                    await task
                    pytest.fail("真实本地 HTTP 服务未启动")
                await asyncio.sleep(0.02)
        env = {
            **os.environ,
            "P6_BROWSER_BASE_URL": f"http://127.0.0.1:{port}",
            "P6_BROWSER_TOKEN": P6_TOKEN,
            "P6_BROWSER_EXECUTABLE": str(browser),
            "P6_REPORT_RUN_ID": str(ctx.run.run_id),
            "P6_REPORT_TARGET": target,
            "P6_REPORT_BYTES_SHA256": ctx.report.bytes_sha256,
            "P6_REPORT_BYTES": str(len(ctx.report.data)),
            "P6_REPORT_ARTIFACT_REF": expected_ref,
        }
        probe = await asyncio.create_subprocess_exec(
            node,
            str(ROOT / "scripts/p6_report_browser_probe.cjs"),
            str(output),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(probe.communicate(), timeout=120)
        finally:
            if probe.returncode is None:
                probe.kill()
                await probe.wait()
        assert probe.returncode == 0, stderr.decode("utf-8", errors="replace")
        assert stdout == b""
        encoded = await asyncio.to_thread(output.read_bytes)
        assert P6_TOKEN.encode() not in encoded
        assert ctx.report.data not in encoded
        proof = json.loads(encoded)
        assert proof["browser"].startswith(("Chrome/", "HeadlessChrome/"))
        assert proof["full_report_rendered"] and proof["refresh_token_cleared"]
        assert proof["browser_storage_empty"] and proof["approval_preview_excludes_body"]
        assert proof["errors"] == [] and proof["signoff_version"] == 3
        assert proof["final_call_status"] == "succeeded" and proof["artifact_ref"] == expected_ref
        assert proof["download"]["sha256"] == ctx.report.bytes_sha256
        assert proof["download"]["bytes"] == len(ctx.report.data)
        call_id = uuid.UUID(proof["created"]["call_id"])
        async with ctx.factory() as session:
            call = await session.get(ToolCall, call_id)
            approval = await session.get(Approval, uuid.UUID(proof["created"]["approval_id"]))
            head = await session.get(ReportAuthority, ctx.report.report_key)
            decisions = (
                (
                    await session.execute(
                        select(ReportSignoff)
                        .where(ReportSignoff.report_key == ctx.report.report_key)
                        .order_by(ReportSignoff.version)
                    )
                )
                .scalars()
                .all()
            )
            assert [row.decision for row in decisions] == ["approve", "withdraw", "approve"]
            assert head.version == 3 and str(head.decision_id) == proof["signoff_id"]
            assert approval.status.value == "approved"
            assert proof["approval_bindings"][0]["intent_sha256"] == approval.intent_sha256
            assert call.status is ToolCallStatus.SUCCEEDED
            assert call.result_summary["outcome"] == "created"
            assert call.result_summary["artifact_ref"] == expected_ref
            request_fingerprint = call.action_fingerprint
        store = ReportStore(config, readonly=True)
        original = store.lookup(str(call_id), request_fingerprint)
        data = store.read(expected_ref, ctx.principal.principal_id, ctx.report.report_key)
        assert data == ctx.report.data
        assert hashlib.sha256(data).hexdigest() == proof["download"]["sha256"]
        assert original["result"]["call_id"] == str(call_id)
        with store.connection() as connection:
            assert connection.execute("SELECT count(*) FROM artifacts").fetchone()[0] == 1
            assert connection.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    finally:
        server.should_exit = True
        try:
            await asyncio.wait_for(task, timeout=20)
        finally:
            listener.close()

"""真实 Chrome、HTTP/SSE 与受限 PG 登录；只允许假 MCP 业务动作。"""

import asyncio
import json
import os
import shutil
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from tests.p6_support import P6_TOKEN
from tests.test_p6_audit_permissions_integration import isolated as isolated
from tests.test_p6_decision_races_integration import context as context

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration


@pytest.mark.parametrize("mode", ["approve-L2", "deny-L2", "approve-L3"])
async def test_real_browser_approval_refresh_and_sse(context, isolated, tmp_path, mode):
    node = shutil.which("node")
    browser = Path(
        os.environ.get(
            "P6_BROWSER_EXECUTABLE", "C:/Program Files/Google/Chrome/Application/chrome.exe"
        )
    )
    assert node and await asyncio.to_thread(browser.is_file), (
        "真实浏览器/Node 不可用，不能以跳过充作通过"
    )
    ready = tmp_path / "server-ready.json"
    evidence = Path(os.environ.get("P6_ACCEPTANCE_EVIDENCE_DIR", str(tmp_path / "evidence")))
    await asyncio.to_thread(evidence.mkdir, parents=True, exist_ok=True)
    output = evidence / f"{mode}.json"
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "P6_BROWSER_TEST_DATABASE_URL": isolated["urls"]["application"]
        .set(drivername="postgresql+asyncpg")
        .render_as_string(hide_password=False),
    }
    with (tmp_path / "server.log").open("wb") as log:
        server = await asyncio.create_subprocess_exec(
            sys.executable,
            str(ROOT / "scripts/p6_browser_server_probe.py"),
            "--schema",
            context.schema,
            "--ready-file",
            str(ready),
            "--workspace",
            str(tmp_path),
            env=env,
            stdout=log,
            stderr=log,
        )
    try:
        async with asyncio.timeout(25):
            while not ready.exists():
                assert server.returncode is None, "真实 HTTP 服务启动失败，详见临时 server.log"
                await asyncio.sleep(0.05)
        service = json.loads(ready.read_text(encoding="utf-8"))
        env = {
            **os.environ,
            "P6_BROWSER_BASE_URL": service["base_url"],
            "P6_BROWSER_TOKEN": P6_TOKEN,
            "P6_BROWSER_EXECUTABLE": str(browser),
        }
        probe = await asyncio.create_subprocess_exec(
            node,
            str(ROOT / "scripts/p6_browser_probe.cjs"),
            str(output),
            mode,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _stdout, stderr = await asyncio.wait_for(probe.communicate(), timeout=90)
        finally:
            if probe.returncode is None:
                probe.kill()
                await probe.wait()
        assert probe.returncode == 0, stderr.decode("utf-8", errors="replace")
        proof = json.loads(output.read_text(encoding="utf-8"))
        assert proof["browser"].startswith(("Chrome/", "HeadlessChrome/"))
        assert proof["refresh_token_cleared"] and proof["streams"] == 2
        assert proof["errors"] == []
        call_id = proof["created"]["call_id"]
        async with asyncio.timeout(20):
            while True:
                calls = (
                    await context.client.get(
                        f"/api/v1/runs/{proof['created']['run_id']}/tool-calls"
                    )
                ).json()["data"]["items"]
                call = next(c for c in calls if c["call_id"] == call_id)
                if call["status"] == ("denied" if mode.startswith("deny") else "succeeded"):
                    break
                await asyncio.sleep(0.05)
        journal = (
            [json.loads(line) for line in context.journal.read_text(encoding="utf-8").splitlines()]
            if context.journal.exists()
            else []
        )
        assert len(journal) == (0 if mode.startswith("deny") else 1)
        async with context.factory() as session:
            approval = (
                (
                    await session.execute(
                        text(
                            "SELECT status,intent_sha256,expected_version,reason FROM approvals "
                            "WHERE approval_id=:id"
                        ),
                        {"id": uuid.UUID(proof["created"]["approval_id"])},
                    )
                )
                .mappings()
                .one()
            )
        assert approval["reason"] == "fixture browser decision"
        assert all(
            b["intent_sha256"] == approval["intent_sha256"] for b in proof["decision_bindings"]
        )
        assert len(proof["decision_bindings"]) == (2 if mode.endswith("L3") else 1)
        proof.update(
            {
                "database_role": service["role"],
                "business_sends": len(journal),
                "final_call_status": call["status"],
                "binding_verified": True,
            }
        )
        output.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    finally:
        if server.returncode is None:
            server.kill()
        await server.wait()

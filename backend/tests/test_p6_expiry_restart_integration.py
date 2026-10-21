"""真实应用进程终止/重启后自动到期；不改到期时间，不访问审批页面或到期 API。"""

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config
from tests.test_p6_audit_permissions_integration import isolated as isolated
from tests.test_p6_creation_races_integration import payload
from tests.test_p6_decision_races_integration import context as context
from tests.test_p6_decision_races_integration import decision_body, evidence

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]


async def state(ctx, call_id):
    async with ctx.factory() as session:
        row = (
            (
                await session.execute(
                    text(
                        "SELECT a.status AS approval,c.status AS call,"
                        "r.status AS run,s.status AS step,"
                        "g.status AS grant,q.status AS request,c.error,clock_timestamp() AS now,"
                        "a.expires_at AS approval_expiry,g.expires_at AS grant_expiry,"
                        "c.deadline_at,"
                        "(SELECT count(*) FROM governance_resource_pins p "
                        "WHERE p.call_id=c.call_id "
                        "AND p.released_at IS NULL) AS active_pins,"
                        "(SELECT count(*) FROM budget_ledger b WHERE b.run_id=r.run_id) "
                        "AS budget_rows,"
                        "(SELECT count(*) FROM run_events e WHERE e.run_id=r.run_id "
                        "AND e.type='approval_expired') AS expiry_events "
                        "FROM tool_calls c JOIN approvals a ON a.call_id=c.call_id "
                        "JOIN runs r ON r.run_id=c.run_id JOIN run_steps s ON s.step_id=c.step_id "
                        "JOIN governance_requests q ON q.run_id=c.run_id "
                        "LEFT JOIN approval_grants g ON g.call_id=c.call_id WHERE c.call_id=:id"
                    ),
                    {"id": uuid.UUID(call_id)},
                )
            )
            .mappings()
            .one()
        )
        return dict(row)


async def launch(ctx, isolated, tmp_path, suffix):
    ready = tmp_path / f"{suffix}.json"
    log = (tmp_path / f"{suffix}.log").open("wb")
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "P6_EXPIRY_TEST_DATABASE_URL": isolated["urls"]["application"]
        .set(drivername="postgresql+asyncpg")
        .render_as_string(hide_password=False),
    }
    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            str(ROOT / "scripts/p6_expiry_restart_probe.py"),
            "--schema",
            ctx.schema,
            "--ready-file",
            str(ready),
            env=env,
            stdout=log,
            stderr=log,
        )
    finally:
        log.close()
    try:
        async with asyncio.timeout(20):
            while not ready.exists():
                assert process.returncode is None, "到期探针启动失败，详见临时子进程日志"
                await asyncio.sleep(0.05)
        return process, json.loads(ready.read_text(encoding="utf-8"))
    except BaseException:
        await stop(process)
        raise


async def stop(process):
    if process.returncode is None:
        process.kill()
    await asyncio.wait_for(process.wait(), timeout=10)


@pytest.mark.parametrize("kind", ["pending", "grant", "deadline"])
async def test_restart_scanner_expires_without_browser_or_http(context, isolated, tmp_path, kind):
    ctx = context
    config = make_p6_config(
        tmp_path,
        inline_worker=False,
        governance={
            "expiry_scan_enabled": False,
            "approval_ttl_s": 30 if kind == "pending" else 600,
            "grant_ttl_s": 60 if kind == "deadline" else 30,
            "call_deadline_s": 60,
        },
    )
    app = make_p6_app(ctx.factory, config)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url="http://fixture",
            headers={"Authorization": f"Bearer {P6_TOKEN}"},
        ) as client,
    ):
        response = await client.post("/api/v1/governance/requests", json=payload())
        assert response.status_code == 202
        created = response.json()["data"]
        if kind != "pending":
            async with ctx.factory() as session:
                row = (
                    (
                        await session.execute(
                            text(
                                "SELECT approval_id,expected_version,intent_sha256 "
                                "FROM approvals WHERE approval_id=:id"
                            ),
                            {"id": uuid.UUID(created["approval_id"])},
                        )
                    )
                    .mappings()
                    .one()
                )
            decision = await client.post(
                f"/api/v1/approvals/{created['approval_id']}/decisions",
                json=decision_body(dict(row)),
            )
            assert decision.status_code == 200
    # 请求进程生命周期已关闭，此后只有 SQL 观察和子进程，完全没有 HTTP/浏览器操作。
    before = await state(ctx, created["call_id"])
    assert before["active_pins"] > 0 and before["budget_rows"] == 0
    expiry = before[
        {"pending": "approval_expiry", "grant": "grant_expiry", "deadline": "deadline_at"}[kind]
    ]
    first, first_ready = await launch(ctx, isolated, tmp_path, "first")
    try:
        live = await state(ctx, created["call_id"])
        assert live["now"] < expiry and live["call"] == "pending"
    finally:
        await stop(first)
    # 真实时钟越过自然 TTL；服务停机期间没有人为推进时钟或 SQL 修改期限。
    async with asyncio.timeout(75):
        while True:
            offline = await state(ctx, created["call_id"])
            if offline["now"] >= expiry:
                break
            await asyncio.sleep(0.1)
    assert offline["call"] == "pending" and offline["active_pins"] == before["active_pins"]
    second, second_ready = await launch(ctx, isolated, tmp_path, "second")
    try:
        assert first_ready["pid"] != second_ready["pid"]
        async with asyncio.timeout(15):
            while True:
                final = await state(ctx, created["call_id"])
                if final["call"] == "denied":
                    break
                await asyncio.sleep(0.05)
        assert final["run"] == "failed" and final["step"] == "denied"
        assert final["request"] == "expired" and final["active_pins"] == 0
        assert final["budget_rows"] == 0 and final["expiry_events"] == 1
        assert final["approval"] == ("expired" if kind == "pending" else "approved")
        assert final["grant"] == (None if kind == "pending" else "invalidated")
        assert (
            final["error"]
            == {
                "pending": "approval_expired",
                "grant": "grant_expired",
                "deadline": "call_deadline_expired",
            }[kind]
        )
        await asyncio.sleep(0.3)
        repeated = await state(ctx, created["call_id"])
        assert {k: v for k, v in repeated.items() if k != "now"} == {
            k: v for k, v in final.items() if k != "now"
        }
        assert not ctx.journal.exists()
        evidence(
            f"automatic-expiry-{kind}",
            {
                "first": first_ready,
                "restarted": second_ready,
                "natural_expiry": expiry.isoformat(),
                "offline_observed": offline["now"].isoformat(),
                "final": {k: str(v) if hasattr(v, "isoformat") else v for k, v in final.items()},
                "http_after_create_and_decision": 0,
                "expiry_sql_updates": 0,
            },
        )
    finally:
        await stop(second)

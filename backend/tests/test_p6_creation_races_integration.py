"""真实受限登录验证创建竞争及已提交响应丢失；不发送业务动作。"""

import asyncio
import json
import uuid

import httpx
import pytest
from sqlalchemy import text

from tests.p6_support import seed_principal
from tests.test_p6_audit_permissions_integration import isolated as isolated
from tests.test_p6_decision_races_integration import context as context
from tests.test_p6_decision_races_integration import evidence

pytestmark = pytest.mark.integration


def payload():
    suffix = uuid.uuid4().hex
    return {
        "create_request_id": str(uuid.uuid4()),
        "tool": "export_report",
        "input": {
            "report_id": suffix,
            "report_sha256": "a" * 64,
            "target": f"exports/{suffix}.pdf",
            "format": "pdf",
        },
    }


async def snapshot(ctx):
    async with ctx.factory() as session:
        return {
            table: await session.scalar(text(f"SELECT count(*) FROM {table}"))  # noqa: S608 - 固定表清单
            for table in (
                "runs",
                "run_steps",
                "run_events",
                "governance_requests",
                "tool_calls",
                "approvals",
                "governance_resource_pins",
                "governance_effects",
                "budget_ledger",
                "audit_logs",
            )
        }


async def concurrent_create(ctx, bodies):
    control = ctx.admin.connect()
    transaction = control.begin()
    tasks = []
    try:
        # SHARE 允许两边先读不存在，阻塞 INSERT；修后第二边会先等请求 advisory 锁。
        control.execute(text(f'LOCK TABLE "{ctx.schema}".governance_requests IN SHARE MODE'))
        tasks = [
            asyncio.create_task(ctx.client.post("/api/v1/governance/requests", json=b))
            for b in bodies
        ]
        async with asyncio.timeout(15):
            while True:
                with ctx.admin.connect() as observer:
                    waits = [
                        dict(r)
                        for r in observer.execute(
                            text(
                                "SELECT pid,wait_event FROM pg_stat_activity WHERE usename=:role "
                                "AND application_name=:name AND wait_event_type='Lock'"
                            ),
                            {"role": ctx.role, "name": ctx.application_name},
                        ).mappings()
                    ]
                if len(waits) == len(tasks):
                    break
                assert not any(t.done() for t in tasks), "请求未进入冻结边界"
                await asyncio.sleep(0.01)
        transaction.commit()
        async with asyncio.timeout(25):
            return await asyncio.gather(*tasks, return_exceptions=True), waits
    finally:
        if transaction.is_active:
            transaction.rollback()
        control.close()
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.parametrize("changed", [False, True])
async def test_concurrent_create_replays_or_rejects_changed_input(context, changed):
    first = payload()
    second = {**first, "input": {**first["input"], "report_sha256": "b" * 64}} if changed else first
    before = await snapshot(context)
    results, waits = await concurrent_create(context, [first, second])
    statuses = [
        r.status_code if isinstance(r, httpx.Response) else type(r).__name__ for r in results
    ]
    evidence(f"create-race-{changed}", {"statuses": statuses, "waits": waits})
    assert sorted(statuses, key=str) == ([202, 409] if changed else [202, 202])
    winner = next(r for r in results if r.status_code == 202)
    after = await snapshot(context)
    assert after["runs"] - before["runs"] == 1
    assert after["governance_requests"] - before["governance_requests"] == 1
    assert after["tool_calls"] - before["tool_calls"] == 1
    assert after["approvals"] - before["approvals"] == 1
    assert after["budget_ledger"] == before["budget_ledger"]
    if not changed:
        assert results[0].json()["data"] == results[1].json()["data"]
    # 任一重放都不得追加事件、审计、pin、效果或预算。
    replay_body = first if results[0] is winner else second
    replay = await context.client.post("/api/v1/governance/requests", json=replay_body)
    assert replay.status_code == 202
    assert replay.json()["data"] == winner.json()["data"]
    assert await snapshot(context) == after
    assert not context.journal.exists()


class DropCommittedResponse(httpx.AsyncBaseTransport):
    def __init__(self, delegate):
        self.delegate = delegate
        self.committed = None

    async def handle_async_request(self, request):
        response = await self.delegate.handle_async_request(request)
        body = await response.aread()
        if self.committed is None:
            assert response.status_code == 202
            self.committed = json.loads(body)["data"]
            await response.aclose()
            raise httpx.ReadError("fixture: committed response lost", request=request)
        return response


async def test_lost_committed_response_replays_original_without_side_effects(context):
    body = payload()
    transport = DropCommittedResponse(context.client._transport)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://fixture", headers=context.client.headers
    ) as client:
        with pytest.raises(httpx.ReadError, match="response lost"):
            await client.post("/api/v1/governance/requests", json=body)
        committed = await snapshot(context)
        for _ in range(3):
            replay = await client.post("/api/v1/governance/requests", json=body)
            assert replay.status_code == 202
            assert replay.json()["data"] == transport.committed
            assert await snapshot(context) == committed
    assert not context.journal.exists()
    evidence(
        "create-lost-response", {"retries": 3, "same_response": True, "no_state_changes": True}
    )


async def test_request_id_replay_does_not_expose_another_principals_run(context):
    body = payload()
    created = await context.client.post("/api/v1/governance/requests", json=body)
    assert created.status_code == 202
    token = "p6-fixture-other-operator-token-0123456789abcdef"
    await seed_principal(context.factory, token=token, principal_id="other-" + uuid.uuid4().hex)
    before = await snapshot(context)
    response = await context.client.post(
        "/api/v1/governance/requests",
        json=body,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404
    assert created.json()["data"]["run_id"] not in response.text
    assert await snapshot(context) == before
    assert not context.journal.exists()
    evidence("create-other-principal", {"status": 404, "no_state_changes": True})

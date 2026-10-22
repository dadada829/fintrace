"""实际应用登录的决策竞态；用 PG 锁等待证明参与者已真实重叠。"""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models import Base
from tests.p6_support import P6_TOKEN, make_p6_app, make_p6_config, seed_principal
from tests.test_p6_audit_permissions_integration import isolated as isolated

pytestmark = pytest.mark.integration


def evidence(name, value):
    directory = os.environ.get("P6_DECISION_EVIDENCE_DIR")
    if directory:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{name}.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


@pytest_asyncio.fixture
async def context(isolated, tmp_path, monkeypatch):
    schema, role = isolated["schema"], isolated["roles"]["application"]
    with isolated["admin"].begin() as connection:
        connection.execute(text(f'SET LOCAL search_path TO "{schema}",public'))
        for table in Base.metadata.sorted_tables:
            if table.name not in ("audit_logs", "audit_heads", "audit_anchor_jobs"):
                connection.execute(
                    text(f'GRANT SELECT,INSERT,UPDATE,DELETE ON "{table.name}" TO "{role}"')
                )
        connection.execute(
            text(f'GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA "{schema}" TO "{role}"')
        )
    application_name = "p6-race-" + uuid.uuid4().hex
    engine = create_async_engine(
        isolated["urls"]["application"].set(drivername="postgresql+asyncpg"),
        pool_size=8,
        max_overflow=0,
        connect_args={
            "server_settings": {
                "search_path": f"{schema},public",
                "application_name": application_name,
            }
        },
    )
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    monkeypatch.setenv("P6_FAKE_JOURNAL", str(tmp_path / "journal.jsonl"))
    monkeypatch.setenv("P6_FAKE_NO_IDEMPOTENCY", "1")
    try:
        await seed_principal(factory)
        app = make_p6_app(
            factory,
            make_p6_config(
                tmp_path,
                inline_worker=False,
                governance={"expiry_scan_enabled": False, "grant_ttl_s": 600},
            ),
        )
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url="http://fixture",
                headers={"Authorization": f"Bearer {P6_TOKEN}"},
            ) as client,
        ):
            yield SimpleNamespace(
                factory=factory,
                client=client,
                runtime=app.state.governance,
                registry=app.state.runs.registry,
                admin=isolated["admin"],
                schema=schema,
                role=role,
                application_name=application_name,
                journal=tmp_path / "journal.jsonl",
            )
    finally:
        await engine.dispose()


async def create(ctx):
    suffix = uuid.uuid4().hex
    start = time.perf_counter_ns()
    response = await ctx.client.post(
        "/api/v1/governance/requests",
        json={
            "create_request_id": str(uuid.uuid4()),
            "tool": "export_report",
            "input": {
                "report_id": suffix,
                "report_sha256": "a" * 64,
                "target": f"exports/{suffix}.pdf",
                "format": "pdf",
            },
        },
    )
    elapsed = time.perf_counter_ns() - start
    assert response.status_code == 202, response.text
    body = response.json()["data"]
    async with ctx.factory() as session:
        approval = (
            (
                await session.execute(
                    text(
                        "SELECT approval_id,expected_version,intent_sha256 FROM approvals "
                        "WHERE approval_id=:id"
                    ),
                    {"id": uuid.UUID(body["approval_id"])},
                )
            )
            .mappings()
            .one()
        )
    return {**body, **dict(approval)}, elapsed


def decision_body(approval, decision="approve", request_id=None):
    return {
        "decision_request_id": str(request_id or uuid.uuid4()),
        "expected_version": approval["expected_version"],
        "intent_sha256": approval["intent_sha256"],
        "decision": decision,
        "reason": "P6 frozen decision fixture",
    }


async def decide(ctx, approval, body):
    start = time.perf_counter_ns()
    response = await ctx.client.post(
        f"/api/v1/approvals/{approval['approval_id']}/decisions", json=body
    )
    return response, time.perf_counter_ns() - start


async def blocked_race(ctx, run_id, operations):
    # 管理连接只持有真实 run 行锁，既不改状态，也不替代参与者的应用数据库登录。
    control = ctx.admin.connect()
    transaction = control.begin()
    tasks = []
    try:
        control.execute(
            text(f'SELECT run_id FROM "{ctx.schema}".runs WHERE run_id=:id FOR UPDATE'),  # noqa: S608 - 随机隔离 schema
            {"id": uuid.UUID(str(run_id))},
        )
        tasks = [asyncio.create_task(operation()) for operation in operations]
        async with asyncio.timeout(10):
            while True:
                with ctx.admin.connect() as observer:
                    rows = observer.execute(
                        text(
                            "SELECT pid,wait_event FROM pg_stat_activity "
                            "WHERE usename=:role AND application_name=:name "
                            "AND wait_event_type='Lock'"
                        ),
                        {"role": ctx.role, "name": ctx.application_name},
                    ).all()
                if len(rows) >= len(tasks):
                    break
                assert not any(t.done() for t in tasks), "参与者没有等到冻结边界，不能当成竞态"
                await asyncio.sleep(0.01)
        transaction.commit()
        async with asyncio.timeout(20):
            result = await asyncio.gather(*tasks)
        return result, [{"pid": row[0], "wait_event": row[1]} for row in rows]
    finally:
        if transaction.is_active:
            transaction.rollback()
        control.close()
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.parametrize("decision", ["approve", "deny"])
async def test_identical_concurrent_decision_replays_original(context, decision):
    ctx = context
    approval, _ = await create(ctx)
    body = decision_body(approval, decision)
    result, waits = await blocked_race(
        ctx,
        approval["run_id"],
        [lambda: decide(ctx, approval, body), lambda: decide(ctx, approval, body)],
    )
    statuses = [r.status_code for r, _ in result]
    evidence(f"same-id-{decision}", {"statuses": statuses, "waits": waits})
    assert statuses == [200, 200]
    assert result[0][0].json()["data"] == result[1][0].json()["data"]


@pytest.mark.parametrize(
    "field,value",
    [("reason", "changed reason"), ("intent_sha256", "b" * 64), ("expected_version", 99)],
)
async def test_replayed_decision_rejects_changed_binding(context, field, value):
    approval, _ = await create(context)
    body = decision_body(approval)
    first, _ = await decide(context, approval, body)
    assert first.status_code == 200
    changed, _ = await decide(context, approval, {**body, field: value})
    evidence(f"changed-{field}", {"first": first.status_code, "changed": changed.status_code})
    assert changed.status_code == 409


async def test_fifty_rounds_approve_deny_duplicate_have_one_terminal(context):
    ctx = context
    records = []
    for index in range(50):
        approval, _ = await create(ctx)
        accept = decision_body(approval)
        reject = decision_body(approval, "deny")
        bodies = [accept, reject, accept]
        bodies = bodies[index % 3 :] + bodies[: index % 3]
        operations = [lambda b=body, a=approval: decide(ctx, a, b) for body in bodies]
        results, waits = await blocked_race(ctx, approval["run_id"], operations)
        async with ctx.factory() as session:
            row = (
                await session.execute(
                    text("SELECT status,decision_request_id FROM approvals WHERE approval_id=:id"),
                    {"id": approval["approval_id"]},
                )
            ).one()
            grants = await session.scalar(
                text("SELECT count(*) FROM approval_grants WHERE call_id=:id"),
                {"id": uuid.UUID(approval["call_id"])},
            )
            events = await session.scalar(
                text(
                    "SELECT count(*) FROM audit_logs WHERE approval_id=:id "
                    "AND event_type IN "
                    "('governance.approval_approved','governance.approval_denied')"
                ),
                {"id": approval["approval_id"]},
            )
        assert row[0] in ("approved", "denied") and events == 1
        assert grants == (1 if row[0] == "approved" else 0)
        for body, (response, _) in zip(bodies, results, strict=True):
            won = uuid.UUID(body["decision_request_id"]) == row[1]
            assert response.status_code == (200 if won else 409), response.text
        successes = [
            response.json()["data"] for response, _ in results if response.status_code == 200
        ]
        assert all(result == successes[0] for result in successes)
        records.append(
            {
                "round": index + 1,
                "approval_id": str(approval["approval_id"]),
                "terminal": row[0],
                "grant_count": grants,
                "terminal_audit_events": events,
                "request_statuses": [response.status_code for response, _ in results],
                "decision_ns": [elapsed for _, elapsed in results],
                "postgres_waiters": waits,
            }
        )
    assert not ctx.journal.exists()
    evidence(
        "fifty-rounds",
        {
            "rounds": records,
            "business_sends": 0,
            "database_role": ctx.role,
            "provider_idempotency": False,
            "purpose": "竞态等待时间不充作无竞争性能基线",
        },
    )


async def test_fifty_uncontended_create_approve_read_baseline(context):
    ctx = context
    records = []
    for index in range(50):
        approval, create_ns = await create(ctx)
        response, approve_ns = await decide(ctx, approval, decision_body(approval))
        assert response.status_code == 200, response.text
        start = time.perf_counter_ns()
        view = await ctx.client.get(f"/api/v1/runs/{approval['run_id']}/tool-calls")
        read_ns = time.perf_counter_ns() - start
        assert view.status_code == 200
        assert len(view.json()["data"]["items"]) == 1
        records.append(
            {
                "sample": index + 1,
                "create_ns": create_ns,
                "approve_ns": approve_ns,
                "read_ns": read_ns,
            }
        )
    async with ctx.factory() as session:
        environment = (
            await session.execute(
                text(
                    "SELECT current_user,session_user,version(),current_setting('max_connections')"
                )
            )
        ).one()
        privileges = (
            await session.execute(
                text(
                    "SELECT has_table_privilege(current_user,'audit_logs',"
                    "'INSERT,UPDATE,DELETE,TRUNCATE')"
                )
            )
        ).scalar_one()
    assert environment[0] == environment[1] == ctx.role and not privileges
    assert not ctx.journal.exists()
    evidence(
        "baseline",
        {
            "samples": records,
            "candidate_sha256": os.environ.get("P6_CANDIDATE_SHA256"),
            "candidate_nonce": os.environ.get("P6_CANDIDATE_NONCE"),
            "run_id": os.environ.get("P6_UNIFIED_RUN_ID"),
            "pid": os.getpid(),
            "warmup_excluded": 0,
            "concurrency": 1,
            "pool_size": 8,
            "environment": list(environment),
            "transport": "本机 ASGI + 真实 PostgreSQL；不含浏览器/HTTP 网络与人工等待",
            "business_sends": 0,
            "audit_direct_write": False,
            "purpose": "首版工程观测，无历史退化比较",
        },
    )

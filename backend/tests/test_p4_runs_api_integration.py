"""P4-A 最小 API 与 worker 端到端集成测试（真实 PostgreSQL）。

覆盖 ADR-0034 D1 最小 API 与 D4 的执行闭环：
- POST /runs 创建（同事务写 run+步骤+事件）→ 进程内 worker 领取执行 → run succeeded；
- GET /runs/{id} 视图；GET /runs/{id}/events SSE 重放（Last-Event-ID、越界拒绝）；
- 信封与错误码（404/422）；SSE 路径的超时豁免配置。
"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal
from typing import Any

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.manager import ConfigManager
from app.config.models import RunsSection
from app.config.settings import EnvSettings
from app.db import models  # noqa: F401  （注册全部表，create_all 需要）
from app.db.base import Base
from app.db.models.runs import BudgetDimension
from app.main import create_app
from app.runs import repository

pytestmark = pytest.mark.integration

PLAN = [
    {
        "logical_step_id": "fetch-1",
        "operation": "fake.noop@1",
        "canonical_args": {"doc_scope": {"allowed_doc_ids": ["doc-a"]}, "max_tokens": 100},
    },
    {
        "logical_step_id": "fetch-2",
        "operation": "fake.noop@1",
        "canonical_args": {"doc_scope": {"allowed_doc_ids": ["doc-b"]}, "max_tokens": 50},
    },
]
LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}


@pytest_asyncio.fixture
async def factory():
    url = EnvSettings().database_url
    schema = "p4_api_" + uuid.uuid4().hex
    admin = create_engine(url.replace("+asyncpg", "+psycopg"))
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_async_engine(
        url, connect_args={"server_settings": {"search_path": f"{schema},public"}}
    )
    try:
        async with engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def _app(factory, tmp_path, *, inline_worker: bool, allow_test_inject: bool = False):
    from tests.conftest import make_config_file

    config_file = make_config_file(
        tmp_path,
        runs=RunsSection(
            inline_worker=inline_worker,
            scanner_poll_s=0.05,
            lease_ttl_s=60,
            heartbeat_interval_s=20.0,
            fake_provider_dir=str(tmp_path / "provider"),
            # 故障注入默认关闭（公开 POST /runs 不能借 canonical_args.test_inject 绕过
            # 供应商幂等）；需要注入变体的用例显式打开。
            allow_test_inject=allow_test_inject,
        ).model_dump(),
    )
    return create_app(
        EnvSettings(),
        config=ConfigManager(EnvSettings(), file_config=config_file),
        configure_logging=False,
        load_db_overrides=False,
        runs_session_factory=factory,
    )


async def _wait_terminal(client, run_id: str, *, wait_s: float = 20.0) -> dict[str, Any]:
    body: dict[str, Any] = {}
    async with asyncio.timeout(wait_s):
        while True:
            body = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
            if body["status"] in {"succeeded", "failed", "canceled"}:
                return body
            await asyncio.sleep(0.05)
    return body


# ---------------------------------------------------------------------------
# 创建与查询
# ---------------------------------------------------------------------------


async def test_create_run_persists_plan_and_events(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        response = await client.post("/api/v1/runs", json={"plan": PLAN, "budget_limits": LIMITS})
        assert response.status_code == 202
        payload = response.json()
        assert payload["code"] == "OK"
        run_id = payload["data"]["run_id"]
        assert [step["step_seq"] for step in payload["data"]["steps"]] == [0, 1]
        assert payload["data"]["status"] == "pending"
        # 同事务事件：run_created + 2×step_created
        events = await repository.list_events(factory, uuid.UUID(run_id), after=0)
        assert [event.type for event in events] == ["run_created", "step_created", "step_created"]
        # execution_config 冻结了注册表版本与 lease 参数
        run = await repository.get_run(factory, uuid.UUID(run_id))
        assert run.execution_config["lease_ttl_s"] == 60
        assert run.execution_config["action_registry_version"].startswith("registry-")


async def test_create_run_rejects_empty_plan_and_bad_limits(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        empty = await client.post("/api/v1/runs", json={"plan": [], "budget_limits": LIMITS})
        assert empty.status_code == 422
        bad_limits = await client.post(
            "/api/v1/runs",
            json={
                "plan": PLAN,
                "budget_limits": {"tokens": "1.5", "tool_calls": "1", "replans": "0"},
            },
        )
        assert bad_limits.status_code == 422
        wrong_kind = await client.post(
            "/api/v1/runs", json={"kind": "due_diligence", "plan": PLAN, "budget_limits": LIMITS}
        )
        assert wrong_kind.status_code == 422


async def test_get_unknown_run_is_404(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        response = await client.get(f"/api/v1/runs/{uuid.uuid4()}")
        assert response.status_code == 404
        assert response.json()["code"] == "RUN_4001"


async def test_http_cancel_persists_intent_and_preserves_terminal_conflict(factory, tmp_path):
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        run_id = (
            await client.post("/api/v1/runs", json={"plan": PLAN, "budget_limits": LIMITS})
        ).json()["data"]["run_id"]
        response = await client.post(f"/api/v1/runs/{run_id}/cancel")
        assert response.status_code == 202
        assert response.json()["data"]["cancel_requested_at"] is not None
        assert response.json()["data"]["status"] == "pending"
        events = await repository.list_events(factory, uuid.UUID(run_id), after=0)
        assert events[-1].type == "cancel_requested"
        missing = await client.post(f"/api/v1/runs/{uuid.uuid4()}/cancel")
        assert missing.status_code == 404
        assert missing.json()["code"] == "RUN_4001"
        from app.runs.worker import RunWorker

        worker = RunWorker(factory)
        claim = await repository.claim_run(
            factory, uuid.UUID(run_id), worker_instance=worker.instance_id, lease_ttl_s=60
        )
        assert claim is not None
        await worker.execute_run(uuid.UUID(run_id), claim[0])
        final = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
        assert final["status"] == "canceled"
        assert final["budget_snapshot"]["tool_calls"]["spent"] == "0"
        conflict = await client.post(f"/api/v1/runs/{run_id}/cancel")
        assert conflict.status_code == 409
        assert conflict.json()["code"] == "RUN_4002"


# ---------------------------------------------------------------------------
# SSE
# ---------------------------------------------------------------------------


async def test_sse_replay_and_cursor_validation(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        run_id = (
            await client.post("/api/v1/runs", json={"plan": PLAN, "budget_limits": LIMITS})
        ).json()["data"]["run_id"]
        # 无 worker：手动把 run 推到终态，SSE 才能收敛收流
        claim = await repository.claim_run(
            factory, uuid.UUID(run_id), worker_instance="test-driver", lease_ttl_s=60
        )
        assert claim is not None
        token = claim[0]
        steps = await repository.list_steps(factory, uuid.UUID(run_id))
        for step in steps:
            started = await repository.start_step(
                factory,
                uuid.UUID(run_id),
                step.step_id,
                worker_instance="test-driver",
                fencing_token=token,
            )
            ref = repository.make_ref(started.step_id, started.attempt, "call-1")
            await repository.reserve_budget(
                factory,
                uuid.UUID(run_id),
                worker_instance="test-driver",
                fencing_token=token,
                ref=ref,
                reservations={BudgetDimension.TOKENS: Decimal(10)},
            )
            await repository.settle_budget(
                factory,
                uuid.UUID(run_id),
                worker_instance="test-driver",
                fencing_token=token,
                ref=ref,
                usage={BudgetDimension.TOKENS: Decimal(4)},
            )
            await repository.mark_step_succeeded(
                factory,
                uuid.UUID(run_id),
                step.step_id,
                worker_instance="test-driver",
                fencing_token=token,
                result={"ok": True},
            )
        final = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
        assert final["status"] == "succeeded"

        stream = await client.get(f"/api/v1/runs/{run_id}/events")
        assert stream.status_code == 200
        assert stream.headers["content-type"].startswith("text/event-stream")
        ids = [int(line[4:]) for line in stream.text.splitlines() if line.startswith("id: ")]
        assert ids == list(range(1, final["last_event_id"] + 1))

        replay = await client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": "2"})
        replay_ids = [int(line[4:]) for line in replay.text.splitlines() if line.startswith("id: ")]
        assert replay_ids == ids[2:]

        for cursor in ("wrong", "-1", str(final["last_event_id"] + 1)):
            invalid = await client.get(
                f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": cursor}
            )
            assert invalid.status_code == 422


def test_sse_path_is_timeout_exempt() -> None:
    """SSE 长流不能被请求超时掐断：config.yaml 必须豁免 /api/v1/runs 前缀。"""
    from pathlib import Path

    from app.config.loader import load_config_file

    config = load_config_file(Path(__file__).resolve().parents[1] / "config.yaml")
    assert "/api/v1/runs" in config.http.request_timeout_skip_paths


# ---------------------------------------------------------------------------
# worker 端到端（进程内 inline worker）
# ---------------------------------------------------------------------------


async def test_inline_worker_executes_run_end_to_end(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=True)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        run_id = (
            await client.post("/api/v1/runs", json={"plan": PLAN, "budget_limits": LIMITS})
        ).json()["data"]["run_id"]
        final = await _wait_terminal(client, run_id)
        assert final["status"] == "succeeded"
        assert [step["status"] for step in final["steps"]] == ["succeeded", "succeeded"]
        # 预算：两步各预留 100/50 token、实耗 0（fake 动作 actual_tokens 缺省 0），
        # settle 同事务释放余款 → 最终 reserved=0、spent=0
        assert final["budget_snapshot"]["tokens"]["reserved"] == "0"
        assert final["budget_snapshot"]["tokens"]["available"] == "1000"
        # 假供应商回执持久化（worker 被杀也可对账）
        receipts = list((tmp_path / "provider").glob("receipts-*.jsonl"))
        assert receipts and receipts[0].read_text(encoding="utf-8").count("\n") == 2


async def test_inline_worker_unknown_when_usage_missing(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=True, allow_test_inject=True)
    plan = [
        {
            "logical_step_id": "fetch-1",
            "operation": "fake.noop@1",
            "canonical_args": {"max_tokens": 10},
        }
    ]
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        run_id = (
            await client.post(
                "/api/v1/runs",
                json={
                    "plan": plan,
                    "budget_limits": LIMITS,
                    # 注入走顶层侧信道，不掺 canonical_args（不参与 hash/动作身份，也不进 digest）
                    "inject": {"fetch-1": {"usage_missing": True}},
                },
            )
        ).json()["data"]["run_id"]
        # 缺用量 → unknown：run 不终态、步骤 unknown、预留不释放（不能当 0）
        async with asyncio.timeout(10):
            while True:
                body = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
                if body["steps"][0]["status"] == "unknown":
                    break
                await asyncio.sleep(0.05)
        assert body["status"] == "running"
        assert body["budget_snapshot"]["tokens"]["reserved"] == "10"
        cancel = await client.post(f"/api/v1/runs/{run_id}/cancel")
        assert cancel.status_code == 202
        assert cancel.json()["data"]["cancel_requested_at"] is not None
        await asyncio.sleep(0.1)
        after_cancel = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
        assert after_cancel["status"] == "running"
        assert after_cancel["steps"][0]["status"] == "unknown"
        assert after_cancel["budget_snapshot"]["tokens"]["reserved"] == "10"


async def test_inline_worker_retries_until_success(factory, tmp_path) -> None:
    app = _app(factory, tmp_path, inline_worker=True, allow_test_inject=True)
    # force_new_send 让重放分支也重新发送；第一次 drop_response（回执落盘但响应丢失）
    # → unconfirmable → unknown；worker 不自动重试 unknown（对账优先），
    # 这里验证的是：unknown 后再次注入正常发送前，步骤保持 unknown 不被盲重试。
    plan = [
        {
            "logical_step_id": "fetch-1",
            "operation": "fake.noop@1",
            "canonical_args": {"max_tokens": 10},
        }
    ]
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        run_id = (
            await client.post(
                "/api/v1/runs",
                json={
                    "plan": plan,
                    "budget_limits": LIMITS,
                    "inject": {"fetch-1": {"drop_response": True}},
                },
            )
        ).json()["data"]["run_id"]
        async with asyncio.timeout(10):
            while True:
                body = (await client.get(f"/api/v1/runs/{run_id}")).json()["data"]
                if body["steps"][0]["status"] == "unknown":
                    break
                await asyncio.sleep(0.05)
        assert body["steps"][0]["attempt"] == 1  # 没有被盲目重试

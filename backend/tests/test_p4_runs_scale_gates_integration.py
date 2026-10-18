"""P4-A ROADMAP 规模门集成测试（真实 PostgreSQL）。

对应 ROADMAP §Phase 4 退出标准里崩溃矩阵之外的三道规模门：

三门各自对应：

- lease/fencing：50 轮双 worker 抢占，见 test_lease_contention_50_rounds；
- 原子预算：1,000 次并发 reserve/settle/release，见 test_budget_1000_ops_concurrent；
- SSE 重放：1,000 事件 20 断点，见 test_sse_replay_1000_events_20_breakpoints。

与 test_p4_runs_repository_integration.py 的分工：那个文件钉协议语义（状态机、
迁移规则、错误路径），本文件钉**规模与并发不变量**。
"""

from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models.runs import BudgetDimension, LedgerOp, Run
from app.main import create_app
from app.runs import repository
from app.runs.budget import BudgetState, LedgerEntry, parse_limits
from app.runs.repository import LeaseLostError, PlanStep

pytestmark = pytest.mark.integration

LIMITS: dict[str, object] = {"tokens": "100000", "tool_calls": "1000", "replans": "0"}


@pytest_asyncio.fixture
async def factory():
    url = EnvSettings().database_url
    schema = "p4_scale_" + uuid.uuid4().hex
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

        def drop_schema() -> None:
            with admin.begin() as connection:
                connection.execute(text("SET LOCAL lock_timeout = '5s'"))
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))

        try:
            # 清理不能同步阻塞事件循环：残余连接需要在同一循环里完成 rollback。
            await asyncio.to_thread(drop_schema)
        finally:
            admin.dispose()


async def _create_run(factory, steps: int = 1) -> uuid.UUID:
    run = await repository.create_run(
        factory,
        kind="linear_audit",
        plan=[
            PlanStep(
                logical_step_id=f"step-{index}",
                operation="fake.noop@1",
                canonical_args={"max_tokens": 100, "actual_tokens": 10},
            )
            for index in range(steps)
        ],
        budget_limits=LIMITS,
        execution_config={"action_registry_version": "scale", "lease_ttl_s": 60},
        trace_id="scale",
    )
    return run.run_id


# ---------------------------------------------------------------------------
# lease/fencing：50 轮双 worker 抢占
# ---------------------------------------------------------------------------


async def test_lease_contention_50_rounds(factory) -> None:
    """50 轮双 worker 同时抢占同一个 run：恰好一个胜者，旧 owner 回写 100% 被拒。"""
    winners = 0
    stale_rejected = 0
    for round_index in range(50):
        run_id = await _create_run(factory)
        # 两个 worker 同时claim（并发；CAS 保证只有一个 RETURNING 成功）
        first, second = await asyncio.gather(
            repository.claim_run(
                factory, run_id, worker_instance=f"w-a-{round_index}", lease_ttl_s=60
            ),
            repository.claim_run(
                factory, run_id, worker_instance=f"w-b-{round_index}", lease_ttl_s=60
            ),
        )
        claimed = [item for item in (first, second) if item is not None]
        assert len(claimed) == 1, f"第 {round_index} 轮胜者数 {len(claimed)} != 1"
        winners += 1
        token, _expires = claimed[0]
        owner = f"w-a-{round_index}" if first is not None else f"w-b-{round_index}"
        loser = f"w-b-{round_index}" if first is not None else f"w-a-{round_index}"
        # 败者用胜者的 fencing token 也写不进去（token 与 owner 绑定校验）
        steps = await repository.list_steps(factory, run_id)
        with pytest.raises(LeaseLostError):
            await repository.start_step(
                factory,
                run_id,
                steps[0].step_id,
                worker_instance=loser,
                fencing_token=token,
            )
        stale_rejected += 1
        # 到期后另一 worker 接管，fencing +1；旧 owner（含旧 token）回写被拒
        async with factory() as session:
            await session.execute(
                text("UPDATE runs SET lease_expires_at = clock_timestamp() - interval '1 second'")
            )
            await session.commit()
        takeover = await repository.claim_run(
            factory, run_id, worker_instance=loser, lease_ttl_s=60
        )
        assert takeover is not None and takeover[0] == token + 1
        with pytest.raises(LeaseLostError):
            await repository.start_step(
                factory,
                run_id,
                steps[0].step_id,
                worker_instance=owner,
                fencing_token=token,  # 旧 token
            )
        stale_rejected += 1
    assert winners == 50
    assert stale_rejected == 100  # 每轮败者 1 次 + 旧 owner 1 次，100% 被拒


# ---------------------------------------------------------------------------
# 原子预算：1,000 次并发 reserve/settle/release
# ---------------------------------------------------------------------------


async def test_budget_1000_ops_concurrent(factory) -> None:
    """10 个并发 worker 共 1,000 次操作：不超上限、余额非负、重放与快照一致。

    每个 ref 一次 reserve + 一次 settle（settle 同事务释放余款）；
    上限设为远大于并发预留总量，验证的是**协议**不超支，而不是把上限当队列用。
    """
    run_id = await _create_run(factory)
    claim = await repository.claim_run(
        factory, run_id, worker_instance="budget-owner", lease_ttl_s=120
    )
    assert claim is not None
    token = claim[0]

    async def one_op(index: int) -> None:
        ref = f"ref-{index:04d}"
        await repository.reserve_budget(
            factory,
            run_id,
            worker_instance="budget-owner",
            fencing_token=token,
            ref=ref,
            reservations={
                BudgetDimension.TOKENS: Decimal(50),
                BudgetDimension.TOOL_CALLS: Decimal(1),
            },
        )
        await repository.settle_budget(
            factory,
            run_id,
            worker_instance="budget-owner",
            fencing_token=token,
            ref=ref,
            usage={BudgetDimension.TOKENS: Decimal(20), BudgetDimension.TOOL_CALLS: Decimal(1)},
        )

    stop_heartbeat = asyncio.Event()

    async def renew_lease() -> None:
        # 规模门验证预算协议，不能把总耗时暗含为租约上限。按生产协议独立续租，
        # 仍校验真实 owner/token/PG 到期时间，续租失败必须使门禁失败。
        while not stop_heartbeat.is_set():
            try:
                await asyncio.wait_for(stop_heartbeat.wait(), timeout=20)
            except TimeoutError:
                assert await repository.heartbeat(
                    factory,
                    run_id,
                    worker_instance="budget-owner",
                    fencing_token=token,
                    lease_ttl_s=120,
                ), "规模门执行中丢失 lease"

    async with asyncio.TaskGroup() as workers:
        workers.create_task(renew_lease())
        try:
            # 10 批 × 100 个并发周期 = 1,000 次完整 reserve/settle 周期。
            # 任一操作失败，先取消并等待同批任务释放连接，再进入 fixture 的 schema 清理。
            for batch in range(10):
                async with asyncio.TaskGroup() as operations:
                    for index in range(100):
                        operations.create_task(one_op(batch * 100 + index))
        finally:
            stop_heartbeat.set()

    async with factory() as session:
        run = await session.get(Run, run_id)
        assert run is not None
        rows = list(
            (
                await session.execute(
                    text(
                        "SELECT dimension, op, amount, ref FROM budget_ledger"
                        " WHERE run_id = :r ORDER BY entry_id"
                    ),
                    {"r": run_id},
                )
            ).all()
        )
        snapshot = run.budget_snapshot
    # 每笔 op 一个 ref：reserve 2 行（tokens+tool_calls）+ settle 2 行
    # + release 1 行（tokens 余款 30；tool_calls 余款 0 不写行）= 5 行 × 1,000
    assert len(rows) == 5000
    state = BudgetState(limits=parse_limits(LIMITS))
    state.replay(
        [
            LedgerEntry(
                dimension=BudgetDimension(row[0]),
                # DB 读出的是字符串，必须转回枚举（apply 用 `is` 比较）
                op=LedgerOp(row[1]),
                amount=Decimal(row[2]),
                ref=row[3],
            )
            for row in rows
        ]
    )
    # 从不超上限：并发期间可用额从未为负（任一笔超限都会在此抛 BudgetError）
    assert state.available(BudgetDimension.TOKENS) == Decimal(100000 - 20000)
    assert state.spent(BudgetDimension.TOKENS) == Decimal(20000)
    assert state.reserved(BudgetDimension.TOKENS) == Decimal(0)
    assert state.spent(BudgetDimension.TOOL_CALLS) == Decimal(1000)
    # 重放与快照完全一致
    assert snapshot["tokens"]["spent"] == "20000"
    assert snapshot["tokens"]["reserved"] == "0"
    assert snapshot["tokens"]["available"] == "80000"
    assert snapshot["tool_calls"]["spent"] == "1000"


# ---------------------------------------------------------------------------
# SSE 重放：1,000 个事件、20 个断点
# ---------------------------------------------------------------------------


async def test_sse_replay_1000_events_20_breakpoints(factory, tmp_path) -> None:
    """1,000 个事件 + 20 个断点重连：严格递增、0 丢失、单次响应 0 重复。"""
    from app.config.manager import ConfigManager
    from tests.conftest import make_config_file

    config_file = make_config_file(
        tmp_path,
        runs={
            "inline_worker": False,
            "scanner_poll_s": 0.05,
            "fake_provider_dir": str(tmp_path / "provider"),
        },
    )
    app = create_app(
        EnvSettings(),
        config=ConfigManager(EnvSettings(), file_config=config_file),
        configure_logging=False,
        load_db_overrides=False,
        runs_session_factory=factory,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://fixture") as client,
    ):
        run_id = await client.post(
            "/api/v1/runs",
            json={"plan": [], "budget_limits": LIMITS},
        )
        assert run_id.status_code == 422  # 空计划拒绝（顺带验证 API 校验）
        run_id = (
            await client.post(
                "/api/v1/runs",
                json={
                    "plan": [
                        {
                            "logical_step_id": "s0",
                            "operation": "fake.noop@1",
                            "canonical_args": {"max_tokens": 10, "actual_tokens": 5},
                        }
                    ],
                    "budget_limits": LIMITS,
                },
            )
        ).json()["data"]["run_id"]

        # 无 worker：手动把 run 推到终态，再补足 1,000 个事件
        claim = await repository.claim_run(
            factory, uuid.UUID(run_id), worker_instance="sse-driver", lease_ttl_s=120
        )
        assert claim is not None
        token = claim[0]
        steps = await repository.list_steps(factory, uuid.UUID(run_id))
        step = await repository.start_step(
            factory,
            uuid.UUID(run_id),
            steps[0].step_id,
            worker_instance="sse-driver",
            fencing_token=token,
        )
        ref = repository.make_ref(step.step_id, step.attempt, "call-1")
        await repository.reserve_budget(
            factory,
            uuid.UUID(run_id),
            worker_instance="sse-driver",
            fencing_token=token,
            ref=ref,
            reservations={BudgetDimension.TOKENS: Decimal(10)},
        )
        await repository.settle_budget(
            factory,
            uuid.UUID(run_id),
            worker_instance="sse-driver",
            fencing_token=token,
            ref=ref,
            usage={BudgetDimension.TOKENS: Decimal(5)},
        )
        await repository.mark_step_succeeded(
            factory,
            uuid.UUID(run_id),
            steps[0].step_id,
            worker_instance="sse-driver",
            fencing_token=token,
            result={"ok": True},
        )
        # 补足到 1,000+：heartbeat/诊断类事件（不改变 status，ADR D2 明确允许）
        async with factory() as session:
            run = await session.get(Run, uuid.UUID(run_id), with_for_update=True)
            assert run is not None
            while run.event_seq < 1000:
                repository.append_event(session, run, "heartbeat", {"i": run.event_seq})
            await session.commit()
            total = run.event_seq

        # 全量一次：event_id 从 1 连续、严格递增、0 重复
        full = await client.get(f"/api/v1/runs/{run_id}/events")
        assert full.status_code == 200
        ids = [int(line[4:]) for line in full.text.splitlines() if line.startswith("id: ")]
        assert len(ids) == total >= 1000
        assert ids == sorted(set(ids))  # 严格递增且无重复
        assert ids == list(range(1, total + 1))  # 0 丢失

        # 20 个断点重连：每次只返回 event_id > Last-Event-ID，且恰好是
        # cursor+1..total 的连续尾段 —— 这一条等式同时蕴含：
        # 严格递增、区间内 0 丢失、单次响应 0 重复、起点严格大于游标。
        first_cursor = total // 21
        seen: list[int] = []
        for point in range(1, 21):
            cursor = total * point // 21
            replay = await client.get(
                f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": str(cursor)}
            )
            part = [int(line[4:]) for line in replay.text.splitlines() if line.startswith("id: ")]
            assert part == list(range(cursor + 1, total + 1)), (
                f"断点 {point}（cursor={cursor}）返回的不是连续尾段"
            )
            seen.extend(part)
        # 累积式重放：断点之前的事件客户端已持有，不在任何断点响应里属正常；
        # 并集（去重）恰好覆盖首个断点之后的全量。
        assert sorted(set(seen)) == list(range(first_cursor + 1, total + 1))

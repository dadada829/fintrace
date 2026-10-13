"""P4-A 仓库层集成测试（真实 PostgreSQL）。

对应 ADR-0034「验证计划（P4-A）」的迁移/恢复状态/同事务事件/lease-fencing/原子预算前几行；
崩溃四窗口（W1~W4）需要独立进程与持久假供应商，另见任务 5/7，不在本文件。

按项目纪律：DSN 不可达时由 scripts/run_integration.py 显式 SKIP（跳过不等于通过），
本文件不自行跳过——没有库就必须红。
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.runs import BudgetDimension, Run, RunStatus, StepStatus
from app.errors import RunBudgetExhaustedError, RunStateConflictError
from app.runs.repository import (
    InvalidTransitionError,
    LeaseLostError,
    PlanStep,
    StepRejectedError,
    claim_run,
    create_run,
    fail_step,
    finish_canceled,
    get_next_step,
    get_run,
    heartbeat,
    list_events,
    list_steps,
    lock_run,
    make_ref,
    mark_step_succeeded,
    mark_step_unknown,
    record_dispatch_intent,
    release_attempt_reservations,
    release_budget,
    request_cancel,
    reserve_budget,
    schedule_step_retry,
    settle_budget,
    start_step,
)

pytestmark = pytest.mark.integration

WORKER_A = "worker-instance-a"
WORKER_B = "worker-instance-b"
LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}


@pytest_asyncio.fixture
async def factory():
    """随机 schema + create_all；与 P1 集成测试同一套隔离手法。"""
    url = EnvSettings().database_url
    schema = "p4_runs_" + uuid.uuid4().hex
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


def _plan(count: int = 2) -> list[PlanStep]:
    return [
        PlanStep(
            logical_step_id=f"step-{index}",
            operation="fake.noop@1",
            canonical_args={"doc_scope": {"allowed_doc_ids": [f"doc-{index}"]}, "n": index},
        )
        for index in range(count)
    ]


async def _create(factory, *, plan: list[PlanStep] | None = None, limits: dict | None = None):
    return await create_run(
        factory,
        kind="linear_audit",
        plan=plan if plan is not None else _plan(),
        budget_limits=limits or LIMITS,
        execution_config={"action_registry_version": "fake@1", "lease_ttl_s": 60},
        trace_id="trace-test",
    )


async def _claim(factory, run_id, *, worker: str = WORKER_A, ttl: int = 60):
    return await claim_run(factory, run_id, worker_instance=worker, lease_ttl_s=ttl)


# ---------------------------------------------------------------------------
# 创建事务
# ---------------------------------------------------------------------------


async def test_create_run_writes_run_steps_and_events_in_one_transaction(factory) -> None:
    run = await _create(factory)
    steps = await list_steps(factory, run.run_id)
    assert [step.step_seq for step in steps] == [0, 1]
    assert all(step.status is StepStatus.PENDING and step.attempt == 1 for step in steps)
    events = await list_events(factory, run.run_id, after=0)
    # run_created + 每步 step_created：序号从 1 起连续
    assert [event.event_id for event in events] == list(range(1, len(events) + 1))
    assert [event.type for event in events] == ["run_created", "step_created", "step_created"]
    assert run.status is RunStatus.PENDING
    assert run.event_seq == 3


async def test_create_run_rejects_empty_plan_without_residue(factory) -> None:
    from app.errors import ValidationError

    with pytest.raises(ValidationError):
        await _create(factory, plan=[])
    # 失败不能留下零步骤 run：库里没有任何 run
    async with factory() as session:
        count = await session.scalar(text("SELECT count(*) FROM runs"))
    assert count == 0


async def test_create_run_rejects_replans_budget_for_linear_kind(factory) -> None:
    from app.errors import ValidationError

    with pytest.raises(ValidationError):
        await _create(factory, limits={"tokens": "10", "tool_calls": "1", "replans": "1"})


async def test_create_run_rejects_duplicate_action_identity(factory) -> None:
    from app.errors import ValidationError

    plan = [
        PlanStep(logical_step_id="dup", operation="fake.noop@1", canonical_args={"a": 1}),
        PlanStep(logical_step_id="dup", operation="fake.noop@1", canonical_args={"a": 1}),
    ]
    with pytest.raises(ValidationError):
        await _create(factory, plan=plan)


# ---------------------------------------------------------------------------
# lease / fencing
# ---------------------------------------------------------------------------


async def test_claim_null_lease_and_terminal_rejection(factory) -> None:
    run = await _create(factory)
    claimed = await _claim(factory, run.run_id)
    assert claimed is not None
    token, expires = claimed
    assert token == 1 and expires is not None
    # 第二个 worker 在 lease 未过期时不可接管
    assert await _claim(factory, run.run_id, worker=WORKER_B) is None


async def test_expired_lease_takeover_increments_fencing(factory) -> None:
    run = await _create(factory)
    await _claim(factory, run.run_id, ttl=1)
    async with factory() as session:
        await session.execute(
            text("UPDATE runs SET lease_expires_at = clock_timestamp() - interval '1 second'")
        )
        await session.commit()
    takeover = await _claim(factory, run.run_id, worker=WORKER_B)
    assert takeover is not None
    assert takeover[0] == 2  # fencing_token +1，不因 heartbeat 增加


async def test_heartbeat_rejects_old_owner_and_expired(factory) -> None:
    run = await _create(factory)
    token, _ = await _claim(factory, run.run_id, ttl=60)
    assert await heartbeat(
        factory, run.run_id, worker_instance=WORKER_A, fencing_token=token, lease_ttl_s=60
    )
    # 旧 owner（token 不匹配）被拒
    assert not await heartbeat(
        factory, run.run_id, worker_instance=WORKER_B, fencing_token=token, lease_ttl_s=60
    )
    # 过期后续租被拒（不允许到期后续租复活）
    async with factory() as session:
        await session.execute(
            text("UPDATE runs SET lease_expires_at = clock_timestamp() - interval '1 second'")
        )
        await session.commit()
    assert not await heartbeat(
        factory, run.run_id, worker_instance=WORKER_A, fencing_token=token, lease_ttl_s=60
    )


async def test_old_owner_writes_are_rejected_after_takeover(factory) -> None:
    run = await _create(factory)
    token_a, _ = await _claim(factory, run.run_id, ttl=1)
    async with factory() as session:
        await session.execute(
            text("UPDATE runs SET lease_expires_at = clock_timestamp() - interval '1 second'")
        )
        await session.commit()
    token_b, _ = await _claim(factory, run.run_id, worker=WORKER_B)
    steps = await list_steps(factory, run.run_id)
    with pytest.raises(LeaseLostError):
        await start_step(
            factory,
            run.run_id,
            steps[0].step_id,
            worker_instance=WORKER_A,
            fencing_token=token_a,
        )
    # 新 owner 可以
    step = await start_step(
        factory, run.run_id, steps[0].step_id, worker_instance=WORKER_B, fencing_token=token_b
    )
    assert step.status is StepStatus.RUNNING


async def test_terminal_run_is_not_claimable(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    steps = await list_steps(factory, run.run_id)
    step = await start_step(
        factory, run.run_id, steps[0].step_id, worker_instance=WORKER_A, fencing_token=token
    )
    ref = make_ref(step.step_id, step.attempt, "call-1")
    await reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    await settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        usage={BudgetDimension.TOKENS: Decimal(10)},
    )
    await mark_step_succeeded(
        factory,
        run.run_id,
        steps[0].step_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        result={"ok": True},
    )
    async with factory() as session:
        current = await session.get(Run, run.run_id)
        assert current is not None and current.status is RunStatus.SUCCEEDED
    # 终态不可领取
    assert await _claim(factory, run.run_id) is None


# ---------------------------------------------------------------------------
# 步骤迁移与 run 收敛
# ---------------------------------------------------------------------------


async def test_full_linear_flow_converges_run(factory) -> None:
    run = await _create(factory)
    token, _ = await _claim(factory, run.run_id)
    for expected_seq in (0, 1):
        step = await get_next_step(
            factory, run.run_id, worker_instance=WORKER_A, fencing_token=token
        )
        assert step is not None and step.step_seq == expected_seq
        started = await start_step(
            factory, run.run_id, step.step_id, worker_instance=WORKER_A, fencing_token=token
        )
        ref = make_ref(started.step_id, started.attempt, f"call-{expected_seq}")
        await reserve_budget(
            factory,
            run.run_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            ref=ref,
            reservations={BudgetDimension.TOKENS: Decimal(100)},
        )
        await record_dispatch_intent(
            factory,
            run.run_id,
            step.step_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            attempt=started.attempt,
            ref=ref,
            request_fingerprint={"operation": started.operation},
        )
        await settle_budget(
            factory,
            run.run_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            ref=ref,
            usage={BudgetDimension.TOKENS: Decimal(70)},
        )
        await mark_step_succeeded(
            factory,
            run.run_id,
            step.step_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            result={"value": expected_seq},
        )
    async with factory() as session:
        current = await session.get(Run, run.run_id)
        assert current is not None and current.status is RunStatus.SUCCEEDED
    # event_seq = max(event_id) = count(*)
    async with factory() as session:
        row = (
            await session.execute(
                text("SELECT max(event_id) AS m, count(*) AS c FROM run_events WHERE run_id = :r"),
                {"r": run.run_id},
            )
        ).first()
        seq = await session.scalar(
            text("SELECT event_seq FROM runs WHERE run_id = :r"), {"r": run.run_id}
        )
    assert row is not None and row.m == row.c == seq


async def test_retry_keeps_identity_and_closes_reservation(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    step = await get_next_step(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
    assert step is not None
    started = await start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER_A, fencing_token=token
    )
    ref = make_ref(started.step_id, started.attempt, "call-1")
    await reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(50)},
    )
    # 对账确认未发送 → 显式释放后调度重试
    released = await release_attempt_reservations(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        prefix=f"{started.step_id}:{started.attempt}:",
    )
    assert released == {ref}
    await schedule_step_retry(
        factory,
        run.run_id,
        step.step_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        error="连接重置，确认未发送",
    )
    steps = await list_steps(factory, run.run_id)
    assert len(steps) == 1  # 重试不新建步骤行
    assert steps[0].attempt == 2
    assert steps[0].status is StepStatus.PENDING
    assert steps[0].step_seq == 0  # 重试不改 step_seq
    # 预留已闭合：available 恢复
    async with factory() as session:
        snapshot = await session.scalar(
            text("SELECT budget_snapshot FROM runs WHERE run_id = :r"), {"r": run.run_id}
        )
    assert snapshot["tokens"]["available"] == "1000"


async def test_failed_step_fails_run_and_keeps_later_steps(factory) -> None:
    run = await _create(factory)
    token, _ = await _claim(factory, run.run_id)
    step = await get_next_step(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
    assert step is not None
    await start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER_A, fencing_token=token
    )
    await fail_step(
        factory,
        run.run_id,
        step.step_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        error="不可恢复",
    )
    async with factory() as session:
        current = await session.get(Run, run.run_id)
        assert current is not None and current.status is RunStatus.FAILED
    # 终态后没有可执行步骤
    assert (
        await get_next_step(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
        is None
    )


async def test_unknown_blocks_subsequent_steps_and_keeps_reservation(factory) -> None:
    run = await _create(factory)
    token, _ = await _claim(factory, run.run_id)
    step = await get_next_step(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
    assert step is not None
    started = await start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER_A, fencing_token=token
    )
    ref = make_ref(started.step_id, started.attempt, "call-1")
    await reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(50)},
    )
    await record_dispatch_intent(
        factory,
        run.run_id,
        step.step_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        attempt=started.attempt,
        ref=ref,
        request_fingerprint={"operation": started.operation},
    )
    await mark_step_unknown(
        factory,
        run.run_id,
        step.step_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        reason="回执与用量均不可确认",
    )
    async with factory() as session:
        current = await session.get(Run, run.run_id)
        assert current is not None and current.status is RunStatus.RUNNING  # run 不终态
    # unknown 阻断后续步骤
    assert (
        await get_next_step(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
        is None
    )
    # 缺 usage 不能当 0：预留仍在，不能标记成功
    with pytest.raises(InvalidTransitionError):
        await mark_step_succeeded(
            factory,
            run.run_id,
            step.step_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            result={"ok": True},
        )


async def test_cancel_requires_cleanup_before_terminal(factory) -> None:
    run = await _create(factory)
    token, _ = await _claim(factory, run.run_id)
    await request_cancel(factory, run.run_id)
    # 取消意图存在 → 不取新步骤
    assert (
        await get_next_step(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
        is None
    )
    # 没有在途/未对账步骤与未闭合预留时可以收敛
    await finish_canceled(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)
    async with factory() as session:
        current = await session.get(Run, run.run_id)
        assert current is not None and current.status is RunStatus.CANCELED


async def test_cancel_blocked_by_unknown_step(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    steps = await list_steps(factory, run.run_id)
    await start_step(
        factory, run.run_id, steps[0].step_id, worker_instance=WORKER_A, fencing_token=token
    )
    await mark_step_unknown(
        factory,
        run.run_id,
        steps[0].step_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        reason="在途不可确认",
    )
    await request_cancel(factory, run.run_id)
    with pytest.raises(InvalidTransitionError):
        await finish_canceled(factory, run.run_id, worker_instance=WORKER_A, fencing_token=token)


# ---------------------------------------------------------------------------
# 预算原子协议
# ---------------------------------------------------------------------------


async def test_budget_reserve_settle_release_cycle(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    ref = "budget-ref-1"
    snapshot = await reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(400), BudgetDimension.TOOL_CALLS: Decimal(2)},
    )
    assert snapshot["tokens"]["available"] == "600"
    assert snapshot["tool_calls"]["available"] == "8"
    snapshot = await settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        usage={BudgetDimension.TOKENS: Decimal(150), BudgetDimension.TOOL_CALLS: Decimal(1)},
    )
    # ADR D2：S=真实用量、L=R-S 同事务写入 → settle 后该 ref 预留即闭合
    assert snapshot["tokens"]["spent"] == "150"
    assert snapshot["tokens"]["reserved"] == "0"
    assert snapshot["tokens"]["available"] == "850"
    # 已闭合的 ref 再 release 是幂等空操作
    snapshot = await release_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
    )
    assert snapshot["tokens"]["reserved"] == "0"
    assert snapshot["tokens"]["available"] == "850"


async def test_budget_over_limit_rejected_atomically(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    with pytest.raises(RunBudgetExhaustedError):
        await reserve_budget(
            factory,
            run.run_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            ref="over-1",
            reservations={
                BudgetDimension.TOKENS: Decimal(100),
                BudgetDimension.TOOL_CALLS: Decimal(99),
            },
        )
    # 整体回滚：tokens 也没有预留，账本无行，snapshot 保持创建时的初始态
    # （初始态带固定上限 —— 真相是上限 + ledger，快照只是可重建缓存；
    #  创建时是空 dict 会让第一次 reserve 之前的 GET /runs 与 peek 表现不一致）
    async with factory() as session:
        snapshot = await session.scalar(
            text("SELECT budget_snapshot FROM runs WHERE run_id = :r"), {"r": run.run_id}
        )
        ledger_rows = await session.scalar(
            text("SELECT count(*) FROM budget_ledger WHERE run_id = :r"), {"r": run.run_id}
        )
    assert snapshot["tokens"]["spent"] == "0"
    assert snapshot["tokens"]["reserved"] == "0"
    assert snapshot["tokens"]["available"] == "1000"
    assert ledger_rows == 0


async def test_duplicate_settle_same_content_is_idempotent_different_conflicts(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    ref = "dup-ref"
    await reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(100)},
    )
    await settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        usage={BudgetDimension.TOKENS: Decimal(40)},
    )
    # 相同内容重放：返回原结果，不双扣
    snapshot = await settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        usage={BudgetDimension.TOKENS: Decimal(40)},
    )
    assert snapshot["tokens"]["spent"] == "40"
    # 相同身份不同金额：报冲突，不能 DO NOTHING 掩盖
    with pytest.raises(RunStateConflictError):
        await settle_budget(
            factory,
            run.run_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            ref=ref,
            usage={BudgetDimension.TOKENS: Decimal(41)},
        )


async def test_settle_over_reservation_is_rejected(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    ref = "over-settle"
    await reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER_A,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    with pytest.raises(RunStateConflictError):
        await settle_budget(
            factory,
            run.run_id,
            worker_instance=WORKER_A,
            fencing_token=token,
            ref=ref,
            usage={BudgetDimension.TOKENS: Decimal(11)},
        )


# ---------------------------------------------------------------------------
# 恢复时的参数复核
# ---------------------------------------------------------------------------


async def test_tampered_canonical_args_refused_on_start(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    token, _ = await _claim(factory, run.run_id)
    steps = await list_steps(factory, run.run_id)
    async with factory() as session:
        await session.execute(
            text(
                "UPDATE run_steps SET canonical_args = canonical_args || '{\"n\": 999}'::jsonb"
                " WHERE step_id = :s"
            ),
            {"s": steps[0].step_id},
        )
        await session.commit()
    # 参数 hash 不一致不是"异常"而是**拒绝执行**：start_step 必须落 denied + run failed
    # + 事件后抛 StepRejectedError。直接抛 CanonicalizationError 会逃出 worker 主循环，
    # run 永久卡 running 且没有任何事件、scanner 反复重领（本轮修复的行为变更）。
    with pytest.raises(StepRejectedError):
        await start_step(
            factory,
            run.run_id,
            steps[0].step_id,
            worker_instance=WORKER_A,
            fencing_token=token,
        )
    steps_after = await list_steps(factory, run.run_id)
    assert steps_after[0].status is StepStatus.DENIED
    assert "重算 hash 不一致" in (steps_after[0].error or "")
    run_after = await get_run(factory, run.run_id)
    assert run_after.status is RunStatus.FAILED
    types = [event.type for event in await list_events(factory, run.run_id, after=0)]
    assert "step_denied" in types and "run_failed" in types


async def test_lock_run_rejects_without_lease(factory) -> None:
    run = await _create(factory, plan=[_plan(1)[0]])
    async with factory() as session:
        with pytest.raises(LeaseLostError):
            await lock_run(session, run.run_id, worker_instance=WORKER_A, fencing_token=1)


async def test_budget_state_helpers_reject_bad_limits(factory) -> None:
    """预算上限的协议违规是**调用方输入错误**：必须转成 ValidationError（→ 422），
    不能让 BudgetError（裸 ValueError）逃到 API 层变成 500。"""
    from app.errors import ValidationError

    with pytest.raises(ValidationError):
        await create_run(
            factory,
            kind="linear_audit",
            plan=_plan(1),
            budget_limits={"tokens": "1.5", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": "fake@1"},
        )
    # 规范整数字符串之外的一切形态都拒绝：小数位/科学计数/非有限/负值/空白
    for bad in ("1.0", "1e3", "Infinity", "NaN", "-1"):
        with pytest.raises(ValidationError):
            await create_run(
                factory,
                kind="linear_audit",
                plan=_plan(1),
                budget_limits={"tokens": bad, "tool_calls": "0", "replans": "0"},
                execution_config={"action_registry_version": "fake@1"},
            )

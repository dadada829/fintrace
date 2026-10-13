"""P4-A 审查修复的集成回归测试（真实 PostgreSQL）。

每个用例都对应本轮审查中**在真实库上复现过**的一条缺陷，注释里写清修复前的实测表现。
隔离手法与 test_p4_runs_repository_integration.py 相同：随机 schema + create_all，跑完即删。
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config.settings import EnvSettings
from app.db.base import Base
from app.db.models.runs import BudgetDimension, BudgetLedger, Run, RunStatus, StepStatus
from app.runs import repository
from app.runs.actions import OutcomeKind
from app.runs.fake_provider import FakeProvider
from app.runs.repository import PlanStep, StepRejectedError

pytestmark = pytest.mark.integration

WORKER = "review-probe-worker"
LIMITS = {"tokens": "1000", "tool_calls": "10", "replans": "0"}


@pytest_asyncio.fixture
async def factory():
    url = EnvSettings().database_url
    schema = "p4_fix_" + uuid.uuid4().hex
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


def _config(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "action_registry_version": "review-probe",
        "lease_ttl_s": 60,
        "heartbeat_interval_s": 20.0,
        "max_attempts": 3,
        "suspect_after_missed_heartbeats": 2,
    }
    base.update(overrides)
    return base


def _plan(count: int = 1, *, args: dict | None = None) -> list[PlanStep]:
    return [
        PlanStep(
            logical_step_id=f"step-{index}",
            operation="fake.noop@1",
            canonical_args=args if args is not None else {"max_tokens": 5},
        )
        for index in range(count)
    ]


async def _create(factory, *, plan=None, limits=None) -> Run:
    return await repository.create_run(
        factory,
        kind="linear_audit",
        plan=plan or _plan(1),
        budget_limits=limits or LIMITS,
        execution_config=_config(),
    )


async def _claim(factory, run_id) -> int:
    outcome = await repository.claim_run(factory, run_id, worker_instance=WORKER, lease_ttl_s=60)
    assert outcome is not None, "新创建的 run 必须可领取"
    return outcome[0]


async def _next_step(factory, run_id, token):
    """取游标步骤；None 说明推进被阻断（取消/失败/unknown），测试里不该发生。"""
    step = await repository.get_next_step(
        factory, run_id, worker_instance=WORKER, fencing_token=token
    )
    assert step is not None, "应有可执行步骤"
    return step


# ---------------------------------------------------------------------------
# S1-1：settle 必须闭合该 ref 在**所有维度**上的预留
# ---------------------------------------------------------------------------


async def test_settle_closes_reservation_on_every_dimension(factory) -> None:
    """修复前余款释放只遍历 usage 里出现的维度：供应商没报 tool_calls 时该维度永久
    outstanding → mark_step_succeeded 抛「存在未闭合预留」、_converge_run 的 open_refs
    永远非空 → run 永不 succeeded（实测 run 卡 running、tool_calls reserved=1）。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    step = await _next_step(factory, run.run_id, token)
    started = await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER, fencing_token=token
    )
    ref = repository.make_ref(started.step_id, started.attempt, "call-1")
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(100), BudgetDimension.TOOL_CALLS: Decimal(1)},
    )
    # usage 只报 tokens（真实适配器常见）
    snapshot = await repository.settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        usage={BudgetDimension.TOKENS: Decimal(37)},
    )
    assert snapshot["tokens"]["spent"] == "37"
    assert snapshot["tool_calls"]["reserved"] == "0", "未报用量的维度也必须闭合"
    await repository.mark_step_succeeded(
        factory,
        run.run_id,
        started.step_id,
        worker_instance=WORKER,
        fencing_token=token,
        result={"ok": True},
    )
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.SUCCEEDED


# ---------------------------------------------------------------------------
# S1-4：相同身份相同内容的 reserve 重放必须返回原结果，而不是"预算不足"
# ---------------------------------------------------------------------------


async def test_reserve_replay_same_content_is_idempotent(factory) -> None:
    """修复前 can_reserve 在幂等过滤之前执行：原 reserve 已把 available 压低，
    重放同一 ref 被判成预算不足（实测 reserve 占剩余额度一半以上即复现），
    违反 ADR-0034 D2「相同身份且相同内容重放返回原结果」。"""
    run = await _create(factory, limits={"tokens": "10", "tool_calls": "10", "replans": "0"})
    token = await _claim(factory, run.run_id)
    reservations = {BudgetDimension.TOKENS: Decimal(10)}
    first = await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref="replay-1",
        reservations=reservations,
    )
    assert first["tokens"]["reserved"] == "10"
    # 重放：必须幂等返回，而不是 RunBudgetExhaustedError
    second = await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref="replay-1",
        reservations=reservations,
    )
    assert second["tokens"]["reserved"] == "10"
    assert second["tokens"]["spent"] == "0"
    async with factory() as session:
        count = await session.scalar(
            text("SELECT count(*) FROM budget_ledger WHERE ref = :r"), {"r": "replay-1"}
        )
    assert count == 1, "重放不能重复落库"


async def test_reserve_replay_different_content_conflicts(factory) -> None:
    """相同身份不同金额必须报冲突，不能用 ON CONFLICT DO NOTHING 掩盖（ADR D2）。"""
    run = await _create(factory, limits={"tokens": "10", "tool_calls": "10", "replans": "0"})
    token = await _claim(factory, run.run_id)
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref="conflict-1",
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    with pytest.raises(repository.RunStateConflictError):
        await repository.reserve_budget(
            factory,
            run.run_id,
            worker_instance=WORKER,
            fencing_token=token,
            ref="conflict-1",
            reservations={BudgetDimension.TOKENS: Decimal(5)},
        )


# ---------------------------------------------------------------------------
# S1-3：schedule_step_retry 的前置条件
# ---------------------------------------------------------------------------


async def test_retry_refused_while_reservation_open(factory) -> None:
    """修复前 schedule_step_retry 不校验旧预留：attempt+1 后旧 ref 前缀再也匹配不到，
    预留永久挂账、run 永不 succeeded。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    step = await _next_step(factory, run.run_id, token)
    started = await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER, fencing_token=token
    )
    ref = repository.make_ref(started.step_id, started.attempt, "call-x")
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    with pytest.raises(repository.InvalidTransitionError):
        await repository.schedule_step_retry(
            factory,
            run.run_id,
            started.step_id,
            worker_instance=WORKER,
            fencing_token=token,
            error="retryable",
        )


async def test_retry_refused_after_dispatch_intent(factory) -> None:
    """修复前有 intent 也允许盲重试，违反 ADR-0034 D4「存在 intent 且缺结果提交，
    一律按可能已发送处理」。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    step = await _next_step(factory, run.run_id, token)
    started = await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER, fencing_token=token
    )
    ref = repository.make_ref(started.step_id, started.attempt, "call-y")
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    await repository.record_dispatch_intent(
        factory,
        run.run_id,
        started.step_id,
        worker_instance=WORKER,
        fencing_token=token,
        attempt=started.attempt,
        ref=ref,
        request_fingerprint={"sha256": "fp"},
    )
    with pytest.raises(repository.InvalidTransitionError):
        await repository.schedule_step_retry(
            factory,
            run.run_id,
            started.step_id,
            worker_instance=WORKER,
            fencing_token=token,
            error="retryable",
        )


async def test_retry_allowed_after_reservations_released(factory) -> None:
    """协议内确认未发送 → 释放预留后可以正常重试（attempt +1）。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    step = await _next_step(factory, run.run_id, token)
    started = await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER, fencing_token=token
    )
    ref = repository.make_ref(started.step_id, started.attempt, "call-z")
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    released = await repository.release_attempt_reservations(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        prefix=repository.ref_prefix(started.step_id, started.attempt),
    )
    assert released == {ref}
    await repository.schedule_step_retry(
        factory,
        run.run_id,
        started.step_id,
        worker_instance=WORKER,
        fencing_token=token,
        error="retryable",
    )
    steps = await repository.list_steps(factory, run.run_id)
    assert steps[0].attempt == 2
    assert steps[0].status is StepStatus.PENDING


# ---------------------------------------------------------------------------
# S1-5：取消意图必须被尊重
# ---------------------------------------------------------------------------


async def test_cancel_wins_over_last_step_success(factory) -> None:
    """修复前 _converge_run 不看 cancel_requested_at：用户请求取消后最后一个在途步骤
    成功，run 收敛成 succeeded，而 _finish 又因终态早退 → 取消永久失效（实测复现）。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    step = await _next_step(factory, run.run_id, token)
    started = await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER, fencing_token=token
    )
    ref = repository.make_ref(started.step_id, started.attempt, "call-c")
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(3)},
    )
    await repository.settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        usage={BudgetDimension.TOKENS: Decimal(3)},
    )
    await repository.request_cancel(factory, run.run_id)
    await repository.mark_step_succeeded(
        factory,
        run.run_id,
        started.step_id,
        worker_instance=WORKER,
        fencing_token=token,
        result={"ok": True},
    )
    after_success = await repository.get_run(factory, run.run_id)
    assert after_success.status is not RunStatus.SUCCEEDED, "取消中的 run 不得收敛成 succeeded"
    # 由 finish_canceled 收敛成 canceled
    await repository.finish_canceled(
        factory, run.run_id, worker_instance=WORKER, fencing_token=token
    )
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.CANCELED


# ---------------------------------------------------------------------------
# S2-1：fail_step 在协议内未发送时必须闭合预留
# ---------------------------------------------------------------------------


async def test_fail_step_releases_reservations_when_never_sent(factory) -> None:
    """修复前 fail_step 一律不释放预留：终态 run 带 outstanding>0 的账本行，
    available 被永久占用且不可重建回收。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    step = await _next_step(factory, run.run_id, token)
    started = await repository.start_step(
        factory, run.run_id, step.step_id, worker_instance=WORKER, fencing_token=token
    )
    ref = repository.make_ref(started.step_id, started.attempt, "call-f")
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref,
        reservations={BudgetDimension.TOKENS: Decimal(10)},
    )
    await repository.fail_step(
        factory,
        run.run_id,
        started.step_id,
        worker_instance=WORKER,
        fencing_token=token,
        error="不可恢复",
    )
    final = await repository.get_run(factory, run.run_id)
    assert final.status is RunStatus.FAILED
    assert final.budget_snapshot["tokens"]["reserved"] == "0", "未发送的预留必须闭合"


# ---------------------------------------------------------------------------
# S1-6：参数复核失败必须走 denied + 事件，而不是逃出 worker
# ---------------------------------------------------------------------------


async def test_tampered_args_become_denied_with_events(factory) -> None:
    """修复前 verify_canonical_args 抛裸 CanonicalizationError 逃出 worker 主循环：
    run 永久卡 running、没有任何事件、scanner 反复重领。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    steps = await repository.list_steps(factory, run.run_id)
    async with factory() as session:
        await session.execute(
            text(
                "UPDATE run_steps SET canonical_args = canonical_args || '{\"n\": 999}'::jsonb"
                " WHERE step_id = :s"
            ),
            {"s": steps[0].step_id},
        )
        await session.commit()
    with pytest.raises(StepRejectedError):
        await repository.start_step(
            factory,
            run.run_id,
            steps[0].step_id,
            worker_instance=WORKER,
            fencing_token=token,
        )
    after = await repository.list_steps(factory, run.run_id)
    assert after[0].status is StepStatus.DENIED
    run_after = await repository.get_run(factory, run.run_id)
    assert run_after.status is RunStatus.FAILED
    types = [e.type for e in await repository.list_events(factory, run.run_id, after=0)]
    assert "step_denied" in types and "run_failed" in types


async def test_unsupported_canonicalization_version_refused(factory) -> None:
    """协议版本不被当前内核实现时必须拒绝执行（修复前版本漂移既不可检测也不可诊断）。"""
    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    steps = await repository.list_steps(factory, run.run_id)
    async with factory() as session:
        await session.execute(
            text("UPDATE run_steps SET canonicalization_version = '1' WHERE step_id = :s"),
            {"s": steps[0].step_id},
        )
        await session.commit()
    with pytest.raises(StepRejectedError):
        await repository.start_step(
            factory,
            run.run_id,
            steps[0].step_id,
            worker_instance=WORKER,
            fencing_token=token,
        )


# ---------------------------------------------------------------------------
# S3-3：初始 snapshot 带固定上限
# ---------------------------------------------------------------------------


async def test_initial_snapshot_carries_limits(factory) -> None:
    """修复前创建时 budget_snapshot={}：第一次 reserve 之前的 GET /runs 拿不到
    limit/available，与 peek_budget_state 表现不一致。"""
    run = await _create(factory)
    snapshot = run.budget_snapshot
    assert snapshot["tokens"]["limit"] == "1000"
    assert snapshot["tokens"]["available"] == "1000"
    assert snapshot["tokens"]["spent"] == "0"


# ---------------------------------------------------------------------------
# F-02 / F-05：API 层输入错误必须是 422 而不是 500 / 执行期失败
# ---------------------------------------------------------------------------


async def test_api_rejects_float_budget_limits_with_422(factory, tmp_path) -> None:
    """修复前 JSON 数字 100.0 穿过 pydantic 与 parse_limits，在 INSERT 时撞
    ck_runs_budget_limits_dims → IntegrityError / HTTP 500（实测复现）。"""
    import httpx

    from app.config.manager import ConfigManager
    from app.config.models import RunsSection
    from app.main import create_app
    from tests.conftest import make_config_file

    config_file = make_config_file(
        tmp_path,
        runs=RunsSection(
            inline_worker=False,
            scanner_poll_s=0.05,
            fake_provider_dir=str(tmp_path / "provider"),
        ).model_dump(),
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
        for bad in (100.0, "1e3", "Infinity"):
            response = await client.post(
                "/api/v1/runs",
                json={
                    "plan": [
                        {
                            "logical_step_id": "s1",
                            "operation": "fake.noop@1",
                            "canonical_args": {"max_tokens": 5},
                        }
                    ],
                    "budget_limits": {"tokens": bad, "tool_calls": "1", "replans": "0"},
                },
            )
            assert response.status_code == 422, (
                f"{bad!r} 应被 422 拒绝，实际 {response.status_code}"
            )


async def test_api_rejects_unregistered_operation_with_422(factory, tmp_path) -> None:
    """修复前未注册的 operation 也正常 202：物化出 pending run，执行期才判
    denied → run failed，把可预防的输入错误变成一次真实的失败运行。"""
    import httpx

    from app.config.manager import ConfigManager
    from app.config.models import RunsSection
    from app.main import create_app
    from tests.conftest import make_config_file

    config_file = make_config_file(
        tmp_path,
        runs=RunsSection(
            inline_worker=False,
            scanner_poll_s=0.05,
            fake_provider_dir=str(tmp_path / "provider"),
        ).model_dump(),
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
        response = await client.post(
            "/api/v1/runs",
            json={
                "plan": [
                    {
                        "logical_step_id": "s1",
                        "operation": "no.such.action@99",
                        "canonical_args": {},
                    }
                ],
                "budget_limits": LIMITS,
            },
        )
        assert response.status_code == 422
    async with factory() as session:
        count = await session.scalar(text("SELECT count(*) FROM runs"))
    assert count == 0, "拒绝的创建不能留下任何 run"


async def test_api_does_not_expose_lease_owner(factory, tmp_path) -> None:
    """修复前 GET /runs/{id} 原样返回 lease_owner（hostname:pid:uuid8），
    与 P1 job_info 不暴露 owner_token 的口径不一致。"""
    import httpx

    from app.config.manager import ConfigManager
    from app.config.models import RunsSection
    from app.main import create_app
    from tests.conftest import make_config_file

    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    assert token >= 1
    config_file = make_config_file(
        tmp_path,
        runs=RunsSection(
            inline_worker=False,
            scanner_poll_s=0.05,
            fake_provider_dir=str(tmp_path / "provider"),
        ).model_dump(),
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
        body = (await client.get(f"/api/v1/runs/{run.run_id}")).json()["data"]
    assert "lease_owner" not in body
    assert body["lease_held"] is True


# ---------------------------------------------------------------------------
# 迁移：amount 必须排除 NaN/Infinity（PG 14+ 的 numeric 支持它们）
# ---------------------------------------------------------------------------


async def test_ledger_rejects_non_finite_amount(factory) -> None:
    """修复前只有 amount>=0 与 amount=trunc(amount) 两条 CHECK；PG 16.15 实测
    'NaN'::numeric >= 0 为真、= trunc('NaN') 也为真 → NaN 可入库，
    之后 SUM 变 NaN、outstanding>0 恒真、该 ref 永不闭合。"""
    run = await _create(factory)
    async with factory() as session:
        for bad in ("NaN", "Infinity", "-Infinity"):
            session.add(
                BudgetLedger(
                    run_id=run.run_id,
                    dimension=BudgetDimension.TOKENS,
                    op="reserve",
                    amount=Decimal(bad),
                    ref=f"probe-{bad}",
                )
            )
            with pytest.raises(IntegrityError):  # NaN/Infinity 被 amount_finite CHECK 拒绝
                await session.flush()
            await session.rollback()


async def test_runs_reject_execution_config_without_registry_version(factory) -> None:
    """ADR D2「JSON schema 校验三维上限和冻结配置」的后半句：残缺的冻结配置
    必须被 DB 拒绝（恢复恰恰要按原版本执行）。"""
    async with factory() as session:
        from app.db.models.runs import Run

        session.add(
            Run(
                run_id=uuid.uuid4(),
                kind="linear_audit",
                status=RunStatus.PENDING,
                execution_config={"lease_ttl_s": 60},  # 缺 action_registry_version
                budget_limits={"tokens": "10", "tool_calls": "10", "replans": "0"},
                budget_snapshot={},
                event_seq=0,
            )
        )
        with pytest.raises(IntegrityError):  # execution_config_shape CHECK 拒绝
            await session.flush()
        await session.rollback()


# ---------------------------------------------------------------------------
# worker：读回冻结参数 + test_inject 默认关闭
# ---------------------------------------------------------------------------


async def test_worker_reads_frozen_execution_config(factory, tmp_path) -> None:
    """修复前 worker 只用进程级 config：运营改 config.yaml 重启后，在飞 run 的
    TTL/心跳/重试上限被静默替换，违反 D2/D3「恢复用原版本」。"""
    run = await _create(
        factory,
        plan=_plan(1, args={"max_tokens": 5}),
    )
    # 把冻结值改成明显不同的数，验证 worker 真的读的是它而不是进程配置
    async with factory() as session:
        await session.execute(
            text(
                "UPDATE runs SET execution_config = execution_config || "
                '\'{"max_attempts": 7, "lease_ttl_s": 45}\'::jsonb WHERE run_id = :r'
            ),
            {"r": run.run_id},
        )
        await session.commit()

    from app.runs.worker import _frozen_params

    refreshed = await repository.get_run(factory, run.run_id)
    lease_ttl, _heartbeat, max_attempts, _suspect = _frozen_params(
        refreshed.execution_config,
        defaults=(60, 20.0, 3, 2),
        run_id=run.run_id,
    )
    assert lease_ttl == 45
    assert max_attempts == 7


async def test_test_inject_in_canonical_args_is_just_a_business_param(tmp_path) -> None:
    """`canonical_args.test_inject` 现在**只是普通业务参数**，没有任何注入语义。

    修复前 worker 会读它并据此绕过供应商幂等、制造第二次真实外发；现在注入只走
    进程内侧信道（InjectionRegistry），canonical_args 里的同名键不产生任何效果。
    """
    from app.runs.actions import NoopAction, request_fingerprint
    from app.runs.canonical import prepare_canonical_args

    provider_dir = tmp_path / "provider"
    # 带 test_inject 键的参数：照常参与 hash 与身份，但不触发任何故障
    storable, _text, digest = prepare_canonical_args(
        {"max_tokens": 5, "test_inject": {"force_new_send": True}}
    )
    assert isinstance(storable, dict)
    fingerprint = request_fingerprint(
        run_id=str(uuid.uuid4()),
        logical_step_id="s1",
        operation="fake.noop@1",
        canonical_args=storable,
        canonicalization_version="2",
        canonical_args_sha256=digest,
    )
    provider = FakeProvider(provider_dir, run_id=uuid.uuid4())
    first = await NoopAction().execute(
        canonical_args=storable, fingerprint=fingerprint, provider=provider
    )
    assert provider.count() == 1
    # 相同身份重放：走 NoopAction 的既有回执分支，不产生第二次外发
    second = await NoopAction().execute(
        canonical_args=storable, fingerprint=fingerprint, provider=provider
    )
    assert provider.count() == 1, "canonical_args.test_inject 不得触发 force_new_send"
    assert first.usage == second.usage


async def test_injection_registry_drives_injection(tmp_path) -> None:
    """侧信道才是有注入效果的地方：登记了才注入，没登记就正常执行。"""
    from app.runs.actions import NoopAction
    from app.runs.injection import Injection, InjectionRegistry, parse_injection

    run_id = uuid.uuid4()
    registry = InjectionRegistry()
    registry.register(run_id, "step-0", Injection(usage_missing=True))

    assert registry.for_step(run_id, "step-0") == Injection(usage_missing=True)
    assert registry.for_step(run_id, "step-1") is None  # 未登记：正常执行
    assert registry.for_step(uuid.uuid4(), "step-0") is None  # 跨 run 隔离
    registered = registry.for_step(run_id, "step-0")
    assert registered is not None

    provider = FakeProvider(tmp_path / "p1", run_id=uuid.uuid4())
    outcome = await NoopAction().execute(
        canonical_args={},
        fingerprint="fp-reg",
        provider=provider,
        inject=registered.as_options(),
    )
    assert outcome.kind is OutcomeKind.UNCONFIRMABLE
    assert provider.count() == 1  # 回执已落盘（缺用量）

    # 非法键/非布尔值一律拒绝：拼错时立刻失败，而不是静默不注入
    with pytest.raises(ValueError):
        parse_injection({"usage_missing": "yes"})
    with pytest.raises(ValueError):
        parse_injection({"no_such_key": True})
    registry.forget(run_id)
    assert registry.for_step(run_id, "step-0") is None


async def test_api_rejects_inject_field_when_disabled(factory, tmp_path) -> None:
    """`inject` 字段只在 runs.allow_test_inject=true 时被接受（生产默认关闭）。"""
    import httpx

    from app.config.manager import ConfigManager
    from app.config.models import RunsSection
    from app.main import create_app
    from tests.conftest import make_config_file

    config_file = make_config_file(
        tmp_path,
        runs=RunsSection(
            inline_worker=False,
            scanner_poll_s=0.05,
            fake_provider_dir=str(tmp_path / "provider"),
            allow_test_inject=False,  # 默认关闭
        ).model_dump(),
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
        response = await client.post(
            "/api/v1/runs",
            json={
                "plan": [
                    {
                        "logical_step_id": "s1",
                        "operation": "fake.noop@1",
                        "canonical_args": {"max_tokens": 5},
                    }
                ],
                "budget_limits": LIMITS,
                "inject": {"s1": {"usage_missing": True}},
            },
        )
        assert response.status_code == 422, "未开启注入时必须 422 拒绝"
    async with factory() as session:
        count = await session.scalar(text("SELECT count(*) FROM runs"))
    assert count == 0, "拒绝的创建不能留下任何 run"


# ---------------------------------------------------------------------------
# 遗留 3：_load_ledger_state 前缀模式下三者必须同范围
# ---------------------------------------------------------------------------


async def test_ledger_prefix_state_scopes_spent_and_released(factory) -> None:
    """前缀模式下 spent / released / outstanding_by_ref 必须按**同一前缀**汇总。

    修复前 `_LEDGER_TOTALS_SQL` 只按 run_id 过滤，而 outstanding 那条多了
    `ref LIKE :ref_prefix`：前缀 state 于是拿到"全局 spent + 前缀 reserved"的错值，
    调 `snapshot()` / `available()` 会得到错数，`available` 为负时还会抛 BudgetError
    （表现为难以定位的偶发失败）。现在两条聚合 SQL 共用同一个 ref_prefix 参数。
    """
    from app.runs.budget import parse_limits

    run = await _create(factory)
    token = await _claim(factory, run.run_id)
    tokens = BudgetDimension.TOKENS
    step_a, step_b = uuid.uuid4(), uuid.uuid4()
    ref_a = repository.make_ref(step_a, 1, "call-a")
    ref_b = repository.make_ref(step_b, 1, "call-b")

    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref_a,
        reservations={tokens: Decimal(100)},
    )
    await repository.reserve_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref_b,
        reservations={tokens: Decimal(50)},
    )
    # ref_a：结算 30，余款 70 由 settle 同事务释放（ADR D2 的 L=R-S）→ 该 ref 预留闭合
    await repository.settle_budget(
        factory,
        run.run_id,
        worker_instance=WORKER,
        fencing_token=token,
        ref=ref_a,
        usage={tokens: Decimal(30)},
    )
    # ref_b：只预留、不结算 —— 让"未结预留"成为可观测的差异点（前缀模式真正要隔离的量）

    async with factory() as session:
        scoped_a = await repository._load_ledger_state(
            session, run.run_id, ref_prefix=repository.ref_prefix(step_a, 1)
        )
        scoped_b = await repository._load_ledger_state(
            session, run.run_id, ref_prefix=repository.ref_prefix(step_b, 1)
        )
        whole = await repository._load_ledger_state(session, run.run_id)

    # A：settle 30、release 70、预留闭合 —— 不得混入 B 的预留
    assert scoped_a.spent(tokens) == Decimal(30)
    assert scoped_a.dimension(tokens).released == Decimal(70)
    assert scoped_a.reserved(tokens) == Decimal(0)
    assert scoped_a.remainder(ref_a) == {}
    # B：只预留未结算 —— spent/released 都为 0，未结预留 50 全部属于它。
    # 修复前 spent/released 是**全 run 汇总**，这里会错拿到 30/70。
    assert scoped_b.spent(tokens) == Decimal(0)
    assert scoped_b.dimension(tokens).released == Decimal(0)
    assert scoped_b.reserved(tokens) == Decimal(50)
    assert scoped_b.remainder(ref_b) == {tokens: Decimal(50)}
    # 无前缀：全 run 汇总（30 spent、70 released、B 的 50 未结）
    assert whole.spent(tokens) == Decimal(30)
    assert whole.dimension(tokens).released == Decimal(70)
    assert whole.reserved(tokens) == Decimal(50)

    # 前缀 state 配上真实上限后 available 必须非负（修复前 spent 是全局值，会算出负额）
    scoped_a.limits = parse_limits(run.budget_limits)
    assert scoped_a.available(tokens) == Decimal(1000 - 30 - 0)

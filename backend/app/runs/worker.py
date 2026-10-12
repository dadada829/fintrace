"""P4-A worker：lease 扫描器 + 心跳续租 + 线性执行器（ADR-0034 D3/D4）。

进程模型：

```text
scanner 循环（scanner_poll_s）
  └─ 候选 run（pending / lease 过期）→ claim_run（CAS，fencing +1）
       └─ execute_run
            ├─ heartbeat 任务（独立异步任务/连接，interval = TTL/3）
            └─ 线性步骤循环（get_next_step 游标）
                 ├─ 能力/预算预检（拒绝类 → denied，不发起调用）
                 ├─ start_step            ← W1（领取后、reserve 前）
                 ├─ reserve_budget        ← W2 前半（外调前）
                 ├─ record_dispatch_intent← W2 后半（发送意图提交后才能网络发送）
                 ├─ action.execute        ← 外调（不持数据库事务/行锁）
                 ├─ settle_budget + mark_step_succeeded
                 └─ 异常分类：unconfirmable → unknown；retryable → 释放+重试；
                    unrecoverable → failed
```

两条铁律：

1. **外调不持锁**：reserve 提交后才网络发送；heartbeat 用独立任务，不等外调结束。
2. **只认 PG 时间的 lease**：疑似死亡只告警；本进程失权（LeaseLostError）后
   停止新发送与写入 —— 已发出的请求未必能撤销，fencing 只保护本地状态。
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import socket
import uuid
from collections.abc import Callable
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.runs import RunStep
from app.errors import RunBudgetExhaustedError, ValidationError
from app.observability.logging import get_logger
from app.runs import repository
from app.runs.actions import (
    Action,
    ActionOutcome,
    ActionRegistry,
    OutcomeKind,
    registry_version,
    request_fingerprint,
)
from app.runs.budget import BudgetError
from app.runs.crash_hook import crash
from app.runs.fake_provider import FakeProvider
from app.runs.recovery import reconcile_orphaned_steps, reconcile_unknown_steps

Factory = async_sessionmaker[AsyncSession]

_logger = get_logger("fintrace.runs.worker")


def worker_instance_id() -> str:
    """进程实例身份：主机名 + PID + 随机后缀。

    不能只用可复用的 PID（重启后同一 PID 会被别的进程占用，lease 归属会错）。
    """
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


class RunWorker:
    """P4-A 单 worker 进程。多个实例竞争接管，同一 run 同时只有一个有效 owner。"""

    def __init__(
        self,
        factory: Factory,
        *,
        registry: ActionRegistry | None = None,
        provider_root: str = "./var/p4-fake-provider",
        provider_factory: Callable[..., FakeProvider] | None = None,
        lease_ttl_s: int = 60,
        heartbeat_interval_s: float = 20.0,
        scanner_poll_s: float = 5.0,
        max_attempts: int = 3,
        instance_id: str | None = None,
    ) -> None:
        self._factory = factory
        self._registry = registry or ActionRegistry()
        # 每个 run 一个回执文件：崩溃矩阵按 run 隔离对账，也便于测试断言。
        # provider_factory 允许矩阵注入"无查询协议"等外部不确定性变体。
        self._provider_root = provider_root
        self._provider_factory = provider_factory or (
            lambda root, run_id: FakeProvider(root, run_id=run_id)
        )
        self._lease_ttl_s = lease_ttl_s
        self._heartbeat_interval_s = heartbeat_interval_s
        self._scanner_poll_s = scanner_poll_s
        self._max_attempts = max_attempts
        self._instance = instance_id or worker_instance_id()
        self._stopping = asyncio.Event()
        self._wake = asyncio.Event()
        self._inflight: set[asyncio.Task[None]] = set()

    @property
    def instance_id(self) -> str:
        return self._instance

    def notify_new_run(self) -> None:
        """创建接口提交计划后唤醒 scanner（同进程部署）；不等下一轮轮询。"""
        self._wake.set()

    def stop(self) -> None:
        self._stopping.set()
        self._wake.set()

    async def serve(self) -> None:
        """主循环：领取候选 run 并并发执行；退出时等在途任务收尾。"""
        _logger.info("p4 worker 已启动", extra={"instance": self._instance})
        try:
            while not self._stopping.is_set():
                try:
                    claimed = await self._scan_and_claim()
                except Exception:
                    # 扫描失败不致命：下一轮重试；DB 不可用时表现为持续告警
                    _logger.exception("scan_and_claim 失败，下一轮重试")
                    claimed = 0
                if claimed == 0:
                    self._wake.clear()
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(self._wake.wait(), timeout=self._scanner_poll_s)
        finally:
            if self._inflight:
                await asyncio.gather(*self._inflight, return_exceptions=True)
            _logger.info("p4 worker 已停止", extra={"instance": self._instance})

    async def _scan_and_claim(self) -> int:
        claimed = 0
        for run_id in await repository.list_claimable_run_ids(self._factory):
            if self._stopping.is_set():
                break
            outcome = await repository.claim_run(
                self._factory,
                run_id,
                worker_instance=self._instance,
                lease_ttl_s=self._lease_ttl_s,
            )
            if outcome is None:
                continue  # 竞争失败：别的 worker 已接管
            fencing_token, _expires = outcome
            task = asyncio.create_task(self._run_guarded(run_id, fencing_token))
            self._inflight.add(task)
            task.add_done_callback(self._inflight.discard)
            claimed += 1
        return claimed

    async def _run_guarded(self, run_id: uuid.UUID, fencing_token: int) -> None:
        """单个 run 的执行守卫：失权/异常不外抛，只记录（不阻塞其他 run）。"""
        try:
            await self.execute_run(run_id, fencing_token)
        except repository.LeaseLostError:
            _logger.info("run 执行中失权，放弃", extra={"run_id": str(run_id)})
        except Exception:
            _logger.exception("run 执行异常", extra={"run_id": str(run_id)})

    async def execute_run(self, run_id: uuid.UUID, fencing_token: int) -> None:
        heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(run_id, fencing_token),
            name=f"p4-heartbeat-{run_id.hex[:8]}",
        )
        try:
            # 接管后对账：上一任 owner 已死（lease 过期才可被接管），
            # 其遗留 running 步骤按 W1/W2/W3 规则处置；unknown 步骤尝试供应商对账。
            await self._reconcile(run_id, fencing_token)
            while not self._stopping.is_set():
                step = await repository.get_next_step(
                    self._factory,
                    run_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                )
                if step is None:
                    break
                await self._execute_step(run_id, fencing_token, step)
            await self._finish(run_id, fencing_token)
        finally:
            heartbeat_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat_task

    def _make_provider(self, run_id: uuid.UUID) -> FakeProvider:
        return self._provider_factory(self._provider_root, run_id=run_id)

    async def _reconcile(self, run_id: uuid.UUID, fencing_token: int) -> None:
        provider = self._make_provider(run_id)
        report = await reconcile_orphaned_steps(
            self._factory,
            run_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
        )
        resolutions = await reconcile_unknown_steps(
            self._factory,
            run_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
            provider=provider,
        )
        if report.decisions or resolutions:
            _logger.info(
                "run 恢复对账",
                extra={
                    "run_id": str(run_id),
                    "orphaned": report.summary()["decisions"],
                    "unknown": [
                        {
                            "step_id": item.step_id,
                            "logical_step_id": item.logical_step_id,
                            "outcome": item.outcome,
                            "reason": item.reason,
                        }
                        for item in resolutions
                    ],
                },
            )

    async def _heartbeat_loop(self, run_id: uuid.UUID, fencing_token: int) -> None:
        """独立续租：外调期间也必须持续（不能等外调结束才 heartbeat）。"""
        missed = 0
        while True:
            await asyncio.sleep(self._heartbeat_interval_s)
            try:
                ok = await repository.heartbeat(
                    self._factory,
                    run_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    lease_ttl_s=self._lease_ttl_s,
                )
            except Exception:  # noqa: BLE001 - 续租失败一律按失权处理（保守）
                ok = False
            if not ok:
                missed += 1
                if missed >= 2:
                    _logger.warning(
                        "heartbeat 连续失败，疑似失权（仅告警，不自动抢占）",
                        extra={"run_id": str(run_id), "missed": missed},
                    )
                return  # 失权即停：后续写入会被 lock_run 拒绝
            missed = 0

    async def _execute_step(self, run_id: uuid.UUID, fencing_token: int, step: RunStep) -> None:
        run = await repository.get_run(self._factory, run_id)
        # 1) 能力预检：动作必须已注册，且版本与创建时冻结的一致
        try:
            action = self._registry.get(step.operation)
        except ValidationError:
            await repository.deny_step(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                reason=f"动作未注册：{step.operation}",
            )
            return
        if run.execution_config.get("action_registry_version") not in (
            None,
            registry_version(self._registry),
        ):
            await repository.deny_step(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                reason="动作注册表版本与创建时冻结的不一致",
            )
            return
        # 2) 预算预检（只读）：明显不足按拒绝处理，不发起调用
        try:
            worst_case = action.estimate_worst_case(step.canonical_args)
            state = await repository.peek_budget_state(self._factory, run_id)
            if not state.can_reserve(worst_case):
                raise BudgetError(f"预算不足：{worst_case}")
        except (BudgetError, ValidationError) as exc:
            # 预检失败（含参数非法）按拒绝处理：不发起调用，保留诊断
            reason = str(exc) or type(exc).__name__
            await repository.deny_step(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                reason=f"预算预检未通过：{reason}",
            )
            return
        # 3) W1：领取步骤（pending → running）
        started = await repository.start_step(
            self._factory,
            run_id,
            step.step_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
        )
        crash(
            "W1_claim_committed",
            run_id=str(run_id),
            step_id=str(started.step_id),
            step_seq=started.step_seq,
            logical_step_id=started.logical_step_id,
            attempt=started.attempt,
        )
        fingerprint = request_fingerprint(
            operation=started.operation,
            canonical_args=started.canonical_args,
            canonicalization_version=started.canonicalization_version,
            canonical_args_sha256=started.canonical_args_sha256,
        )
        call_id = uuid.uuid4().hex
        ref = repository.make_ref(started.step_id, started.attempt, call_id)
        # 4) W2 前半：提交预留后才允许外调
        try:
            await repository.reserve_budget(
                self._factory,
                run_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                ref=ref,
                reservations=worst_case,
                detail={
                    "step_id": str(started.step_id),
                    "attempt": started.attempt,
                    "call_id": call_id,
                    "bound": "worst_case",
                },
            )
        except RunBudgetExhaustedError as exc:
            # 锁内复核仍不足（竞争）：按失败处理并保留诊断，不发起调用
            await repository.fail_step(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                error=f"锁内预算复核失败：{exc}",
            )
            return
        crash(
            "W2_reserve_committed",
            run_id=str(run_id),
            step_id=str(started.step_id),
            attempt=started.attempt,
            ref=ref,
        )
        # 5) W2 后半：发送意图提交后才能网络发送
        await repository.record_dispatch_intent(
            self._factory,
            run_id,
            step.step_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
            attempt=started.attempt,
            ref=ref,
            request_fingerprint={"sha256": fingerprint, "operation": started.operation},
        )
        # 6) 外调（不持数据库事务/行锁）；inject 来自 canonical_args.test_inject（仅测试）
        crash(
            "INTENT_committed_before_send",
            run_id=str(run_id),
            step_id=str(started.step_id),
            attempt=started.attempt,
            ref=ref,
            fingerprint=fingerprint,
        )
        inject = started.canonical_args.get("test_inject")
        provider = self._make_provider(run_id)
        outcome = await action.execute(
            canonical_args=started.canonical_args,
            fingerprint=fingerprint,
            provider=provider,
            inject=inject if isinstance(inject, dict) else None,
        )
        crash(
            "W3_send_done_before_settle",
            run_id=str(run_id),
            step_id=str(started.step_id),
            attempt=started.attempt,
            ref=ref,
            fingerprint=fingerprint,
            outcome=outcome.kind.value,
        )
        # 7) 按分类走状态机
        await self._apply_outcome(
            run_id=run_id,
            fencing_token=fencing_token,
            step=started,
            action=action,
            ref=ref,
            fingerprint=fingerprint,
            outcome=outcome,
            provider=provider,
        )

    async def _apply_outcome(
        self,
        *,
        run_id: uuid.UUID,
        fencing_token: int,
        step: RunStep,
        action: Action,
        ref: str,
        fingerprint: str,
        outcome: ActionOutcome,
        provider: FakeProvider,
    ) -> None:
        if outcome.kind is OutcomeKind.SUCCEEDED:
            try:
                await repository.settle_budget(
                    self._factory,
                    run_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    ref=ref,
                    usage=outcome.usage,
                    detail={
                        "step_id": str(step.step_id),
                        "attempt": step.attempt,
                        "request_fingerprint": fingerprint,
                        "usage_schema_version": "fake-v1",
                    },
                )
            except Exception as exc:  # noqa: BLE001 - 结算异常统一转 unknown 对账
                # 用量超过预留等真实异常：记诊断并转 unknown，不截断伪造通过
                await repository.mark_step_unknown(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    reason=f"结算异常，保持待对账：{exc}",
                )
                return
            await repository.mark_step_succeeded(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                result=outcome.result,
            )
            crash(
                "W4_step_succeeded_committed",
                run_id=str(run_id),
                step_id=str(step.step_id),
                step_seq=step.step_seq,
                logical_step_id=step.logical_step_id,
                attempt=step.attempt,
                ref=ref,
            )
            return
        if outcome.kind is OutcomeKind.UNCONFIRMABLE:
            await repository.mark_step_unknown(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                reason=outcome.reason or "结果或用量不可确认",
            )
            return
        if outcome.kind is OutcomeKind.RETRYABLE:
            can_retry = action.safe_replay and step.attempt < self._max_attempts
            if not can_retry:
                await repository.fail_step(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    error=outcome.error or "不可重试的故障",
                )
                return
            # 仅「未发送或对账确认可安全重试」时才释放预留（provider 无回执 = 协议内未发送）
            if provider.query(fingerprint) is None:
                await repository.release_attempt_reservations(
                    self._factory,
                    run_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    prefix=f"{step.step_id}:{step.attempt}:",
                    detail={"reason": "协议内确认未发送"},
                )
            await repository.schedule_step_retry(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                error=outcome.error or "可重试故障",
            )
            return
        await repository.fail_step(
            self._factory,
            run_id,
            step.step_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
            error=outcome.error or "不可恢复的失败",
        )

    async def _finish(self, run_id: uuid.UUID, fencing_token: int) -> None:
        """循环结束后的收尾：请求过取消且无在途/未结预留 → 收敛 canceled。"""
        try:
            run = await repository.get_run(self._factory, run_id)
        except Exception:  # 收尾失败只记录，不影响其他 run
            _logger.exception("finish 读取 run 失败", extra={"run_id": str(run_id)})
            return
        if run.cancel_requested_at is None or run.status in repository.TERMINAL_RUN:
            return
        try:
            await repository.finish_canceled(
                self._factory,
                run_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
            )
        except repository.InvalidTransitionError:
            # 还有在途/未对账步骤或未结预留：保持原状，等对账（ADR-0034 D2）
            _logger.info("取消收敛被在途/预留阻断，保持待对账", extra={"run_id": str(run_id)})


async def serve(
    factory: Factory,
    *,
    provider_root: str = "./var/p4-fake-provider",
    lease_ttl_s: int = 60,
    heartbeat_interval_s: float = 20.0,
    scanner_poll_s: float = 5.0,
    max_attempts: int = 3,
) -> None:
    """独立进程入口：`python -m app.runs.worker`。"""
    worker = RunWorker(
        factory,
        provider_root=provider_root,
        lease_ttl_s=lease_ttl_s,
        heartbeat_interval_s=heartbeat_interval_s,
        scanner_poll_s=scanner_poll_s,
        max_attempts=max_attempts,
    )
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Windows 无信号句柄（NotImplementedError），由 KeyboardInterrupt 兜底
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, worker.stop)
    await worker.serve()


def _main() -> None:
    import asyncio

    from app.config.loader import load_config_file
    from app.config.settings import EnvSettings
    from app.db.session import get_session_factory, init_engine

    settings = EnvSettings()
    config = load_config_file(_config_path())
    runs = config.runs
    init_engine(settings.database_url)
    asyncio.run(
        serve(
            get_session_factory(),
            provider_root=runs.fake_provider_dir,
            lease_ttl_s=runs.lease_ttl_s,
            heartbeat_interval_s=runs.heartbeat_interval_s,
            scanner_poll_s=runs.scanner_poll_s,
            max_attempts=runs.max_attempts,
        )
    )


def _config_path() -> Path:
    """backend/config.yaml（worker 独立进程启动时读取结构性配置）。"""
    return Path(__file__).resolve().parents[2] / "config.yaml"


if __name__ == "__main__":  # pragma: no cover - 进程入口
    _main()

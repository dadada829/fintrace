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
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.runs import BudgetDimension, RunStep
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
from app.runs.fake_provider import FakeProvider, Receipt
from app.runs.injection import InjectionRegistry
from app.runs.recovery import reconcile_orphaned_steps, reconcile_unknown_steps

Factory = async_sessionmaker[AsyncSession]

_logger = get_logger("fintrace.runs.worker")


def worker_instance_id() -> str:
    """进程实例身份：主机名 + PID + 随机后缀。

    不能只用可复用的 PID（重启后同一 PID 会被别的进程占用，lease 归属会错）。
    """
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


def _receipt_usage(receipt: Receipt) -> dict[BudgetDimension, Decimal] | None:
    """回执 usage → 结算用量；缺字段返回 None（不能当 0，ADR-0034 D2）。"""
    if receipt.usage is None:
        return None
    usage: dict[BudgetDimension, Decimal] = {}
    for dimension in (BudgetDimension.TOKENS, BudgetDimension.TOOL_CALLS):
        if dimension.value not in receipt.usage:
            return None
        usage[dimension] = Decimal(str(receipt.usage[dimension.value]))
    return usage


def _frozen_params(
    execution_config: dict[str, Any],
    *,
    defaults: tuple[int, float, int, int],
    run_id: uuid.UUID,
) -> tuple[int, float, int, int]:
    """从 `execution_config` 读回创建时冻结的 lease/重试参数（D2/D3）。

    冻结值缺失或非法时**不静默回落到进程配置**：告警并保留默认值，
    也不能让"恢复用原版本"变成一句空话。
    """
    lease_ttl, heartbeat, max_attempts, suspect = defaults
    # (键, 是否取整)；lease_ttl_s / max_attempts / suspect 是整数，heartbeat 是秒数
    spec: tuple[tuple[str, bool], ...] = (
        ("lease_ttl_s", True),
        ("heartbeat_interval_s", False),
        ("max_attempts", True),
        ("suspect_after_missed_heartbeats", True),
    )
    for key, integral in spec:
        if key not in execution_config:
            continue
        raw = execution_config[key]
        if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
            _logger.warning(
                "execution_config 参数类型非法，回落到进程配置",
                extra={"run_id": str(run_id), "key": key, "value": raw},
            )
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            _logger.warning(
                "execution_config 参数无法解析，回落到进程配置",
                extra={"run_id": str(run_id), "key": key, "value": raw},
            )
            continue
        if value <= 0:
            _logger.warning(
                "execution_config 参数非正，回落到进程配置",
                extra={"run_id": str(run_id), "key": key, "value": raw},
            )
            continue
        resolved: int | float = int(value) if integral else value
        if key == "lease_ttl_s":
            lease_ttl = int(resolved)
        elif key == "heartbeat_interval_s":
            heartbeat = float(resolved)
        elif key == "max_attempts":
            max_attempts = int(resolved)
        else:
            suspect = int(resolved)
    return lease_ttl, heartbeat, max_attempts, suspect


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
        suspect_after_missed_heartbeats: int = 2,
        injections: InjectionRegistry | None = None,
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
        self._suspect_after_missed_heartbeats = suspect_after_missed_heartbeats
        # 故障注入走进程内侧信道：默认 None（生产 worker 不构造它，等于完全不注入）。
        # 不再读 canonical_args.test_inject —— 那是参与 hash 与动作身份的可恢复业务
        # 参数，掺注入键会污染身份、让公开 POST /runs 能绕过供应商幂等并双扣预算，
        # 还会通过 result echo 改变业务 digest。
        self._injections = injections
        self._instance = instance_id or worker_instance_id()
        self._stopping = asyncio.Event()
        self._wake = asyncio.Event()
        self._inflight: set[asyncio.Task[None]] = set()
        #: 本进程正在执行的 run（scanner 跳过，避免自己接管自己的在途任务）
        self._active: dict[uuid.UUID, asyncio.Task[None]] = {}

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
            # 自我竞争防护：lease 过期而 execute_run 仍在飞时，同一进程的 scanner 会
            # 以新 fencing token 再领同一个 run，两个执行者互相把对方判成 W3 unknown。
            # fencing 本身没错，但结果质量会退化（本可 succeeded 的 run 卡死）。
            if run_id in self._active:
                continue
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
            self._active[run_id] = task
            task.add_done_callback(self._forget_run)
            claimed += 1
        return claimed

    def _forget_run(self, task: asyncio.Task[None]) -> None:
        """任务收尾：从在飞集合摘除（按 run_id 反查，_active 用于防自我竞争）。"""
        self._inflight.discard(task)
        for run_id, active in list(self._active.items()):
            if active is task:
                self._active.pop(run_id, None)
                break

    async def _run_guarded(self, run_id: uuid.UUID, fencing_token: int) -> None:
        """单个 run 的执行守卫：失权/异常不外抛，只记录（不阻塞其他 run）。"""
        try:
            await self.execute_run(run_id, fencing_token)
        except repository.LeaseLostError:
            _logger.info("run 执行中失权，放弃", extra={"run_id": str(run_id)})
        except Exception:
            _logger.exception("run 执行异常", extra={"run_id": str(run_id)})

    async def execute_run(self, run_id: uuid.UUID, fencing_token: int) -> None:
        # D2/D3：恢复用创建时冻结的 lease/重试参数，不用进程级 config ——
        # 否则运营改 config.yaml 重启 worker 后，在飞 run 的 TTL/心跳/重试上限被静默替换。
        run = await repository.get_run(self._factory, run_id)
        lease_ttl_s, heartbeat_interval_s, max_attempts, suspect_after = _frozen_params(
            run.execution_config,
            defaults=(
                self._lease_ttl_s,
                self._heartbeat_interval_s,
                self._max_attempts,
                self._suspect_after_missed_heartbeats,
            ),
            run_id=run_id,
        )
        heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(
                run_id,
                fencing_token,
                suspect_after=suspect_after,
                lease_ttl_s=lease_ttl_s,
                heartbeat_interval_s=heartbeat_interval_s,
            ),
            name=f"p4-heartbeat-{run_id.hex[:8]}",
        )
        try:
            # 接管后对账：上一任 owner 已死（lease 过期才可被接管），
            # 其遗留 running 步骤按 W1/W2/W3 规则处置；unknown 步骤尝试供应商对账。
            await self._reconcile(run_id, fencing_token)
            while not self._stopping.is_set():
                try:
                    step = await repository.get_next_step(
                        self._factory,
                        run_id,
                        worker_instance=self._instance,
                        fencing_token=fencing_token,
                    )
                except repository.LeaseLostError:
                    _logger.info("run 执行中失权，放弃", extra={"run_id": str(run_id)})
                    return
                if step is None:
                    break
                try:
                    await self._execute_step(
                        run_id,
                        fencing_token,
                        step,
                        max_attempts=max_attempts,
                    )
                except repository.StepRejectedError:
                    # 步骤已按协议拒绝（参数复核失败：denied + run failed + 事件已落）
                    return
                except repository.InvalidTransitionError as exc:
                    # 单步状态迁移被拒（取消/失败落在 get_next_step 与 start_step 之间）：
                    # 只放弃这个 run 的推进并走 _finish 收敛，不把异常吞掉后无声卡死。
                    _logger.info(
                        "步骤迁移被拒，停止推进并收敛",
                        extra={"run_id": str(run_id), "reason": str(exc)},
                    )
                    break
                except repository.LeaseLostError:
                    _logger.info("run 执行中失权，放弃", extra={"run_id": str(run_id)})
                    return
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

    async def _heartbeat_loop(
        self,
        run_id: uuid.UUID,
        fencing_token: int,
        *,
        suspect_after: int,
        lease_ttl_s: int,
        heartbeat_interval_s: float,
    ) -> None:
        """独立续租：外调期间也必须持续（不能等外调结束才 heartbeat）。

        续租失败**不立即停**：一次瞬时抖动（连接池重连、DB 短暂不可用、锁等待超时）
        就永久停止续租，等于把偶发故障放大成必然丢租约 —— lease 到期后被接管、
        在途执行者的结果永远无法结算，run 卡死在 unknown + 未闭合预留。

        连续失败累计到 `suspect_after`（OQ5 预登记 2）才判定疑似失权：只告警并停止
        新发送，不抢占（接管只以 PG 中 lease 实际到期为准，D3）。
        """
        missed = 0
        while True:
            await asyncio.sleep(heartbeat_interval_s)
            try:
                ok = await repository.heartbeat(
                    self._factory,
                    run_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    lease_ttl_s=lease_ttl_s,
                )
            except Exception:  # noqa: BLE001 - 续租失败按疑似失权累计，不立即放弃
                ok = False
            if ok:
                missed = 0
                continue
            missed += 1
            if missed < suspect_after:
                _logger.warning(
                    "heartbeat 失败，继续重试（未达疑似失权阈值）",
                    extra={
                        "run_id": str(run_id),
                        "missed": missed,
                        "threshold": suspect_after,
                    },
                )
                continue
            _logger.warning(
                "heartbeat 连续失败，疑似失权（仅告警，不自动抢占；后续写入会被拒绝）",
                extra={"run_id": str(run_id), "missed": missed},
            )
            return  # 停止新发送：后续写入会被 lock_run 拒绝

    async def _execute_step(
        self,
        run_id: uuid.UUID,
        fencing_token: int,
        step: RunStep,
        *,
        max_attempts: int,
    ) -> None:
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
            run_id=str(run_id),
            logical_step_id=started.logical_step_id,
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
        # 6) 外调（不持数据库事务/行锁）。故障注入走进程内侧信道
        # （InjectionRegistry），**不读 canonical_args**：那是参与 hash 与动作身份的
        # 可恢复业务参数，掺 test_inject 会污染身份、让公开 POST /runs 能绕过供应商
        # 幂等并双扣预算，还会通过 result echo 改变业务 digest。
        crash(
            "INTENT_committed_before_send",
            run_id=str(run_id),
            step_id=str(started.step_id),
            attempt=started.attempt,
            ref=ref,
            fingerprint=fingerprint,
        )
        injection = (
            self._injections.for_step(run_id, started.logical_step_id)
            if self._injections is not None
            else None
        )
        provider = self._make_provider(run_id)
        outcome = await action.execute(
            canonical_args=started.canonical_args,
            fingerprint=fingerprint,
            provider=provider,
            inject=injection.as_options() if injection is not None else None,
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
            max_attempts=max_attempts,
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
        max_attempts: int,
    ) -> None:
        if outcome.kind is OutcomeKind.SUCCEEDED:
            # 结算 + 标记成功 + run 收敛 + 事件必须同一个事务（ADR-0034 D2）：
            # 分成两个 commit 会留下"预算已结算、步骤仍 running"的中间态，恢复时
            # 还会二次 settle 并往审计流写用量为空的假结算记录。
            receipt: dict[str, Any] | None = None
            queried = provider.query(fingerprint)
            if queried is not None:
                receipt = {
                    "call_id": queried.call_id,
                    "request_fingerprint": queried.request_fingerprint,
                    "sent_at": queried.sent_at,
                }
            try:
                await repository.settle_and_succeed(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    ref=ref,
                    usage=outcome.usage,
                    result=outcome.result,
                    receipt=receipt,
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
            can_retry = action.safe_replay and step.attempt < max_attempts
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
            # D2 迁移规则：「未发出请求，**或**对账确认调用已结束且可安全重试」才允许
            # attempt + 1。两种情况下旧预留都必须闭合：只按"无回执"释放时，调用确实
            # 已结束的重试会把旧 ref 永久挂账（前缀换成 N+1 后再也匹配不到），
            # _converge_run 的 open_refs 永远非空 → run 永不 succeeded。
            receipt_for_retry = provider.query(fingerprint)
            if receipt_for_retry is None:
                # 协议内确认未发送：全额释放
                await repository.release_attempt_reservations(
                    self._factory,
                    run_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    prefix=f"{step.step_id}:{step.attempt}:",
                    detail={"reason": "协议内确认未发送"},
                )
            else:
                # 对账确认调用已结束：按回执真实用量结算（缺用量/超额 → unknown，不伪造）
                usage = _receipt_usage(receipt_for_retry)
                if usage is None:
                    await repository.mark_step_unknown(
                        self._factory,
                        run_id,
                        step.step_id,
                        worker_instance=self._instance,
                        fencing_token=fencing_token,
                        reason="重试前对账：回执缺用量或字段不完整，保持待对账",
                    )
                    return
                try:
                    await repository.settle_and_succeed(
                        self._factory,
                        run_id,
                        step.step_id,
                        worker_instance=self._instance,
                        fencing_token=fencing_token,
                        ref=ref,
                        usage=usage,
                        result=dict(receipt_for_retry.result),
                        receipt={
                            "call_id": receipt_for_retry.call_id,
                            "request_fingerprint": receipt_for_retry.request_fingerprint,
                            "sent_at": receipt_for_retry.sent_at,
                        },
                        detail={
                            "step_id": str(step.step_id),
                            "attempt": step.attempt,
                            "request_fingerprint": fingerprint,
                            "source": "retry_reconcile",
                            "usage_schema_version": "fake-v1",
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    await repository.mark_step_unknown(
                        self._factory,
                        run_id,
                        step.step_id,
                        worker_instance=self._instance,
                        fencing_token=fencing_token,
                        reason=f"重试前对账结算异常，保持待对账：{exc}",
                    )
                    return
                return  # 对账已成功：不需要重试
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
    suspect_after_missed_heartbeats: int = 2,
    injections: InjectionRegistry | None = None,
) -> None:
    """独立进程入口：`python -m app.runs.worker`。"""
    worker = RunWorker(
        factory,
        provider_root=provider_root,
        lease_ttl_s=lease_ttl_s,
        heartbeat_interval_s=heartbeat_interval_s,
        scanner_poll_s=scanner_poll_s,
        max_attempts=max_attempts,
        suspect_after_missed_heartbeats=suspect_after_missed_heartbeats,
        injections=injections,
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
    # 独立进程默认不接注入侧信道（生产部署）；矩阵驱动显式传 InjectionRegistry。
    asyncio.run(
        serve(
            get_session_factory(),
            provider_root=runs.fake_provider_dir,
            lease_ttl_s=runs.lease_ttl_s,
            heartbeat_interval_s=runs.heartbeat_interval_s,
            scanner_poll_s=runs.scanner_poll_s,
            max_attempts=runs.max_attempts,
            suspect_after_missed_heartbeats=runs.suspect_after_missed_heartbeats,
        )
    )


def _config_path() -> Path:
    """backend/config.yaml（worker 独立进程启动时读取结构性配置）。"""
    return Path(__file__).resolve().parents[2] / "config.yaml"


if __name__ == "__main__":  # pragma: no cover - 进程入口
    _main()

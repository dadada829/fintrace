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
                 └─ 异常分类：不可确认 → unknown；确认未发送 → 释放+有限重试；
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
import math
import os
import signal
import socket
import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.acquisition.actions import DOWNLOAD_OPERATION, AcquisitionAction
from app.db.models.runs import Run
from app.diligence.online import OPERATION as ATTRIBUTION_OPERATION
from app.diligence.online import AttributionAction
from app.errors import ValidationError
from app.gating.constants import GOVERNED_KIND, GOVERNED_OPERATION
from app.gating.gateway import GovernedToolAction
from app.observability.logging import get_logger
from app.runs import repository
from app.runs.actions import (
    ActionRegistry,
    registry_version,
)
from app.runs.fake_provider import FakeProvider
from app.runs.injection import InjectionRegistry
from app.runs.recovery import reconcile_orphaned_steps, reconcile_unknown_steps
from app.runs.retrieval import RETRIEVAL_OPERATION, RetrievalAction

Factory = async_sessionmaker[AsyncSession]

if TYPE_CHECKING:
    from app.runs.executor import ActionExecutor

_logger = get_logger("fintrace.runs.worker")


def worker_instance_id() -> str:
    """进程实例身份：主机名 + PID + 随机后缀。

    不能只用可复用的 PID（重启后同一 PID 会被别的进程占用，lease 归属会错）。
    """
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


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
        if not math.isfinite(value) or value <= 0 or (integral and not value.is_integer()):
            _logger.warning(
                "execution_config 参数不是有限正数或合法整数，回落到进程配置",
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
        acquisition_registry: ActionRegistry | None = None,
        provider_root: str = "./var/p4-fake-provider",
        provider_factory: Callable[..., FakeProvider] | None = None,
        lease_ttl_s: int = 60,
        heartbeat_interval_s: float = 20.0,
        scanner_poll_s: float = 5.0,
        max_attempts: int = 3,
        suspect_after_missed_heartbeats: int = 2,
        injections: InjectionRegistry | None = None,
        instance_id: str | None = None,
        workflow_enabled: bool = False,
    ) -> None:
        self._factory = factory
        self._registry = registry or ActionRegistry()
        self._acquisition_registry = acquisition_registry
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
        self._workflow_enabled = workflow_enabled
        from app.runs.executor import ActionExecutor

        self._executor = ActionExecutor(
            self._factory,
            self._registry,
            instance_id=self._instance,
            provider_factory=self._make_provider,
            injections=self._injections,
        )
        self._acquisition_executor = (
            ActionExecutor(
                self._factory,
                acquisition_registry,
                instance_id=self._instance,
                provider_factory=self._make_provider,
                injections=self._injections,
            )
            if acquisition_registry is not None
            else None
        )
        self._stopping = asyncio.Event()
        self._wake = asyncio.Event()
        self._inflight: set[asyncio.Task[None]] = set()
        #: 本进程正在执行的 run（scanner 跳过，避免自己接管自己的在途任务）
        self._active: dict[uuid.UUID, asyncio.Task[None]] = {}

    @property
    def instance_id(self) -> str:
        return self._instance

    def _execution_for(self, run: Run) -> tuple[ActionRegistry, ActionExecutor]:
        """固定获取配置与既有配置各自持有执行器；并发时不修改共享状态。"""
        profile = run.execution_config.get("execution_profile")
        if run.kind == "report_acquisition":
            if (
                profile != "acquisition-v1"
                or self._acquisition_registry is None
                or self._acquisition_executor is None
            ):
                raise ValidationError("获取任务的冻结执行配置不可用")
            return self._acquisition_registry, self._acquisition_executor
        if profile is not None:
            raise ValidationError("运行类型与冻结执行配置不相容")
        return self._registry, self._executor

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
        for run_id in await repository.list_claimable_run_ids(
            self._factory,
            exclude=tuple(self._active),
            include_workflows=self._workflow_enabled,
            include_acquisitions=self._acquisition_registry is not None,
        ):
            if self._stopping.is_set():
                break
            # 自我竞争防护：lease 过期而 execute_run 仍在飞时，同一进程的 scanner 会
            # 以新 fencing token 再领同一个 run，两个执行者互相把对方判成 W3 unknown。
            # fencing 本身没错，但结果质量会退化（本可 succeeded 的 run 卡死）。
            if run_id in self._active:
                continue
            run = await repository.get_run(self._factory, run_id)
            lease_ttl_s, _, _, _ = _frozen_params(
                run.execution_config,
                defaults=(
                    self._lease_ttl_s,
                    self._heartbeat_interval_s,
                    self._max_attempts,
                    self._suspect_after_missed_heartbeats,
                ),
                run_id=run_id,
            )
            outcome = await repository.claim_run(
                self._factory,
                run_id,
                worker_instance=self._instance,
                lease_ttl_s=lease_ttl_s,
                include_workflows=self._workflow_enabled,
                include_acquisitions=self._acquisition_registry is not None,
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
        if run.kind in ("due_diligence", GOVERNED_KIND) and not self._workflow_enabled:
            return
        registry, executor = self._execution_for(run)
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
        lease_uncertain = asyncio.Event()
        heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(
                run_id,
                fencing_token,
                suspect_after=suspect_after,
                lease_ttl_s=lease_ttl_s,
                heartbeat_interval_s=heartbeat_interval_s,
                lease_uncertain=lease_uncertain,
            ),
            name=f"p4-heartbeat-{run_id.hex[:8]}",
        )
        try:
            # 接管后对账：旧 lease 到期不代表旧进程已经停止，不能据此重发。
            if (
                run.kind == "due_diligence"
                and run.cancel_requested_at is None
                and run.execution_config.get("action_registry_version")
                != registry_version(registry)
            ):
                from app.workflow.repository import suspend_unavailable_registry

                await suspend_unavailable_registry(
                    self._factory,
                    run_id,
                    owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                )
                return
            # 其遗留 running 步骤按 W1/W2/W3 规则处置；unknown 步骤尝试供应商对账。
            await self._reconcile(run_id, fencing_token, lease_uncertain=lease_uncertain)
            if run.kind == GOVERNED_KIND:
                from app.gating.engine import GovernedRunEngine

                await GovernedRunEngine(self._factory, executor).run(
                    run_id,
                    owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                    max_attempts=max_attempts,
                    lease_uncertain=lease_uncertain,
                    stopping=self._stopping,
                )
                return
            if run.kind == "due_diligence":
                if not self._workflow_enabled:
                    return
                from app.workflow.engine import WorkflowEngine

                await WorkflowEngine(self._factory, executor).run(
                    run_id,
                    owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                    max_attempts=max_attempts,
                    lease_uncertain=lease_uncertain,
                    stopping=self._stopping,
                )
                return
            while not self._stopping.is_set() and not lease_uncertain.is_set():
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
                    if (
                        run.kind == "report_acquisition"
                        and step.logical_step_id == "discover"
                        and "source_deployment_id" in run.execution_config
                    ):
                        from app.acquisition.repository import pause_unavailable_source

                        if await pause_unavailable_source(
                            self._factory,
                            run_id,
                            owner={
                                "worker_instance": self._instance,
                                "fencing_token": fencing_token,
                            },
                        ):
                            break
                    await executor.execute(
                        run_id,
                        fencing_token,
                        step,
                        max_attempts=max_attempts,
                        lease_uncertain=lease_uncertain,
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
            if run.kind == "report_acquisition":
                from app.acquisition.repository import yield_waiting_lease

                with contextlib.suppress(repository.LeaseLostError):
                    await yield_waiting_lease(
                        self._factory,
                        run_id,
                        owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                    )
            if run.kind in ("due_diligence", GOVERNED_KIND):
                from app.workflow.repository import yield_suspended_lease

                with contextlib.suppress(repository.LeaseLostError):
                    await yield_suspended_lease(
                        self._factory,
                        run_id,
                        owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                    )

    def _make_provider(self, run_id: uuid.UUID) -> FakeProvider:
        return self._provider_factory(self._provider_root, run_id=run_id)

    async def _reconcile(
        self,
        run_id: uuid.UUID,
        fencing_token: int,
        *,
        lease_uncertain: asyncio.Event | None = None,
    ) -> None:
        registry, _executor = self._execution_for(await repository.get_run(self._factory, run_id))
        for step in await repository.list_steps(self._factory, run_id):
            if step.operation not in (
                RETRIEVAL_OPERATION,
                ATTRIBUTION_OPERATION,
                GOVERNED_OPERATION,
                DOWNLOAD_OPERATION,
            ) or step.status not in (
                repository.StepStatus.RUNNING,
                repository.StepStatus.UNKNOWN,
            ):
                continue
            try:
                action = registry.get(step.operation)
            except ValidationError:
                action = None
            if not isinstance(
                action, (RetrievalAction, AttributionAction, GovernedToolAction, AcquisitionAction)
            ):
                await repository.record_recovery_blocked(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    reason="复合检索/治理恢复能力不可用，保留待对账",
                )
                continue
            run = await repository.get_run(self._factory, run_id)
            if run.execution_config.get("action_registry_version") != registry_version(registry):
                # 恢复入口也必须遵守创建时的动作版本，不能在普通执行检查之前先发对账请求。
                if isinstance(action, GovernedToolAction):
                    await action.gateway.block_recovery(
                        run,
                        step,
                        owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                        reason="治理动作注册表版本已变化，保留在途调用/效果占位待对账",
                    )
                elif isinstance(action, AcquisitionAction) or repository.pending_model_calls(step):
                    await repository.record_recovery_blocked(
                        self._factory,
                        run_id,
                        step.step_id,
                        worker_instance=self._instance,
                        fencing_token=fencing_token,
                        reason="动作注册表与创建时冻结版本不一致，停止复合检索恢复",
                    )
                else:
                    await repository.fail_step(
                        self._factory,
                        run_id,
                        step.step_id,
                        worker_instance=self._instance,
                        fencing_token=fencing_token,
                        error="动作注册表与创建时冻结版本不一致，停止复合检索恢复",
                    )
                continue
            await action.execute_step(
                self._factory,
                run,
                step,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                lease_uncertain=lease_uncertain or asyncio.Event(),
            )
        run = await repository.get_run(self._factory, run_id)
        if run.status in repository.TERMINAL_RUN:
            return
        report = await reconcile_orphaned_steps(
            self._factory,
            run_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
            exclude_operations=(
                RETRIEVAL_OPERATION,
                ATTRIBUTION_OPERATION,
                GOVERNED_OPERATION,
                DOWNLOAD_OPERATION,
            ),
        )
        resolutions = (
            []
            if run.kind == "report_acquisition"
            else await reconcile_unknown_steps(
                self._factory,
                run_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                provider=self._make_provider(run_id),
                exclude_operations=(
                    RETRIEVAL_OPERATION,
                    ATTRIBUTION_OPERATION,
                    GOVERNED_OPERATION,
                    DOWNLOAD_OPERATION,
                ),
            )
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
        lease_uncertain: asyncio.Event,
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
            lease_uncertain.set()
            return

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
    registry: ActionRegistry | None = None,
    acquisition_registry: ActionRegistry | None = None,
    workflow_enabled: bool = False,
) -> None:
    """独立进程入口：`python -m app.runs.worker`。"""
    worker = RunWorker(
        factory,
        registry=registry,
        acquisition_registry=acquisition_registry,
        provider_root=provider_root,
        lease_ttl_s=lease_ttl_s,
        heartbeat_interval_s=heartbeat_interval_s,
        scanner_poll_s=scanner_poll_s,
        max_attempts=max_attempts,
        suspect_after_missed_heartbeats=suspect_after_missed_heartbeats,
        injections=injections,
        workflow_enabled=workflow_enabled,
    )
    loop = asyncio.get_running_loop()
    signals = [signal.SIGINT, signal.SIGTERM]
    if os.name == "nt":
        signals.append(signal.SIGBREAK)
    previous_handlers = {}
    for sig in signals:
        try:
            loop.add_signal_handler(sig, worker.stop)
        except NotImplementedError:
            # Windows 的控制台进程组用 Ctrl+Break 退出；同样先停止扫描并等待在途收尾。
            previous_handlers[sig] = signal.signal(
                sig, lambda *_: loop.call_soon_threadsafe(worker.stop)
            )
    try:
        await worker.serve()
    finally:
        for sig, previous in previous_handlers.items():
            signal.signal(sig, previous)


def _main() -> None:
    import asyncio

    from app.acquisition.runtime import assemble_acquisition
    from app.config.manager import ConfigManager
    from app.config.settings import EnvSettings
    from app.db.session import dispose_engine, get_session_factory, init_engine
    from app.gating.runtime import GovernanceRuntime
    from app.observability.logging import setup_logging
    from app.runs.wiring import build_action_registry

    settings = EnvSettings()
    settings.validate_for_env()
    config = ConfigManager(settings)
    runs = config.file.runs
    setup_logging(level=config.log_level, fmt=config.log_format)

    # 独立进程默认不接注入侧信道（生产部署）；矩阵驱动显式传 InjectionRegistry。
    async def run_worker() -> None:
        engine = init_engine(
            settings.database_url,
            echo=settings.db_echo,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_pool_max_overflow,
            pool_timeout_s=settings.db_pool_timeout_s,
        )
        registry = None
        governance: GovernanceRuntime | None = None
        acquisition = None
        try:
            registry = await build_action_registry(settings, config)
            if config.file.governance.enabled:
                governance = GovernanceRuntime(get_session_factory(), config.file.governance, runs)
                registry.register(governance.action)
                governance.bind_action_registry(registry)
                await governance.start()
            acquisition = await assemble_acquisition(get_session_factory(), config.file)
            await serve(
                get_session_factory(),
                registry=registry,
                acquisition_registry=acquisition.registry if acquisition is not None else None,
                provider_root=runs.fake_provider_dir,
                lease_ttl_s=runs.lease_ttl_s,
                heartbeat_interval_s=runs.heartbeat_interval_s,
                scanner_poll_s=runs.scanner_poll_s,
                max_attempts=runs.max_attempts,
                suspect_after_missed_heartbeats=runs.suspect_after_missed_heartbeats,
                workflow_enabled=runs.workflow_enabled or governance is not None,
            )
        finally:
            try:
                if acquisition is not None:
                    await acquisition.close()
            finally:
                try:
                    if governance is not None:
                        await governance.close()
                finally:
                    try:
                        if registry is not None:
                            await registry.close()
                    finally:
                        await dispose_engine(engine)

    asyncio.run(run_worker())


if __name__ == "__main__":  # pragma: no cover - 进程入口
    _main()

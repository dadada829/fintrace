"""P4-A 仓库层：四表的同事务协议（ADR-0034 D2/D3/D4）。

所有函数遵循三条铁律：

1. **状态与事件同事务**：每次迁移都在同一事务追加事件；`runs.event_seq` 是事务内
   递增的分配器（`append_event` 要求调用方已持有 run 行锁）。
2. **先锁父行再写子表**：worker 的所有写入先 `SELECT runs ... FOR UPDATE`，
   校验 owner/token/未到期/允许状态，再写 run_steps/ledger/events；
   锁顺序统一 runs → run_steps → ledger/events。旧 owner 的写入全部被拒。
3. **外部不确定性按 unknown 处理**：已登记 `dispatch_intent` 但结果/用量不可确认时
   步骤转 `unknown`、run 保持 `running` 停止推进、预留不释放 —— 先对账再收敛。

崩溃窗口（D4）在本模块的落点：

```text
W1 领取后     start_step 已提交、reserve 前          → 恢复：步骤回 pending，重新领取
W2 外调前     reserve 已提交、dispatch_intent 前     → 恢复：release 全额、回 pending
W3 成功后提交前 intent 已提交、结果/结算未提交       → 恢复：unknown，可查询先对账
W4 提交后     结果/结算/事件均已提交                 → 恢复：不重跑，续跑后续步骤
```

预算身份（ref）：`f"{step_id}:{attempt}:{call_id}"`，**调用前生成并保存**；
供应商幂等键从稳定动作四元组（run_id, logical_step_id, operation, canonical_args_sha256）
派生，ref 只区分实际发送尝试，不参与动作身份。
"""

from __future__ import annotations

import copy
import uuid
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, TypedDict, cast

from sqlalchemy import ColumnElement, CursorResult, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.question_runs import AnnualQuestionRequest
from app.db.models.runs import (
    QUESTION_RUN_KIND,
    BudgetDimension,
    BudgetLedger,
    LedgerOp,
    Run,
    RunEvent,
    RunStatus,
    RunStep,
    StepStatus,
)
from app.errors import (
    RunBudgetExhaustedError,
    RunNotFoundError,
    RunStateConflictError,
    ValidationError,
)
from app.observability.logging import get_logger
from app.observability.redaction import redact_value
from app.runs.budget import BudgetError, BudgetState, LedgerEntry, parse_limits
from app.runs.canonical import (
    CANONICALIZATION_VERSION,
    CanonicalizationError,
    prepare_canonical_args,
    verify_canonical_args,
)
from app.runs.crash_hook import crash
from app.runs.usage import receipt_json

Factory = async_sessionmaker[AsyncSession]
#: P6 治理记录/审计与步骤状态必须在同一事务提交；回调不得自行 commit/rollback。
AuditHook = Callable[[AsyncSession, Run, RunStep], Awaitable[None]]


class LeaseOwner(TypedDict):
    worker_instance: str
    fencing_token: int


TERMINAL_RUN = {RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELED}
#: run 可被领取/接管的状态（终态永不领取）
CLAIMABLE_RUN = (RunStatus.PENDING, RunStatus.RUNNING)

_logger = get_logger("fintrace.runs.repository")


class LeaseLostError(RuntimeError):
    """lease 已丢失（过期被接管、心跳失权或终态）：旧 worker 不得再写任何行。"""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class InvalidTransitionError(RuntimeError):
    """状态机不接受该迁移（如终态回退、unknown 未对账就推进）。"""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


class StepRejectedError(RuntimeError):
    """步骤被拒绝执行（参数复核/协议版本不符）：已落 denied + run failed + 事件。

    worker 捕获后只需放弃该 run，不需要再补状态迁移 —— 与 LeaseLostError 同级，
    但语义是"已按协议拒绝"，不是"失权"。
    """

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.details = details or {}


def make_ref(step_id: uuid.UUID, attempt: int, call_id: str) -> str:
    """预留身份：调用前生成并保存；绑定 step + attempt + call。"""
    return f"{step_id}:{attempt}:{call_id}"


def ref_prefix(step_id: uuid.UUID, attempt: int) -> str:
    return f"{step_id}:{attempt}:"


# ---------------------------------------------------------------------------
# 计划与创建
# ---------------------------------------------------------------------------


class PlanStep:
    """创建 run 的步骤提议（未落库的业务参数）。"""

    __slots__ = ("canonical_args", "logical_step_id", "operation")

    def __init__(
        self, *, logical_step_id: str, operation: str, canonical_args: dict[str, Any]
    ) -> None:
        if not logical_step_id:
            raise ValidationError("logical_step_id 不能为空")
        if not operation:
            raise ValidationError("operation 不能为空")
        self.logical_step_id = logical_step_id
        self.operation = operation
        self.canonical_args = canonical_args


async def create_run(
    factory: Factory,
    *,
    kind: str,
    plan: Sequence[PlanStep],
    budget_limits: dict[str, Any],
    execution_config: dict[str, Any],
    trace_id: str | None = None,
    workflow_request: dict[str, Any] | None = None,
    create_request: tuple[str, uuid.UUID, str] | None = None,
    existing_request: Callable[[AsyncSession], Awaitable[Run | None]] | None = None,
    precondition: Callable[[AsyncSession], Awaitable[None]] | None = None,
    on_create: Callable[[AsyncSession, Run], Awaitable[None]] | None = None,
) -> Run:
    """创建事务：先校验，再一次性写 run + 全部步骤 + 事件，同事务提交。

    - 空计划拒绝，失败不能留下零步骤 run；
    - P4-A（`kind = linear_audit`）的 replans 上限必须为 0（无动态重规划）；
    - `execution_config` 创建时冻结：内核/动作注册表版本、lease 参数与有限重试策略。

    P6 的两个可选钩子必须与创建同事务：

    - `precondition`：在写 run 之前、同一事务内重验主体/资源授权与预算天花板；
    - `existing_request`：先查服务端请求去重表；并发丢响应时返回原 run，而不是
      再建一个治理 run/审批/外发；
    - `on_create`：在 run/steps flush 之后、commit 之前写治理请求、审批、资源 pin、
      效果占位与审计。任何一步失败（含审计/FK）都整体回滚。
    """
    if not plan:
        raise ValidationError("计划不能为空：拒绝创建零步骤 run")
    if not kind:
        raise ValidationError("kind 不能为空")
    if kind == "due_diligence" and workflow_request is None:
        raise ValidationError("尽调 run 必须通过工作流创建入口初始化")
    if workflow_request is not None and kind != "due_diligence":
        raise ValidationError("线性 run 不能带工作流目标")
    if not execution_config.get("action_registry_version"):
        raise ValidationError("execution_config.action_registry_version 不能为空")
    # 预算上限/参数规范化的协议违规是**调用方输入错误**，必须转成 ValidationError（422），
    # 不能让 BudgetError/CanonicalizationError（裸 ValueError）逃到 API 层变 500。
    try:
        limits = parse_limits(budget_limits)
    except BudgetError as exc:
        raise ValidationError(str(exc), details={"field": "budget_limits"}) from exc
    if (
        kind in ("linear_audit", "governed_tools", "report_acquisition", QUESTION_RUN_KIND)
        and limits[BudgetDimension.REPLANS] != 0
    ):
        raise ValidationError("该内核的 replans 上限必须为 0")

    prepared: list[tuple[PlanStep, dict[str, Any] | list[Any], str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    for index, step in enumerate(plan):
        try:
            storable, _text, digest = prepare_canonical_args(step.canonical_args)
        except CanonicalizationError as exc:
            raise ValidationError(
                f"步骤 {index} 的 canonical_args 不满足规范化协议：{exc}",
                details={"step_seq": index, "logical_step_id": step.logical_step_id},
            ) from exc
        action_key = (step.logical_step_id, step.operation, digest)
        if action_key in seen:
            raise ValidationError(
                f"计划内动作身份重复：{step.logical_step_id}/{step.operation}",
                details={"step_seq": index},
            )
        seen.add(action_key)
        prepared.append((step, storable, digest, CANONICALIZATION_VERSION))

    run = Run(
        run_id=uuid.uuid4(),
        kind=kind,
        status=RunStatus.PENDING,
        goal=workflow_request["goal"] if workflow_request else None,
        execution_config=dict(execution_config),
        budget_limits={dimension.value: str(amount) for dimension, amount in limits.items()},
        # 初始快照带固定上限（真相是上限 + ledger，快照只是可重建缓存）。
        # 空 dict 会让第一次 reserve 之前的 GET /runs 与 peek_budget_state 表现不一致。
        budget_snapshot=BudgetState(limits=limits).snapshot(),
        event_seq=0,  # flush 前必须显式为 0：append_event 在其上 +1，不能依赖 server_default
        trace_id=trace_id,
    )
    async with factory() as session:
        if precondition is not None:
            await precondition(session)
        if existing_request is not None:
            existing = await existing_request(session)
            if existing is not None:
                return existing
        if create_request is not None:
            from app.diligence.creation import existing_request as diligence_existing

            existing = await diligence_existing(session, *create_request)
            if existing is not None:
                return existing
        session.add(run)
        await session.flush()  # 先拿 run_id 供步骤/事件引用
        for step_seq, (step, storable, digest, canon_version) in enumerate(prepared):
            session.add(
                RunStep(
                    step_id=uuid.uuid4(),
                    run_id=run.run_id,
                    step_seq=step_seq,
                    logical_step_id=step.logical_step_id,
                    operation=step.operation,
                    canonical_args=storable,
                    canonicalization_version=canon_version,
                    canonical_args_sha256=digest,
                    status=StepStatus.PENDING,
                    attempt=1,
                )
            )
        append_event(session, run, "run_created", {"kind": kind, "steps": len(prepared)})
        for step_seq, (step, _storable, digest, _canon) in enumerate(prepared):
            append_event(
                session,
                run,
                "step_created",
                {
                    "step_seq": step_seq,
                    "logical_step_id": step.logical_step_id,
                    "operation": step.operation,
                    "canonical_args_sha256": digest,
                },
            )
        if workflow_request is not None:
            from app.workflow.repository import initialize_locked

            await initialize_locked(session, run, workflow_request)
        await session.flush()
        if on_create is not None:
            await on_create(session, run)
        if create_request is not None:
            from app.db.models.diligence import DiligenceCreateRequest

            namespace, request_id, request_sha = create_request
            session.add(
                DiligenceCreateRequest(
                    namespace=namespace,
                    request_id=request_id,
                    request_sha256=request_sha,
                    run_id=run.run_id,
                )
            )
        try:
            await session.commit()
        except IntegrityError:
            # 并发同 create_request_id：唯一约束竞争失败的一方回读原 run。
            # 只吞“确实已有同请求”的情况；其他完整性错误（含审计/FK）必须回滚上抛。
            await session.rollback()
            if existing_request is None:
                raise
            existing = await existing_request(session)
            if existing is None:
                raise
            return existing
    _logger.info("run 已创建", extra={"run_id": str(run.run_id), "steps": len(prepared)})
    return run


# ---------------------------------------------------------------------------
# 事件
# ---------------------------------------------------------------------------


def append_event(session: AsyncSession, run: Run, type_: str, payload: dict[str, Any]) -> None:
    """调用方必须持有 run 行锁；序号与状态在同一事务原子提交。"""
    run.event_seq += 1
    session.add(
        RunEvent(
            run_id=run.run_id,
            event_id=run.event_seq,
            type=type_,
            payload=redact_value({"run_id": str(run.run_id), **payload}),
        )
    )


def run_info(run: Run) -> dict[str, Any]:
    """对外视图（API/SSE 用）；与 P1 的 job_info 同风格。

    `lease_owner` 是内部归属凭据（`hostname:pid:uuid8`），**不对外暴露**：P1 的
    `job_info` 同样刻意不含 owner_token。排障信息走日志，不借 HTTP 泄露部署拓扑。
    """
    return {
        "run_id": str(run.run_id),
        "kind": run.kind,
        "status": run.status.value,
        "trace_id": run.trace_id,
        "last_event_id": run.event_seq,
        "budget_limits": run.budget_limits,
        "budget_snapshot": run.budget_snapshot,
        "lease_held": run.lease_owner is not None,
        "lease_expires_at": run.lease_expires_at.isoformat() if run.lease_expires_at else None,
        "fencing_token": run.fencing_token,
        "cancel_requested_at": (
            run.cancel_requested_at.isoformat() if run.cancel_requested_at else None
        ),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }


async def get_run(factory: Factory, run_id: uuid.UUID) -> Run:
    async with factory() as session:
        run = await session.get(Run, run_id)
        if run is None:
            raise RunNotFoundError("任务不存在", details={"run_id": str(run_id)})
        return run


async def list_steps(factory: Factory, run_id: uuid.UUID) -> list[RunStep]:
    async with factory() as session:
        return list(
            (
                await session.scalars(
                    select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_seq)
                )
            ).all()
        )


async def list_events(
    factory: Factory, run_id: uuid.UUID, *, after: int, limit: int = 256
) -> list[RunEvent]:
    async with factory() as session:
        return list(
            (
                await session.scalars(
                    select(RunEvent)
                    .where(RunEvent.run_id == run_id, RunEvent.event_id > after)
                    .order_by(RunEvent.event_id)
                    .limit(limit)
                )
            ).all()
        )


async def list_claimable_run_ids(
    factory: Factory,
    *,
    limit: int = 16,
    exclude: Sequence[uuid.UUID] = (),
    include_workflows: bool = False,
    include_acquisitions: bool = False,
    question_runs_only: bool = False,
) -> list[uuid.UUID]:
    """scanner 候选：未领取（pending）或 lease 已过期的 run；终态永不领取。

    只按 PG 时间判断到期；疑似死亡只告警，不在此抢占（D3）。
    """
    async with factory() as session:
        # 普通线性 run 直接按 runs 表领取；带工作流的 kind 必须看 phase：
        # suspended（等审批/待对账/不可用版本）不得被普通扫描反复领取。
        condition: ColumnElement[bool] = Run.kind.not_in(("due_diligence", "governed_tools"))
        if include_workflows:
            from app.db.models.workflow import RunWorkflow

            condition = (
                condition
                | select(RunWorkflow.run_id)
                .where(
                    RunWorkflow.run_id == Run.run_id,
                    (RunWorkflow.phase != "suspended") | Run.cancel_requested_at.is_not(None),
                )
                .exists()
            )
        if not include_acquisitions:
            condition = condition & (Run.kind != "report_acquisition")
        else:
            from app.db.models.acquisition import AcquisitionJob

            condition = condition & (
                (Run.kind != "report_acquisition")
                | Run.cancel_requested_at.is_not(None)
                | select(AcquisitionJob.acquisition_id)
                .where(
                    AcquisitionJob.run_id == Run.run_id,
                    AcquisitionJob.stage.not_in(("awaiting_confirmation", "paused")),
                )
                .exists()
            )
        rows = (
            await session.execute(
                select(Run.run_id)
                .where(
                    Run.status.in_(CLAIMABLE_RUN),
                    (Run.kind == QUESTION_RUN_KIND)
                    & select(AnnualQuestionRequest.run_id)
                    .where(
                        AnnualQuestionRequest.run_id == Run.run_id,
                        AnnualQuestionRequest.paused.is_(False),
                    )
                    .exists()
                    if question_runs_only
                    else condition & (Run.kind != QUESTION_RUN_KIND),
                    Run.run_id.not_in(exclude),
                    (Run.lease_expires_at.is_(None))
                    | (Run.lease_expires_at <= func.clock_timestamp()),
                )
                .order_by(Run.created_at)
                .limit(limit)
            )
        ).scalars()
        return list(rows)


async def peek_budget_state(factory: Factory, run_id: uuid.UUID) -> BudgetState:
    """只读预算状态（锁外预检，供拒绝类决策）；权威校验仍在锁内的 reserve。"""
    async with factory() as session:
        run = await session.get(Run, run_id)
        if run is None:
            raise RunNotFoundError("任务不存在", details={"run_id": str(run_id)})
        return await _load_budget_state(session, run)


# ---------------------------------------------------------------------------
# lease：CAS 领取/接管、heartbeat、写入防线
# ---------------------------------------------------------------------------

_CLAIM_SQL = text(
    """
    UPDATE runs
    SET status = 'running',
        lease_owner = :worker_instance,
        fencing_token = fencing_token + 1,
        lease_expires_at = clock_timestamp() + make_interval(secs => :ttl_s)
    WHERE run_id = :run_id
      AND status IN ('pending', 'running')
      AND (lease_expires_at IS NULL OR lease_expires_at <= clock_timestamp())
    RETURNING fencing_token, lease_expires_at
    """
)


async def claim_run(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    lease_ttl_s: int,
    include_workflows: bool = False,
    include_acquisitions: bool = False,
    question_runs_only: bool = False,
) -> tuple[int, datetime] | None:
    """首次领取与到期接管共用同一 CAS；只有提交成功者才可执行。

    返回 `(fencing_token, lease_expires_at)`；不可领取（终态/lease 未过期）返回 None。
    疑似死亡只告警，接管以 PG 中 lease 到期为准（D3）。
    """
    async with factory() as session:
        # 新 kind 先持相同父锁核对挂起状态；HTTP resume 不能借领取绕过审批。
        kind = await session.scalar(select(Run.kind).where(Run.run_id == run_id))
        if (kind == QUESTION_RUN_KIND) != question_runs_only:
            return None
        if question_runs_only:
            # The control command and lease acquisition hold the same parent row lock.
            await session.scalar(select(Run.run_id).where(Run.run_id == run_id).with_for_update())
            ready = await session.scalar(
                select(AnnualQuestionRequest.paused).where(AnnualQuestionRequest.run_id == run_id)
            )
            if ready is not False:
                return None
        if kind == "report_acquisition" and not include_acquisitions:
            return None
        if kind in ("due_diligence", "governed_tools"):
            if not include_workflows:
                return None
            from app.db.models.workflow import RunWorkflow

            locked_run = await session.get(Run, run_id, with_for_update=True)
            workflow = await session.get(RunWorkflow, run_id)
            if locked_run is None or workflow is None:
                return None
            if workflow.phase == "suspended" and locked_run.cancel_requested_at is None:
                return None
        row = (
            await session.execute(
                _CLAIM_SQL,
                {
                    "run_id": run_id,
                    "worker_instance": worker_instance,
                    "ttl_s": lease_ttl_s,
                },
            )
        ).first()
        if row is None:
            await session.rollback()
            return None
        run = await session.get(Run, run_id)
        if run is None:  # pragma: no cover - UPDATE 成功则行必在
            await session.rollback()
            return None
        append_event(
            session,
            run,
            "lease_acquired",
            {
                "lease_owner": worker_instance,
                "fencing_token": int(row.fencing_token),
                "lease_expires_at": row.lease_expires_at.isoformat(),
            },
        )
        await session.commit()
        return int(row.fencing_token), row.lease_expires_at


async def heartbeat(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    lease_ttl_s: int,
) -> bool:
    """续租：同时匹配 owner、领取时的 fencing token、run 非终态及 lease 尚未到期。

    更新 0 行即失权，不允许到期后续租复活。所有时间判断用数据库时间。
    """
    async with factory() as session:
        result = await session.execute(
            text(
                """
                UPDATE runs
                SET lease_expires_at = clock_timestamp() + make_interval(secs => :ttl_s)
                WHERE run_id = :run_id
                  AND lease_owner = :worker_instance
                  AND fencing_token = :fencing_token
                  AND status IN ('pending', 'running')
                  AND lease_expires_at > clock_timestamp()
                """
            ),
            {
                "run_id": run_id,
                "worker_instance": worker_instance,
                "fencing_token": fencing_token,
                "ttl_s": lease_ttl_s,
            },
        )
        await session.commit()
        return cast("CursorResult[Any]", result).rowcount == 1


async def lock_run(
    session: AsyncSession,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
) -> Run:
    """写入防线：锁 run 行 → 校验 owner/token/未到期/允许状态，再写子表。

    所有 worker 写步骤/预算/事件都必须先过这一关；接管用同一父行锁串行化，
    旧 owner 的子表、账本及事件写入都被拒绝。
    """
    run = await session.get(Run, run_id, with_for_update=True)
    if run is None:
        raise RunNotFoundError("任务不存在", details={"run_id": str(run_id)})
    if run.status in TERMINAL_RUN:
        raise LeaseLostError(f"run 已终态（{run.status.value}），拒绝写入")
    await _validate_lease(
        session, run, worker_instance=worker_instance, fencing_token=fencing_token
    )
    return run


async def _validate_lease(
    session: AsyncSession,
    run: Run,
    *,
    worker_instance: str,
    fencing_token: int,
) -> None:
    """已持锁前提下校验 owner/token/未到期；调用方负责先 FOR UPDATE。"""
    if run.lease_owner != worker_instance or run.fencing_token != fencing_token:
        raise LeaseLostError("lease 已丢失：owner 或 fencing token 不匹配")
    if run.lease_expires_at is None:  # pragma: no cover - 防御
        raise LeaseLostError("lease 缺失：未领取的 run 不允许写")
    # 到期判断用数据库时间（now() 固定为事务开始时间，锁等待后可能过时）
    db_now = await session.scalar(text("SELECT clock_timestamp()"))
    if run.lease_expires_at <= db_now:
        raise LeaseLostError("lease 已过期：写入被拒")


# ---------------------------------------------------------------------------
# 步骤迁移（D2「步骤与 run 的迁移规则」表）
# ---------------------------------------------------------------------------


async def start_step(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    precondition: AuditHook | None = None,
) -> RunStep:
    """W1：有效 worker 领取当前 pending 步骤（步骤 pending → running）。

    run 首次领取时 pending → running。这是崩溃窗口 W1 的注入点：
    reserve 前死亡 → 恢复时步骤回 pending，无该尝试的预留与发送意图。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        _reject_cancel_and_failure(run)
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status is not StepStatus.PENDING:
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可领取")
        # 调用方的准入重验与 pending→running 共用父锁/事务，拒绝时不留下开始事件。
        if precondition is not None:
            await precondition(session, run, step)
        # 参数 hash 复核失败（或协议版本不被本内核支持）是**拒绝执行**，不是异常：
        # 走 denied + run failed + 事件（D2「授权/动作能力检查拒绝」行）。
        # 直接抛出会逃出 worker 主循环，run 永久卡 running 且没有任何事件，scanner 反复重领。
        try:
            verify_canonical_args(
                step.canonical_args,
                step.canonical_args_sha256,
                canonicalization_version=step.canonicalization_version,
            )
        except CanonicalizationError as exc:
            step.status = StepStatus.DENIED
            # 脱敏后再落库：step.error 会进 run 视图、事件与 digest，必须与其它写入路径一致
            step.error = redact_value(str(exc))
            step.finished_at = _now()
            append_event(
                session,
                run,
                "step_denied",
                {
                    "step_id": str(step.step_id),
                    "step_seq": step.step_seq,
                    "reason": f"canonical_args 复核拒绝执行：{exc}",
                },
            )
            if run.kind == "due_diligence":
                await _stop_workflow_consumption(session, run, "invalid_action", str(exc))
            else:
                run.status = RunStatus.FAILED
                run.finished_at = _now()
                append_event(
                    session,
                    run,
                    "run_failed",
                    {"reason": "step_denied", "step_id": str(step.step_id)},
                )
            await session.commit()
            raise StepRejectedError(str(exc), details={"step_id": str(step.step_id)}) from exc
        step.status = StepStatus.RUNNING
        step.started_at = _now()
        if run.status is RunStatus.PENDING:
            run.status = RunStatus.RUNNING
        append_event(
            session,
            run,
            "step_started",
            {
                "step_id": str(step.step_id),
                "step_seq": step.step_seq,
                "logical_step_id": step.logical_step_id,
                "attempt": step.attempt,
            },
        )
        await session.commit()
        return step


async def record_dispatch_intent(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    attempt: int,
    ref: str,
    request_fingerprint: dict[str, Any],
    finalizer: AuditHook | None = None,
    before_step: Callable[[AsyncSession, Run], Awaitable[None]] | None = None,
) -> None:
    """W2 之后、外调之前：持久化发送意图（D4）。

    只有有效 lease、完成 reserve 并提交该事件后才能网络发送。存在 intent 且缺结果提交，
    一律按可能已发送处理 —— 不能从缺少回执推导「供应商没有执行」。

    P6 的许可消费/治理记录与 intent 必须在同一事务（`finalizer`）：分两次 commit
    会留下“已发送但许可仍 available”或“许可已绑定但无发送意图”的不可解释状态。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        _reject_cancel_and_failure(run)
        if before_step is not None:
            await before_step(session, run)
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        append_event(
            session,
            run,
            "dispatch_intent",
            {
                "step_id": str(step_id),
                "attempt": attempt,
                "ref": ref,
                "request_fingerprint": request_fingerprint,
            },
        )
        if finalizer is not None:
            await finalizer(session, run, step)
        await session.commit()


async def mark_step_succeeded(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    result: dict[str, Any],
    receipt: dict[str, Any] | None = None,
    precondition: AuditHook | None = None,
) -> None:
    """确认成功且用量完成结算：步骤 running/unknown → succeeded（不可回退、不再次外调）。

    同事务校验该尝试全部预留已闭合，并尝试 run 级收敛（全部 succeeded 且无未结预留）。
    `receipt` 落 `run_steps.receipt`（供应商对账回执：call_id / request_fingerprint /
    sent_at），W3 对账后可回溯"是哪一次真实发送"。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status not in (StepStatus.RUNNING, StepStatus.UNKNOWN):
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可标记成功")
        if pending_model_calls(step):
            raise InvalidTransitionError("存在未确认模型发送，不能标记成功")
        open_refs = await _open_refs_with_prefix(
            session, run_id, ref_prefix(step.step_id, step.attempt)
        )
        if open_refs:
            raise InvalidTransitionError(
                "存在未闭合预留，不能标记成功（先对账结算）",
                details={"open_refs": sorted(open_refs)},
            )
        if precondition is not None:
            await precondition(session, run, step)
        await _save_step_success_locked(session, run, step, result, receipt)
        await session.flush()
        crash(
            "OQ9_parent_flushed_before_commit",
            run_id=str(run_id),
            step_id=str(step_id),
            stage="parent",
        )
        await session.commit()


async def _save_step_success_locked(
    session: AsyncSession,
    run: Run,
    step: RunStep,
    result: dict[str, Any],
    receipt: dict[str, Any] | None = None,
) -> None:
    """调用方已校验 owner、步骤及预留；不提交，由外层控制完整事务。"""
    step.status = StepStatus.SUCCEEDED
    step.result = result
    if receipt is not None:
        step.receipt = receipt
    step.error = None
    step.finished_at = _now()
    append_event(
        session,
        run,
        "step_succeeded",
        {"step_id": str(step.step_id), "step_seq": step.step_seq, "attempt": step.attempt},
    )
    await _converge_run(session, run)


async def commit_local_step(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    write_result: Callable[[AsyncSession, Run, RunStep], Awaitable[dict[str, Any]]],
    allow_metered: bool = False,
) -> None:
    """本地结果写入、步骤成功及事件一次提交。

    默认只接受无供应商回执的步骤。`allow_metered=True` 仅供同一步骤内已完成
    MeteredContext 结算的模型成文使用：必须没有未确认发送、没有未闭合预留，
    回执本身保留用于对账；禁止借这个开关绕过模型发送的结算。
    """
    async with factory() as session, session.begin():
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        _reject_cancel_and_failure(run)
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status != StepStatus.RUNNING:
            raise InvalidTransitionError("本地提交只接受 running 步骤")
        if step.receipt is not None and not allow_metered:
            raise InvalidTransitionError("本地提交只接受无外调回执的 running 步骤")
        verify_canonical_args(
            step.canonical_args,
            step.canonical_args_sha256,
            canonicalization_version=step.canonicalization_version,
        )
        if allow_metered and pending_model_calls(step):
            raise InvalidTransitionError("存在未确认模型发送，不能提交结果")
        if await _open_refs_with_prefix(session, run_id, ref_prefix(step.step_id, step.attempt)):
            raise InvalidTransitionError("存在未闭合预留，不能提交结果")
        if not allow_metered and (
            await session.scalar(
                select(RunEvent.event_id)
                .where(
                    RunEvent.run_id == run_id,
                    RunEvent.type == "dispatch_intent",
                    RunEvent.payload["step_id"].astext == str(step_id),
                )
                .limit(1)
            )
            is not None
        ):
            raise InvalidTransitionError("存在发送意图的步骤不能冒充本地计算")
        result = await write_result(session, run, step)
        await _save_step_success_locked(session, run, step, result)
        await session.flush()
        crash("P5_local_flushed_before_commit", run_id=str(run_id), step_id=str(step_id))


async def settle_and_succeed(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    ref: str,
    usage: dict[BudgetDimension, Decimal],
    result: dict[str, Any],
    receipt: dict[str, Any] | None = None,
    detail: dict[str, Any] | None = None,
    finalizer: AuditHook | None = None,
) -> dict[str, dict[str, str]]:
    return await settle_and_finish(
        factory,
        run_id,
        step_id,
        worker_instance=worker_instance,
        fencing_token=fencing_token,
        ref=ref,
        usage=usage,
        result=result,
        receipt=receipt,
        detail=detail,
        finalizer=finalizer,
    )


async def settle_and_finish(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    ref: str,
    usage: dict[BudgetDimension, Decimal],
    result: dict[str, Any],
    receipt: dict[str, Any] | None = None,
    detail: dict[str, Any] | None = None,
    finalizer: AuditHook | None = None,
    terminal_status: StepStatus = StepStatus.SUCCEEDED,
    terminal_error: str | None = None,
) -> dict[str, dict[str, str]]:
    """结算 + 步骤终态 + run 收敛 + 事件，**同一个事务**（ADR-0034 D2）。

    settle_budget 与 mark_step_succeeded 分成两个事务时，两个 commit 之间被杀会留下
    "预算已结算、步骤仍 running/unknown" 的中间态 —— 它不属于 W1~W4 任何一个窗口，
    恢复还会二次进入 settle 并往审计流写一条用量为空的假结算记录。
    """
    if terminal_status not in (StepStatus.SUCCEEDED, StepStatus.FAILED):
        raise InvalidTransitionError("结算只允许成功或已确认的失败终态")
    if terminal_status is StepStatus.FAILED and not terminal_error:
        raise InvalidTransitionError("失败结算缺少原因")
    if terminal_status is StepStatus.SUCCEEDED and terminal_error is not None:
        raise InvalidTransitionError("成功结算不能包含失败原因")
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status not in (StepStatus.RUNNING, StepStatus.UNKNOWN):
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可标记成功")
        state = await _load_budget_state(session, run)
        to_settle = await _pending_writes(session, run_id, ref, LedgerOp.SETTLE, usage)
        try:
            for dimension, amount in to_settle.items():
                state.apply(LedgerEntry(dimension, LedgerOp.SETTLE, amount, ref))
        except BudgetError as exc:
            raise RunStateConflictError(str(exc), details={"ref": ref}) from None
        remainder = state.remainder(ref)
        for dimension, amount in remainder.items():
            state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, amount, ref))
        for dimension, amount in to_settle.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.SETTLE,
                amount=amount,
                ref=ref,
                detail=detail,
            )
        for dimension, amount in remainder.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.RELEASE,
                amount=amount,
                ref=ref,
                detail={"reason": "settle_remainder"},
            )
        _refresh_snapshot(session, run, state)
        append_event(
            session,
            run,
            "budget_settled",
            {
                "ref": ref,
                "usage": {dimension.value: str(amount) for dimension, amount in to_settle.items()},
                "released": {
                    dimension.value: str(amount) for dimension, amount in remainder.items()
                },
            },
        )
        open_refs = await _open_refs_with_prefix(
            session, run_id, ref_prefix(step.step_id, step.attempt)
        )
        if open_refs:
            raise InvalidTransitionError(
                "存在未闭合预留，不能标记成功（先对账结算）",
                details={"open_refs": sorted(open_refs)},
            )
        step.status = terminal_status
        step.result = result
        if receipt is not None:
            step.receipt = receipt
        step.error = terminal_error
        step.finished_at = _now()
        if finalizer is not None:
            await finalizer(session, run, step)
        append_event(
            session,
            run,
            "step_succeeded" if terminal_status is StepStatus.SUCCEEDED else "step_failed",
            {"step_id": str(step.step_id), "step_seq": step.step_seq, "attempt": step.attempt},
        )
        if terminal_status is StepStatus.FAILED:
            if run.kind == "due_diligence":
                await _stop_workflow_consumption(
                    session, run, "tool_rejected", terminal_error or ""
                )
            else:
                run.status = RunStatus.FAILED
                run.finished_at = _now()
                append_event(
                    session,
                    run,
                    "run_failed",
                    {"reason": "step_failed", "step_id": str(step.step_id)},
                )
        await _converge_run(session, run)
        # 测试探针：flush 之后、commit 之前硬杀（"结果事务提交期间被杀"）。
        # 恢复必须看到整事务回滚：无 settle 行、无成功事件、预留仍在。
        # 必须先 flush：autoflush=False 下到此为止没有任何 SQL 发出，不 flush 的探针
        # 实际测的是"一条 SQL 都没发就被杀"，与"flush 成功、commit 失败"不是同一窗口。
        #
        # 这个注入点必须留在**生产路径**上：`settle_budget` 里同名的那一个现在只被
        # 测试调用（worker/recovery 都走本函数），少了这里崩溃矩阵的 W3_settle_flushed
        # 变体永远不会触发 —— 表现为"进程正常结束、未被硬杀"，是假通过。
        await session.flush()
        crash(
            "W3_settle_flushed_before_commit",
            run_id=str(run_id),
            ref=ref,
        )
        await session.commit()
        return dict(run.budget_snapshot)


async def schedule_step_retry(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    error: str,
    confirmed_not_sent: bool = False,
) -> None:
    """可重试故障：旧预留闭合、attempt +1、步骤回 pending；run 不先终态再复活。

    仅限「未发出请求，或对账确认调用已结束且可安全重试」；原尝试错误/回执写事件。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        _reject_cancel_and_failure(run)
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status not in (StepStatus.RUNNING, StepStatus.UNKNOWN):
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可调度重试")
        if confirmed_not_sent:
            await _close_unsent_attempt(session, run, step, reason=error)
        # ADR D2 迁移规则：「未发出请求，**或**对账确认调用已结束且可安全重试」才
        # 允许转 pending + attempt + 1。旧预留未闭合或已提交 dispatch_intent 时重试，
        # 等于把未确认花费永久挂账（_converge_run 的 open_refs 永远非空，run 永不
        # succeeded），并构成「存在 intent 却盲重试」的协议违约（D4）。
        open_refs = await _open_refs_with_prefix(
            session, run_id, ref_prefix(step.step_id, step.attempt)
        )
        if open_refs:
            raise InvalidTransitionError(
                "旧尝试预留未闭合，不能调度重试（先 release 或对账 settle）",
                details={"open_refs": sorted(open_refs)},
            )
        if not confirmed_not_sent and await _attempt_has_intent(
            session, run_id, step.step_id, step.attempt
        ):
            raise InvalidTransitionError(
                "该尝试已提交 dispatch_intent，一律按可能已发送处理："
                "禁止盲重试，先按 W3 转 unknown 对账"
            )
        step.status = StepStatus.PENDING
        step.attempt += 1
        step.started_at = None
        step.finished_at = None
        append_event(
            session,
            run,
            "step_retry_scheduled",
            {
                "step_id": str(step.step_id),
                "step_seq": step.step_seq,
                "attempt": step.attempt,
                "error": error,
            },
        )
        await session.commit()


async def fail_step(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    error: str,
    confirmed_not_sent: bool = False,
    reason_code: str = "step_failed",
    finalizer: AuditHook | None = None,
) -> None:
    """重试次数耗尽或确定不可恢复：步骤 failed、run failed；后续 pending 保留但不执行。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status in (StepStatus.SUCCEEDED, StepStatus.FAILED):
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可再失败")
        # 协议内未发送（无 dispatch_intent）时，旧预留必须同事务闭合：否则终态 run 带
        # outstanding>0 的账本行，available 被永久占用且不可重建回收。
        # 已提交 intent 的尝试保留预留（未确认花费只能人工/对账处理）。
        if confirmed_not_sent:
            await _close_unsent_attempt(session, run, step, reason=error)
        elif not await _attempt_has_intent(session, run_id, step.step_id, step.attempt):
            await release_refs_locked(
                session,
                run,
                prefix=ref_prefix(step.step_id, step.attempt),
                detail={"reason": "fail_step：协议内未发送，闭合预留"},
            )
        step.status = StepStatus.FAILED
        step.error = redact_value(error) if isinstance(error, str) else error
        step.finished_at = _now()
        if finalizer is not None:
            await finalizer(session, run, step)
        append_event(
            session,
            run,
            "step_failed",
            {
                "step_id": str(step.step_id),
                "step_seq": step.step_seq,
                "attempt": step.attempt,
                "error": error,
            },
        )
        if run.kind == "due_diligence":
            await _stop_workflow_consumption(session, run, reason_code, error)
        else:
            run.status = RunStatus.FAILED
            run.finished_at = _now()
            append_event(
                session, run, "run_failed", {"reason": "step_failed", "step_id": str(step.step_id)}
            )
        await session.commit()


async def deny_step(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    reason: str,
    reason_code: str = "step_denied",
    confirmed_not_sent: bool = False,
    finalizer: AuditHook | None = None,
) -> None:
    """授权/预算/动作能力检查拒绝：步骤 denied、run failed，不发起调用。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status not in (StepStatus.PENDING, StepStatus.RUNNING):
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可拒绝")
        if step.status is StepStatus.PENDING and confirmed_not_sent:
            # pending 步骤通常没有预留；若存在（例如调用方先 reserve 后拒绝），
            # 同事务释放，避免终态 run 带 outstanding 预留。
            await _close_unsent_attempt(session, run, step, reason=reason)
        if step.status is StepStatus.RUNNING:
            if not confirmed_not_sent:
                raise InvalidTransitionError("running 步骤只有确认未发送时才能拒绝")
            await _close_unsent_attempt(session, run, step, reason=reason)
        step.status = StepStatus.DENIED
        step.error = redact_value(reason) if isinstance(reason, str) else reason
        step.finished_at = _now()
        if finalizer is not None:
            await finalizer(session, run, step)
        append_event(
            session,
            run,
            "step_denied",
            {"step_id": str(step.step_id), "step_seq": step.step_seq, "reason": reason},
        )
        if run.kind == "due_diligence":
            await _stop_workflow_consumption(session, run, reason_code, reason)
        else:
            run.status = RunStatus.FAILED
            run.finished_at = _now()
            append_event(
                session, run, "run_failed", {"reason": "step_denied", "step_id": str(step.step_id)}
            )
        await session.commit()


async def mark_step_unknown(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    reason: str,
    finalizer: AuditHook | None = None,
) -> None:
    """W3：intent 存在但结果/用量不可确认 → unknown；run 保持 running、停止推进。

    保留预留及待对账原因；缺 usage 不能当 0，也不能伪造 settle。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await session.get(RunStep, step_id, with_for_update=True)
        if step is None or step.run_id != run_id:
            raise RunNotFoundError("步骤不存在", details={"step_id": str(step_id)})
        if step.status not in (StepStatus.RUNNING, StepStatus.UNKNOWN):
            raise InvalidTransitionError(f"步骤状态 {step.status.value} 不可转 unknown")
        if step.status is StepStatus.UNKNOWN:
            # 幂等：unknown → unknown 是空转，重复发事件会干扰"按动作/尝试逐次核对迁移"
            # 的门禁判定（ADR-0034 D2：不能用事件总数代替状态迁移数验证）。
            await session.rollback()
            return
        step.status = StepStatus.UNKNOWN
        step.error = redact_value(reason) if isinstance(reason, str) else reason
        step.finished_at = None
        if finalizer is not None:
            await finalizer(session, run, step)
        append_event(
            session,
            run,
            "step_unknown",
            {
                "step_id": str(step.step_id),
                "step_seq": step.step_seq,
                "attempt": step.attempt,
                "reason": reason,
            },
        )
        await session.commit()


async def request_cancel(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    precondition: Callable[[AsyncSession, Run], Awaitable[None]] | None = None,
) -> None:
    """持久取消意图（非 worker 的授权入口，也持 run 行锁并同事务记事件）。

    取消不是外部副作用撤销：无法确认的在途动作仍为 unknown，不能靠取消释放其预算。
    `precondition` 供 P7 在**同一写事务**内重验调用者权限与资源范围，避免
    “授权检查后、写入前被撤权”的窗口；不传时保持 P4 既有语义。
    """
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        if run is None:
            raise RunNotFoundError("任务不存在", details={"run_id": str(run_id)})
        if precondition is not None:
            await precondition(session, run)
        await request_cancel_locked(session, run)
        await session.commit()


async def request_cancel_locked(
    session: AsyncSession, run: Run, *, payload: dict[str, Any] | None = None
) -> None:
    """Record cancellation in the caller's transaction while it holds the Run lock."""
    if run.status in TERMINAL_RUN:
        raise RunStateConflictError("终态 run 不可取消", details={"status": run.status.value})
    if run.cancel_requested_at is None:
        run.cancel_requested_at = await _db_now(session)
    append_event(session, run, "cancel_requested", payload or {})


async def record_recovery_blocked(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    reason: str,
    finalizer: AuditHook | None = None,
) -> None:
    """恢复能力/版本不符：保留费用与 unknown，并对新的阻塞原因单独留诊断。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await session.get(RunStep, step_id, with_for_update=True)
        if (
            step is None
            or step.run_id != run_id
            or step.status not in (StepStatus.RUNNING, StepStatus.UNKNOWN)
        ):
            raise InvalidTransitionError("步骤不处于可恢复状态")
        safe_reason = cast(str, redact_value(reason))[:1000]
        if step.status is StepStatus.UNKNOWN and step.error == safe_reason and finalizer is None:
            return
        step.status, step.error, step.finished_at = StepStatus.UNKNOWN, safe_reason, None
        if finalizer is not None:
            await finalizer(session, run, step)
        append_event(
            session, run, "step_recovery_blocked", {"step_id": str(step_id), "reason": safe_reason}
        )
        await session.commit()


async def finish_canceled(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
) -> None:
    """无 running/unknown 步骤且无未闭合预留后，run 转 canceled。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        if run.cancel_requested_at is None:
            raise InvalidTransitionError("未请求取消，不得收敛为 canceled")
        blocking = await _blocking_steps(session, run_id)
        if blocking:
            raise InvalidTransitionError(
                "存在在途/未对账步骤，不能提前宣称 canceled", details={"blocking": blocking}
            )
        open_refs = await _open_refs(session, run_id)
        if open_refs:
            raise InvalidTransitionError(
                "存在未闭合预留，不能宣称 canceled", details={"open_refs": sorted(open_refs)}
            )
        run.status = RunStatus.CANCELED
        run.finished_at = _now()
        append_event(session, run, "run_canceled", {})
        await session.commit()


# ---------------------------------------------------------------------------
# 预算账本（D2「原子协议」）
# ---------------------------------------------------------------------------


async def _load_budget_state(session: AsyncSession, run: Run) -> BudgetState:
    """带真实上限的账本状态（_replay_ledger 已保证 flush 后重放）。"""
    state = await _load_ledger_state(session, run.run_id)
    state.limits = parse_limits(run.budget_limits)
    return state


async def _existing_entry(
    session: AsyncSession, run_id: uuid.UUID, ref: str, dimension: BudgetDimension, op: LedgerOp
) -> BudgetLedger | None:
    result = await session.execute(
        select(BudgetLedger).where(
            BudgetLedger.run_id == run_id,
            BudgetLedger.ref == ref,
            BudgetLedger.dimension == dimension,
            BudgetLedger.op == op,
        )
    )
    return result.scalars().one_or_none()


async def _pending_writes(
    session: AsyncSession,
    run_id: uuid.UUID,
    ref: str,
    op: LedgerOp,
    amounts: dict[BudgetDimension, Decimal],
) -> dict[BudgetDimension, Decimal]:
    """过滤出真正要落库的行：已落库且金额相同 → 幂等跳过；金额不同 → 报冲突。

    先过滤再推进内存账本状态，避免「重复 settle 没落库但 snapshot 被推两遍」。
    不能用 ON CONFLICT DO NOTHING 掩盖内容冲突（ADR-0034 D2）。
    """
    pending: dict[BudgetDimension, Decimal] = {}
    for dimension, amount in amounts.items():
        existing = await _existing_entry(session, run_id, ref, dimension, op)
        if existing is None:
            pending[dimension] = amount
        elif Decimal(existing.amount) != amount:
            raise RunStateConflictError(
                "同一预留身份重复记账且内容不一致",
                details={
                    "ref": ref,
                    "dimension": dimension.value,
                    "op": op.value,
                    "existing": str(existing.amount),
                    "incoming": str(amount),
                },
            )
    return pending


async def _write_ledger(
    session: AsyncSession,
    run: Run,
    *,
    dimension: BudgetDimension,
    op: LedgerOp,
    amount: Decimal,
    ref: str,
    detail: dict[str, Any] | None,
) -> None:
    """写一行账本（调用方已通过 _pending_writes 确认此行不存在）。"""
    session.add(
        BudgetLedger(
            run_id=run.run_id,
            dimension=dimension,
            op=op,
            amount=amount,
            ref=ref,
            detail=redact_value(detail) if detail is not None else None,
        )
    )


def _refresh_snapshot(session: AsyncSession, run: Run, state: BudgetState) -> None:
    run.budget_snapshot = state.snapshot()


async def reserve_budget(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    ref: str,
    reservations: dict[BudgetDimension, Decimal],
    detail: dict[str, Any] | None = None,
) -> dict[str, dict[str, str]]:
    """W2 前半：锁 run 行 → 校验 ownership/期限 → 校验上限与账本 → 同事务写账本。

    余额检查在锁内完成，禁止锁外先查后扣；多维一起 reserve，任一不足全部回滚。
    返回更新后的 snapshot。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        _reject_cancel_and_failure(run)
        # 幂等过滤必须先于余额校验：同 ref 同内容重放时，原 reserve 已把 available
        # 压低，若先校验就会把"可幂等重放"误判成"预算不足"（违反 D2「相同身份且相同
        # 内容重放返回原结果」；实测 reserve 占剩余额度一半以上即复现）。
        pending = await _pending_writes(session, run.run_id, ref, LedgerOp.RESERVE, reservations)
        if not pending:
            # 已完整落库的同内容 reserve：直接返回既有 snapshot，不重复记账、不重复发事件
            _refresh_snapshot(session, run, await _load_budget_state(session, run))
            await session.commit()
            return dict(run.budget_snapshot)
        state = await _load_budget_state(session, run)
        if not state.can_reserve(pending):
            raise RunBudgetExhaustedError(
                "预算不足，拒绝预留",
                details={
                    "ref": ref,
                    "requested": {d.value: str(a) for d, a in pending.items()},
                },
            )
        for dimension, amount in pending.items():
            state.apply(LedgerEntry(dimension, LedgerOp.RESERVE, amount, ref))
        for dimension, amount in pending.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.RESERVE,
                amount=amount,
                ref=ref,
                detail=detail,
            )
        _refresh_snapshot(session, run, state)
        append_event(
            session,
            run,
            "budget_reserved",
            {
                "ref": ref,
                "reservations": {
                    dimension.value: str(amount) for dimension, amount in reservations.items()
                },
            },
        )
        await session.commit()
        return dict(run.budget_snapshot)


async def settle_budget(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    ref: str,
    usage: dict[BudgetDimension, Decimal],
    detail: dict[str, Any] | None = None,
) -> dict[str, dict[str, str]]:
    """按供应商真实用量结算（S）；usage 超过预留记真实异常并抛错，不截断伪造通过。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        state = await _load_budget_state(session, run)
        # 幂等过滤 + 先校验后落库：超额在任何一行落库前整体回滚（不截断伪造通过）
        to_settle = await _pending_writes(session, run.run_id, ref, LedgerOp.SETTLE, usage)
        try:
            for dimension, amount in to_settle.items():
                state.apply(LedgerEntry(dimension, LedgerOp.SETTLE, amount, ref))
        except BudgetError as exc:
            raise RunStateConflictError(str(exc), details={"ref": ref}) from None
        # ADR D2：调用完成时 S=真实用量、L=R-S 同事务写入（缺 usage 不能当 0）。
        # 余款释放必须覆盖该 ref 在**所有维度**上的未结预留：只遍历 usage 里出现的维度时，
        # 供应商没报的那个维度会永久 outstanding → mark_step_succeeded 永远抛
        # "存在未闭合预留"、_converge_run 的 open_refs 永远非空 → run 永不 succeeded
        # （实测：tool_calls 预留一直 reserved=1，run 卡 running）。
        remainder = state.remainder(ref)
        for dimension, amount in remainder.items():
            state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, amount, ref))
        for dimension, amount in to_settle.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.SETTLE,
                amount=amount,
                ref=ref,
                detail=detail,
            )
        for dimension, amount in remainder.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.RELEASE,
                amount=amount,
                ref=ref,
                detail={"reason": "settle_remainder"},
            )
        _refresh_snapshot(session, run, state)
        # 测试探针：flush 之后、commit 之前硬杀（"结果事务提交期间被杀"）。
        # 恢复必须看到整事务回滚：无 settle 行、无成功事件、预留仍在。
        # 必须先 flush：autoflush=False 下到此为止没有任何 SQL 发出，不 flush 的探针
        # 实际测的是"一条 SQL 都没发就被杀"，与"flush 成功、commit 失败"不是同一窗口。
        await session.flush()
        crash(
            "W3_settle_flushed_before_commit",
            run_id=str(run_id),
            ref=ref,
        )
        append_event(
            session,
            run,
            "budget_settled",
            {
                "ref": ref,
                "usage": {dimension.value: str(amount) for dimension, amount in to_settle.items()},
                "released": {
                    dimension.value: str(amount) for dimension, amount in remainder.items()
                },
            },
        )
        await session.commit()
        return dict(run.budget_snapshot)


async def release_budget(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    ref: str,
    detail: dict[str, Any] | None = None,
) -> dict[str, dict[str, str]]:
    """释放该 ref 全部未结预留（未发送/收尾）；unknown 的预留不在此释放。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        # 落库需要在释放前的真实数值：先按库内行状态计算，幂等过滤后再推进内存状态。
        # 注意：rollback() 会过期会话里的 ORM 实例，之后再读 run.budget_snapshot 会触发
        # 懒加载并在异步会话里炸 MissingGreenlet —— 必须先取快照再回滚。
        snapshot = dict(run.budget_snapshot)
        before = await _outstanding_by_dimension(session, run_id, ref)
        if not before:
            await session.rollback()
            return snapshot
        state = await _load_budget_state(session, run)
        pending = await _pending_writes(session, run.run_id, ref, LedgerOp.RELEASE, before)
        if not pending:
            await session.rollback()
            return snapshot
        for dimension, amount in pending.items():
            state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, amount, ref))
        for dimension, amount in pending.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.RELEASE,
                amount=amount,
                ref=ref,
                detail=detail,
            )
        _refresh_snapshot(session, run, state)
        append_event(
            session,
            run,
            "budget_released",
            {
                "ref": ref,
                "released": {dimension.value: str(amount) for dimension, amount in before.items()},
            },
        )
        await session.commit()
        return dict(run.budget_snapshot)


def _model_receipts(step: RunStep) -> dict[str, Any]:
    receipt = copy.deepcopy(step.receipt or {})
    section = receipt.setdefault("metered_retrieval", {"version": 1, "calls": {}})
    if not isinstance(section, dict) or section.get("version") != 1:
        raise RunStateConflictError("模型回执版本不兼容")
    if not isinstance(section.get("calls"), dict):
        raise RunStateConflictError("模型回执 calls 非对象")
    return receipt


def pending_model_calls(step: RunStep) -> list[dict[str, Any]]:
    """未决发送独立于金额；零额 intent 也会阻止父步骤成功。"""
    calls = _model_receipts(step)["metered_retrieval"]["calls"]
    return [
        {
            **attempt,
            "request_key": key,
            "request_hash": call["request_hash"],
            "profile_hash": call["profile_hash"],
        }
        for key, call in calls.items()
        for attempt in call["attempts"]
        if attempt["state"] not in ("settled", "not_sent")
    ]


async def _lock_model_step(session: AsyncSession, run_id: uuid.UUID, step_id: uuid.UUID) -> RunStep:
    step = await session.get(RunStep, step_id, with_for_update=True)
    if step is None or step.run_id != run_id:
        raise RunNotFoundError("模型调用步骤不存在")
    if step.status not in (StepStatus.RUNNING, StepStatus.UNKNOWN):
        raise InvalidTransitionError("模型调用需要 running/unknown 步骤")
    return step


def _save_model_receipts(step: RunStep, receipt: dict[str, Any]) -> None:
    if len(receipt_json(receipt).encode("utf-8")) > 8 * 1024 * 1024:
        raise RunStateConflictError("步骤模型回执超过 8 MiB 上限")
    step.receipt = receipt


async def begin_model_call(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    request_key: str,
    request_hash: str,
    profile_hash: str,
    attempt_index: int,
    reservations: dict[BudgetDimension, Decimal],
    detail: dict[str, Any],
    reconciliation_for: str | None = None,
    guard: Callable[[AsyncSession, Run], Awaitable[None]] | None = None,
    finalizer: AuditHook | None = None,
) -> dict[str, Any]:
    """复用已持久尝试，或原子提交新尝试的预留、子身份和发送意图。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        if guard is not None:
            await guard(session, run)
        step = await _lock_model_step(session, run_id, step_id)
        receipt = _model_receipts(step)
        calls = receipt["metered_retrieval"]["calls"]
        call = calls.get(request_key)
        if call is not None:
            if call["request_hash"] != request_hash or call["profile_hash"] != profile_hash:
                raise RunStateConflictError("稳定模型子身份对应的请求或能力已变化")
            if 0 <= attempt_index < len(call["attempts"]):
                return {**copy.deepcopy(call["attempts"][attempt_index]), "existing": True}
        pending_calls = pending_model_calls(step)
        if run.consumption_stopped:
            raise InvalidTransitionError("run 已停止新消耗，不发起模型或远程对账调用")
        if reconciliation_for is not None:
            if not pending_calls or any(
                item["ref"] != reconciliation_for for item in pending_calls
            ):
                raise InvalidTransitionError("对账只能查询唯一未决的原调用")
        elif pending_calls:
            raise InvalidTransitionError("存在未确认模型调用，禁止新发送")
        if reconciliation_for is None:
            _reject_cancel_and_failure(run)
        if call is None:
            if len(calls) >= 64:
                raise RunStateConflictError("单步骤逻辑模型请求超过 64 个")
            call = {
                "request_hash": request_hash,
                "profile_hash": profile_hash,
                "attempts": [],
                "reconciliation_for": reconciliation_for,
            }
            calls[request_key] = call
        if attempt_index != len(call["attempts"]) or not 0 <= attempt_index < 10:
            raise RunStateConflictError("模型尝试序号不连续或超过上限")
        state = await _load_budget_state(session, run)
        ref = make_ref(step.step_id, step.attempt, uuid.uuid4().hex)
        try:
            state.reserve(ref, reservations)
        except BudgetError as exc:
            raise RunBudgetExhaustedError(str(exc)) from None
        for dimension, amount in reservations.items():
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.RESERVE,
                amount=amount,
                ref=ref,
                detail=detail,
            )
        attempt = {"ref": ref, "state": "intent", "attempt_index": attempt_index}
        call["attempts"].append(attempt)
        _save_model_receipts(step, receipt)
        _refresh_snapshot(session, run, state)
        append_event(session, run, "budget_reserved", {"ref": ref, "model_call": True})
        append_event(
            session,
            run,
            "dispatch_intent",
            {
                "step_id": str(step_id),
                "attempt": step.attempt,
                "ref": ref,
                "request_fingerprint": {"sha256": request_key},
                "request_hash": request_hash,
                "profile_sha256": profile_hash,
                "model_call": True,
                "attempt_index": attempt_index,
            },
        )
        if finalizer is not None:
            await finalizer(session, run, step)
        await session.commit()
        return copy.deepcopy(attempt)


async def finish_model_call(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    request_key: str,
    attempt_index: int,
    usage: dict[BudgetDimension, Decimal],
    response: dict[str, Any],
    detail: dict[str, Any],
    finalizer: AuditHook | None = None,
) -> None:
    """真实用量、可重放响应、调用完成标记与事件同事务；父步骤可继续下一子调用。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await _lock_model_step(session, run_id, step_id)
        receipt = _model_receipts(step)
        attempt = receipt["metered_retrieval"]["calls"][request_key]["attempts"][attempt_index]
        usage_json = {key.value: str(value) for key, value in usage.items()}
        if attempt["state"] == "settled":
            if attempt["response"] != response or attempt["usage"] != usage_json:
                raise RunStateConflictError("同一模型回执重放内容不同")
            return
        if attempt["state"] == "not_sent":
            raise RunStateConflictError("已确认未发送的尝试不能结算")
        ref = attempt["ref"]
        state = await _load_budget_state(session, run)
        pending = await _pending_writes(session, run_id, ref, LedgerOp.SETTLE, usage)
        try:
            for dimension, amount in pending.items():
                state.apply(LedgerEntry(dimension, LedgerOp.SETTLE, amount, ref))
        except BudgetError as exc:
            raise RunStateConflictError(str(exc)) from None
        remainder = state.remainder(ref)
        for dimension, amount in remainder.items():
            state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, amount, ref))
        for op, amounts in ((LedgerOp.SETTLE, pending), (LedgerOp.RELEASE, remainder)):
            for dimension, amount in amounts.items():
                await _write_ledger(
                    session, run, dimension=dimension, op=op, amount=amount, ref=ref, detail=detail
                )
        attempt.update(state="settled", response=response, usage=usage_json)
        _save_model_receipts(step, receipt)
        _refresh_snapshot(session, run, state)
        append_event(session, run, "budget_settled", {"ref": ref, "usage": usage_json})
        append_event(
            session,
            run,
            "model_call_settled",
            {
                "step_id": str(step_id),
                "ref": ref,
                "request_key": request_key,
                "attempt_index": attempt_index,
            },
        )
        if finalizer is not None:
            await finalizer(session, run, step)
        await session.flush()
        crash(
            "OQ9_call_settle_flushed_before_commit",
            run_id=str(run_id),
            ref=ref,
            stage=detail.get("stage"),
        )
        await session.commit()


async def interrupt_model_call(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    request_key: str,
    attempt_index: int,
    reason: str,
    confirmed_not_sent: bool = False,
    observation: dict[str, Any] | None = None,
    finalizer: AuditHook | None = None,
) -> None:
    """可信未发送释放；其余不确定性与步骤 unknown 同事务持久化。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await _lock_model_step(session, run_id, step_id)
        receipt = _model_receipts(step)
        attempt = receipt["metered_retrieval"]["calls"][request_key]["attempts"][attempt_index]
        if attempt["state"] in ("settled", "not_sent"):
            return
        safe_reason = cast(str, redact_value(reason))[:1000]
        if observation is not None:
            attempt["observation"] = observation
        if confirmed_not_sent:
            state = await _load_budget_state(session, run)
            remainder = state.remainder(attempt["ref"])
            for dimension, amount in remainder.items():
                state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, amount, attempt["ref"]))
                await _write_ledger(
                    session,
                    run,
                    dimension=dimension,
                    op=LedgerOp.RELEASE,
                    amount=amount,
                    ref=attempt["ref"],
                    detail={"reason": "模型发送器确认未发送"},
                )
            _refresh_snapshot(session, run, state)
            attempt.update(state="not_sent", reason=safe_reason)
            event = "dispatch_not_sent"
        else:
            attempt.update(state="unknown", reason=safe_reason)
            step.status = StepStatus.UNKNOWN
            step.error = safe_reason
            step.finished_at = None
            event = "step_unknown"
        _save_model_receipts(step, receipt)
        append_event(
            session,
            run,
            event,
            {
                "step_id": str(step_id),
                "ref": attempt["ref"],
                "reason": safe_reason,
                "model_call": True,
                "attempt_index": attempt_index,
            },
        )
        if finalizer is not None:
            await finalizer(session, run, step)
        await session.commit()


async def cancel_confirmed_retrieval(
    factory: Factory,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
) -> bool:
    """已取消且全部子调用费用已确认时封存部分进度；未决调用仍阻止取消收敛。"""
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        if run.cancel_requested_at is None:
            return False
        step = await _lock_model_step(session, run_id, step_id)
        if pending_model_calls(step) or await _open_refs(session, run_id):
            return False
        other = await session.scalar(
            select(RunStep.step_id)
            .where(
                RunStep.run_id == run_id,
                RunStep.step_id != step_id,
                RunStep.status.in_((StepStatus.RUNNING, StepStatus.UNKNOWN)),
            )
            .limit(1)
        )
        if other is not None:
            return False
        # 父检索未完成；保留其子回执，与其他未执行步骤一起封存在 canceled run 中。
        step.status = StepStatus.PENDING
        step.started_at = None
        step.finished_at = None
        append_event(session, run, "step_stopped_for_cancel", {"step_id": str(step_id)})
        run.status = RunStatus.CANCELED
        run.finished_at = _now()
        append_event(session, run, "run_canceled", {})
        await session.commit()
        return True


# 账本聚合 SQL（替代全量逐行重放）。每个 ref 的 R-S-L >= 0 由唯一键及
# BudgetState.apply 保证；outstanding(ref, dim) 为三类操作的带符号和。
_LEDGER_TOTALS_SQL = text(
    """
    SELECT dimension,
           SUM(CASE WHEN op = 'settle' THEN amount ELSE 0 END) AS spent,
           SUM(CASE WHEN op = 'release' THEN amount ELSE 0 END) AS released
    FROM budget_ledger
    WHERE run_id = :run_id AND ref LIKE :ref_prefix
    GROUP BY dimension
    """
)
_LEDGER_OUTSTANDING_SQL = text(
    """
    SELECT ref, dimension,
           SUM(CASE op
                 WHEN 'reserve' THEN amount
                 WHEN 'settle' THEN -amount
                 WHEN 'release' THEN -amount
               END) AS outstanding
    FROM budget_ledger
    WHERE run_id = :run_id AND ref LIKE :ref_prefix
    GROUP BY ref, dimension
    HAVING SUM(CASE op
                 WHEN 'reserve' THEN amount
                 WHEN 'settle' THEN -amount
                 WHEN 'release' THEN -amount
               END) > 0
        OR BOOL_AND(op = 'reserve')
    ORDER BY ref
    """
)
_LEDGER_REF_OUTSTANDING_SQL = text(
    """
    SELECT dimension,
           SUM(CASE op
                 WHEN 'reserve' THEN amount
                 WHEN 'settle' THEN -amount
                 WHEN 'release' THEN -amount
               END) AS outstanding
    FROM budget_ledger
    WHERE run_id = :run_id AND ref = :ref
    GROUP BY dimension
    HAVING SUM(CASE op
                 WHEN 'reserve' THEN amount
                 WHEN 'settle' THEN -amount
                 WHEN 'release' THEN -amount
               END) > 0
    """
)


async def _load_ledger_state(
    session: AsyncSession, run_id: uuid.UUID, *, ref_prefix: str | None = None
) -> BudgetState:
    """聚合查询加载账本状态；先 flush，保证看到同事务内未落盘的行。

    生产/测试工厂都是 autoflush=False，所有"读回来判断"的路径都必须先 flush，
    否则会漏算本事务已写入的 settle/release（run 不收敛、snapshot 少算都源于此）。

    为什么用聚合而不是逐行重放：逐行重放单笔 O(行数)，1,000 次预算操作就是
    O(n²)（实测单笔从 56ms 劣化到 120ms，ROADMAP 的 1,000 次门直接跑爆）。
    保留 outstanding > 0 的项，以及尚无 settle/release 的 reserve（包括零额）。
    零额预留也必须允许按真实用量结算 0，不能与「从未 reserve」混同；已有结算或
    释放且 outstanding = 0 的项仍不加载。reserve 查重与结算重放由唯一键 +
    _pending_writes 先行保证，open_refs 仍只认 outstanding > 0。

    **前缀模式的不变量**：传入 `ref_prefix` 时，`spent` / `released` /
    `outstanding_by_ref` **三者都按同一前缀范围汇总**。此前只有 outstanding 按前缀
    过滤而 spent/released 仍是全 run 汇总 —— 前缀 state 调 `snapshot()` /
    `available()` 会得到"全局 spent + 前缀 reserved"的错值（`available()` 为负时还会
    抛 BudgetError，表现为难以定位的偶发失败）。现在两条 SQL 共用同一个
    `ref_prefix` 参数，从数据层面消除该陷阱；无前缀时传 `'%'`，行为与原先一致。
    """
    await session.flush()
    # 无前缀时用 '%' 而不是 NULL：ref LIKE '%' 匹配全部，且避免 NULL 的 LIKE 语义分歧
    prefix_param = f"{ref_prefix}%" if ref_prefix else "%"
    state = BudgetState(limits={dimension: Decimal(0) for dimension in BudgetDimension})
    for dimension, spent, released in (
        await session.execute(_LEDGER_TOTALS_SQL, {"run_id": run_id, "ref_prefix": prefix_param})
    ).all():
        dimension_state = state.dimension(BudgetDimension(dimension))
        dimension_state.settled = Decimal(spent or 0)
        dimension_state.released = Decimal(released or 0)
    rows = (
        await session.execute(
            _LEDGER_OUTSTANDING_SQL,
            {"run_id": run_id, "ref_prefix": prefix_param},
        )
    ).all()
    for ref, dimension, outstanding in rows:
        state.dimension(BudgetDimension(dimension)).outstanding_by_ref[ref] = Decimal(outstanding)
    return state


def _outstanding_refs(state: BudgetState) -> set[str]:
    return {
        ref
        for dimension in BudgetDimension
        for ref, outstanding in state.dimension(dimension).outstanding_by_ref.items()
        if outstanding > 0
    }


async def _outstanding_by_dimension(
    session: AsyncSession, run_id: uuid.UUID, ref: str
) -> dict[BudgetDimension, Decimal]:
    """某 ref 各维度未结预留（精确匹配；写 release 行前的真实数值）。

    必须精确匹配而不是 LIKE 前缀：`a:1:x` 与 `a:1:xy` 互为前缀，LIKE 会把
    另一个 ref 的预留算进来。
    """
    await session.flush()
    rows = (
        await session.execute(_LEDGER_REF_OUTSTANDING_SQL, {"run_id": run_id, "ref": ref})
    ).all()
    return {
        dimension: outstanding
        for dimension, outstanding in ((BudgetDimension(r[0]), Decimal(r[1])) for r in rows)
        if outstanding > 0
    }


# ---------------------------------------------------------------------------
# 游标与收敛
# ---------------------------------------------------------------------------


async def next_executable_step(session: AsyncSession, run: Run) -> RunStep | None:
    """游标：ORDER BY step_seq 首个 pending 步骤（不另设 runs.cursor）。

    推进前检查 run 非终态、取消意图和失败状态；遇到 unknown 必须阻断后续步骤。
    """
    if run.status in TERMINAL_RUN:
        return None
    if run.cancel_requested_at is not None:
        return None
    blocking = await _blocking_steps(session, run.run_id)
    if blocking:
        return None
    result = await session.execute(
        select(RunStep)
        .where(RunStep.run_id == run.run_id, RunStep.status == StepStatus.PENDING)
        .order_by(RunStep.step_seq)
        .limit(1)
    )
    return result.scalars().one_or_none()


async def get_next_step(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
) -> RunStep | None:
    """worker 主循环：锁 run 行 → 校验 → 按游标取首个可执行 pending 步骤。

    与 next_executable_step 的区别：本函数自带行锁与 owner 校验，返回的步骤
    已经过取消/失败/unknown 阻断检查；unknown 必须阻断后续步骤。
    """
    async with factory() as session:
        run = await session.get(Run, run_id, with_for_update=True)
        if run is None:
            raise RunNotFoundError("任务不存在", details={"run_id": str(run_id)})
        if run.status in TERMINAL_RUN:
            # 终态 run 没有下一步；读游标是查询语义，不以失权异常打断 worker 循环
            await session.rollback()
            return None
        await _validate_lease(
            session, run, worker_instance=worker_instance, fencing_token=fencing_token
        )
        step = await next_executable_step(session, run)
        if step is None:
            await session.rollback()
            return None
        session.expunge_all()
        return step


async def _blocking_steps(session: AsyncSession, run_id: uuid.UUID) -> list[str]:
    """阻断后续推进的步骤：running / unknown / failed / denied（按 logical_step_id 报出）。"""
    # autoflush=False：先把同事务内的状态变更刷出来，否则读到的是旧状态
    await session.flush()
    rows = (
        await session.execute(
            select(RunStep.logical_step_id, RunStep.status).where(
                RunStep.run_id == run_id,
                RunStep.status.in_(
                    [
                        StepStatus.RUNNING,
                        StepStatus.UNKNOWN,
                        StepStatus.FAILED,
                        StepStatus.DENIED,
                    ]
                ),
            )
        )
    ).all()
    return [f"{logical}:{status.value}" for logical, status in rows]


async def _converge_run(session: AsyncSession, run: Run) -> None:
    """全部步骤 succeeded 且全部预留闭合 → run succeeded（同事务）。

    已请求取消的 run **不在此收敛**：取消意图是持久事实，最后一个在途步骤成功时
    也必须由 `finish_canceled` 收敛成 canceled。否则用户请求取消后对外看到
    succeeded，而 `_finish` 又因终态早退，取消永久失效（实测复现）。
    """
    if run.kind == "due_diligence":
        return  # 固定工作流只在 final_verify/report_generation 之后收敛。
    if run.status in TERMINAL_RUN:
        return
    if run.cancel_requested_at is not None:
        return
    await session.flush()  # 收敛判断必须看到本事务刚提交的步骤状态变更
    blocking = await _blocking_steps(session, run.run_id)
    if blocking:
        return
    pending = await session.scalar(
        select(RunStep.step_id).where(
            RunStep.run_id == run.run_id, RunStep.status != StepStatus.SUCCEEDED
        )
    )
    if pending is not None:
        return
    open_refs = await _open_refs(session, run.run_id)
    if open_refs:
        return
    run.status = RunStatus.SUCCEEDED
    run.finished_at = _now()
    append_event(session, run, "run_succeeded", {})


async def _open_refs(session: AsyncSession, run_id: uuid.UUID) -> set[str]:
    return _outstanding_refs(await _load_ledger_state(session, run_id))


async def _open_refs_with_prefix(session: AsyncSession, run_id: uuid.UUID, prefix: str) -> set[str]:
    return _outstanding_refs(await _load_ledger_state(session, run_id, ref_prefix=prefix))


async def release_refs_locked(
    session: AsyncSession,
    run: Run,
    *,
    prefix: str,
    detail: dict[str, Any] | None = None,
) -> set[str]:
    """在**已持有 run 行锁**的会话内释放某前缀下全部未结预留。

    与 release_attempt_reservations 的区别：不自建会话、不重新加锁 —— 供
    reconcile_orphaned_steps 等同事务批量处置调用。在持锁会话里调后者会
    在新会话里再锁同一行造成自死锁（崩溃矩阵 W2 恢复实测抓到）。
    """
    state = await _load_ledger_state(session, run.run_id, ref_prefix=prefix)
    released: set[str] = set()
    for dimension in BudgetDimension:
        for ref, outstanding in list(state.dimension(dimension).outstanding_by_ref.items()):
            if outstanding <= 0:
                continue
            state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, outstanding, ref))
            await _write_ledger(
                session,
                run,
                dimension=dimension,
                op=LedgerOp.RELEASE,
                amount=outstanding,
                ref=ref,
                detail=detail,
            )
            released.add(ref)
    if released:
        full = await _load_budget_state(session, run)
        _refresh_snapshot(session, run, full)
    return released


async def release_attempt_reservations(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    prefix: str,
    detail: dict[str, Any] | None = None,
) -> set[str]:
    """显式释放某次尝试（step:attempt 前缀）全部未结预留。

    仅限调用方已确认「未发出请求，或对账确认调用已结束且可安全重试」；
    unknown 的预留代表未确认花费，不由此处释放。
    """
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        state = await _load_ledger_state(session, run.run_id, ref_prefix=prefix)
        released: set[str] = set()
        for dimension in BudgetDimension:
            for ref, outstanding in list(state.dimension(dimension).outstanding_by_ref.items()):
                if outstanding <= 0:
                    continue
                state.apply(LedgerEntry(dimension, LedgerOp.RELEASE, outstanding, ref))
                await _write_ledger(
                    session,
                    run,
                    dimension=dimension,
                    op=LedgerOp.RELEASE,
                    amount=outstanding,
                    ref=ref,
                    detail=detail,
                )
                released.add(ref)
        if released:
            full = await _load_budget_state(session, run)
            _refresh_snapshot(session, run, full)
            append_event(session, run, "budget_released", {"refs": sorted(released)})
        await session.commit()
        return released


# ---------------------------------------------------------------------------
# 内部辅助
# ---------------------------------------------------------------------------


async def _close_unsent_attempt(
    session: AsyncSession, run: Run, step: RunStep, *, reason: str
) -> None:
    """可信适配器确认未发送：证明、释放与重试/失败必须在同一事务提交。"""
    released = await release_refs_locked(
        session,
        run,
        prefix=ref_prefix(step.step_id, step.attempt),
        detail={"reason": "适配器确认未发送"},
    )
    append_event(
        session,
        run,
        "dispatch_not_sent",
        {
            "step_id": str(step.step_id),
            "attempt": step.attempt,
            "reason": reason,
            "released_refs": sorted(released),
        },
    )


async def _stop_workflow_consumption(
    session: AsyncSession, run: Run, code: str, diagnostic: str
) -> None:
    from app.db.models.workflow import RunWorkflow

    run.consumption_stopped = True
    workflow = await session.get(RunWorkflow, run.run_id, with_for_update=True)
    if workflow is not None:
        workflow.block_reason = code
        if workflow.termination_reason is None:
            workflow.termination_reason = code
    append_event(session, run, "consumption_stopped", {"reason": code, "diagnostic": diagnostic})


def _reject_cancel_and_failure(run: Run) -> None:
    """已请求取消或已有失败步骤时，不发起新业务调用。"""
    if run.cancel_requested_at is not None:
        raise InvalidTransitionError("run 已请求取消，不发起新调用")
    if run.status is RunStatus.FAILED:
        raise InvalidTransitionError("run 已失败，不发起新调用")
    if run.consumption_stopped:
        raise InvalidTransitionError("run 已停止新消耗")


async def _attempt_has_intent(
    session: AsyncSession, run_id: uuid.UUID, step_id: uuid.UUID, attempt: int
) -> bool:
    """该 attempt 是否已提交 dispatch_intent（存在即按"可能已发送"处理，D4）。"""
    row = await session.scalar(
        text(
            """
            SELECT 1 FROM run_events
            WHERE run_id = :run_id
              AND type = 'dispatch_intent'
              AND payload->>'step_id' = :step_id
              AND (payload->>'attempt')::int = :attempt
            LIMIT 1
            """
        ),
        {"run_id": run_id, "step_id": str(step_id), "attempt": attempt},
    )
    return row is not None


async def _db_now(session: AsyncSession) -> datetime:
    """数据库时间（D3：所有时间判断用数据库时间，不用应用时钟）。"""
    return cast("datetime", await session.scalar(text("SELECT clock_timestamp()")))


def _now() -> datetime:
    """应用时钟：只用于**不参与任何判定**的展示时间戳（started_at/finished_at）。

    lease 到期、取消与预算判定一律走 `_db_now()`（D3：now() 固定为事务开始时间，
    锁等待后可能过时，到期判断必须用 clock_timestamp()）。
    """
    return datetime.now(UTC)

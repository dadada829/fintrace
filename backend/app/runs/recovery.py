"""接管后的恢复对账（ADR-0034 D4 四窗口的恢复侧）。

worker 领取一个 run 时，上一任 owner 必然已死（lease 过期才可被接管），它遗留的
`running` 步骤按窗口规则处置：

| 窗口 |  DB 形态（相对该 attempt） | 恢复决策 |
|---|---|---|
| W1 领取后 | running、无预留、无 intent | 回 `pending`（无该尝试预留或发送意图） |
| W2 外调前 | running、有预留、无 intent | 确认未发送：原 ref 全额 release，同事务回 `pending` |
| W3 外调后/提交前 | running、有 intent | 转 `unknown`：保留预留与待对账原因，停止推进 |
| W4 提交后 | 已 succeeded/failed | 不重跑（游标天然跳过） |

`unknown` 的后续对账（可查询供应商）在 `reconcile_unknown_steps`：按 intent 里的
请求指纹查供应商，拿到回执与真实用量才同事务结算并成功；查不到/缺用量保持
`unknown` —— 缺 usage 不能当 0，也不能伪造 settle。

所有决策返回结构化记录（窗口、步骤、ref、原因），供崩溃矩阵的同步探针落证。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.runs import BudgetDimension, RunStep, StepStatus
from app.observability.logging import get_logger
from app.runs import repository
from app.runs.repository import Factory, append_event, lock_run

_logger = get_logger("fintrace.runs.recovery")


@dataclass(frozen=True)
class ReconcileDecision:
    """一次接管对账决策（矩阵探针与日志同源）。"""

    window: str  # W1 / W2 / W3 / clean
    step_id: str
    logical_step_id: str
    attempt: int
    action: str  # requeue / release_requeue / mark_unknown / none
    ref: str | None = None
    reason: str = ""


@dataclass
class ReconcileReport:
    run_id: uuid.UUID
    decisions: list[ReconcileDecision] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": str(self.run_id),
            "decisions": [
                {
                    "window": decision.window,
                    "step_id": decision.step_id,
                    "logical_step_id": decision.logical_step_id,
                    "attempt": decision.attempt,
                    "action": decision.action,
                    "ref": decision.ref,
                    "reason": decision.reason,
                }
                for decision in self.decisions
            ],
        }


async def _attempt_intent(
    session: AsyncSession, run_id: uuid.UUID, step_id: uuid.UUID, attempt: int
) -> dict[str, Any] | None:
    """该 attempt 是否已提交 dispatch_intent（存在即按可能已发送处理）。"""
    row = await session.scalar(
        text(
            """
            SELECT payload FROM run_events
            WHERE run_id = :run_id
              AND type = 'dispatch_intent'
              AND payload->>'step_id' = :step_id
              AND (payload->>'attempt')::int = :attempt
            ORDER BY event_id DESC
            LIMIT 1
            """
        ),
        {"run_id": run_id, "step_id": str(step_id), "attempt": attempt},
    )
    return dict(row) if row is not None else None


async def _open_refs_for_attempt(
    session: AsyncSession, run_id: uuid.UUID, step_id: uuid.UUID, attempt: int
) -> set[str]:
    return await repository._open_refs_with_prefix(session, run_id, f"{step_id}:{attempt}:")


async def reconcile_orphaned_steps(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    exclude_operations: tuple[str, ...] = (),
) -> ReconcileReport:
    """接管后处置上一任 owner 遗留的 running 步骤（W1/W2/W3 规则）。"""
    report = ReconcileReport(run_id=run_id)
    async with factory() as session:
        run = await lock_run(
            session, run_id, worker_instance=worker_instance, fencing_token=fencing_token
        )
        running = list(
            (
                await session.execute(
                    select(RunStep)
                    .where(
                        RunStep.run_id == run_id,
                        RunStep.status == StepStatus.RUNNING,
                        RunStep.operation.not_in(exclude_operations),
                    )
                    .order_by(RunStep.step_seq)
                )
            ).scalars()
        )
        for step in running:
            intent = await _attempt_intent(session, run_id, step.step_id, step.attempt)
            open_refs = await _open_refs_for_attempt(session, run_id, step.step_id, step.attempt)
            if intent is not None:
                # W3：intent 存在即按可能已发送处理；缺结果提交 → unknown
                step.status = StepStatus.UNKNOWN
                step.finished_at = None
                append_event(
                    session,
                    run,
                    "step_unknown",
                    {
                        "step_id": str(step.step_id),
                        "step_seq": step.step_seq,
                        "attempt": step.attempt,
                        "reason": "接管对账：发送意图已提交、结果/结算未提交，保持待对账",
                        "ref": intent.get("ref"),
                    },
                )
                report.decisions.append(
                    ReconcileDecision(
                        window="W3",
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        attempt=step.attempt,
                        action="mark_unknown",
                        ref=str(intent.get("ref")) if intent.get("ref") else None,
                        reason="intent 已提交，结果/用量不可确认",
                    )
                )
                continue
            if open_refs:
                # W2：有预留无 intent —— 确认未发送，全额释放后回 pending。
                # 必须在**本会话内**释放：调 release_attempt_reservations 会新开会话
                # 再锁同一 run 行，而本会话已持锁 → 自死锁（实测恢复进程干等 155s）。
                released = await repository.release_refs_locked(
                    session,
                    run,
                    prefix=f"{step.step_id}:{step.attempt}:",
                    detail={"reason": "W2 接管对账：确认未发送"},
                )
                step.status = StepStatus.PENDING
                step.started_at = None
                step.finished_at = None
                append_event(
                    session,
                    run,
                    "step_recovered_pending",
                    {
                        "step_id": str(step.step_id),
                        "step_seq": step.step_seq,
                        "attempt": step.attempt,
                        "released_refs": sorted(released),
                        "reason": "W2：reserve 已提交、无发送意图，确认未发送",
                    },
                )
                report.decisions.append(
                    ReconcileDecision(
                        window="W2",
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        attempt=step.attempt,
                        action="release_requeue",
                        ref=sorted(released)[0] if released else None,
                        reason="预留已提交、无 intent，全额释放并回 pending",
                    )
                )
                continue
            # W1：running 但无预留无 intent —— 直接回 pending
            step.status = StepStatus.PENDING
            step.started_at = None
            step.finished_at = None
            append_event(
                session,
                run,
                "step_recovered_pending",
                {
                    "step_id": str(step.step_id),
                    "step_seq": step.step_seq,
                    "attempt": step.attempt,
                    "reason": "W1：领取后、预留前，无该尝试预留与发送意图",
                },
            )
            report.decisions.append(
                ReconcileDecision(
                    window="W1",
                    step_id=str(step.step_id),
                    logical_step_id=step.logical_step_id,
                    attempt=step.attempt,
                    action="requeue",
                    reason="无预留、无 intent，回 pending 重新领取",
                )
            )
        await session.commit()
    if report.decisions:
        _logger.info(
            "run 接管对账完成",
            extra={"run_id": str(run_id), "decisions": report.summary()["decisions"]},
        )
    return report


@dataclass(frozen=True)
class UnknownResolution:
    """一个 unknown 步骤的对账结果。"""

    step_id: str
    logical_step_id: str
    outcome: str  # settled_succeeded / still_unknown
    reason: str


async def reconcile_unknown_steps(
    factory: Factory,
    run_id: uuid.UUID,
    *,
    worker_instance: str,
    fencing_token: int,
    provider: Any,
    exclude_operations: tuple[str, ...] = (),
) -> list[UnknownResolution]:
    """对 unknown 步骤做供应商对账（可查询时先对账，不重复副作用）。

    `provider.query(fingerprint)` 拿到回执与真实用量 → 同事务 settle + 标记成功；
    查不到回执或回执缺用量 → 保持 unknown（缺 usage 不能当 0）。
    """
    resolutions: list[UnknownResolution] = []
    async with factory() as session:
        unknowns = list(
            (
                await session.execute(
                    select(RunStep)
                    .where(
                        RunStep.run_id == run_id,
                        RunStep.status == StepStatus.UNKNOWN,
                        RunStep.operation.not_in(exclude_operations),
                    )
                    .order_by(RunStep.step_seq)
                )
            ).scalars()
        )
        for step in unknowns:
            intent = await _attempt_intent(session, run_id, step.step_id, step.attempt)
            if intent is None:
                resolutions.append(
                    UnknownResolution(
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        outcome="still_unknown",
                        reason="无发送意图可对账",
                    )
                )
                continue
            fingerprint = str((intent.get("request_fingerprint") or {}).get("sha256", ""))
            ref = str(intent.get("ref") or "")
            receipt = provider.query(fingerprint) if fingerprint else None
            if receipt is None:
                resolutions.append(
                    UnknownResolution(
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        outcome="still_unknown",
                        reason="供应商无查询协议或回执缺失，保持待对账",
                    )
                )
                continue
            if receipt.usage is None:
                resolutions.append(
                    UnknownResolution(
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        outcome="still_unknown",
                        reason="回执缺用量，保持待对账（不能当 0）",
                    )
                )
                continue
            usage = {
                dimension: Decimal(receipt.usage[dimension.value])
                for dimension in (BudgetDimension.TOKENS, BudgetDimension.TOOL_CALLS)
                if dimension.value in receipt.usage
            }
            # 缺字段不能当 0：usage 不完整时保持 unknown 对账，不伪造 settle（ADR-0034 D2）
            if set(usage) != {BudgetDimension.TOKENS, BudgetDimension.TOOL_CALLS}:
                resolutions.append(
                    UnknownResolution(
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        outcome="still_unknown",
                        reason="回执用量字段不完整，保持待对账（不能当 0）",
                    )
                )
                continue
            await session.commit()  # 先收尾只读事务，再走带锁的结算
            receipt_view = {
                "call_id": receipt.call_id,
                "request_fingerprint": receipt.request_fingerprint,
                "sent_at": receipt.sent_at,
            }
            try:
                # 结算 + 标记成功 + 收敛 + 事件必须同一个事务（ADR-0034 D2/D4 W3）：
                # 拆成两个 commit 会留下"预算已结算、步骤仍 unknown"的中间态，
                # 恢复时二次 settle 还会往审计流写用量为空的假结算记录。
                await repository.settle_and_succeed(
                    factory,
                    run_id,
                    step.step_id,
                    worker_instance=worker_instance,
                    fencing_token=fencing_token,
                    ref=ref,
                    usage=usage,
                    result=dict(receipt.result),
                    receipt=receipt_view,
                    detail={
                        "step_id": str(step.step_id),
                        "attempt": step.attempt,
                        "request_fingerprint": fingerprint,
                        "source": "reconcile_receipt",
                        "usage_schema_version": "fake-v1",
                    },
                )
            except repository.LeaseLostError:
                # 失权不是"对账失败"：已失权的 worker 不应继续外调，也不该把
                # fencing 事件记成供应商对账故障（归因错误会误导排障）。
                _logger.info(
                    "对账期间失权，停止对账",
                    extra={"run_id": str(run_id), "step_id": str(step.step_id)},
                )
                raise
            except Exception as exc:  # noqa: BLE001 - 对账失败保持 unknown，不伪造成功
                resolutions.append(
                    UnknownResolution(
                        step_id=str(step.step_id),
                        logical_step_id=step.logical_step_id,
                        outcome="still_unknown",
                        reason=f"对账结算异常：{exc}",
                    )
                )
                continue
            resolutions.append(
                UnknownResolution(
                    step_id=str(step.step_id),
                    logical_step_id=step.logical_step_id,
                    outcome="settled_succeeded",
                    reason="按回执真实用量同事务结算并成功",
                )
            )
    return resolutions


__all__ = [
    "ReconcileDecision",
    "ReconcileReport",
    "UnknownResolution",
    "reconcile_orphaned_steps",
    "reconcile_unknown_steps",
]

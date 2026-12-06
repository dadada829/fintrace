"""共享的单动作执行边界；外调、计量、重试和故障窗口归此模块所有。"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any

from app.acquisition.actions import AcquisitionAction
from app.db.models.runs import BudgetDimension, RunStep
from app.diligence.action import DiligenceAction
from app.diligence.online import AttributionAction
from app.errors import RunBudgetExhaustedError, ValidationError
from app.gating.gateway import GovernedToolAction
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
from app.runs.retrieval import RetrievalAction


def _receipt_usage(receipt: Receipt) -> dict[BudgetDimension, Decimal] | None:
    if receipt.usage is None:
        return None
    if any(
        d.value not in receipt.usage for d in (BudgetDimension.TOKENS, BudgetDimension.TOOL_CALLS)
    ):
        return None
    return {
        d: Decimal(str(receipt.usage[d.value]))
        for d in (BudgetDimension.TOKENS, BudgetDimension.TOOL_CALLS)
    }


class ActionExecutor:
    def __init__(
        self,
        factory: repository.Factory,
        registry: ActionRegistry,
        *,
        instance_id: str,
        provider_factory: Callable[[uuid.UUID], FakeProvider],
        injections: InjectionRegistry | None = None,
    ) -> None:
        self._factory, self._registry, self._instance = factory, registry, instance_id
        self._make_provider, self._injections = provider_factory, injections

    async def execute(
        self,
        run_id: uuid.UUID,
        fencing_token: int,
        step: RunStep,
        *,
        max_attempts: int,
        lease_uncertain: asyncio.Event,
    ) -> None:
        if lease_uncertain.is_set():
            raise repository.LeaseLostError("heartbeat 连续失败，停止新发送")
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
            if isinstance(action, GovernedToolAction):
                if step.status in (repository.StepStatus.RUNNING, repository.StepStatus.UNKNOWN):
                    await action.gateway.block_recovery(
                        run,
                        step,
                        owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                        reason="治理动作注册表版本已变化，保留在途调用待对账",
                    )
                else:
                    await action.gateway.deny_step(
                        run,
                        step,
                        owner={"worker_instance": self._instance, "fencing_token": fencing_token},
                        reason="动作注册表版本与创建时冻结的不一致",
                        code="registry_version_unavailable",
                    )
                return
            await repository.deny_step(
                self._factory,
                run_id,
                step.step_id,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                reason="动作注册表版本与创建时冻结的不一致",
            )
            return
        if isinstance(action, GovernedToolAction):
            await action.execute_step(
                self._factory,
                run,
                step,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                lease_uncertain=lease_uncertain,
            )
            return
        if isinstance(action, AcquisitionAction):
            await action.execute_step(
                self._factory,
                run,
                step,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                lease_uncertain=lease_uncertain,
            )
            return
        if isinstance(action, (DiligenceAction, AttributionAction)):
            try:
                await action.execute_step(
                    self._factory,
                    run,
                    step,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    lease_uncertain=lease_uncertain,
                )
            except repository.InvalidTransitionError as exc:
                if not isinstance(action, DiligenceAction):
                    raise
                await repository.fail_step(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    error=str(exc),
                    confirmed_not_sent=True,
                )
            except (ValueError, TimeoutError) as exc:
                await repository.fail_step(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    error=str(exc),
                    confirmed_not_sent=not isinstance(action, DiligenceAction),
                )
            return
        if isinstance(action, RetrievalAction):
            await action.execute_step(
                self._factory,
                run,
                step,
                worker_instance=self._instance,
                fencing_token=fencing_token,
                lease_uncertain=lease_uncertain,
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
                reason_code="budget_exhausted"
                if isinstance(exc, BudgetError)
                else "invalid_action",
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
                reason_code="budget_exhausted",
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
        if lease_uncertain.is_set():
            raise repository.LeaseLostError("heartbeat 连续失败，停止新发送")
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
            # D2 迁移规则：「未发出请求，**或**对账确认调用已结束且可安全重试」才允许
            # attempt + 1。两种情况下旧预留都必须闭合：只按"无回执"释放时，调用确实
            # 已结束的重试会把旧 ref 永久挂账（前缀换成 N+1 后再也匹配不到），
            # _converge_run 的 open_refs 永远非空 → run 永不 succeeded。
            receipt_for_retry = provider.query(fingerprint)
            if receipt_for_retry is None:
                if outcome.confirmed_not_sent:
                    if action.safe_replay and step.attempt < max_attempts:
                        await repository.schedule_step_retry(
                            self._factory,
                            run_id,
                            step.step_id,
                            worker_instance=self._instance,
                            fencing_token=fencing_token,
                            error=outcome.error or "适配器确认未发送，可安全重试",
                            confirmed_not_sent=True,
                        )
                    else:
                        await repository.fail_step(
                            self._factory,
                            run_id,
                            step.step_id,
                            worker_instance=self._instance,
                            fencing_token=fencing_token,
                            error=outcome.error or "未发送，但已达重试上限或动作不可重放",
                            confirmed_not_sent=True,
                        )
                    return
                # 此时 dispatch_intent 已提交；缺回执不能证明未发送，也不能因为
                # safe_replay=True 就退还可能已经花掉的预算。保持 unknown 等待对账。
                await repository.mark_step_unknown(
                    self._factory,
                    run_id,
                    step.step_id,
                    worker_instance=self._instance,
                    fencing_token=fencing_token,
                    reason=outcome.error or "可重试结果缺少回执，无法确认未发送，保持待对账",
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
            return
        await repository.fail_step(
            self._factory,
            run_id,
            step.step_id,
            worker_instance=self._instance,
            fencing_token=fencing_token,
            error=outcome.error or "不可恢复的失败",
        )

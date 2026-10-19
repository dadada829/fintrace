"""P6 Gateway：模型可达的外部副作用唯一入口（ADR-0057 D2/D3/D5/D6）。

Gateway 负责准入、风险策略、审批等待、许可消费与治理记录；真正的执行仍由
P4 的 `ActionExecutor` / lease / 预算账本承担。它不新建工具队列、不复制
checkpoint，也不在持锁时调用网络。

关键发送顺序（与 P4 的四窗口对齐）：

    start_step → reserve → record_dispatch_intent(+许可消费/审计) → MCP 调用
    → settle_and_succeed(+治理终态/审计) 或 unknown(+保留预留)

任何“已发送但本地未提交”都进入 unknown；没有原请求回执时绝不盲重发。
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import (
    Approval,
    ApprovalGrant,
    ApprovalStatus,
    EffectStatus,
    GovernancePrincipal,
    GovernanceRequest,
    GovernanceResource,
    GovernanceResourcePin,
    GrantStatus,
    PinStatus,
    ResourceStatus,
    RiskLevel,
    RunDenial,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.runs import BudgetDimension, Run, RunStep, StepStatus
from app.db.models.workflow import RunWorkflow
from app.errors import (
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    ValidationError,
)
from app.gating import constants as c
from app.gating.identity import Permission, Principal, load_current_principal
from app.gating.repository import (
    GovernedRequestResult,
    _close_effect_locked,
    _release_pins_locked,
    append_audit,
    create_governed_request,
    db_now,
)
from app.mcp.client import (
    McpClientPool,
    McpError,
    McpNotSentError,
    McpRegistryMismatch,
)
from app.mcp.types import ToolOutput, ToolRegistry, ToolSpec, ToolUsage
from app.observability.redaction import redact_value
from app.runs import repository as core
from app.runs.actions import ActionOutcome, request_fingerprint
from app.runs.canonical import canonical_json, verify_canonical_args
from app.runs.fake_provider import FakeProvider

_MAX_RESULT_PREVIEW_BYTES = 8192
_MAX_RECONCILE_ATTEMPTS = 5


def _digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _bounded_preview(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    safe = redact_value(value)
    encoded = canonical_json(safe).encode("utf-8")
    if len(encoded) <= _MAX_RESULT_PREVIEW_BYTES:
        return cast(dict[str, Any], safe)
    return {"truncated": True, "sha256": hashlib.sha256(encoded).hexdigest(), "bytes": len(encoded)}


def _verified_output(
    payload: dict[str, Any], *, tool: str, fingerprint: str, call_id: uuid.UUID
) -> ToolOutput:
    """发送后的响应只有完整匹配原动作身份和真实用量才能结算。"""
    output = ToolOutput.model_validate(payload)
    if (
        not output.ok
        or output.tool != tool
        or output.request_fingerprint != fingerprint
        or output.receipt.get("call_id") != str(call_id)
        or output.receipt.get("request_fingerprint") != fingerprint
    ):
        raise McpError("工具响应成功标志/工具名/动作指纹/回执身份与请求不一致")
    return output


class Gateway:
    def __init__(
        self,
        factory: core.Factory,
        *,
        registry: ToolRegistry,
        client: McpClientPool,
        chain_id: str = "governance",
        approval_ttl_s: int = 900,
        grant_ttl_s: int = 300,
        call_deadline_s: int = 1800,
        max_renewals: int = 3,
    ) -> None:
        self.factory = factory
        self.registry = registry
        self.client = client
        self.chain_id = chain_id
        self.approval_ttl_s = approval_ttl_s
        self.grant_ttl_s = grant_ttl_s
        self.call_deadline_s = call_deadline_s
        self.max_renewals = max_renewals

    async def invoke(
        self,
        principal: Principal,
        *,
        run_id: uuid.UUID,
        create_request_id: uuid.UUID,
        namespace: str,
        tool: str,
        tool_input: dict[str, Any],
        budget_limits: dict[str, Any],
        execution_config: dict[str, Any],
        trace_id: str | None,
    ) -> GovernedRequestResult:
        """模型在既有工作流内发起工具意图的唯一服务端入口。

        首版采用“派生受治理子 run”的接线：子 run 与来源 run 共享
        `authority_run_id`，因此拒绝约束/未决效果跨 run 生效；来源 run 不被
        改写为成功，也不能通过公开 resume 获得权限。真正的 P5 工作流在步骤
        内调用本方法后仍应停止推进，直到审批/对账结束。
        """
        async with self.factory() as session:
            parent = await session.get(Run, run_id)
            if parent is None:
                raise NotFoundError("来源 run 不存在")
            if parent.principal_id != principal.principal_id:
                raise NotFoundError("来源 run 不存在")
            if parent.status in core.TERMINAL_RUN:
                raise RunStateConflictError("已终结 run 不能发起新的工具意图")
        return await self.create_request(
            principal,
            namespace=namespace,
            create_request_id=create_request_id,
            tool=tool,
            tool_input=tool_input,
            budget_limits=budget_limits,
            execution_config=execution_config,
            trace_id=trace_id,
            authority_run_id=run_id,
            trusted_internal=True,
        )

    async def create_request(
        self,
        principal: Principal,
        *,
        namespace: str,
        create_request_id: uuid.UUID,
        tool: str,
        tool_input: dict[str, Any],
        budget_limits: dict[str, Any],
        execution_config: dict[str, Any],
        trace_id: str | None,
        authority_run_id: uuid.UUID | None = None,
        trusted_internal: bool = False,
        max_pending_approvals: int = 100,
    ) -> GovernedRequestResult:
        return await create_governed_request(
            self.factory,
            registry=self.registry,
            principal=principal,
            namespace=namespace,
            create_request_id=create_request_id,
            tool=tool,
            tool_input=tool_input,
            budget_limits=budget_limits,
            execution_config=execution_config,
            trace_id=trace_id,
            authority_run_id=authority_run_id,
            trusted_internal=trusted_internal,
            chain_id=self.chain_id,
            approval_ttl_s=self.approval_ttl_s,
            call_deadline_s=self.call_deadline_s,
            max_pending_approvals=max_pending_approvals,
        )

    # ------------------------------------------------------------------
    # 步骤执行前：确认审批/许可，或保持挂起
    # ------------------------------------------------------------------

    async def _call_for_step(
        self, session: AsyncSession, run: Run, step: RunStep, *, lock: bool = True
    ) -> ToolCall | None:
        statement = select(ToolCall).where(
            ToolCall.run_id == run.run_id, ToolCall.step_id == step.step_id
        )
        if lock:
            statement = statement.with_for_update()
        return cast(ToolCall | None, await session.scalar(statement))

    async def _spec_and_args(self, step: RunStep) -> tuple[ToolSpec, dict[str, Any]]:
        verify_canonical_args(
            step.canonical_args,
            step.canonical_args_sha256,
            canonicalization_version=step.canonicalization_version,
        )
        tool = step.canonical_args.get("tool")
        tool_input = step.canonical_args.get("input")
        if not isinstance(tool, str) or not isinstance(tool_input, dict):
            raise ValidationError("治理步骤缺少 tool/input")
        spec = self.registry.get(tool)
        parsed = spec.validate_input(tool_input)
        return spec, parsed.model_dump(mode="json")

    async def prepare_step(
        self,
        run: Run,
        step: RunStep,
        *,
        owner: core.LeaseOwner,
        lease_uncertain: asyncio.Event,
    ) -> str:
        """返回 `dispatch` / `suspended` / `terminal`；只做持久检查，不调用网络。"""
        spec, _args = await self._spec_and_args(step)
        try:
            await self.client.ensure()
        except McpRegistryMismatch as exc:
            await self.deny_step(
                run,
                step,
                owner=owner,
                reason=f"工具注册表不可用/已变化，停用该能力：{exc}",
                code="tool_registry_unavailable",
            )
            return "terminal"
        except Exception as exc:  # noqa: BLE001 - 启动失败按不可用拒绝，不发送
            await self.deny_step(
                run,
                step,
                owner=owner,
                reason=f"MCP 服务不可用：{type(exc).__name__}",
                code="tool_unavailable",
            )
            return "terminal"

        async with self.factory() as session:
            locked_run = await core.lock_run(session, run.run_id, **owner)
            call = await self._call_for_step(session, locked_run, step)
            if call is None:
                raise RunStateConflictError("治理工具调用记录不存在")
            if call.status is ToolCallStatus.DENIED:
                return "terminal"
            if call.status is ToolCallStatus.SUCCEEDED:
                return "terminal"
            if call.status is ToolCallStatus.UNKNOWN:
                return "reconcile"  # 由 execute_step 走对账，不重发
            if spec.risk in (RiskLevel.L2, RiskLevel.L3):
                approval = await session.scalar(
                    select(Approval)
                    .where(Approval.call_id == call.call_id)
                    .order_by(Approval.generation.desc())
                    .limit(1)
                )
                grant = await session.scalar(
                    select(ApprovalGrant).where(
                        ApprovalGrant.call_id == call.call_id,
                        ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
                    )
                )
                if approval is None or approval.status is not ApprovalStatus.APPROVED:
                    if approval is not None and approval.status is ApprovalStatus.PENDING:
                        wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
                        if wf is not None and wf.phase != c.PHASE_SUSPENDED:
                            wf.phase = c.PHASE_SUSPENDED
                            wf.block_reason = "approval_required"
                            wf.version += 1
                            core.append_event(
                                session,
                                locked_run,
                                "governed_run_suspended",
                                {"reason": "approval_required"},
                            )
                            await session.commit()
                        return "suspended"
                    return "terminal"
                if grant is None:
                    return "suspended"
                now = await db_now(session)
                if grant.expires_at <= now:
                    return "suspended"
            return "dispatch"

    async def deny_step(
        self,
        run: Run,
        step: RunStep,
        *,
        owner: core.LeaseOwner,
        reason: str,
        code: str = "governed_denied",
    ) -> None:
        call = await self._call_for_step_read(run.run_id, step.step_id)
        call_id = call.call_id if call else None
        await core.deny_step(
            self.factory,
            run.run_id,
            step.step_id,
            worker_instance=owner["worker_instance"],
            fencing_token=owner["fencing_token"],
            reason=reason,
            reason_code=code,
            confirmed_not_sent=False,
            finalizer=self._finalizer_denied(call_id=call_id, reason=reason),
        )

    async def _call_for_step_read(self, run_id: uuid.UUID, step_id: uuid.UUID) -> ToolCall | None:
        async with self.factory() as session:
            return cast(
                ToolCall | None,
                await session.scalar(
                    select(ToolCall).where(ToolCall.run_id == run_id, ToolCall.step_id == step_id)
                ),
            )

    async def block_recovery(
        self, run: Run, step: RunStep, *, owner: core.LeaseOwner, reason: str
    ) -> None:
        """能力版本不符时，同事务保留步骤、调用、效果占位与审计的 unknown。"""
        call = await self._call_for_step_read(run.run_id, step.step_id)
        if call is None:
            await core.record_recovery_blocked(
                self.factory, run.run_id, step.step_id, **owner, reason=reason
            )
            return
        await core.mark_step_unknown(
            self.factory,
            run.run_id,
            step.step_id,
            **owner,
            reason=reason,
            finalizer=self._finalizer_unknown(call_id=call.call_id, reason=reason),
        )

    # ------------------------------------------------------------------
    # 事务内 finalizer：步骤/预算/治理/审计同提交
    # ------------------------------------------------------------------

    def _finalizer_dispatch(
        self, *, call_id: uuid.UUID, ref: str, fingerprint: str
    ) -> Callable[[AsyncSession, Run, RunStep], Awaitable[None]]:
        async def finalize(session: AsyncSession, run: Run, step: RunStep) -> None:
            await self._dispatch_locked(
                session, run=run, step=step, call_id=call_id, ref=ref, fingerprint=fingerprint
            )

        return finalize

    async def _dispatch_locked(
        self,
        session: AsyncSession,
        *,
        run: Run,
        step: RunStep,
        call_id: uuid.UUID,
        ref: str,
        fingerprint: str,
    ) -> None:
        call = await session.get(ToolCall, call_id, with_for_update=True)
        if call is None:
            raise RunStateConflictError("治理调用记录不存在")
        if call.run_id != run.run_id or call.step_id != step.step_id:
            raise RunStateConflictError("治理调用与步骤归属不一致")
        if call.action_fingerprint != fingerprint:
            raise ForbiddenError("动作指纹与创建时冻结的稳定身份不一致，拒绝发送")
        if call.status is not ToolCallStatus.PENDING:
            raise RunStateConflictError(f"调用状态 {call.status.value} 不能发送")
        # 拒绝约束必须在实际发送前再检查一次：另一个兄弟/派生 run 可能在本 run
        # 创建之后才写入同一 authority 范围的拒绝，不能用旧批准越过它。
        authority = run.authority_run_id or run.run_id
        denial = await session.scalar(
            select(RunDenial).where(
                RunDenial.authority_run_id == authority,
                RunDenial.capability_family == call.capability_family,
            )
        )
        if denial is not None:
            raise ForbiddenError(
                "该能力族在 authority 范围内已被拒绝，拒绝发送",
                details={"capability_family": call.capability_family},
            )
        now = await db_now(session)
        if run.cancel_requested_at is not None or run.consumption_stopped:
            raise RunStateConflictError("run 已取消/停止消耗，不能发送")
        if call.deadline_at is not None and call.deadline_at <= now:
            raise RunStateConflictError("调用绝对截止时间已过，不能发送")
        requester_version = run.execution_config.get("governance_requester_authorization_version")
        if type(requester_version) is not int:
            raise ForbiddenError("治理请求缺少冻结的请求者授权版本，拒绝发送")
        requester = await load_current_principal(
            session,
            call.principal_id,
            required_authorization_version=requester_version,
            required_permissions=(Permission.SUBMIT_INTENT,),
        )

        approval: Approval | None = None
        grant: ApprovalGrant | None = None
        if call.risk in (RiskLevel.L2, RiskLevel.L3):
            approval = await session.scalar(
                select(Approval)
                .where(Approval.call_id == call.call_id)
                .order_by(Approval.generation.desc())
                .limit(1)
                .with_for_update()
            )
            if approval is None or approval.status is not ApprovalStatus.APPROVED:
                raise ForbiddenError("没有有效批准，拒绝发送")
            if approval.decided_by is None:
                raise ForbiddenError("审批缺少批准者，拒绝发送")
            if int(requester.authorization_version) != approval.requester_authorization_version:
                raise ForbiddenError("请求者授权版本已变化，拒绝发送")
            if approval.intent_sha256 != call.intent_sha256:
                raise ForbiddenError("审批意图摘要与调用不一致")
            decider = await session.get(
                GovernancePrincipal, approval.decided_by, with_for_update=True
            )
            if decider is None or not decider.enabled:
                raise ForbiddenError("批准者主体已禁用")
            decider_permissions = {str(value) for value in (decider.permissions or [])}
            required = {str(Permission.DECIDE_APPROVAL)}
            if call.risk is RiskLevel.L3:
                required.add(str(Permission.APPROVE_DESTRUCTIVE))
            if not required.issubset(decider_permissions):
                raise ForbiddenError("批准者权限已变化，拒绝发送")
            if approval.decide_authorization_version != int(decider.authorization_version):
                raise ForbiddenError("批准者授权版本已变化，拒绝发送")
            grant = await session.scalar(
                select(ApprovalGrant)
                .where(
                    ApprovalGrant.call_id == call.call_id,
                    ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
                )
                .with_for_update()
            )
            if grant is None:
                raise ForbiddenError("没有未闭合许可，拒绝发送")
            if grant.expires_at <= now:
                raise ForbiddenError("许可已过期，拒绝新的发送")
            if grant.intent_sha256 != call.intent_sha256:
                raise ForbiddenError("许可意图摘要与调用不一致")
            if grant.action_fingerprint != call.action_fingerprint:
                raise ForbiddenError("许可绑定的动作指纹与调用不一致")
            if grant.status is GrantStatus.AVAILABLE:
                grant.status = GrantStatus.BOUND
                grant.bound_at = now
            grant.dispatch_ref = ref
            grant.attempts += 1

        if call.tool in ("delete_document", "purge_run_data"):
            await self._recheck_delete_pins_locked(session, call=call)
        call.status = ToolCallStatus.RUNNING
        call.dispatched_at = call.dispatched_at or now
        call.receipt = {**(call.receipt or {}), "ref": ref, "action_fingerprint": fingerprint}
        call.version += 1
        request = await session.get(
            GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
        )
        if request is not None:
            request.status = c.REQUEST_EXECUTING
        core.append_event(
            session,
            run,
            "tool_dispatch_authorized",
            {
                "call_id": str(call.call_id),
                "ref": ref,
                "risk": str(call.risk),
                "grant_id": str(grant.grant_id) if grant else None,
            },
        )
        await append_audit(
            session,
            chain_id=self.chain_id,
            event_type=c.AUDIT_EVENT_DISPATCH,
            principal_id=call.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            approval_id=approval.approval_id if approval else None,
            payload={
                "ref": ref,
                "action_fingerprint": fingerprint,
                "grant_id": str(grant.grant_id) if grant else None,
                "attempts": grant.attempts if grant else 0,
            },
        )

    def _finalizer_success(
        self, *, call_id: uuid.UUID
    ) -> Callable[[AsyncSession, Run, RunStep], Awaitable[None]]:
        async def finalize(session: AsyncSession, run: Run, step: RunStep) -> None:
            await self._success_locked(session, run=run, step=step, call_id=call_id)

        return finalize

    async def _recheck_delete_pins_locked(self, session: AsyncSession, *, call: ToolCall) -> None:
        """发送前在共享资源行锁下重验：任何其他活动 pin 都拒绝删除。"""
        pins = list(
            (
                await session.scalars(
                    select(GovernanceResourcePin).where(
                        GovernanceResourcePin.call_id == call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
            ).all()
        )
        for pin in pins:
            resource = await session.get(
                GovernanceResource,
                (pin.resource_kind, pin.resource_id),
                with_for_update=True,
                populate_existing=True,
            )
            if resource is None or resource.status is ResourceStatus.DELETED:
                raise ForbiddenError("资源已删除/墓碑化，拒绝发送删除")
            other = await session.scalar(
                select(func.count())
                .select_from(GovernanceResourcePin)
                .where(
                    GovernanceResourcePin.resource_kind == pin.resource_kind,
                    GovernanceResourcePin.resource_id == pin.resource_id,
                    GovernanceResourcePin.status == PinStatus.ACTIVE,
                    GovernanceResourcePin.call_id != call.call_id,
                )
            )
            if int(other or 0) > 0:
                raise ForbiddenError("资源存在其他活动 pin，拒绝发送删除")

    async def _success_locked(
        self, session: AsyncSession, *, run: Run, step: RunStep, call_id: uuid.UUID
    ) -> None:
        call = await session.get(ToolCall, call_id, with_for_update=True)
        if call is None:
            raise RunStateConflictError("治理调用记录不存在")
        if call.status not in (ToolCallStatus.RUNNING, ToolCallStatus.UNKNOWN):
            raise RunStateConflictError(f"调用状态 {call.status.value} 不能转成功")
        now = await db_now(session)
        result = step.result or {}
        call.status = ToolCallStatus.SUCCEEDED
        call.result_digest = _digest(result)
        call.result_summary = _bounded_preview(result)
        if step.receipt is not None:
            call.receipt = {**(call.receipt or {}), **step.receipt}
        call.error = None
        call.finished_at = now
        call.version += 1
        request = await session.get(
            GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
        )
        if request is not None:
            request.status = c.REQUEST_SUCCEEDED
        grant = await session.scalar(
            select(ApprovalGrant)
            .where(
                ApprovalGrant.call_id == call.call_id,
                ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
            )
            .with_for_update()
        )
        if grant is not None:
            grant.status = GrantStatus.CLOSED
            grant.closed_at = now
        await _close_effect_locked(
            session,
            run_id=run.run_id,
            call_id=call.call_id,
            status=EffectStatus.EXECUTED,
            chain_id=self.chain_id,
            principal_id=call.principal_id,
            reason="succeeded",
        )
        if call.tool in ("delete_document", "purge_run_data"):
            await self._tombstone_resources_locked(session, call=call, run=run, now=now)
        await _release_pins_locked(
            session,
            run_id=run.run_id,
            call_id=call.call_id,
            chain_id=self.chain_id,
            principal_id=call.principal_id,
            reason="succeeded",
        )
        wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
        if wf is not None:
            wf.phase = c.PHASE_DONE
            wf.block_reason = None
            wf.termination_reason = None
            wf.version += 1
        core.append_event(
            session,
            run,
            "tool_call_succeeded",
            {"call_id": str(call.call_id), "result_digest": call.result_digest},
        )
        await append_audit(
            session,
            chain_id=self.chain_id,
            event_type=c.AUDIT_EVENT_SUCCEEDED,
            principal_id=call.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            payload={
                "result_digest": call.result_digest,
                "tool": call.tool,
                "risk": str(call.risk),
            },
        )

    async def _tombstone_resources_locked(
        self, session: AsyncSession, *, call: ToolCall, run: Run, now: datetime
    ) -> None:
        """L3 删除成功后保留资源身份与墓碑，审计/锚点不随业务清理删除。"""
        pins = list(
            (
                await session.scalars(
                    select(GovernanceResourcePin).where(
                        GovernanceResourcePin.call_id == call.call_id,
                        GovernanceResourcePin.status == PinStatus.ACTIVE,
                    )
                )
            ).all()
        )
        for pin in pins:
            resource = await session.get(
                GovernanceResource,
                (pin.resource_kind, pin.resource_id),
                with_for_update=True,
            )
            if resource is None:  # pragma: no cover
                continue
            resource.status = ResourceStatus.DELETED
            resource.tombstoned_at = now
            await append_audit(
                session,
                chain_id=self.chain_id,
                event_type=c.AUDIT_EVENT_RESOURCE_DELETED,
                principal_id=call.principal_id,
                run_id=run.run_id,
                call_id=call.call_id,
                payload={
                    "resource_kind": pin.resource_kind,
                    "resource_id": pin.resource_id,
                    "resource_version": pin.resource_version,
                },
            )

    def _finalizer_unknown(
        self, *, call_id: uuid.UUID, reason: str
    ) -> Callable[[AsyncSession, Run, RunStep], Awaitable[None]]:
        async def finalize(session: AsyncSession, run: Run, step: RunStep) -> None:
            await self._unknown_locked(session, run=run, call_id=call_id, reason=reason)

        return finalize

    async def _unknown_locked(
        self, session: AsyncSession, *, run: Run, call_id: uuid.UUID, reason: str
    ) -> None:
        call = await session.get(ToolCall, call_id, with_for_update=True)
        if call is None:
            raise RunStateConflictError("治理调用记录不存在")
        if call.status in (ToolCallStatus.SUCCEEDED, ToolCallStatus.DENIED, ToolCallStatus.FAILED):
            raise RunStateConflictError(f"调用已终态（{call.status.value}），不能转 unknown")
        call.status = ToolCallStatus.UNKNOWN
        call.error = redact_value(reason)
        call.reconcile_attempts += 1
        call.version += 1
        request = await session.get(
            GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
        )
        if request is not None:
            request.status = c.REQUEST_UNKNOWN
        await _close_effect_locked(
            session,
            run_id=run.run_id,
            call_id=call.call_id,
            status=EffectStatus.UNKNOWN,
            chain_id=self.chain_id,
            principal_id=call.principal_id,
            reason=reason,
        )
        wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
        if wf is not None:
            wf.phase = c.PHASE_SUSPENDED
            wf.block_reason = "unconfirmed_calls"
            wf.version += 1
        core.append_event(
            session,
            run,
            "tool_call_unknown",
            {"call_id": str(call.call_id), "reason": reason},
        )
        await append_audit(
            session,
            chain_id=self.chain_id,
            event_type=c.AUDIT_EVENT_UNKNOWN,
            principal_id=call.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            payload={"reason": reason, "reconcile_attempts": call.reconcile_attempts},
        )

    def _finalizer_failed(
        self, *, call_id: uuid.UUID, error: str, confirmed_not_sent: bool
    ) -> Callable[[AsyncSession, Run, RunStep], Awaitable[None]]:
        async def finalize(session: AsyncSession, run: Run, step: RunStep) -> None:
            await self._failed_locked(
                session,
                run=run,
                call_id=call_id,
                error=error,
                confirmed_not_sent=confirmed_not_sent,
            )

        return finalize

    async def _failed_locked(
        self,
        session: AsyncSession,
        *,
        run: Run,
        call_id: uuid.UUID,
        error: str,
        confirmed_not_sent: bool,
    ) -> None:
        call = await session.get(ToolCall, call_id, with_for_update=True)
        if call is None:
            raise RunStateConflictError("治理调用记录不存在")
        if call.status in (ToolCallStatus.SUCCEEDED, ToolCallStatus.DENIED, ToolCallStatus.FAILED):
            raise RunStateConflictError(f"调用已终态（{call.status.value}），不能转失败")
        now = await db_now(session)
        call.status = ToolCallStatus.FAILED
        call.error = redact_value(error)
        call.finished_at = now
        call.version += 1
        request = await session.get(
            GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
        )
        if request is not None:
            request.status = c.REQUEST_FAILED
        grant = await session.scalar(
            select(ApprovalGrant)
            .where(
                ApprovalGrant.call_id == call.call_id,
                ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
            )
            .with_for_update()
        )
        if grant is not None:
            grant.status = GrantStatus.CLOSED
            grant.closed_at = now
        if confirmed_not_sent:
            await _close_effect_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                status=EffectStatus.NOT_EXECUTED,
                chain_id=self.chain_id,
                principal_id=call.principal_id,
                reason=error,
            )
            await _release_pins_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                chain_id=self.chain_id,
                principal_id=call.principal_id,
                reason=error,
            )
        else:
            await _close_effect_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                status=EffectStatus.UNKNOWN,
                chain_id=self.chain_id,
                principal_id=call.principal_id,
                reason=error,
            )
        wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
        if wf is not None:
            wf.phase = c.PHASE_DONE
            wf.block_reason = "tool_failed"
            wf.termination_reason = "tool_failed"
            wf.version += 1
        core.append_event(
            session,
            run,
            "tool_call_failed",
            {
                "call_id": str(call.call_id),
                "error": error,
                "confirmed_not_sent": confirmed_not_sent,
            },
        )
        await append_audit(
            session,
            chain_id=self.chain_id,
            event_type=c.AUDIT_EVENT_FAILED,
            principal_id=call.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            payload={"error": error, "confirmed_not_sent": confirmed_not_sent},
        )

    def _finalizer_denied(
        self, *, call_id: uuid.UUID | None, reason: str
    ) -> Callable[[AsyncSession, Run, RunStep], Awaitable[None]]:
        async def finalize(session: AsyncSession, run: Run, step: RunStep) -> None:
            if call_id is None:
                return
            call = await session.get(ToolCall, call_id, with_for_update=True)
            if call is None:
                return
            now = await db_now(session)
            call.status = ToolCallStatus.DENIED
            call.error = redact_value(reason)
            call.finished_at = now
            call.version += 1
            request = await session.get(
                GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
            )
            if request is not None:
                request.status = c.REQUEST_DENIED
            grant = await session.scalar(
                select(ApprovalGrant)
                .where(
                    ApprovalGrant.call_id == call.call_id,
                    ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
                )
                .with_for_update()
            )
            if grant is not None:
                grant.status = GrantStatus.INVALIDATED
                grant.closed_at = now
            await _close_effect_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                status=EffectStatus.NOT_EXECUTED,
                chain_id=self.chain_id,
                principal_id=call.principal_id,
                reason=reason,
            )
            await _release_pins_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                chain_id=self.chain_id,
                principal_id=call.principal_id,
                reason=reason,
            )
            wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
            if wf is not None:
                wf.phase = c.PHASE_DONE
                wf.block_reason = "governed_denied"
                wf.termination_reason = "governed_denied"
                wf.version += 1
            core.append_event(
                session, run, "tool_call_denied", {"call_id": str(call.call_id), "reason": reason}
            )
            await append_audit(
                session,
                chain_id=self.chain_id,
                event_type=c.AUDIT_EVENT_DENIED,
                principal_id=call.principal_id,
                run_id=run.run_id,
                call_id=call.call_id,
                payload={"reason": reason},
            )

        return finalize

    # ------------------------------------------------------------------
    # 结果分类 / 对账
    # ------------------------------------------------------------------

    async def execute_step(
        self,
        run: Run,
        step: RunStep,
        *,
        owner: core.LeaseOwner,
        lease_uncertain: asyncio.Event,
        max_attempts: int,
    ) -> None:
        call = await self._call_for_step_read(run.run_id, step.step_id)
        if call is None:
            await self.deny_step(
                run, step, owner=owner, reason="治理调用记录缺失", code="governed_state"
            )
            return
        # 已发送的调用先恢复/对账。政策变化不能把未知效果改为“未执行”，
        # 也不能释放其资源 pin；此分支只查询原回执，不发送原业务动作。
        if step.status is StepStatus.UNKNOWN:
            await self._reconcile_call(run, step, call, owner=owner)
            return
        if step.status is StepStatus.RUNNING:
            if await self._attempt_has_intent(run, step):
                await core.mark_step_unknown(
                    self.factory,
                    run.run_id,
                    step.step_id,
                    worker_instance=owner["worker_instance"],
                    fencing_token=owner["fencing_token"],
                    reason="发送意图已提交、结果未提交：保持待对账",
                    finalizer=self._finalizer_unknown(
                        call_id=call.call_id, reason="发送意图已提交、结果未提交"
                    ),
                )
                return
            await core.schedule_step_retry(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                error="接管恢复：无发送意图，确认未发送",
                confirmed_not_sent=True,
            )
            return
        if step.status is not StepStatus.PENDING:
            return

        spec, args = await self._spec_and_args(step)
        if (
            call.policy_version != self.registry.policy_version
            or call.schema_sha256 != spec.schema_sha256
        ):
            await self.deny_step(
                run,
                step,
                owner=owner,
                reason="工具/schema/政策版本已变化，旧治理动作停止",
                code="policy_version_changed",
            )
            return

        decision = await self.prepare_step(run, step, owner=owner, lease_uncertain=lease_uncertain)
        if decision == "reconcile":
            await self._reconcile_call(run, step, call, owner=owner)
            return
        if decision in ("suspended", "terminal"):
            return
        if lease_uncertain.is_set():
            raise core.LeaseLostError("heartbeat 连续失败，停止新发送")

        started = await core.start_step(
            self.factory,
            run.run_id,
            step.step_id,
            worker_instance=owner["worker_instance"],
            fencing_token=owner["fencing_token"],
        )
        fingerprint = request_fingerprint(
            run_id=str(run.run_id),
            logical_step_id=started.logical_step_id,
            operation=started.operation,
            canonical_args=started.canonical_args,
            canonicalization_version=started.canonicalization_version,
            canonical_args_sha256=started.canonical_args_sha256,
        )
        call_id = call.call_id
        ref = core.make_ref(started.step_id, started.attempt, uuid.uuid4().hex)
        worst_case = self.estimate_worst_case(started.canonical_args)
        try:
            state = await core.peek_budget_state(self.factory, run.run_id)
            if not state.can_reserve(worst_case):
                await self.deny_step(
                    run,
                    started,
                    owner=owner,
                    reason="预算预检未通过",
                    code="budget_exhausted",
                )
                return
            await core.reserve_budget(
                self.factory,
                run.run_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                ref=ref,
                reservations=worst_case,
                detail={"call_id": str(call_id), "bound": "worst_case"},
            )
        except Exception as exc:  # noqa: BLE001 - 预算竞争失败不发送
            await core.fail_step(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                error=f"预算预留失败：{exc}",
                confirmed_not_sent=True,
                reason_code="budget_exhausted",
                finalizer=self._finalizer_failed(
                    call_id=call_id, error=f"预算预留失败：{exc}", confirmed_not_sent=True
                ),
            )
            return

        try:
            await core.record_dispatch_intent(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                attempt=started.attempt,
                ref=ref,
                request_fingerprint={"sha256": fingerprint, "operation": started.operation},
                finalizer=self._finalizer_dispatch(
                    call_id=call_id, ref=ref, fingerprint=fingerprint
                ),
            )
        except core.LeaseLostError:
            raise
        except Exception as exc:  # noqa: BLE001 - 许可/权限失败：确认未发送，释放并拒绝
            await core.deny_step(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason=f"发送前授权复核失败：{exc}",
                reason_code="authorization_denied",
                confirmed_not_sent=True,
                finalizer=self._finalizer_denied(call_id=call_id, reason=str(exc)),
            )
            return

        if lease_uncertain.is_set():
            raise core.LeaseLostError("heartbeat 连续失败，停止新发送")
        try:
            result = await self.client.call_tool(
                spec.name,
                args,
                request_fingerprint=fingerprint,
                call_id=str(call_id),
            )
        except McpNotSentError as exc:
            await core.fail_step(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                error=str(exc),
                confirmed_not_sent=True,
                finalizer=self._finalizer_failed(
                    call_id=call_id, error=str(exc), confirmed_not_sent=True
                ),
            )
            return
        except (TimeoutError, McpError, OSError) as exc:
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason=f"外部调用结果/回执不可确认：{type(exc).__name__}",
                finalizer=self._finalizer_unknown(
                    call_id=call_id, reason=f"外部调用结果不可确认：{type(exc).__name__}"
                ),
            )
            return

        if result.is_error:
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="外部动作返回错误；无最终未执行证明，保持待对账",
                finalizer=self._finalizer_unknown(
                    call_id=call_id, reason="外部动作返回错误，保持待对账"
                ),
            )
            return
        try:
            output = _verified_output(
                result.structured, tool=spec.name, fingerprint=fingerprint, call_id=call_id
            )
        except Exception:  # noqa: BLE001 - 结构不合契约也是“已发送、结果不可用”
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="工具结果 schema 校验失败，保持待对账",
                finalizer=self._finalizer_unknown(
                    call_id=call_id, reason="工具结果 schema 校验失败"
                ),
            )
            return
        usage = {
            BudgetDimension.TOKENS: Decimal(output.usage.tokens),
            BudgetDimension.TOOL_CALLS: Decimal(output.usage.tool_calls),
        }
        try:
            await core.settle_and_succeed(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                ref=ref,
                usage=usage,
                result=output.result,
                receipt={
                    "call_id": str(call_id),
                    "request_fingerprint": fingerprint,
                    **output.receipt,
                },
                detail={
                    "call_id": str(call_id),
                    "tool": spec.name,
                    "usage_schema_version": "mcp-fake-v1",
                },
                finalizer=self._finalizer_success(call_id=call_id),
            )
        except Exception as exc:  # noqa: BLE001 - 结算异常保持 unknown 对账
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason=f"结算异常，保持待对账：{exc}",
                finalizer=self._finalizer_unknown(
                    call_id=call_id, reason=f"结算异常：{type(exc).__name__}"
                ),
            )

    async def _attempt_has_intent(self, run: Run, step: RunStep) -> bool:
        from app.runs.repository import _attempt_has_intent

        async with self.factory() as session:
            return await _attempt_has_intent(session, run.run_id, step.step_id, step.attempt)

    async def _reconcile_call(
        self,
        run: Run,
        step: RunStep,
        call: ToolCall,
        *,
        owner: core.LeaseOwner,
    ) -> None:
        """只按原请求指纹查询回执；查不到/无查询能力保持 unknown，不重发。"""
        if call.reconcile_attempts >= _MAX_RECONCILE_ATTEMPTS:
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="对账次数达到上限，仍待人工核对",
                finalizer=self._finalizer_unknown(call_id=call.call_id, reason="对账次数达到上限"),
            )
            return
        try:
            receipt = await self.client.call_tool(
                "get_tool_receipt",
                {
                    "request_fingerprint": call.action_fingerprint,
                    "call_id": str(call.call_id),
                },
                request_fingerprint=call.action_fingerprint,
                call_id=str(call.call_id),
            )
            if receipt.is_error:
                raise McpError("回执查询返回错误，不能结算")
            output = _verified_output(
                receipt.structured,
                tool="get_tool_receipt",
                fingerprint=call.action_fingerprint,
                call_id=call.call_id,
            )
            body = output.result
            if isinstance(body, dict):
                if body.get("request_fingerprint") != call.action_fingerprint:
                    raise McpError("回执指纹与待对账动作不一致")
                receipt_body = body.get("receipt")
                if (
                    not isinstance(receipt_body, dict)
                    or receipt_body.get("call_id") != str(call.call_id)
                    or receipt_body.get("request_fingerprint") != call.action_fingerprint
                ):
                    raise McpError("回执 call_id 与待对账调用不一致")
        except Exception:  # noqa: BLE001 - 无对账能力即保持 unknown
            body = None
        if (
            not isinstance(body, dict)
            or body.get("found") is not True
            or body.get("is_error") is not False
            or not isinstance(body.get("original_result"), dict)
            or not isinstance(body.get("usage"), dict)
        ):
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="供应商回执未找到或不可核实，保持 unknown",
                finalizer=self._finalizer_unknown(
                    call_id=call.call_id, reason="回执未找到或不可核实"
                ),
            )
            return
        try:
            measured = ToolUsage.model_validate(body["usage"])
            usage = {
                BudgetDimension.TOKENS: Decimal(measured.tokens),
                BudgetDimension.TOOL_CALLS: Decimal(measured.tool_calls),
            }
        except (KeyError, TypeError, ValueError):
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="回执用量不完整，保持待对账（不能当 0）",
                finalizer=self._finalizer_unknown(call_id=call.call_id, reason="回执用量不完整"),
            )
            return
        ref = str((call.receipt or {}).get("ref") or "")
        if not ref:
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="缺少原预留引用，无法结算，保持待对账",
                finalizer=self._finalizer_unknown(call_id=call.call_id, reason="缺少原预留引用"),
            )
            return
        try:
            await core.settle_and_succeed(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                ref=ref,
                usage=usage,
                result=dict(body["original_result"]),
                receipt={
                    "call_id": str(call.call_id),
                    "request_fingerprint": call.action_fingerprint,
                    "source": "mcp_receipt_lookup",
                },
                detail={
                    "call_id": str(call.call_id),
                    "source": "mcp_receipt_lookup",
                    "usage_schema_version": "mcp-fake-v1",
                },
                finalizer=self._finalizer_success(call_id=call.call_id),
            )
        except Exception:  # noqa: BLE001 - 结算失败保持 unknown
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason="回执结算失败，保持待核对",
                finalizer=self._finalizer_unknown(call_id=call.call_id, reason="回执结算失败"),
            )

    @staticmethod
    def estimate_worst_case(canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        """假 MCP 工具当前只计一次工具调用；token 上界为 0（不是缺省 1000）。"""
        return {
            BudgetDimension.TOKENS: Decimal(0),
            BudgetDimension.TOOL_CALLS: Decimal(1),
        }


class GovernedToolAction:
    """P4 动作：`p6.tool@1`。执行边界仍由 ActionExecutor/lease 控制。"""

    operation = c.GOVERNED_OPERATION
    safe_replay = False
    risk_level = "governed"

    def __init__(self, gateway: Gateway) -> None:
        self.gateway = gateway

    def validate_args(self, canonical_args: dict[str, Any]) -> tuple[ToolSpec, dict[str, Any]]:
        tool = canonical_args.get("tool")
        tool_input = canonical_args.get("input")
        if not isinstance(tool, str) or not isinstance(tool_input, dict):
            raise ValidationError("治理动作缺少 tool/input")
        spec = self.gateway.registry.get(tool)
        parsed = spec.validate_input(tool_input)
        return spec, parsed.model_dump(mode="json")

    def estimate_worst_case(self, canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        self.validate_args(canonical_args)
        return self.gateway.estimate_worst_case(canonical_args)

    async def execute(
        self,
        *,
        canonical_args: dict[str, Any],
        fingerprint: str,
        provider: FakeProvider,
        inject: dict[str, Any] | None = None,
    ) -> ActionOutcome:
        raise core.InvalidTransitionError("治理动作必须通过步骤执行器调用")

    async def execute_step(
        self,
        factory: core.Factory,
        run: Run,
        step: RunStep,
        *,
        worker_instance: str,
        fencing_token: int,
        lease_uncertain: asyncio.Event,
    ) -> None:
        owner: core.LeaseOwner = {
            "worker_instance": worker_instance,
            "fencing_token": fencing_token,
        }
        await self.gateway.execute_step(
            run, step, owner=owner, lease_uncertain=lease_uncertain, max_attempts=3
        )


__all__ = ["Gateway", "GovernedToolAction"]

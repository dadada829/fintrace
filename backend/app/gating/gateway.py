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
from app.db.models.workflow import RunState, RunWorkflow
from app.errors import (
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    UnauthorizedError,
    ValidationError,
)
from app.gating import constants as c
from app.gating.identity import Permission, Principal, load_current_principal
from app.gating.receipt_query import query_receipt
from app.gating.receipt_query import verified_output as _verified_output
from app.gating.repository import (
    GovernedRequestResult,
    _close_effect_locked,
    _release_pins_locked,
    append_audit,
    create_governed_request,
    db_now,
    register_governed_step_locked,
)
from app.gating.results import (
    load_result,
    minimal_receipt,
    prepare_result,
    result_digest,
    safe_value,
    save_prepared,
)
from app.mcp.client import (
    McpClientPool,
    McpError,
    McpNotSentError,
    McpRegistryMismatch,
)
from app.mcp.types import ToolRegistry, ToolSpec, ToolUsage
from app.observability.redaction import redact_value
from app.runs import repository as core
from app.runs.actions import ActionOutcome, request_fingerprint
from app.runs.canonical import verify_canonical_args
from app.runs.crash_hook import crash
from app.runs.fake_provider import FakeProvider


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
        report_manifest: dict[str, Any] | None = None,
    ) -> None:
        self.factory = factory
        self.registry = registry
        self.client = client
        self.chain_id = chain_id
        self.approval_ttl_s = approval_ttl_s
        self.grant_ttl_s = grant_ttl_s
        self.call_deadline_s = call_deadline_s
        self.max_renewals = max_renewals
        self.report_manifest = report_manifest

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
        step_id: uuid.UUID | None = None,
        owner: core.LeaseOwner | None = None,
    ) -> GovernedRequestResult:
        """业务流程工具绑定当前冻结步骤；非业务的旧派生入口保持兼容。"""
        if step_id is not None:
            if owner is None:
                raise ForbiddenError("流程工具登记必须持有当前 lease")
            return await self.register_workflow_step(
                run_id,
                step_id,
                owner=owner,
                principal=principal,
                expected_tool=tool,
                expected_input=tool_input,
                create_request_id=create_request_id,
                namespace=namespace,
            )
        async with self.factory() as session:
            parent = await session.get(Run, run_id)
            if parent is None:
                raise NotFoundError("来源 run 不存在")
            if parent.principal_id != principal.principal_id:
                raise NotFoundError("来源 run 不存在")
            if parent.kind == "due_diligence":
                raise ValidationError("业务流程工具必须绑定冻结步骤，禁止派生子 run 绕过挂起")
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

    async def register_workflow_step(
        self,
        run_id: uuid.UUID,
        step_id: uuid.UUID,
        *,
        owner: core.LeaseOwner,
        principal: Principal | None = None,
        expected_tool: str | None = None,
        expected_input: dict[str, Any] | None = None,
        create_request_id: uuid.UUID | None = None,
        namespace: str | None = None,
    ) -> GovernedRequestResult:
        """只为当前串行组的冻结工具步骤登记意图；等待与预算留在来源 run。"""
        from app.workflow.domain import Phase

        async with self.factory() as session:
            run = await core.lock_run(session, run_id, **owner)
            context = run.execution_config.get("workflow_governance")
            if run.kind != "due_diligence" or not context or run.principal_id is None:
                raise ForbiddenError("来源流程未冻结治理身份及工具计划")
            if principal is not None and run.principal_id != principal.principal_id:
                raise NotFoundError("来源 run 不存在")
            if run.cancel_requested_at is not None or run.consumption_stopped:
                raise RunStateConflictError("来源流程已取消或停止消耗")
            if run.status in core.TERMINAL_RUN:
                raise RunStateConflictError("来源流程已终结")
            if run.execution_config.get("report_export") is not None:
                # 首次登记先按主体排序锁报告授权。若先锁请求者，再锁另一位
                # 签核者，会与签核/撤权事务形成反向锁序；既有调用恢复不重签核。
                probe = await session.get(RunStep, step_id)
                if probe is None or probe.run_id != run_id:
                    raise RunStateConflictError("来源工具步骤不存在")
                if await self._call_for_step(session, run, probe, lock=False) is None:
                    from app.gating.report_execution import admit_report

                    report_spec, report_args = await self._spec_and_args(probe)
                    if report_spec.capability_family == "reports.local-export":
                        await admit_report(session, run.principal_id, report_args)
            principal = await load_current_principal(
                session,
                run.principal_id,
                required_authorization_version=context["authorization_version"],
                required_permissions=(Permission.SUBMIT_INTENT,),
            )
            wf = await session.get(RunWorkflow, run_id, with_for_update=True)
            state = await session.get(RunState, (run_id, wf.current_state_id)) if wf else None
            if (
                wf is None
                or state is None
                or state.group_manifest is None
                or state.group_manifest["member_ids"] != [str(step_id)]
                or wf.phase not in (Phase.EXECUTE, Phase.SUSPENDED)
            ):
                raise RunStateConflictError("工具不属于当前串行执行组")
            step = await session.get(RunStep, step_id)
            if step is None or step.run_id != run_id or step.operation != c.GOVERNED_OPERATION:
                raise RunStateConflictError("来源工具步骤不存在")
            spec, args = await self._spec_and_args(step)
            if expected_tool is not None:
                normalized = spec.validate_input(expected_input or {}).model_dump(mode="json")
                if spec.name != expected_tool or args != normalized:
                    raise RunStateConflictError("工具意图与冻结步骤不一致")
            identity = uuid.uuid5(step_id, "governed-intent")
            if create_request_id is not None and create_request_id != identity:
                raise ValidationError("流程意图请求 ID 必须由稳定步骤身份派生")
            scope = context["namespace"]
            if namespace is not None and namespace != scope:
                raise ValidationError("流程意图命名空间与冻结值不一致")
            call = await self._call_for_step(session, run, step)
            if call is None:
                if wf.phase != Phase.EXECUTE or step.status is not StepStatus.PENDING:
                    raise RunStateConflictError("只有当前待执行工具可以首次登记")
                if context["policy_version"] != self.registry.policy_version:
                    raise ForbiddenError("冻结工具政策版本已变化")
                await register_governed_step_locked(
                    session,
                    run,
                    step,
                    registry=self.registry,
                    principal=principal,
                    namespace=scope,
                    create_request_id=identity,
                    authority_run_id=None,
                    budget_limits=run.budget_limits,
                    chain_id=self.chain_id,
                    approval_ttl_s=context["approval_ttl_s"],
                    call_deadline_s=context["call_deadline_s"],
                    max_pending_approvals=context["max_pending_approvals"],
                )
                await session.flush()
                call = await self._call_for_step(session, run, step)
            if call is None:
                raise RunStateConflictError("流程意图登记后不可见")
            request = await session.get(
                GovernanceRequest, (call.request_namespace, call.request_id)
            )
            if request is None:
                raise RunStateConflictError("流程意图缺少请求记录")
            approval = await session.scalar(
                select(Approval)
                .where(Approval.call_id == call.call_id)
                .order_by(Approval.generation.desc())
                .limit(1)
            )
            await session.commit()
            return GovernedRequestResult(run=run, request=request, call=call, approval=approval)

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

    async def _check_start_locked(self, session: AsyncSession, run: Run, step: RunStep) -> None:
        """续批与领取以同一 run 锁仲裁，旧 prepare 不能启动新一代待批步骤。"""
        from app.workflow.domain import Phase

        wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
        if wf is None or wf.phase not in (c.PHASE_PENDING, Phase.EXECUTE):
            raise core.InvalidTransitionError("治理流程已暂停/结束，重新检查审批后再领取")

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
        self,
        *,
        call_id: uuid.UUID,
        ref: str,
        fingerprint: str,
        report_request_sha: str | None = None,
    ) -> Callable[[AsyncSession, Run, RunStep], Awaitable[None]]:
        async def finalize(session: AsyncSession, run: Run, step: RunStep) -> None:
            await self._dispatch_locked(
                session, run=run, step=step, call_id=call_id, ref=ref, fingerprint=fingerprint
            )
            if report_request_sha is not None:
                call = await session.get(ToolCall, call_id)
                if call is None:
                    raise ForbiddenError("报告调用不存在")
                call.receipt = {**(call.receipt or {}), "report_request_sha256": report_request_sha}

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

    def _report_prelock(self, call_id: uuid.UUID) -> Callable[[AsyncSession, Run], Awaitable[None]]:
        async def lock(session: AsyncSession, run: Run) -> None:
            from app.gating.report_execution import lock_bound_call

            call = await session.get(ToolCall, call_id)
            if call is None or call.run_id != run.run_id:
                raise ForbiddenError("报告调用归属不一致")
            await lock_bound_call(session, call)

        return lock

    async def _settle_report_rejected(
        self,
        run: Run,
        step: RunStep,
        call: ToolCall,
        *,
        owner: core.LeaseOwner,
        ref: str,
        usage: dict[BudgetDimension, Decimal],
        result: dict[str, Any],
        receipt: dict[str, Any],
    ) -> None:
        reason = "local_report_rejected:" + str(result["reason"])

        async def finalize(session: AsyncSession, locked: Run, locked_step: RunStep) -> None:
            await self._failed_locked(
                session,
                run=locked,
                call_id=call.call_id,
                error=reason,
                confirmed_not_sent=False,
                confirmed_not_executed=True,
            )
            current = await session.get(ToolCall, call.call_id)
            if current is None:
                raise ForbiddenError("报告调用不存在")
            current.result_summary = result
            current.result_digest = result_digest(result)
            current.receipt = {**(current.receipt or {}), **minimal_receipt(receipt)}
            await append_audit(
                session,
                chain_id=self.chain_id,
                event_type="report.export_rejected",
                run_id=locked.run_id,
                call_id=call.call_id,
                principal_id=call.principal_id,
                payload=result,
            )

        await core.settle_and_finish(
            self.factory,
            run.run_id,
            step.step_id,
            **owner,
            ref=ref,
            usage=usage,
            result=result,
            receipt=receipt,
            detail={"tool": "export_report", "usage_schema_version": "local-report-v1"},
            finalizer=finalize,
            terminal_status=StepStatus.FAILED,
            terminal_error=reason,
        )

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
        result = await load_result(session, run.run_id, step.step_id, step.result or {})
        prepared = prepare_result(run.run_id, step.step_id, result)
        step.result = prepared.projection
        await save_prepared(session, prepared)
        call.status = ToolCallStatus.SUCCEEDED
        call.result_digest = result_digest(safe_value(result))
        call.result_summary = prepared.projection
        if step.receipt is not None:
            call.receipt = {**(call.receipt or {}), **minimal_receipt(step.receipt)}
            if step.receipt.get("source") == "mcp_receipt_lookup":
                call.receipt["source"] = "mcp_receipt_lookup"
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
            if run.kind == "due_diligence":
                if wf.phase == c.PHASE_SUSPENDED:
                    if wf.resume_phase != "state_executor":
                        raise RunStateConflictError("来源流程缺少有效恢复阶段")
                    wf.phase, wf.resume_phase = wf.resume_phase, None
            else:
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
            if run.kind == "due_diligence" and wf.phase != c.PHASE_SUSPENDED:
                wf.resume_phase = wf.phase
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
        confirmed_not_executed: bool = False,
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
        if confirmed_not_sent or confirmed_not_executed:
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
                **({"confirmed_not_executed": True} if confirmed_not_executed else {}),
            },
        )
        await append_audit(
            session,
            chain_id=self.chain_id,
            event_type=c.AUDIT_EVENT_FAILED,
            principal_id=call.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            payload={
                "error": error,
                "confirmed_not_sent": confirmed_not_sent,
                **({"confirmed_not_executed": True} if confirmed_not_executed else {}),
            },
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
                # 业务流程由其控制器收敛 failed/canceled；提前 done 会遗留 running run。
                wf.phase = (
                    (wf.resume_phase or "state_executor")
                    if run.kind == "due_diligence"
                    else c.PHASE_DONE
                )
                wf.resume_phase = None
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
        if call is None and run.kind == "due_diligence":
            try:
                registered = await self.register_workflow_step(
                    run.run_id, step.step_id, owner=owner
                )
                call = registered.call
            except (
                ForbiddenError,
                UnauthorizedError,
                ValidationError,
                RunStateConflictError,
            ) as exc:
                await self.deny_step(run, step, owner=owner, reason=str(exc), code="governed_state")
                return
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

        report_wire = None
        report_request_sha = None
        if spec.capability_family == "reports.local-export":
            from app.gating.report_execution import prepare_wire
            from app.mcp.report_types import request_sha256

            try:
                async with self.factory() as session:
                    report_wire = await prepare_wire(session, call, step, run)
                report_request_sha = request_sha256(
                    report_wire, str(call.call_id), call.action_fingerprint
                )
            except Exception as exc:  # noqa: BLE001 - 正文/底层异常不进入治理日志
                await self.deny_step(
                    run,
                    step,
                    owner=owner,
                    reason="报告装配未通过：" + type(exc).__name__,
                    code="report_invalid",
                )
                return
        started = await core.start_step(
            self.factory,
            run.run_id,
            step.step_id,
            worker_instance=owner["worker_instance"],
            fencing_token=owner["fencing_token"],
            precondition=self._check_start_locked,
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
                    call_id=call_id,
                    ref=ref,
                    fingerprint=fingerprint,
                    report_request_sha=report_request_sha,
                ),
                **(
                    {"before_step": self._report_prelock(call_id)}
                    if report_wire is not None
                    else {}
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
        crash(
            "P6_before_send",
            run_id=str(run.run_id),
            step_id=str(started.step_id),
            call_id=str(call_id),
            stage=spec.name,
            fingerprint=fingerprint,
        )
        try:
            result = await self.client.call_tool(
                spec.name,
                report_wire.model_dump(mode="json") if report_wire is not None else args,
                request_fingerprint=fingerprint,
                call_id=str(call_id),
            )
            crash(
                "P6_after_response",
                run_id=str(run.run_id),
                step_id=str(started.step_id),
                call_id=str(call_id),
                stage=spec.name,
                fingerprint=fingerprint,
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
            if report_wire is not None:
                from app.gating.report_execution import verified_result

                verified_result(
                    output.result, call=call, step=started, run=run, request_sha=report_request_sha
                )
                if output.usage.tokens != 0 or output.usage.tool_calls != 1:
                    raise McpError("本地报告用量与冻结能力不一致")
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
            if report_wire is not None and output.result["outcome"] == "rejected_not_executed":
                await self._settle_report_rejected(
                    run,
                    started,
                    call,
                    owner=owner,
                    ref=ref,
                    usage=usage,
                    result=output.result,
                    receipt=output.receipt,
                )
                return
            await core.settle_and_succeed(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                ref=ref,
                usage=usage,
                result=safe_value(output.result),
                receipt={
                    "call_id": str(call_id),
                    "request_fingerprint": fingerprint,
                    **minimal_receipt(output.receipt),
                },
                detail={
                    "call_id": str(call_id),
                    "tool": spec.name,
                    "usage_schema_version": (
                        "local-report-v1" if report_wire is not None else "mcp-fake-v1"
                    ),
                },
                finalizer=self._finalizer_success(call_id=call_id),
            )
            crash(
                "P6_after_commit",
                run_id=str(run.run_id),
                step_id=str(started.step_id),
                call_id=str(call_id),
                stage=spec.name,
                fingerprint=fingerprint,
            )
        except Exception as exc:  # noqa: BLE001 - 结算异常保持 unknown 对账
            await core.mark_step_unknown(
                self.factory,
                run.run_id,
                started.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason=f"结算异常，保持待对账：{type(exc).__name__}",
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
        if (
            call.capability_family == "reports.local-export"
            and self.report_manifest != run.execution_config.get("report_export")
        ):
            await core.record_recovery_blocked(
                self.factory,
                run.run_id,
                step.step_id,
                **owner,
                reason="报告部署清单已变化，不向异源执行端查询或重发",
                finalizer=self._finalizer_unknown(call_id=call.call_id, reason="报告部署清单变化"),
            )
            return
        failure_reason = "供应商回执未找到或不可核实，保持 unknown"
        try:
            body = await query_receipt(
                self.factory,
                registry=self.registry,
                client=self.client,
                chain_id=self.chain_id,
                run=run,
                step=step,
                call=call,
                owner=owner,
            )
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
        except Exception as exc:  # noqa: BLE001 - 无对账能力即保持 unknown
            failure_reason = f"回执查询受阻：{type(exc).__name__}"
            body = None
        if (
            not isinstance(body, dict)
            or body.get("found") is not True
            or body.get("is_error") is not False
            or not isinstance(body.get("original_result"), dict)
            or not isinstance(body.get("usage"), dict)
        ):
            await core.record_recovery_blocked(
                self.factory,
                run.run_id,
                step.step_id,
                worker_instance=owner["worker_instance"],
                fencing_token=owner["fencing_token"],
                reason=failure_reason,
                finalizer=self._finalizer_unknown(call_id=call.call_id, reason=failure_reason),
            )
            return
        try:
            if call.capability_family == "reports.local-export":
                from app.gating.report_execution import verified_result

                verified_result(body["original_result"], call=call, step=step, run=run)
            measured = ToolUsage.model_validate(body["usage"])
            if call.capability_family == "reports.local-export" and (
                measured.tokens != 0 or measured.tool_calls != 1
            ):
                raise ValueError("本地报告原调用用量不一致")
            usage = {
                BudgetDimension.TOKENS: Decimal(measured.tokens),
                BudgetDimension.TOOL_CALLS: Decimal(measured.tool_calls),
            }
        except (KeyError, TypeError, ValueError, RunStateConflictError):
            await core.record_recovery_blocked(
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
            await core.record_recovery_blocked(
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
            async with self.factory() as session:
                latest = await session.get(RunStep, step.step_id)
                query_receipts = dict(latest.receipt or {}) if latest is not None else {}
            if (
                call.capability_family == "reports.local-export"
                and body["original_result"]["outcome"] == "rejected_not_executed"
            ):
                await self._settle_report_rejected(
                    run,
                    step,
                    call,
                    owner=owner,
                    ref=ref,
                    usage=usage,
                    result=body["original_result"],
                    receipt={
                        **query_receipts,
                        "call_id": str(call.call_id),
                        "request_fingerprint": call.action_fingerprint,
                        "source": "mcp_receipt_lookup",
                    },
                )
                return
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
                    **query_receipts,
                    "call_id": str(call.call_id),
                    "request_fingerprint": call.action_fingerprint,
                    "source": "mcp_receipt_lookup",
                },
                detail={
                    "call_id": str(call.call_id),
                    "source": "mcp_receipt_lookup",
                    "usage_schema_version": (
                        "local-report-v1"
                        if call.capability_family == "reports.local-export"
                        else "mcp-fake-v1"
                    ),
                },
                finalizer=self._finalizer_success(call_id=call.call_id),
            )
        except Exception:  # noqa: BLE001 - 结算失败保持 unknown
            await core.record_recovery_blocked(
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

    def __init__(self, gateway: Gateway, *, execution_fingerprint: str | None = None) -> None:
        self.gateway = gateway
        if execution_fingerprint is not None:
            self.execution_fingerprint = execution_fingerprint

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

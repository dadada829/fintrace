"""P6 审批决策、许可续批、到期扫描与人工对账（ADR-0057 D4/D6/D7）。

这里把三类事实分开，不能用其中一个冒充另一个：

- **审批决定的终态**（approvals.status）不可改写；
- **许可是否还能发送**（approval_grants.status / expires_at）可以失效；
- **外部动作是否已经发生**（tool_calls.status / 效果占位）只能通过回执或
  机器可核实的最终“未执行”证明改变。

到期扫描不依赖浏览器/SSE/worker 是否在线；严格以 PostgreSQL 时间为界。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import Select, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import (
    Approval,
    ApprovalGrant,
    ApprovalStatus,
    EffectStatus,
    GovernancePrincipal,
    GovernanceReconciliation,
    GovernanceRequest,
    GrantStatus,
    RiskLevel,
    RunDenial,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.runs import Run, RunStatus, RunStep, StepStatus
from app.db.models.workflow import RunWorkflow
from app.errors import (
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    UnauthorizedError,
    ValidationError,
)
from app.gating import constants as c
from app.gating.identity import Permission, Principal
from app.gating.repository import (
    _close_effect_locked,
    _release_pins_locked,
    append_audit,
    db_now,
    ensure_chain,
)
from app.observability.redaction import redact_value
from app.runs import repository as core

_MAX_CANDIDATES = 100


@dataclass(frozen=True)
class ApprovalView:
    approval: Approval
    call: ToolCall
    grant: ApprovalGrant | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "approval_id": str(self.approval.approval_id),
            "run_id": str(self.approval.run_id),
            "call_id": str(self.approval.call_id),
            "status": self.approval.status.value,
            "tool": self.approval.tool,
            "risk": self.approval.risk.value,
            "generation": self.approval.generation,
            "intent_sha256": self.approval.intent_sha256,
            "impact_summary": self.approval.impact_summary,
            "resource_scope": self.approval.resource_scope,
            "target_scope": self.approval.target_scope,
            "budget_scope": self.approval.budget_scope,
            "expires_at": self.approval.expires_at.isoformat(),
            "expected_version": self.approval.expected_version,
            "renewal_count": self.approval.renewal_count,
            "decided_by": self.approval.decided_by,
            "decided_at": self.approval.decided_at.isoformat()
            if self.approval.decided_at
            else None,
            "reason": self.approval.reason,
            "grant": (
                {
                    "grant_id": str(self.grant.grant_id),
                    "status": self.grant.status.value,
                    "expires_at": self.grant.expires_at.isoformat(),
                    "attempts": self.grant.attempts,
                }
                if self.grant is not None
                else None
            ),
        }


async def _lock_approval_rows(
    session: AsyncSession,
    approval_id: uuid.UUID,
    *,
    report_approver: Principal | None = None,
) -> tuple[Approval, ToolCall, Run, RunWorkflow, RunStep, ApprovalGrant | None]:
    probe = await session.get(Approval, approval_id)
    if probe is None:
        raise NotFoundError("审批不存在")
    call_probe = await session.get(ToolCall, probe.call_id)
    if call_probe is None:  # pragma: no cover - FK 保证
        raise NotFoundError("工具调用不存在")
    run = await session.get(Run, probe.run_id, with_for_update=True, populate_existing=True)
    if run is None:
        raise NotFoundError("任务不存在")
    wf = await session.get(RunWorkflow, probe.run_id, with_for_update=True, populate_existing=True)
    if wf is None:
        raise RunStateConflictError("治理工作流进度不存在")
    if report_approver is not None:
        from app.gating.report_execution import lock_bound_call

        await lock_bound_call(session, call_probe, approver=report_approver)
    step = await session.get(
        RunStep, call_probe.step_id, with_for_update=True, populate_existing=True
    )
    if step is None:  # pragma: no cover
        raise NotFoundError("步骤不存在")
    call = await session.get(ToolCall, probe.call_id, with_for_update=True, populate_existing=True)
    if call is None:  # pragma: no cover
        raise NotFoundError("工具调用不存在")
    approval = await session.get(
        Approval, approval_id, with_for_update=True, populate_existing=True
    )
    if approval is None:  # pragma: no cover
        raise NotFoundError("审批不存在")
    grant = await session.scalar(
        select(ApprovalGrant)
        .where(
            ApprovalGrant.call_id == call.call_id,
            ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return approval, call, run, wf, step, grant


async def _lock_call_rows(
    session: AsyncSession, call_id: uuid.UUID
) -> tuple[ToolCall, Run, RunWorkflow, RunStep, Approval | None, ApprovalGrant | None]:
    call_probe = await session.get(ToolCall, call_id)
    if call_probe is None:
        raise NotFoundError("工具调用不存在")
    run = await session.get(Run, call_probe.run_id, with_for_update=True, populate_existing=True)
    if run is None:  # pragma: no cover
        raise NotFoundError("任务不存在")
    wf = await session.get(
        RunWorkflow, call_probe.run_id, with_for_update=True, populate_existing=True
    )
    if wf is None:  # pragma: no cover
        raise RunStateConflictError("治理工作流进度不存在")
    step = await session.get(
        RunStep, call_probe.step_id, with_for_update=True, populate_existing=True
    )
    if step is None:  # pragma: no cover
        raise NotFoundError("步骤不存在")
    call = await session.get(ToolCall, call_id, with_for_update=True, populate_existing=True)
    if call is None:  # pragma: no cover
        raise NotFoundError("工具调用不存在")
    approval = await session.scalar(
        select(Approval)
        .where(Approval.call_id == call.call_id)
        .order_by(Approval.generation.desc())
        .limit(1)
        .with_for_update()
    )
    grant = await session.scalar(
        select(ApprovalGrant)
        .where(
            ApprovalGrant.call_id == call.call_id,
            ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
        )
        .with_for_update()
    )
    return call, run, wf, step, approval, grant


async def _check_principal_locked(
    session: AsyncSession,
    principal_id: str,
    *,
    expected_authorization_version: int | None,
    required: tuple[Permission, ...],
) -> GovernancePrincipal:
    row = await session.get(
        GovernancePrincipal, principal_id, with_for_update=True, populate_existing=True
    )
    if row is None or not row.enabled:
        raise UnauthorizedError("主体已禁用或不存在")
    permissions = {str(value) for value in (row.permissions or [])}
    missing = [str(permission) for permission in required if str(permission) not in permissions]
    if missing:
        raise ForbiddenError("主体缺少所需权限", details={"missing_permissions": missing})
    if (
        expected_authorization_version is not None
        and int(row.authorization_version) != expected_authorization_version
    ):
        raise ForbiddenError(
            "主体授权版本已变化，停止新的发送/决策",
            details={
                "expected": expected_authorization_version,
                "actual": int(row.authorization_version),
            },
        )
    return row


async def _upsert_denial_locked(
    session: AsyncSession,
    *,
    run: Run,
    call: ToolCall,
    approval: Approval | None,
    reason: str,
) -> None:
    authority = run.authority_run_id or run.run_id
    await session.execute(
        pg_insert(RunDenial)
        .values(
            authority_run_id=authority,
            capability_family=call.capability_family,
            denied_run_id=run.run_id,
            approval_id=approval.approval_id if approval else None,
            intent_sha256=call.intent_sha256,
            reason=reason,
        )
        .on_conflict_do_nothing(index_elements=["authority_run_id", "capability_family"])
    )


async def _close_call_denied_locked(
    session: AsyncSession,
    *,
    run: Run,
    wf: RunWorkflow,
    step: RunStep,
    call: ToolCall,
    approval: Approval | None,
    grant: ApprovalGrant | None,
    chain_id: str,
    principal_id: str | None,
    reason: str,
    request_status: str,
    explicit: bool,
    decider: Principal | None = None,
    decision_request_id: uuid.UUID | None = None,
) -> None:
    now = await db_now(session)
    if call.status in (ToolCallStatus.SUCCEEDED, ToolCallStatus.FAILED):
        raise RunStateConflictError("工具调用已终态，不能再拒绝/过期")
    if call.status is ToolCallStatus.UNKNOWN:
        raise RunStateConflictError("工具调用结果未知：没有最终未执行证明不能拒绝/过期")
    if step.status is StepStatus.SUCCEEDED:
        raise RunStateConflictError("步骤已成功，不能拒绝/过期")
    if grant is not None and grant.status is GrantStatus.BOUND:
        raise RunStateConflictError("许可已绑定发送尝试：到期/拒绝不能当作未执行")

    if approval is not None:
        if explicit:
            if approval.status is not ApprovalStatus.PENDING:
                raise RunStateConflictError("审批已不是待决策状态")
            approval.status = ApprovalStatus.DENIED
            approval.decided_by = decider.principal_id if decider else None
            approval.decided_at = now
            approval.decide_authorization_version = (
                decider.authorization_version if decider else None
            )
            approval.decision_request_id = decision_request_id
            approval.reason = reason
        elif approval.status is ApprovalStatus.PENDING:
            approval.status = ApprovalStatus.EXPIRED
            approval.reason = reason
            approval.decided_at = now
    if grant is not None and grant.status is GrantStatus.AVAILABLE:
        grant.status = GrantStatus.INVALIDATED
        grant.closed_at = now

    call.status = ToolCallStatus.DENIED
    call.error = redact_value(reason)
    call.finished_at = now
    call.version += 1
    step.status = StepStatus.DENIED
    step.error = redact_value(reason)
    step.finished_at = now

    request = await session.get(
        GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
    )
    if request is not None:
        request.status = request_status
    if explicit:
        await _upsert_denial_locked(session, run=run, call=call, approval=approval, reason=reason)
    await _close_effect_locked(
        session,
        run_id=run.run_id,
        call_id=call.call_id,
        status=EffectStatus.NOT_EXECUTED,
        chain_id=chain_id,
        principal_id=principal_id,
        reason=reason,
    )
    await _release_pins_locked(
        session,
        run_id=run.run_id,
        call_id=call.call_id,
        chain_id=chain_id,
        principal_id=principal_id,
        reason=reason,
    )

    wf.phase = c.PHASE_DONE
    wf.block_reason = "approval_denied" if explicit else "approval_expired"
    wf.termination_reason = wf.block_reason
    wf.version += 1
    run.status = RunStatus.FAILED
    run.finished_at = now
    core.append_event(
        session,
        run,
        "approval_denied" if explicit else "approval_expired",
        {
            "call_id": str(call.call_id),
            "approval_id": str(approval.approval_id) if approval else None,
            "reason": reason,
        },
    )
    core.append_event(
        session,
        run,
        "step_denied",
        {"step_id": str(step.step_id), "step_seq": step.step_seq, "reason": reason},
    )
    core.append_event(
        session, run, "run_failed", {"reason": wf.block_reason, "step_id": str(step.step_id)}
    )
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_APPROVAL_DENIED if explicit else c.AUDIT_EVENT_APPROVAL_EXPIRED,
        principal_id=principal_id,
        run_id=run.run_id,
        call_id=call.call_id,
        approval_id=approval.approval_id if approval else None,
        payload={"reason": reason, "explicit": explicit},
    )
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_DENIED,
        principal_id=principal_id,
        run_id=run.run_id,
        call_id=call.call_id,
        approval_id=approval.approval_id if approval else None,
        payload={"reason": reason, "explicit": explicit},
    )


async def _expire_one(session: AsyncSession, *, approval_id: uuid.UUID, chain_id: str) -> bool:
    approval, call, run, wf, step, grant = await _lock_approval_rows(session, approval_id)
    now = await db_now(session)
    if approval.status is ApprovalStatus.PENDING:
        if approval.expires_at > now:
            return False
        await _close_call_denied_locked(
            session,
            run=run,
            wf=wf,
            step=step,
            call=call,
            approval=approval,
            grant=grant,
            chain_id=chain_id,
            principal_id=approval.requester_principal_id,
            reason="approval_expired",
            request_status=c.REQUEST_EXPIRED,
            explicit=False,
        )
        return True
    if approval.status is ApprovalStatus.APPROVED:
        deadline_expired = call.deadline_at is not None and call.deadline_at <= now
        grant_expired = (
            grant is not None and grant.status is GrantStatus.AVAILABLE and grant.expires_at <= now
        )
        if deadline_expired or grant_expired:
            await _close_call_denied_locked(
                session,
                run=run,
                wf=wf,
                step=step,
                call=call,
                approval=approval,
                grant=grant,
                chain_id=chain_id,
                principal_id=approval.requester_principal_id,
                reason="call_deadline_expired" if deadline_expired else "grant_expired",
                request_status=c.REQUEST_EXPIRED,
                explicit=False,
            )
            return True
    return False


async def decide_approval(
    factory: core.Factory,
    *,
    principal: Principal,
    approval_id: uuid.UUID,
    decision: str,
    reason: str,
    expected_version: int,
    intent_sha256: str,
    decision_request_id: uuid.UUID,
    confirm_target: str | None,
    grant_ttl_s: int,
    chain_id: str = "governance",
) -> dict[str, Any]:
    if decision not in ("approve", "deny"):
        raise ValidationError("decision 必须是 approve 或 deny")
    async with factory() as session:
        await ensure_chain(session, chain_id)
        # 请求去重先于 run 锁：重复请求等首次事务提交后回读原决定。
        # hash 碰撞只串行化无关请求；真实身份仍由唯一 UUID 与审批绑定判定。
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"p6:approval-decision:{decision_request_id}"},
        )
        existing = await session.scalar(
            select(Approval).where(Approval.decision_request_id == decision_request_id)
        )
        if existing is not None:
            if existing.approval_id != approval_id:
                raise RunStateConflictError("决策请求 ID 已用于其它审批")
            if existing.requester_principal_id != principal.principal_id:
                # 不向另一个主体确认该审批是否存在。
                raise NotFoundError("审批不存在")
            if (
                existing.reason != reason
                or existing.expected_version != expected_version
                or existing.intent_sha256 != intent_sha256
                or (
                    existing.risk is RiskLevel.L3
                    and decision == "approve"
                    and confirm_target != str((existing.target_scope or {}).get("name") or "")
                )
            ):
                raise RunStateConflictError("相同决策请求对应不同绑定内容")
            if existing.status is ApprovalStatus.APPROVED and decision == "approve":
                view = await _approval_view(session, existing.approval_id)
                return view.as_dict()
            if existing.status is ApprovalStatus.DENIED and decision == "deny":
                view = await _approval_view(session, existing.approval_id)
                return view.as_dict()
            raise RunStateConflictError("相同决策请求对应不同决定")

        approval, call, run, wf, step, grant = await _lock_approval_rows(
            session, approval_id, report_approver=principal if decision == "approve" else None
        )
        if approval.requester_principal_id != principal.principal_id:
            raise NotFoundError("审批不存在")
        decider_row = await _check_principal_locked(
            session,
            principal.principal_id,
            expected_authorization_version=None,
            required=(Permission.DECIDE_APPROVAL,),
        )
        if approval.intent_sha256 != intent_sha256:
            raise RunStateConflictError("审批绑定的完整意图摘要不一致")
        if approval.expected_version != expected_version or call.version != expected_version:
            raise RunStateConflictError("审批/调用版本已变化，请刷新后重试")
        if approval.status is not ApprovalStatus.PENDING:
            raise RunStateConflictError("审批已有终态")
        now = await db_now(session)
        if approval.expires_at <= now:
            await _close_call_denied_locked(
                session,
                run=run,
                wf=wf,
                step=step,
                call=call,
                approval=approval,
                grant=grant,
                chain_id=chain_id,
                principal_id=principal.principal_id,
                reason="approval_expired",
                request_status=c.REQUEST_EXPIRED,
                explicit=False,
            )
            await session.commit()
            raise RunStateConflictError("审批已过期，不能批准/拒绝")
        if reason.strip() == "":
            raise ValidationError("审批理由不能为空")

        if decision == "deny":
            await _close_call_denied_locked(
                session,
                run=run,
                wf=wf,
                step=step,
                call=call,
                approval=approval,
                grant=grant,
                chain_id=chain_id,
                principal_id=principal.principal_id,
                reason=reason,
                request_status=c.REQUEST_DENIED,
                explicit=True,
                decider=principal,
                decision_request_id=decision_request_id,
            )
            await session.commit()
            return (await _approval_view(session, approval_id)).as_dict()

        if approval.risk is RiskLevel.L3:
            if str(Permission.APPROVE_DESTRUCTIVE) not in {
                str(value) for value in (decider_row.permissions or [])
            }:
                raise ForbiddenError(
                    "批准破坏性动作需要 approve_destructive 权限",
                    details={"missing_permissions": [str(Permission.APPROVE_DESTRUCTIVE)]},
                )
            expected_target = str((approval.target_scope or {}).get("name") or "")
            if not confirm_target or confirm_target != expected_target:
                raise ValidationError(
                    "L3 破坏性动作必须显式确认目标名称",
                    details={"target": expected_target},
                )
        if call.status is ToolCallStatus.DENIED:
            raise RunStateConflictError("工具调用已被拒绝")
        if call.status is not ToolCallStatus.PENDING:
            raise RunStateConflictError("工具调用已开始执行，不能再批准")
        if approval.call_deadline_at <= now:
            await _close_call_denied_locked(
                session,
                run=run,
                wf=wf,
                step=step,
                call=call,
                approval=approval,
                grant=grant,
                chain_id=chain_id,
                principal_id=principal.principal_id,
                reason="call_deadline_expired",
                request_status=c.REQUEST_EXPIRED,
                explicit=False,
            )
            await session.commit()
            raise RunStateConflictError("调用绝对截止时间已过")

        approval.status = ApprovalStatus.APPROVED
        approval.decided_by = decider_row.principal_id
        approval.decided_at = now
        approval.decide_authorization_version = int(decider_row.authorization_version)
        approval.decision_request_id = decision_request_id
        approval.reason = reason
        grant = ApprovalGrant(
            grant_id=uuid.uuid4(),
            approval_id=approval.approval_id,
            call_id=call.call_id,
            run_id=run.run_id,
            generation=approval.generation,
            status=GrantStatus.AVAILABLE,
            intent_sha256=approval.intent_sha256,
            action_fingerprint=approval.action_fingerprint,
            authorization_version=int(decider_row.authorization_version),
            expires_at=min(now + timedelta(seconds=grant_ttl_s), approval.call_deadline_at),
        )
        session.add(grant)
        call.version += 1
        request = await session.get(
            GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
        )
        if request is not None:
            request.status = c.REQUEST_APPROVED
        if run.kind == "due_diligence":
            if wf.resume_phase != "state_executor":
                raise RunStateConflictError("来源流程缺少审批恢复阶段")
            wf.phase = wf.resume_phase
        else:
            wf.phase = c.PHASE_PENDING
        wf.block_reason = None
        wf.resume_phase = None
        wf.version += 1
        core.append_event(
            session,
            run,
            "approval_granted",
            {
                "approval_id": str(approval.approval_id),
                "call_id": str(call.call_id),
                "grant_id": str(grant.grant_id),
                "expires_at": grant.expires_at.isoformat(),
            },
        )
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_APPROVAL_APPROVED,
            principal_id=principal.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            approval_id=approval.approval_id,
            payload={
                "decided_by": principal.principal_id,
                "authorization_version": principal.authorization_version,
                "reason": reason,
            },
        )
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_GRANT_ISSUED,
            principal_id=principal.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            approval_id=approval.approval_id,
            payload={
                "grant_id": str(grant.grant_id),
                "expires_at": grant.expires_at.isoformat(),
                "generation": grant.generation,
            },
        )
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise RunStateConflictError("审批已被并发决定") from exc
        return (await _approval_view(session, approval_id)).as_dict()


async def renew_approval(
    factory: core.Factory,
    *,
    principal: Principal,
    call_id: uuid.UUID,
    renewal_request_id: uuid.UUID,
    expected_call_version: int,
    approval_ttl_s: int,
    max_renewals: int,
    chain_id: str = "governance",
) -> dict[str, Any]:
    """仅允许内容不变、旧许可仍有效且完全未消费时续批；不重置尝试/绝对截止。"""
    async with factory() as session:
        await ensure_chain(session, chain_id)
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"p6:approval-renewal:{renewal_request_id}"},
        )
        previous = await session.scalar(
            select(Approval).where(Approval.renewal_request_id == renewal_request_id)
        )
        if previous is not None:
            previous_call = await session.get(ToolCall, previous.call_id)
            if (
                previous.call_id != call_id
                or previous_call is None
                or previous_call.principal_id != principal.principal_id
                or previous.expected_version - 1 != expected_call_version
            ):
                raise NotFoundError("工具调用不存在")
            view = await _approval_view(session, previous.approval_id)
            return view.as_dict()
        call, run, wf, step, approval, grant = await _lock_call_rows(session, call_id)
        if call.principal_id != principal.principal_id:
            raise NotFoundError("工具调用不存在")
        await _check_principal_locked(
            session,
            principal.principal_id,
            expected_authorization_version=None,
            required=(Permission.SUBMIT_INTENT,),
        )
        if call.version != expected_call_version:
            raise RunStateConflictError("调用版本已变化，请刷新后重试")
        if (
            run.status in core.TERMINAL_RUN
            or run.cancel_requested_at is not None
            or run.consumption_stopped
        ):
            raise RunStateConflictError("run 已终结/取消/停止消耗，不能续批")
        if step.status is not StepStatus.PENDING:
            raise RunStateConflictError("执行尝试已开始，不能替换审批许可")
        if call.status is not ToolCallStatus.PENDING:
            raise RunStateConflictError("只有尚未执行且未终结的调用可以续批")
        if approval is None or approval.status is not ApprovalStatus.APPROVED:
            raise RunStateConflictError("旧审批不是已批准状态，不能续批")
        if grant is None or grant.status is not GrantStatus.AVAILABLE:
            raise RunStateConflictError("旧许可已被消费或失效，不能续批")
        now = await db_now(session)
        if grant.expires_at <= now:
            raise RunStateConflictError("旧许可已过期，不能续批")
        if approval.renewal_count + 1 > max_renewals:
            raise RunStateConflictError("续批次数达到上限")
        if approval.call_deadline_at <= now:
            raise RunStateConflictError("调用绝对截止时间已过")
        grant.status = GrantStatus.INVALIDATED
        grant.closed_at = now
        new_approval = Approval(
            approval_id=uuid.uuid4(),
            call_id=call.call_id,
            run_id=run.run_id,
            generation=approval.generation + 1,
            requester_principal_id=approval.requester_principal_id,
            requester_authorization_version=principal.authorization_version,
            status=ApprovalStatus.PENDING,
            tool=approval.tool,
            risk=approval.risk,
            policy_version=approval.policy_version,
            schema_sha256=approval.schema_sha256,
            intent_sha256=approval.intent_sha256,
            action_fingerprint=approval.action_fingerprint,
            impact_summary=approval.impact_summary,
            resource_scope=approval.resource_scope,
            target_scope=approval.target_scope,
            budget_scope=approval.budget_scope,
            expires_at=min(now + timedelta(seconds=approval_ttl_s), approval.call_deadline_at),
            call_deadline_at=approval.call_deadline_at,
            expected_version=call.version + 1,
            previous_approval_id=approval.approval_id,
            renewal_request_id=renewal_request_id,
            renewal_count=approval.renewal_count + 1,
        )
        session.add(new_approval)
        call.version += 1
        request = await session.get(
            GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
        )
        if request is not None:
            request.status = c.REQUEST_PENDING_APPROVAL
        if run.kind == "due_diligence":
            wf.resume_phase = wf.phase
        wf.phase = c.PHASE_SUSPENDED
        wf.block_reason = "approval_required"
        wf.version += 1
        core.append_event(
            session,
            run,
            "approval_renewed",
            {
                "call_id": str(call.call_id),
                "previous_approval_id": str(approval.approval_id),
                "approval_id": str(new_approval.approval_id),
                "generation": new_approval.generation,
            },
        )
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_RENEWED,
            principal_id=principal.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            approval_id=new_approval.approval_id,
            payload={
                "previous_approval_id": str(approval.approval_id),
                "generation": new_approval.generation,
                "renewal_count": new_approval.renewal_count,
            },
        )
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_GRANT_INVALIDATED,
            principal_id=principal.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            approval_id=approval.approval_id,
            payload={"grant_id": str(grant.grant_id), "reason": "renewed"},
        )
        await session.commit()
        return (await _approval_view(session, new_approval.approval_id)).as_dict()


async def expire_due(
    factory: core.Factory,
    *,
    chain_id: str = "governance",
    limit: int = _MAX_CANDIDATES,
) -> dict[str, int]:
    """有界到期扫描：先无锁找候选，再按统一锁顺序重验。

    候选必须覆盖三类独立事实：
    1. 待审批记录本身到期；
    2. 已批准但**许可**先到期（许可 TTL 通常短于审批）；
    3. 未发送调用的绝对截止时间已过。

    只看 `approvals.expires_at` 会漏掉第 2/3 类，导致调用永久 pending。
    """
    expired = 0
    skipped = 0
    async with factory() as session:
        now = await db_now(session)
        candidate_ids: list[uuid.UUID] = []

        async def _collect(statement: Select[Any]) -> None:
            rows = (await session.scalars(statement.limit(limit))).all()
            for row in rows:
                if row not in candidate_ids:
                    candidate_ids.append(row)

        await _collect(
            select(Approval.approval_id)
            .where(
                Approval.status == ApprovalStatus.PENDING,
                Approval.expires_at <= now,
            )
            .order_by(Approval.expires_at)
        )
        await _collect(
            select(ApprovalGrant.approval_id)
            .join(Approval, Approval.approval_id == ApprovalGrant.approval_id)
            .where(
                ApprovalGrant.status == GrantStatus.AVAILABLE,
                ApprovalGrant.expires_at <= now,
            )
            .order_by(ApprovalGrant.expires_at)
        )
        await _collect(
            select(Approval.approval_id)
            .join(
                ToolCall,
                (ToolCall.run_id == Approval.run_id) & (ToolCall.call_id == Approval.call_id),
            )
            .where(
                Approval.status == ApprovalStatus.APPROVED,
                ToolCall.status == ToolCallStatus.PENDING,
                ToolCall.deadline_at <= now,
            )
            .order_by(ToolCall.deadline_at)
        )
        # 三类候选合并后仍受同一个有界上限约束，避免单轮扫描无界增长。
        candidate_ids = candidate_ids[:limit]
    for approval_id in candidate_ids:
        async with factory() as session:
            try:
                changed = await _expire_one(session, approval_id=approval_id, chain_id=chain_id)
                if changed:
                    await session.commit()
                    expired += 1
                else:
                    await session.rollback()
                    skipped += 1
            except (RunStateConflictError, UnauthorizedError, ForbiddenError):
                await session.rollback()
                skipped += 1
    return {"evaluated": len(candidate_ids), "expired": expired, "skipped": skipped}


async def record_reconciliation(
    factory: core.Factory,
    *,
    principal: Principal,
    call_id: uuid.UUID,
    decision: str,
    evidence_digest: str,
    evidence_scope: dict[str, Any],
    reason: str,
    chain_id: str = "governance",
) -> dict[str, Any]:
    """人工对账只记录/收尾，不借此直接发送、释放未知预留或增加预算。"""
    if decision not in ("completed", "not_executed", "unknown"):
        raise ValidationError("对账决定非法")
    if len(evidence_digest) != 64 or any(ch not in "0123456789abcdef" for ch in evidence_digest):
        raise ValidationError("证据摘要必须是 64 位小写十六进制")
    async with factory() as session:
        await ensure_chain(session, chain_id)
        call, run, wf, step, _approval, grant = await _lock_call_rows(session, call_id)
        if call.principal_id != principal.principal_id:
            raise NotFoundError("工具调用不存在")
        await _check_principal_locked(
            session,
            principal.principal_id,
            expected_authorization_version=None,
            required=(Permission.RECONCILE_DECIDE,),
        )
        if call.status is not ToolCallStatus.UNKNOWN:
            raise RunStateConflictError("只有 unknown 调用需要人工对账")
        now = await db_now(session)
        row = GovernanceReconciliation(
            reconciliation_id=uuid.uuid4(),
            call_id=call.call_id,
            principal_id=principal.principal_id,
            decision=decision,
            evidence_digest=evidence_digest,
            evidence_scope=redact_value(evidence_scope),
            reason=reason,
        )
        session.add(row)
        settled = False
        if decision == "not_executed":
            if not (
                evidence_scope.get("authoritative_final_not_executed") is True
                and evidence_scope.get("sender_stopped") is True
            ):
                raise ValidationError("最终未执行结论必须同时具备权威最终证明与旧发送方已停止证据")
            ref = str((call.receipt or {}).get("ref") or "")
            if ref:
                await core.release_refs_locked(
                    session,
                    run,
                    prefix=core.ref_prefix(step.step_id, step.attempt),
                    detail={"reason": "人工对账：权威最终未执行"},
                )
            call.status = ToolCallStatus.DENIED
            call.error = redact_value(reason)
            call.finished_at = now
            call.version += 1
            step.status = StepStatus.DENIED
            step.error = redact_value(reason)
            step.finished_at = now
            request = await session.get(
                GovernanceRequest, (call.request_namespace, call.request_id), with_for_update=True
            )
            if request is not None:
                request.status = c.REQUEST_DENIED
            if grant is not None:
                grant.status = GrantStatus.INVALIDATED
                grant.closed_at = now
            await _close_effect_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                status=EffectStatus.NOT_EXECUTED,
                chain_id=chain_id,
                principal_id=principal.principal_id,
                reason=reason,
            )
            await _release_pins_locked(
                session,
                run_id=run.run_id,
                call_id=call.call_id,
                chain_id=chain_id,
                principal_id=principal.principal_id,
                reason=reason,
            )
            wf.phase = c.PHASE_DONE
            wf.block_reason = "reconciled_not_executed"
            wf.termination_reason = wf.block_reason
            wf.version += 1
            run.status = RunStatus.FAILED
            run.finished_at = now
            core.append_event(
                session,
                run,
                "reconciliation_not_executed",
                {"call_id": str(call.call_id), "reason": reason},
            )
            settled = True
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_RECONCILED,
            principal_id=principal.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            payload={
                "decision": decision,
                "evidence_digest": evidence_digest,
                "evidence_scope": evidence_scope,
                "reason": reason,
                "settled": settled,
            },
        )
        await session.commit()
        return {
            "reconciliation_id": str(row.reconciliation_id),
            "call_id": str(call.call_id),
            "decision": decision,
            "settled": settled,
            "status": call.status.value,
        }


async def _approval_view(
    factory_or_session: core.Factory | AsyncSession, approval_id: uuid.UUID
) -> ApprovalView:
    if isinstance(factory_or_session, AsyncSession):
        session = factory_or_session
        approval = await session.get(Approval, approval_id)
        if approval is None:
            raise NotFoundError("审批不存在")
        call = await session.get(ToolCall, approval.call_id)
        if call is None:  # pragma: no cover
            raise NotFoundError("工具调用不存在")
        grant = await session.scalar(
            select(ApprovalGrant)
            .where(
                ApprovalGrant.call_id == call.call_id,
                ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
            )
            .order_by(ApprovalGrant.grant_id.desc())
            .limit(1)
        )
        return ApprovalView(approval=approval, call=call, grant=grant)
    async with factory_or_session() as session:
        return await _approval_view(session, approval_id)


__all__ = [
    "ApprovalView",
    "decide_approval",
    "expire_due",
    "record_reconciliation",
    "renew_approval",
]

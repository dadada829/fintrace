"""P6 治理持久协议：请求去重、审批/许可、效果占位、资源 pin 与审计追加。

所有状态迁移遵循 ADR-0057 D6/D7 的统一锁顺序：

    请求去重记录 → 执行 run → 主体政策行 → 共享资源行（按稳定 ID）→ step
    → tool_call → approval/grant → 审计链头

审批决策/查询/到期扫描先无锁找候选 ID，再按此顺序重验版本；不可先锁
approval 再反向取 run。应用绝不能在没有发送意图的情况下“先批准再补发”。
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import (
    Approval,
    ApprovalGrant,
    ApprovalStatus,
    AuditLog,
    EffectStatus,
    GovernanceEffect,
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
from app.db.models.runs import Run, RunStep
from app.db.models.workflow import RunWorkflow
from app.errors import (
    ApprovalDeniedError,
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    ValidationError,
)
from app.gating import constants as c
from app.gating.audit import AUDIT_CANONICALIZATION_VERSION
from app.gating.identity import (
    Permission,
    Principal,
    load_current_principal,
)
from app.mcp.types import (
    ToolRegistry,
    ToolSpec,
    effect_key_for,
    impact_summary,
    resource_for,
    target_confirmation,
)
from app.observability.redaction import redact_value
from app.runs import repository as core
from app.runs.actions import request_fingerprint
from app.runs.canonical import canonical_json

_DB_NOW = text("SELECT clock_timestamp()")


@dataclass(frozen=True)
class GovernedRequestResult:
    run: Run
    request: GovernanceRequest
    call: ToolCall
    approval: Approval | None

    def public_view(self) -> dict[str, Any]:
        return {
            "run_id": str(self.run.run_id),
            "request_id": str(self.request.request_id),
            "tool": self.request.tool,
            "risk": str(self.request.risk),
            "status": self.request.status,
            "call_id": str(self.call.call_id),
            "approval_id": str(self.approval.approval_id) if self.approval else None,
            "approval_expires_at": (
                self.approval.expires_at.isoformat() if self.approval else None
            ),
            "policy_version": self.request.policy_version,
        }


async def db_now(session: AsyncSession) -> datetime:
    return cast(datetime, await session.scalar(_DB_NOW))


async def ensure_chain(session: AsyncSession, chain_id: str) -> None:
    # 首次启动还没有可锁的链头；API 与独立 worker 共享事务锁后再登记 genesis。
    await session.execute(
        text(
            "SELECT pg_advisory_xact_lock("
            "hashtextextended(current_schema() || '/audit-genesis/' || :chain, 0))"
        ),
        {"chain": chain_id},
    )
    await session.execute(text("SELECT ft_audit_genesis(:chain)"), {"chain": chain_id})


async def append_audit(
    session: AsyncSession,
    *,
    chain_id: str,
    event_type: str,
    principal_id: str | None = None,
    run_id: uuid.UUID | None = None,
    call_id: uuid.UUID | None = None,
    approval_id: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> tuple[int, str]:
    """与业务事务同提交的审计追加；审计/FK 失败使整个迁移回滚。"""
    safe_payload = redact_value(payload or {})
    statement = text(
        """
        SELECT out_seq, out_hash
          FROM ft_audit_append(
              :chain, :event,
              CAST(:principal AS text),
              CAST(:run AS uuid),
              CAST(:call AS uuid),
              CAST(:approval AS uuid),
              CAST(:payload AS jsonb),
              :canon
          )
        """
    )
    row = (
        await session.execute(
            statement,
            {
                "chain": chain_id,
                "event": event_type,
                "principal": principal_id,
                "run": str(run_id) if run_id else None,
                "call": str(call_id) if call_id else None,
                "approval": str(approval_id) if approval_id else None,
                "payload": canonical_json(safe_payload),
                "canon": AUDIT_CANONICALIZATION_VERSION,
            },
        )
    ).one()
    seq = int(row.out_seq)
    digest = str(row.out_hash)
    # 应用只可插入待办身份列；状态/回执/签名时间使用数据库默认值，不能写签名列。
    await session.execute(
        text(
            "INSERT INTO audit_anchor_jobs(chain_id,seq,head_hash,idempotency_key) "
            "VALUES (:chain,:seq,:hash,:key)"
        ),
        {"chain": chain_id, "seq": seq, "hash": digest, "key": f"{chain_id}:{seq}:{digest}"},
    )
    return seq, digest


def request_digest(*, tool: str, tool_input: dict[str, Any], authority: uuid.UUID | None) -> str:
    material = canonical_json(
        {
            "tool": tool,
            "input": tool_input,
            "authority_run_id": str(authority) if authority else None,
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def intent_digest(*, tool: str, tool_input: dict[str, Any]) -> str:
    return hashlib.sha256(
        canonical_json({"tool": tool, "input": tool_input}).encode("utf-8")
    ).hexdigest()


async def _get_request(
    session: AsyncSession, namespace: str, request_id: uuid.UUID
) -> GovernanceRequest | None:
    return await session.get(GovernanceRequest, (namespace, request_id))


async def register_governed_step_locked(
    session: AsyncSession,
    run: Run,
    step: RunStep,
    *,
    registry: ToolRegistry,
    principal: Principal,
    namespace: str,
    create_request_id: uuid.UUID,
    authority_run_id: uuid.UUID | None,
    budget_limits: dict[str, Any],
    chain_id: str,
    approval_ttl_s: int,
    call_deadline_s: int,
    max_pending_approvals: int,
) -> None:
    """调用方持 run 锁；步骤、许可等待、pin 和审计同事务登记。"""
    tool = step.canonical_args["tool"]
    spec = registry.get(tool)
    if (
        run.execution_config.get("report_export") is not None
        and spec.capability_family != "reports.local-export"
    ):
        raise ValidationError("真实报告部署禁止执行假业务能力")
    parsed = spec.validate_input(step.canonical_args["input"])
    input_json = parsed.model_dump(mode="json")
    report_admission = None
    if spec.capability_family == "reports.local-export":
        from app.gating.report_execution import admit_report
        from app.mcp.types import MAX_RECEIPT_QUERIES

        if run.execution_config.get("report_export") is None:
            raise ValidationError("真实报告能力缺少冻结部署清单")
        if (
            core.parse_limits(run.budget_limits).get(core.BudgetDimension.TOOL_CALLS, 0)
            < 1 + MAX_RECEIPT_QUERIES
        ):
            raise ValidationError("真实报告需预留业务调用及五次独立对账额度")
        report_admission = await admit_report(session, principal.principal_id, input_json)
    digest = request_digest(tool=tool, tool_input=input_json, authority=authority_run_id)
    intent_sha = intent_digest(tool=tool, tool_input=input_json)
    now = await db_now(session)
    # 事务内重新读取主体政策，并把待办上限的检查放进同一串行化边界，
    # 避免并发创建时各自看到“未超限”而突破 approval_max_pending。
    requester = await load_current_principal(
        session,
        principal.principal_id,
        required_authorization_version=principal.authorization_version,
        required_permissions=(Permission.SUBMIT_INTENT,),
    )
    if spec.risk in (RiskLevel.L2, RiskLevel.L3):
        pending = await session.scalar(
            select(func.count())
            .select_from(Approval)
            .where(
                Approval.requester_principal_id == principal.principal_id,
                Approval.status == ApprovalStatus.PENDING,
            )
        )
        if int(pending or 0) >= max_pending_approvals:
            raise RunStateConflictError("待审批数量达到上限")
    effective_authority = run.run_id
    if authority_run_id is not None:
        parent = await session.get(Run, authority_run_id)
        if parent is None or parent.principal_id != principal.principal_id:
            raise ForbiddenError("authority run 不属于当前主体")
        effective_authority = parent.authority_run_id or parent.run_id
    run.principal_id = principal.principal_id
    run.authority_run_id = effective_authority
    denial = await session.get(RunDenial, (effective_authority, spec.capability_family))
    if denial is not None:
        raise ApprovalDeniedError(
            "该能力族在本次 authority 范围内已被拒绝，禁止再次提议",
            details={
                "capability_family": spec.capability_family,
                "approval_id": str(denial.approval_id) if denial.approval_id else None,
            },
        )
    action_fp = request_fingerprint(
        run_id=str(run.run_id),
        logical_step_id=step.logical_step_id,
        operation=step.operation,
        canonical_args=step.canonical_args,
        canonicalization_version=step.canonicalization_version,
        canonical_args_sha256=step.canonical_args_sha256,
    )
    request = GovernanceRequest(
        namespace=namespace,
        request_id=create_request_id,
        request_sha256=digest,
        principal_id=principal.principal_id,
        tool=tool,
        risk=spec.risk,
        capability_family=spec.capability_family,
        policy_version=registry.policy_version,
        schema_sha256=spec.schema_sha256,
        intent_sha256=intent_sha,
        intent_preview=redact_value(input_json),
        effect_key=None,
        status=c.REQUEST_CREATED,
        run_id=run.run_id,
        authority_run_id=effective_authority,
    )
    session.add(request)
    if report_admission is not None:
        from app.mcp.report_types import intent_preview

        preview = intent_preview(input_json)
    else:
        preview = redact_value(input_json)
    call = ToolCall(
        call_id=uuid.uuid4(),
        run_id=run.run_id,
        step_id=step.step_id,
        request_namespace=namespace,
        request_id=create_request_id,
        principal_id=principal.principal_id,
        tool=tool,
        operation=c.GOVERNED_OPERATION,
        capability_family=spec.capability_family,
        risk=spec.risk,
        policy_version=registry.policy_version,
        schema_sha256=spec.schema_sha256,
        action_fingerprint=action_fp,
        intent_sha256=intent_sha,
        args_preview=preview,
        status=ToolCallStatus.PENDING,
        attempt=1,
        version=1,
        deadline_at=now + timedelta(seconds=call_deadline_s),
    )
    session.add(call)
    request.effect_key = effect_key_for(
        principal_id=principal.principal_id,
        tool=spec,
        args=parsed,
        authority_run_id=str(effective_authority),
        deployment_id=(run.execution_config.get("report_export") or {}).get("deployment_id"),
    )
    await session.flush()
    if report_admission is not None:
        from app.gating.report_execution import bind_report_call

        bind_report_call(session, call.call_id, report_admission)

    resource = resource_for(tool=spec, args=parsed)
    if resource is not None:
        await _pin_resource_locked(
            session,
            run=run,
            call=call,
            spec=spec,
            resource=resource,
            principal=principal,
            chain_id=chain_id,
        )
    if request.effect_key is not None:
        await _open_effect_locked(
            session,
            run=run,
            call=call,
            effect_key=request.effect_key,
            spec=spec,
            principal=principal,
            chain_id=chain_id,
        )

    approval: Approval | None = None
    if spec.risk in (RiskLevel.L2, RiskLevel.L3):
        deadline_at = call.deadline_at
        if deadline_at is None:  # pragma: no cover - 创建时必然写入
            raise RunStateConflictError("治理调用缺少绝对截止时间")
        expires_at = min(now + timedelta(seconds=approval_ttl_s), deadline_at)
        approval = Approval(
            approval_id=uuid.uuid4(),
            call_id=call.call_id,
            run_id=run.run_id,
            generation=1,
            requester_principal_id=principal.principal_id,
            requester_authorization_version=requester.authorization_version,
            status=ApprovalStatus.PENDING,
            tool=tool,
            risk=spec.risk,
            policy_version=registry.policy_version,
            schema_sha256=spec.schema_sha256,
            intent_sha256=intent_sha,
            action_fingerprint=action_fp,
            impact_summary=impact_summary(tool=spec, args=parsed),
            resource_scope=(
                {
                    "kind": resource[0],
                    "id": resource[1],
                    "content_sha256": resource[2],
                }
                if resource
                else {}
            ),
            target_scope={"name": target_confirmation(tool=spec, args=parsed)}
            if target_confirmation(tool=spec, args=parsed)
            else {},
            budget_scope={str(key): str(value) for key, value in budget_limits.items()},
            expires_at=expires_at,
            call_deadline_at=deadline_at,
            expected_version=call.version,
            renewal_count=0,
        )
        session.add(approval)
        request.status = c.REQUEST_PENDING_APPROVAL
        if run.kind == "due_diligence":
            wf = await session.get(RunWorkflow, run.run_id, with_for_update=True)
            if wf is None or wf.phase != "state_executor":
                raise RunStateConflictError("来源流程不在工具步骤执行阶段")
            wf.resume_phase = wf.phase
            wf.phase, wf.block_reason = c.PHASE_SUSPENDED, "approval_required"
            wf.version += 1
        else:
            session.add(
                RunWorkflow(
                    run_id=run.run_id,
                    phase=c.PHASE_SUSPENDED,
                    version=1,
                    block_reason="approval_required",
                    resume_phase=None,
                    progress_keys=[],
                    resume_requests={},
                )
            )
        core.append_event(
            session,
            run,
            "approval_required",
            {
                "run_id": str(run.run_id),
                "call_id": str(call.call_id),
                "approval_id": str(approval.approval_id),
                "tool": tool,
                "risk": str(spec.risk),
                "expires_at": expires_at.isoformat(),
            },
        )
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_APPROVAL_REQUESTED,
            principal_id=principal.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            approval_id=approval.approval_id,
            payload={
                "tool": tool,
                "risk": str(spec.risk),
                "intent_sha256": intent_sha,
                "expires_at": expires_at.isoformat(),
            },
        )
    else:
        request.status = c.REQUEST_PENDING_EXECUTION
        if run.kind != "due_diligence":
            session.add(
                RunWorkflow(
                    run_id=run.run_id,
                    phase=c.PHASE_PENDING,
                    version=1,
                    block_reason=None,
                    resume_phase=None,
                    progress_keys=[],
                    resume_requests={},
                )
            )
        core.append_event(
            session,
            run,
            "tool_call_ready",
            {"call_id": str(call.call_id), "tool": tool, "risk": str(spec.risk)},
        )
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_REQUEST_CREATED,
        principal_id=principal.principal_id,
        run_id=run.run_id,
        call_id=call.call_id,
        approval_id=approval.approval_id if approval else None,
        payload={
            "request_id": str(create_request_id),
            "tool": tool,
            "risk": str(spec.risk),
            "intent_sha256": intent_sha,
            "authority_run_id": str(effective_authority),
            "effect_key": request.effect_key,
        },
    )
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_CALL_CREATED,
        principal_id=principal.principal_id,
        run_id=run.run_id,
        call_id=call.call_id,
        payload={
            "tool": tool,
            "operation": c.GOVERNED_OPERATION,
            "action_fingerprint": action_fp,
            "schema_sha256": spec.schema_sha256,
        },
    )


async def close_unsent_workflow_calls_locked(session: AsyncSession, run: Run) -> None:
    """run 持锁后关闭未发送意图；在途及 unknown 的预留/pin 完整保留。"""
    context = run.execution_config.get("workflow_governance")
    chain_id = context["chain_id"] if context else run.execution_config.get("governance_chain_id")
    if chain_id is None:
        if run.kind != c.GOVERNED_KIND:
            return
        # 兼容冻结链 ID 之前创建的独立请求；从实际审计记录确定，不能猜默认链。
        chain_id = (
            await session.execute(
                select(AuditLog.chain_id).where(AuditLog.run_id == run.run_id).distinct()
            )
        ).scalar_one()
    now = await db_now(session)
    calls = (
        await session.scalars(
            select(ToolCall).where(
                ToolCall.run_id == run.run_id, ToolCall.status == ToolCallStatus.PENDING
            )
        )
    ).all()
    for call in calls:
        step = await session.get(RunStep, call.step_id)
        if step is None or step.status is not core.StepStatus.PENDING:
            continue
        grants = (
            await session.scalars(
                select(ApprovalGrant).where(
                    ApprovalGrant.call_id == call.call_id,
                    ApprovalGrant.status.in_((GrantStatus.AVAILABLE, GrantStatus.BOUND)),
                )
            )
        ).all()
        if any(g.status is GrantStatus.BOUND for g in grants):
            raise RunStateConflictError("已绑定许可不能当作未发送取消")
        reason = "workflow_canceled" if run.cancel_requested_at else "workflow_stopped"
        step.status, step.error, step.finished_at = core.StepStatus.DENIED, reason, now
        call.status, call.error, call.finished_at = ToolCallStatus.DENIED, reason, now
        call.version += 1
        request = await session.get(GovernanceRequest, (call.request_namespace, call.request_id))
        if request is not None:
            request.status = c.REQUEST_DENIED
        approvals = (
            await session.scalars(
                select(Approval).where(
                    Approval.call_id == call.call_id, Approval.status == ApprovalStatus.PENDING
                )
            )
        ).all()
        for approval in approvals:
            approval.status, approval.reason = ApprovalStatus.INVALIDATED, reason
        for grant in grants:
            grant.status, grant.closed_at = GrantStatus.INVALIDATED, now
        await _close_effect_locked(
            session,
            run_id=run.run_id,
            call_id=call.call_id,
            status=EffectStatus.NOT_EXECUTED,
            chain_id=chain_id,
            principal_id=call.principal_id,
            reason=reason,
        )
        await _release_pins_locked(
            session,
            run_id=run.run_id,
            call_id=call.call_id,
            chain_id=chain_id,
            principal_id=call.principal_id,
            reason=reason,
        )
        core.append_event(
            session, run, "tool_call_denied", {"call_id": str(call.call_id), "reason": reason}
        )
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_DENIED,
            principal_id=call.principal_id,
            run_id=run.run_id,
            call_id=call.call_id,
            payload={"reason": reason, "confirmed_not_sent": True},
        )


async def create_governed_request(
    factory: core.Factory,
    *,
    registry: ToolRegistry,
    principal: Principal,
    namespace: str,
    create_request_id: uuid.UUID,
    tool: str,
    tool_input: dict[str, Any],
    budget_limits: dict[str, Any],
    execution_config: dict[str, Any],
    trace_id: str | None,
    authority_run_id: uuid.UUID | None = None,
    trusted_internal: bool = False,
    chain_id: str = "governance",
    approval_ttl_s: int = 900,
    call_deadline_s: int = 1800,
    max_pending_approvals: int = 100,
) -> GovernedRequestResult:
    """创建治理请求 + 唯一执行 run（同一事务）。

    公共 API 不传 `authority_run_id`：新的独立人类请求建立新授权范围。只有受信任
    内部调用（真实工作流派生）可在 `trusted_internal=True` 时继承 authority；
    即便传入，也必须在事务内验证该 authority run 属于同一主体。
    """
    spec = registry.get(tool)
    parsed = spec.validate_input(tool_input)
    input_json = parsed.model_dump(mode="json")
    digest = request_digest(tool=tool, tool_input=input_json, authority=authority_run_id)
    intent_sha = intent_digest(tool=tool, tool_input=input_json)
    step_args = {"tool": tool, "input": input_json}
    logical_step_id = f"governed/{tool}"

    if authority_run_id is not None and not trusted_internal:
        raise ForbiddenError("公共请求不能自报 authority run")
    if authority_run_id is not None:
        async with factory() as probe:
            parent = await probe.get(Run, authority_run_id)
            if parent is None:
                raise NotFoundError("authority run 不存在")
            if parent.principal_id != principal.principal_id:
                raise ForbiddenError("authority run 不属于当前主体")

    async def _existing(session: AsyncSession) -> Run | None:
        # 去重必须早于创建 run/资源及中途 flush；唯一冲突不一定发生在 commit。
        # hash 碰撞只串行化无关请求，真实身份仍由 namespace/UUID 与主体校验确定。
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"p6:create:{namespace}:{create_request_id}"},
        )
        row = await _get_request(session, namespace, create_request_id)
        if row is None:
            return None
        if row.principal_id != principal.principal_id:
            raise NotFoundError("请求不存在")
        if row.request_sha256 != digest:
            raise RunStateConflictError("相同请求 ID 对应不同内容")
        return await session.get(Run, row.run_id)

    async def _on_create(session: AsyncSession, run: Run) -> None:
        step = await session.scalar(
            select(RunStep).where(
                RunStep.run_id == run.run_id, RunStep.logical_step_id == logical_step_id
            )
        )
        if step is None:
            raise RunStateConflictError("治理步骤未物化")
        await register_governed_step_locked(
            session,
            run,
            step,
            registry=registry,
            principal=principal,
            namespace=namespace,
            create_request_id=create_request_id,
            authority_run_id=authority_run_id,
            budget_limits=budget_limits,
            chain_id=chain_id,
            approval_ttl_s=approval_ttl_s,
            call_deadline_s=call_deadline_s,
            max_pending_approvals=max_pending_approvals,
        )

    if not execution_config.get("action_registry_version"):
        raise ValidationError("治理创建缺少冻结的动作注册表版本")
    execution_config = {
        **execution_config,
        "workflow_engine_version": c.GOVERNED_ENGINE_VERSION,
        "workflow_schema_version": "governed-tools-v1",
        "workflow_business_mode": "governance",
        "governance_policy_version": registry.policy_version,
        "governance_chain_id": chain_id,
        "governance_tool": tool,
        "governance_risk": str(spec.risk),
        "governance_schema_sha256": spec.schema_sha256,
        "governance_intent_sha256": intent_sha,
        "governance_requester_authorization_version": principal.authorization_version,
    }
    run = await core.create_run(
        factory,
        kind=c.GOVERNED_KIND,
        plan=[
            core.PlanStep(
                logical_step_id=logical_step_id,
                operation=c.GOVERNED_OPERATION,
                canonical_args=step_args,
            )
        ],
        budget_limits=budget_limits,
        execution_config=execution_config,
        trace_id=trace_id,
        existing_request=_existing,
        on_create=_on_create,
    )
    async with factory() as session:
        request = await _get_request(session, namespace, create_request_id)
        if request is None:  # pragma: no cover - create_run 已提交
            raise RunStateConflictError("治理请求创建后不可见")
        call = await session.scalar(select(ToolCall).where(ToolCall.run_id == request.run_id))
        if call is None:  # pragma: no cover
            raise RunStateConflictError("治理工具调用创建后不可见")
        approval = await session.scalar(
            select(Approval).where(
                Approval.call_id == call.call_id, Approval.status == ApprovalStatus.PENDING
            )
        )
        return GovernedRequestResult(run=run, request=request, call=call, approval=approval)


# ---------------------------------------------------------------------------
# 资源 pin / 效果占位
# ---------------------------------------------------------------------------


async def _lock_resource_locked(
    session: AsyncSession, *, kind: str, resource_id: str
) -> GovernanceResource:
    await session.execute(
        pg_insert(GovernanceResource)
        .values(resource_kind=kind, resource_id=resource_id)
        .on_conflict_do_nothing(index_elements=["resource_kind", "resource_id"])
    )
    row = await session.get(GovernanceResource, (kind, resource_id), with_for_update=True)
    if row is None:  # pragma: no cover - 唯一键插入后必然可见
        raise RunStateConflictError("资源行加锁失败")
    return row


async def _pin_resource_locked(
    session: AsyncSession,
    *,
    run: Run,
    call: ToolCall,
    spec: ToolSpec,
    resource: tuple[str, str, str | None, str | None],
    principal: Principal,
    chain_id: str,
) -> None:
    kind, resource_id, content_sha, target_name = resource
    row = await _lock_resource_locked(session, kind=kind, resource_id=resource_id)
    if row.status is ResourceStatus.DELETED:
        raise ApprovalDeniedError("资源已删除并保留墓碑，不能复用同一 ID 注册新内容")
    if content_sha is not None:
        if row.content_sha256 is None:
            row.content_sha256 = content_sha
        elif row.content_sha256 != content_sha:
            if spec.name == "export_report":
                raise RunStateConflictError("报告内容已变化：必须绑定已发布的不可变版本")
            active_other = await session.scalar(
                select(func.count())
                .select_from(GovernanceResourcePin)
                .where(
                    GovernanceResourcePin.resource_kind == kind,
                    GovernanceResourcePin.resource_id == resource_id,
                    GovernanceResourcePin.status == PinStatus.ACTIVE,
                )
            )
            if int(active_other or 0) > 0:
                raise RunStateConflictError("资源存在活动 pin，不能替换内容")
            row.content_sha256 = content_sha
            row.resource_version += 1
    if spec.effect_mode == "delete":
        active_other = await session.scalar(
            select(func.count())
            .select_from(GovernanceResourcePin)
            .where(
                GovernanceResourcePin.resource_kind == kind,
                GovernanceResourcePin.resource_id == resource_id,
                GovernanceResourcePin.status == PinStatus.ACTIVE,
                GovernanceResourcePin.call_id != call.call_id,
            )
        )
        if int(active_other or 0) > 0:
            raise ApprovalDeniedError(
                "存在待批/在途/unknown 引用，拒绝物理删除",
                details={"resource_kind": kind, "resource_id": resource_id},
            )
    else:
        # 非删除写入不能越过已存在的删除意图：否则“B 检查无 pin 后 A 新建
        # 删除 pin、B 再导入”会形成“已删资源又被写”的不可解释状态。
        from app.db.models.governance import ToolCall as ToolCallRow

        active_delete = await session.scalar(
            select(func.count())
            .select_from(GovernanceResourcePin)
            .join(ToolCallRow, ToolCallRow.call_id == GovernanceResourcePin.call_id)
            .where(
                GovernanceResourcePin.resource_kind == kind,
                GovernanceResourcePin.resource_id == resource_id,
                GovernanceResourcePin.status == PinStatus.ACTIVE,
                ToolCallRow.tool.in_(("delete_document", "purge_run_data")),
            )
        )
        if int(active_delete or 0) > 0:
            raise RunStateConflictError("资源存在待批/在途删除意图，拒绝新的写入/导入")
    session.add(
        GovernanceResourcePin(
            pin_id=uuid.uuid4(),
            call_id=call.call_id,
            resource_kind=kind,
            resource_id=resource_id,
            content_sha256=row.content_sha256,
            resource_version=row.resource_version,
            status=PinStatus.ACTIVE,
        )
    )
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_RESOURCE_PINNED,
        principal_id=principal.principal_id,
        run_id=run.run_id,
        call_id=call.call_id,
        payload={
            "resource_kind": kind,
            "resource_id": resource_id,
            "resource_version": row.resource_version,
            "content_sha256": row.content_sha256,
            "target": target_name,
        },
    )


async def _open_effect_locked(
    session: AsyncSession,
    *,
    run: Run,
    call: ToolCall,
    effect_key: str,
    spec: ToolSpec,
    principal: Principal,
    chain_id: str,
) -> None:
    existing = await session.get(GovernanceEffect, effect_key, with_for_update=True)
    if existing is not None and existing.status in (EffectStatus.OPEN, EffectStatus.UNKNOWN):
        if existing.call_id != call.call_id:
            raise RunStateConflictError(
                "同一实际效果已有未决占位；不能换 run/请求 ID/审批绕过",
                details={
                    "effect_key": effect_key,
                    "call_id": str(existing.call_id) if existing.call_id else None,
                },
            )
        return
    if existing is None:
        existing = GovernanceEffect(
            effect_key=effect_key,
            authority_run_id=run.authority_run_id or run.run_id,
            call_id=call.call_id,
            capability_family=spec.capability_family,
            status=EffectStatus.OPEN,
        )
        session.add(existing)
    else:
        existing.call_id = call.call_id
        existing.authority_run_id = run.authority_run_id or run.run_id
        existing.status = EffectStatus.OPEN
        existing.closed_at = None
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_EFFECT_OPENED,
        principal_id=principal.principal_id,
        run_id=run.run_id,
        call_id=call.call_id,
        payload={"effect_key": effect_key, "capability_family": spec.capability_family},
    )


async def _release_pins_locked(
    session: AsyncSession,
    *,
    run_id: uuid.UUID,
    call_id: uuid.UUID,
    chain_id: str,
    principal_id: str | None,
    reason: str,
) -> int:
    pins = list(
        (
            await session.scalars(
                select(GovernanceResourcePin)
                .where(
                    GovernanceResourcePin.call_id == call_id,
                    GovernanceResourcePin.status == PinStatus.ACTIVE,
                )
                .with_for_update()
            )
        ).all()
    )
    now = await db_now(session)
    for pin in pins:
        pin.status = PinStatus.RELEASED
        pin.released_at = now
    if pins:
        await append_audit(
            session,
            chain_id=chain_id,
            event_type=c.AUDIT_EVENT_RESOURCE_RELEASED,
            principal_id=principal_id,
            run_id=run_id,
            call_id=call_id,
            payload={"released": len(pins), "reason": reason},
        )
    return len(pins)


async def _close_effect_locked(
    session: AsyncSession,
    *,
    run_id: uuid.UUID,
    call_id: uuid.UUID,
    status: EffectStatus,
    chain_id: str,
    principal_id: str | None,
    reason: str,
) -> None:
    effect = await session.scalar(
        select(GovernanceEffect).where(GovernanceEffect.call_id == call_id).with_for_update()
    )
    if effect is None:
        return
    effect.status = status
    effect.closed_at = await db_now(session)
    await append_audit(
        session,
        chain_id=chain_id,
        event_type=c.AUDIT_EVENT_EFFECT_CLOSED,
        principal_id=principal_id,
        run_id=run_id,
        call_id=call_id,
        payload={"effect_key": effect.effect_key, "status": str(status), "reason": reason},
    )


# ---------------------------------------------------------------------------
# 查询
# ---------------------------------------------------------------------------


async def list_tool_calls(
    factory: core.Factory, run_id: uuid.UUID, *, offset: int = 0, limit: int = 50
) -> list[ToolCall]:
    async with factory() as session:
        return list(
            (
                await session.scalars(
                    select(ToolCall)
                    .where(ToolCall.run_id == run_id)
                    .order_by(ToolCall.created_at, ToolCall.call_id)
                    .offset(offset)
                    .limit(limit)
                )
            ).all()
        )


async def list_approvals(
    factory: core.Factory,
    principal_id: str,
    *,
    statuses: tuple[ApprovalStatus, ...] = (ApprovalStatus.PENDING,),
    offset: int = 0,
    limit: int = 50,
) -> list[Approval]:
    async with factory() as session:
        return list(
            (
                await session.scalars(
                    select(Approval)
                    .where(
                        Approval.requester_principal_id == principal_id,
                        Approval.status.in_(statuses),
                    )
                    .order_by(Approval.expires_at, Approval.approval_id)
                    .offset(offset)
                    .limit(limit)
                )
            ).all()
        )


async def get_call(factory: core.Factory, call_id: uuid.UUID) -> ToolCall:
    async with factory() as session:
        call = await session.get(ToolCall, call_id)
        if call is None:
            raise NotFoundError("工具调用不存在")
        return call


async def get_call_for_principal(
    factory: core.Factory, call_id: uuid.UUID, principal_id: str
) -> ToolCall:
    call = await get_call(factory, call_id)
    if call.principal_id != principal_id:
        raise NotFoundError("工具调用不存在")
    return call


__all__ = [
    "GovernedRequestResult",
    "append_audit",
    "create_governed_request",
    "db_now",
    "ensure_chain",
    "get_call",
    "get_call_for_principal",
    "intent_digest",
    "list_approvals",
    "list_tool_calls",
    "request_digest",
]

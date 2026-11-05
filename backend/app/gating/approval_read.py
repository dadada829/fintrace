"""P7 审批读模型：工具动作许可与历史决定（只读投影）。

只读取既有 `approvals`/`tool_calls`/`approval_grants`/`report_call_bindings`；不创建
审批、不发送工具、不改变许可。最终决定仍由 P6 `decide_approval` 事务判定。

授权边界与既有 P6 列表一致：当前主体只能看到自己作为请求者的审批；无权资源统一
返回“审批不存在”，不泄露其他主体是否存在待办。
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    ApprovalCallView,
    ApprovalDetail,
    ApprovalGrantRef,
    ApprovalHistoryItem,
    ApprovalListPage,
    ApprovalReportRef,
    ApprovalSummary,
    isoformat,
)
from app.db.models.governance import (
    Approval,
    ApprovalGrant,
    GrantStatus,
    RiskLevel,
    ToolCall,
    ToolCallStatus,
)
from app.db.models.report_exports import ReportCallBinding
from app.db.models.runs import Run
from app.errors import NotFoundError
from app.gating.identity import Permission, Principal
from app.gating.repository import db_now

_ACTIVE_GRANTS = (GrantStatus.AVAILABLE, GrantStatus.BOUND)


def _iso(value: Any) -> str | None:
    return isoformat(value)


def _is_expired(approval: Approval, call: ToolCall, now: Any) -> bool:
    if approval.status.value == "expired":
        return True
    if approval.status.value == "pending" and approval.expires_at <= now:
        return True
    return bool(
        approval.status.value == "approved"
        and call.status is ToolCallStatus.PENDING
        and call.deadline_at is not None
        and call.deadline_at <= now
    )


def _can_decide(principal: Principal, approval: Approval, call: ToolCall, now: Any) -> bool:
    if approval.status.value != "pending" or approval.expires_at <= now:
        return False
    if call.status is not ToolCallStatus.PENDING:
        return False
    if not principal.has(Permission.DECIDE_APPROVAL):
        return False
    return not (approval.risk is RiskLevel.L3 and not principal.has(Permission.APPROVE_DESTRUCTIVE))


def _blockers(principal: Principal, approval: Approval, call: ToolCall, now: Any) -> list[str]:
    blockers: list[str] = []
    if approval.status.value != "pending":
        blockers.append("审批已有终态，只能查看历史")
    elif approval.expires_at <= now:
        blockers.append("审批已过期")
    elif call.status is not ToolCallStatus.PENDING:
        blockers.append("工具调用已开始或已进入终态")
    if not principal.has(Permission.DECIDE_APPROVAL):
        blockers.append("当前主体缺少 decide_approval 权限")
    if approval.risk is RiskLevel.L3 and not principal.has(Permission.APPROVE_DESTRUCTIVE):
        blockers.append("批准 L3 破坏性动作需要 approve_destructive 权限")
    return blockers


def _summary(
    approval: Approval,
    call: ToolCall,
    run: Run,
    grant: ApprovalGrant | None,
    binding: ReportCallBinding | None,
    *,
    principal: Principal,
    now: Any,
) -> ApprovalSummary:
    return ApprovalSummary(
        approval_id=approval.approval_id,
        run_id=approval.run_id,
        call_id=approval.call_id,
        status=approval.status.value,
        tool=approval.tool,
        risk=approval.risk.value,
        generation=approval.generation,
        intent_sha256=approval.intent_sha256,
        impact_summary=approval.impact_summary,
        resource_scope=dict(approval.resource_scope or {}),
        target_scope=dict(approval.target_scope or {}),
        budget_scope=dict(approval.budget_scope or {}),
        expires_at=isoformat(approval.expires_at) or "",
        call_deadline_at=_iso(call.deadline_at),
        expected_version=approval.expected_version,
        renewal_count=approval.renewal_count,
        created_at=isoformat(approval.created_at) or "",
        decided_by=approval.decided_by,
        decided_at=_iso(approval.decided_at),
        reason=approval.reason,
        call_status=call.status.value,
        call_attempt=call.attempt,
        call_version=call.version,
        run_status=run.status.value,
        run_kind=run.kind,
        is_expired=_is_expired(approval, call, now),
        can_decide=_can_decide(principal, approval, call, now),
        report=(
            ApprovalReportRef(
                report_key=binding.report_key,
                source_run_id=approval.run_id,
                signoff_id=binding.signoff_id,
                signoff_version=binding.signoff_version,
                approver_id=binding.approver_id,
            )
            if binding is not None
            else None
        ),
        grant=(
            ApprovalGrantRef(
                grant_id=grant.grant_id,
                status=grant.status.value,
                expires_at=isoformat(grant.expires_at) or "",
                attempts=grant.attempts,
            )
            if grant is not None
            else None
        ),
    )


def _history_item(approval: Approval) -> ApprovalHistoryItem:
    return ApprovalHistoryItem(
        approval_id=approval.approval_id,
        generation=approval.generation,
        status=approval.status.value,
        risk=approval.risk.value,
        expected_version=approval.expected_version,
        created_at=isoformat(approval.created_at) or "",
        expires_at=isoformat(approval.expires_at) or "",
        decided_by=approval.decided_by,
        decided_at=_iso(approval.decided_at),
        reason=approval.reason,
        renewal_count=approval.renewal_count,
    )


def _call_view(call: ToolCall) -> ApprovalCallView:
    return ApprovalCallView(
        call_id=call.call_id,
        step_id=call.step_id,
        tool=call.tool,
        operation=call.operation,
        capability_family=call.capability_family,
        risk=call.risk.value,
        status=call.status.value,
        attempt=call.attempt,
        version=call.version,
        args_preview=dict(call.args_preview or {}),
        result_digest=call.result_digest,
        receipt=dict(call.receipt or {}) if call.receipt is not None else None,
        error=call.error,
        created_at=isoformat(call.created_at) or "",
        dispatched_at=_iso(call.dispatched_at),
        finished_at=_iso(call.finished_at),
        deadline_at=_iso(call.deadline_at),
    )


async def _grants_for(
    session: AsyncSession, call_ids: list[uuid.UUID]
) -> dict[uuid.UUID, ApprovalGrant]:
    if not call_ids:
        return {}
    rows = list(
        (
            await session.scalars(
                select(ApprovalGrant)
                .where(
                    ApprovalGrant.call_id.in_(call_ids),
                    ApprovalGrant.status.in_(_ACTIVE_GRANTS),
                )
                .order_by(ApprovalGrant.created_at.desc())
            )
        ).all()
    )
    result: dict[uuid.UUID, ApprovalGrant] = {}
    for row in rows:
        result.setdefault(row.call_id, row)
    return result


async def _bindings_for(
    session: AsyncSession, call_ids: list[uuid.UUID]
) -> dict[uuid.UUID, ReportCallBinding]:
    if not call_ids:
        return {}
    rows = list(
        (
            await session.scalars(
                select(ReportCallBinding).where(ReportCallBinding.call_id.in_(call_ids))
            )
        ).all()
    )
    return {row.call_id: row for row in rows}


async def approvals_page(
    session: AsyncSession,
    principal: Principal,
    *,
    statuses: tuple[str, ...],
    run_id: uuid.UUID | None,
    offset: int,
    limit: int,
) -> ApprovalListPage:
    principal.require(Permission.VIEW)
    now = await db_now(session)
    statement = select(Approval).where(
        Approval.requester_principal_id == principal.principal_id,
        Approval.status.in_(tuple(_status(value) for value in statuses)),
    )
    if run_id is not None:
        statement = statement.where(Approval.run_id == run_id)
    rows = list(
        (
            await session.scalars(
                statement.order_by(Approval.expires_at, Approval.approval_id)
                .offset(offset)
                .limit(limit + 1)
            )
        ).all()
    )
    has_more = len(rows) > limit
    page = rows[:limit]
    call_ids = [row.call_id for row in page]
    run_ids = [row.run_id for row in page]
    calls = (
        {
            row.call_id: row
            for row in (
                await session.scalars(select(ToolCall).where(ToolCall.call_id.in_(call_ids)))
            ).all()
        }
        if call_ids
        else {}
    )
    runs = (
        {
            row.run_id: row
            for row in (await session.scalars(select(Run).where(Run.run_id.in_(run_ids)))).all()
        }
        if run_ids
        else {}
    )
    grants = await _grants_for(session, call_ids)
    bindings = await _bindings_for(session, call_ids)
    items: list[ApprovalSummary] = []
    for approval in page:
        call = calls.get(approval.call_id)
        run = runs.get(approval.run_id)
        if call is None or run is None:  # pragma: no cover - FK 保证
            continue
        items.append(
            _summary(
                approval,
                call,
                run,
                grants.get(call.call_id),
                bindings.get(call.call_id),
                principal=principal,
                now=now,
            )
        )
    return ApprovalListPage(
        server_time=isoformat(now) or "",
        items=items,
        next_offset=offset + limit if has_more else None,
    )


async def approval_detail(
    session: AsyncSession, principal: Principal, approval_id: uuid.UUID
) -> ApprovalDetail:
    principal.require(Permission.VIEW)
    now = await db_now(session)
    approval = await session.get(Approval, approval_id)
    if approval is None or approval.requester_principal_id != principal.principal_id:
        raise NotFoundError("审批不存在")
    call = await session.get(ToolCall, approval.call_id)
    run = await session.get(Run, approval.run_id)
    if call is None or run is None:  # pragma: no cover
        raise NotFoundError("审批关联的工具调用不存在")
    grant = await session.scalar(
        select(ApprovalGrant)
        .where(ApprovalGrant.call_id == call.call_id, ApprovalGrant.status.in_(_ACTIVE_GRANTS))
        .order_by(ApprovalGrant.created_at.desc())
        .limit(1)
    )
    binding = await session.scalar(
        select(ReportCallBinding).where(ReportCallBinding.call_id == call.call_id)
    )
    history = list(
        (
            await session.scalars(
                select(Approval)
                .where(Approval.call_id == call.call_id)
                .order_by(Approval.generation, Approval.created_at)
            )
        ).all()
    )
    return ApprovalDetail(
        server_time=isoformat(now) or "",
        approval=_summary(
            approval,
            call,
            run,
            grant,
            binding,
            principal=principal,
            now=now,
        ),
        call=_call_view(call),
        history=[_history_item(row) for row in history],
        decision_blockers=_blockers(principal, approval, call, now),
    )


def _status(value: str) -> Any:
    from app.db.models.governance import ApprovalStatus

    return ApprovalStatus(value)


__all__ = ["approval_detail", "approvals_page"]

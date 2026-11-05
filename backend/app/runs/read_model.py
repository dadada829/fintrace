"""运行列表、快照、事件分页与历史回放。

只读约定：

- 调用方在读取前设置 `REPEATABLE READ, READ ONLY`；本模块不写任何业务表。
- 快照、事件页和历史回放都由同一只读事务内的已提交版本产生。
- 列表使用 `(created_at, run_id)` 键集分页；计数只在页面内，不泄露不可见 run。
- 历史尝试只由事件重建；`run_steps` 当前行单独作为 `current_state`。
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    MAX_EVENT_LIMIT,
    MAX_PAGE_SIZE,
    MAX_REPLAY_EVENTS,
    MAX_REPLAY_PAGE_SIZE,
    MAX_REPLAY_SCAN_EVENTS,
    SSE_BATCH,
    TERMINAL_RUN_STATUSES,
    ContextAuditSummary,
    EventPage,
    ReplayAttemptsPage,
    ReplayPage,
    ReplayView,
    ReportRef,
    RunListPage,
    RunSnapshot,
    RunSummary,
    StepState,
    isoformat,
)
from app.db.models.diligence import DiligenceArtifact, DiligencePublication
from app.db.models.report_exports import ReportAuthority, ReportGrant
from app.db.models.runs import Run, RunEvent, RunStatus, RunStep
from app.db.models.workflow import RunWorkflow
from app.errors import ValidationError
from app.gating.identity import Permission, Principal
from app.gating.run_access import (
    allowed_run_operations,
    load_run_for_view,
    report_read_access,
)
from app.runs import cursor as cursor_module
from app.runs import replay_cursor
from app.runs.event_projection import build_attempts, event_view


async def list_runs(
    session: AsyncSession,
    principal: Principal,
    *,
    kind: str | None,
    status: RunStatus | None,
    report_available: bool | None,
    cursor: str | None,
    limit: int,
) -> RunListPage:
    from app.gating.run_access import run_visibility_clause

    principal.require(Permission.VIEW_RUN)
    if not 1 <= limit <= MAX_PAGE_SIZE:
        raise ValidationError("列表分页大小超出上限", details={"max_limit": MAX_PAGE_SIZE})
    digest = cursor_module.filter_sha256(
        kind=kind,
        status=status.value if status is not None else None,
        report_available=report_available,
    )
    position = (
        cursor_module.decode_run_cursor(cursor, expected_filters_sha256=digest)
        if cursor is not None
        else None
    )
    publication_exists = exists(
        select(1).select_from(DiligencePublication).where(DiligencePublication.run_id == Run.run_id)
    )
    statement = select(Run).where(run_visibility_clause(principal))
    if kind is not None:
        statement = statement.where(Run.kind == kind)
    if status is not None:
        statement = statement.where(Run.status == status)
    if report_available is not None:
        statement = statement.where(publication_exists if report_available else ~publication_exists)
    if position is not None:
        statement = statement.where(
            or_(
                Run.created_at < position.created_at,
                and_(
                    Run.created_at == position.created_at,
                    Run.run_id < position.run_id,
                ),
            )
        )
    rows = list(
        (
            await session.scalars(
                statement.order_by(Run.created_at.desc(), Run.run_id.desc()).limit(limit + 1)
            )
        ).all()
    )
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = (
        cursor_module.encode_run_cursor(
            created_at=page[-1].created_at,
            run_id=page[-1].run_id,
            filters_sha256=digest,
        )
        if has_more and page
        else None
    )
    run_ids = [row.run_id for row in page]
    published = (
        set(
            (
                await session.scalars(
                    select(DiligencePublication.run_id).where(
                        DiligencePublication.run_id.in_(run_ids)
                    )
                )
            ).all()
        )
        if run_ids
        else set()
    )
    authorities = (
        {
            row.source_run_id: row
            for row in (
                await session.scalars(
                    select(ReportAuthority).where(ReportAuthority.source_run_id.in_(run_ids))
                )
            ).all()
        }
        if run_ids
        else {}
    )
    report_keys = [row.report_key for row in authorities.values()]
    grants = (
        {
            row.report_key: row
            for row in (
                await session.scalars(
                    select(ReportGrant).where(
                        ReportGrant.report_key.in_(report_keys),
                        ReportGrant.principal_id == principal.principal_id,
                    )
                )
            ).all()
        }
        if report_keys
        else {}
    )
    workflows = (
        {
            row.run_id: row
            for row in (
                await session.scalars(select(RunWorkflow).where(RunWorkflow.run_id.in_(run_ids)))
            ).all()
        }
        if run_ids
        else {}
    )

    def read_state(row: Run) -> tuple[bool, str, int | None]:
        if row.run_id not in published:
            return False, "not_published", None
        authority = authorities.get(row.run_id)
        if authority is None:
            return False, "unregistered", None
        grant = grants.get(authority.report_key)
        if grant is None:
            return False, "never_granted", None
        if "read" in set(grant.rights or ()):
            return True, "granted", grant.version
        return False, "revoked", grant.version

    items = []
    for row in page:
        readable, read_access, grant_version = read_state(row)
        items.append(
            RunSummary(
                run_id=row.run_id,
                kind=row.kind,
                status=row.status.value,
                created_at=isoformat(row.created_at) or "",
                updated_at=isoformat(row.updated_at) or "",
                finished_at=isoformat(row.finished_at),
                cancel_requested_at=isoformat(row.cancel_requested_at),
                report_available=row.run_id in published,
                report_version=(
                    authorities[row.run_id].version if row.run_id in authorities else None
                ),
                workflow_phase=(workflows[row.run_id].phase if row.run_id in workflows else None),
                report_readable=readable,
                report_read_access=read_access,
                report_grant_version=grant_version,
            )
        )
    return RunListPage(items=items, next_cursor=next_cursor)


async def run_snapshot(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID
) -> RunSnapshot:
    run = await load_run_for_view(session, principal, run_id)
    steps = list(
        (
            await session.scalars(
                select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_seq)
            )
        ).all()
    )
    workflow: dict[str, Any] | None = None
    workflow_resumable = False
    if run.kind == "due_diligence":
        from app.workflow.domain import Phase
        from app.workflow.repository import read_progress

        workflow = await read_progress(session, run_id)
        wf = await session.get(RunWorkflow, run_id)
        # 与 workflow.resume 的前提一致：只有服务端登记了恢复阶段、且不是等待
        # 外部审批的挂起，才把 resume 作为建议操作返回。
        workflow_resumable = (
            wf is not None
            and wf.phase == Phase.SUSPENDED
            and wf.resume_phase is not None
            and wf.block_reason != "approval_required"
        )
    elif run.kind == "governed_tools":
        row = await session.get(RunWorkflow, run_id)
        workflow = (
            {
                "phase": row.phase,
                "block_reason": row.block_reason,
                "version": row.version,
            }
            if row is not None
            else None
        )
    publication = await session.get(DiligencePublication, run_id)
    authority = await session.scalar(
        select(ReportAuthority).where(ReportAuthority.source_run_id == run_id)
    )
    read_access, readable, grant_version = await report_read_access(
        session, principal, run_id, authority
    )
    if publication is None:
        report = ReportRef(state="not_published", read_access="not_published")
    elif authority is None:
        report = ReportRef(
            state="unregistered",
            artifact_id=publication.artifact_id,
            published_sha256=publication.sha256,
            read_access=read_access,
        )
    else:
        report = ReportRef(
            state="published",
            artifact_id=authority.artifact_id,
            published_sha256=authority.published_sha256,
            version=authority.version,
            decision_id=authority.decision_id,
            readable=readable,
            read_access=read_access,
            grant_version=grant_version,
        )
    audit_config = (run.execution_config or {}).get("p7_context_audit")
    audit_summary = ContextAuditSummary()
    if isinstance(audit_config, dict):
        audit_count = await session.scalar(
            select(func.count())
            .select_from(DiligenceArtifact)
            .where(
                DiligenceArtifact.run_id == run_id,
                DiligenceArtifact.business_key.like("p7-context/%"),
            )
        )
        audit_summary = ContextAuditSummary(
            enabled=bool(audit_config.get("enabled")) if "enabled" in audit_config else None,
            policy_version=audit_config.get("policy_version")
            if isinstance(audit_config.get("policy_version"), str)
            else None,
            template_version=audit_config.get("template_version")
            if isinstance(audit_config.get("template_version"), str)
            else None,
            audit_count=int(audit_count or 0),
        )
    return RunSnapshot(
        run_id=run.run_id,
        kind=run.kind,
        status=run.status.value,
        trace_id=run.trace_id,
        created_at=isoformat(run.created_at) or "",
        updated_at=isoformat(run.updated_at) or "",
        finished_at=isoformat(run.finished_at),
        cancel_requested_at=isoformat(run.cancel_requested_at),
        consumption_stopped=bool(run.consumption_stopped),
        lease_held=run.lease_owner is not None,
        lease_expires_at=isoformat(run.lease_expires_at),
        budget_limits=dict(run.budget_limits or {}),
        budget_snapshot=dict(run.budget_snapshot or {}),
        event_watermark=run.event_seq,
        steps=[
            StepState(
                step_id=row.step_id,
                step_seq=row.step_seq,
                logical_step_id=row.logical_step_id,
                operation=row.operation,
                status=row.status.value,
                attempt=row.attempt,
                error=row.error,
                started_at=isoformat(row.started_at),
                finished_at=isoformat(row.finished_at),
            )
            for row in steps
        ],
        workflow=workflow,
        report=report,
        allowed_operations=allowed_run_operations(
            principal, run, workflow_resumable=workflow_resumable
        ),
        context_audit=audit_summary,
    )


async def events_page(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    *,
    after: int,
    limit: int,
) -> EventPage:
    run = await load_run_for_view(session, principal, run_id)
    if after < 0 or after > run.event_seq:
        raise ValidationError(
            "事件游标超出当前 run 范围",
            details={"after": after, "watermark": run.event_seq},
        )
    if not 1 <= limit <= MAX_EVENT_LIMIT:
        raise ValidationError("事件分页大小超出上限", details={"max_limit": MAX_EVENT_LIMIT})
    rows = list(
        (
            await session.scalars(
                select(RunEvent)
                .where(RunEvent.run_id == run_id, RunEvent.event_id > after)
                .order_by(RunEvent.event_id)
                .limit(limit)
            )
        ).all()
    )
    page = rows
    next_after = page[-1].event_id if page else after
    terminal = run.status.value in TERMINAL_RUN_STATUSES and next_after >= run.event_seq
    return EventPage(
        run_id=run_id,
        watermark=run.event_seq,
        terminal=terminal,
        next_after=next_after,
        events=[event_view(row) for row in page],
    )


async def raw_events_after(
    session: AsyncSession, run_id: uuid.UUID, after: int, *, limit: int = SSE_BATCH
) -> list[RunEvent]:
    """SSE 批量读取；调用方已完成授权并校验游标。"""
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


async def replay(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    *,
    watermark: int | None,
) -> ReplayView:
    run = await load_run_for_view(session, principal, run_id)
    bound = run.event_seq if watermark is None else watermark
    if bound < 0 or bound > run.event_seq:
        raise ValidationError(
            "回放水位超出当前 run 范围",
            details={"watermark": bound, "current": run.event_seq},
        )
    total = await session.scalar(
        select(func.count())
        .select_from(RunEvent)
        .where(RunEvent.run_id == run_id, RunEvent.event_id <= bound)
    )
    if int(total or 0) > MAX_REPLAY_EVENTS:
        raise ValidationError(
            "回放范围事件数超过单次上限，请用事件分页读取",
            details={"events": int(total or 0), "max_events": MAX_REPLAY_EVENTS},
        )
    events = list(
        (
            await session.scalars(
                select(RunEvent)
                .where(RunEvent.run_id == run_id, RunEvent.event_id <= bound)
                .order_by(RunEvent.event_id)
            )
        ).all()
    )
    attempts, reasons, _ = build_attempts(events)
    reasons = list(dict.fromkeys(reasons))
    current = await run_snapshot(session, principal, run_id)
    incomplete = bool(reasons) or any(not item.complete for item in attempts)
    return ReplayView(
        run_id=run_id,
        watermark=bound,
        incomplete=incomplete,
        incomplete_reasons=reasons,
        timeline=[event_view(row) for row in events],
        attempts=attempts,
        current_state=current,
    )


async def replay_page(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    *,
    cursor: str | None,
    watermark: int | None,
    after: int | None,
    limit: int,
    type_: str | None,
    step_id: uuid.UUID | None,
) -> ReplayPage:
    """冻结水位的事件分页；游标绑定 run/过滤条件/schema/水位。"""
    run = await load_run_for_view(session, principal, run_id)
    if not 1 <= limit <= MAX_REPLAY_PAGE_SIZE:
        raise ValidationError("回放分页大小超出上限", details={"max_limit": MAX_REPLAY_PAGE_SIZE})
    if type_ is not None and (not type_.strip() or len(type_) > 128):
        raise ValidationError("事件类型过滤非法")
    type_ = type_.strip() if type_ is not None else None

    bound: int
    position: int
    try:
        if cursor is not None:
            peeked = replay_cursor.peek_replay_cursor(cursor)
            if peeked.run_id != run_id:
                raise replay_cursor.ReplayCursorError("回放游标不属于当前任务")
            if watermark is not None and watermark != peeked.watermark:
                raise replay_cursor.ReplayCursorError("回放游标水位与请求参数不一致")
            bound = peeked.watermark
            position = peeked.after
        else:
            bound = run.event_seq if watermark is None else watermark
            position = 0 if after is None else after
    except replay_cursor.ReplayCursorError as exc:
        raise ValidationError(str(exc)) from exc

    if bound < 0 or bound > run.event_seq:
        raise ValidationError(
            "回放水位超出当前 run 范围",
            details={"watermark": bound, "current": run.event_seq},
        )
    if position < 0 or position > bound:
        raise ValidationError(
            "回放游标超出冻结水位范围",
            details={"after": position, "watermark": bound},
        )
    digest = replay_cursor.filter_sha256(type_=type_, step_id=step_id, watermark=bound)
    if cursor is not None:
        try:
            decoded = replay_cursor.decode_replay_cursor(
                cursor, run_id=run_id, expected_filters_sha256=digest
            )
        except replay_cursor.ReplayCursorError as exc:
            raise ValidationError(str(exc)) from exc
        position = decoded.after

    conditions = [RunEvent.run_id == run_id, RunEvent.event_id <= bound]
    if type_ is not None:
        conditions.append(RunEvent.type == type_)
    if step_id is not None:
        conditions.append(RunEvent.payload["step_id"].astext == str(step_id))

    total = await session.scalar(select(func.count()).select_from(RunEvent).where(*conditions))
    rows = list(
        (
            await session.scalars(
                select(RunEvent)
                .where(*conditions, RunEvent.event_id > position)
                .order_by(RunEvent.event_id)
                .limit(limit + 1)
            )
        ).all()
    )
    has_more = len(rows) > limit
    page = rows[:limit]
    next_after = page[-1].event_id if page else position
    event_types = list(
        (
            await session.scalars(
                select(RunEvent.type)
                .where(RunEvent.run_id == run_id, RunEvent.event_id <= bound)
                .distinct()
                .order_by(RunEvent.type)
            )
        ).all()
    )
    return ReplayPage(
        run_id=run_id,
        watermark=bound,
        event_total=int(total or 0),
        after=position,
        limit=limit,
        type=type_,
        step_id=step_id,
        event_types=event_types,
        next_after=next_after,
        next_cursor=(
            replay_cursor.encode_replay_cursor(
                run_id=run_id, watermark=bound, after=next_after, filters_sha256=digest
            )
            if has_more
            else None
        ),
        has_more=has_more,
        timeline=[event_view(row) for row in page],
    )


async def replay_attempts(
    session: AsyncSession,
    principal: Principal,
    run_id: uuid.UUID,
    *,
    watermark: int | None,
) -> ReplayAttemptsPage:
    """在冻结水位内重建全部尝试；超过扫描上限时受控失败，不静默截断。"""
    run = await load_run_for_view(session, principal, run_id)
    bound = run.event_seq if watermark is None else watermark
    if bound < 0 or bound > run.event_seq:
        raise ValidationError(
            "回放水位超出当前 run 范围",
            details={"watermark": bound, "current": run.event_seq},
        )
    total = await session.scalar(
        select(func.count())
        .select_from(RunEvent)
        .where(RunEvent.run_id == run_id, RunEvent.event_id <= bound)
    )
    event_total = int(total or 0)
    if event_total > MAX_REPLAY_SCAN_EVENTS:
        raise ValidationError(
            "回放尝试重建超过扫描上限，请缩小回放范围",
            details={"events": event_total, "max_events": MAX_REPLAY_SCAN_EVENTS},
        )
    events = list(
        (
            await session.scalars(
                select(RunEvent)
                .where(RunEvent.run_id == run_id, RunEvent.event_id <= bound)
                .order_by(RunEvent.event_id)
            )
        ).all()
    )
    attempts, reasons, _ = build_attempts(events)
    reasons = list(dict.fromkeys(reasons))
    return ReplayAttemptsPage(
        run_id=run_id,
        watermark=bound,
        event_total=event_total,
        incomplete=bool(reasons) or any(not item.complete for item in attempts),
        incomplete_reasons=reasons,
        attempts=attempts,
    )


__all__ = [
    "events_page",
    "list_runs",
    "raw_events_after",
    "replay",
    "replay_attempts",
    "replay_page",
    "run_snapshot",
]

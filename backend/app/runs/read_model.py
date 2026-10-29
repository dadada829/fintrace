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
    SSE_BATCH,
    TERMINAL_RUN_STATUSES,
    EventPage,
    ReplayView,
    ReportRef,
    RunListPage,
    RunSnapshot,
    RunSummary,
    StepState,
    isoformat,
)
from app.db.models.diligence import DiligencePublication
from app.db.models.report_exports import ReportAuthority
from app.db.models.runs import Run, RunEvent, RunStatus, RunStep
from app.db.models.workflow import RunWorkflow
from app.errors import ValidationError
from app.gating.identity import Permission, Principal
from app.gating.run_access import load_run_for_view
from app.runs import cursor as cursor_module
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
    items = [
        RunSummary(
            run_id=row.run_id,
            kind=row.kind,
            status=row.status.value,
            created_at=isoformat(row.created_at) or "",
            updated_at=isoformat(row.updated_at) or "",
            finished_at=isoformat(row.finished_at),
            cancel_requested_at=isoformat(row.cancel_requested_at),
            report_available=row.run_id in published,
            report_version=(authorities[row.run_id].version if row.run_id in authorities else None),
            workflow_phase=(workflows[row.run_id].phase if row.run_id in workflows else None),
        )
        for row in page
    ]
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
    if run.kind == "due_diligence":
        from app.workflow.repository import read_progress

        workflow = await read_progress(session, run_id)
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
    if publication is None:
        report = ReportRef(state="not_published")
    elif authority is None:
        report = ReportRef(
            state="unregistered",
            artifact_id=publication.artifact_id,
            published_sha256=publication.sha256,
        )
    else:
        report = ReportRef(
            state="published",
            artifact_id=authority.artifact_id,
            published_sha256=authority.published_sha256,
            version=authority.version,
            decision_id=authority.decision_id,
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


__all__ = [
    "events_page",
    "list_runs",
    "raw_events_after",
    "replay",
    "run_snapshot",
]

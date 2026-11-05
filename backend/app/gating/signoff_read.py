"""P7 报告内容签核读模型与决定结果投影（只读 + 复用 P6 写事务）。

内容签核与工具动作许可分开：

- 报告 `read` 授权决定能否阅读正文；`signoff` 授权决定能否签核；
- 自动创建者授权只给 `read`，不会产生 `signoff`；
- 阅读/签核不依赖 `report_export` 配置，也不触发导出或外部发送。
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.read_models import (
    SignoffDecisionView,
    SignoffDetail,
    SignoffListPage,
    SignoffSummary,
    isoformat,
)
from app.db.models.report_exports import ReportAuthority, ReportGrant, ReportSignoff
from app.db.models.runs import Run
from app.errors import NotFoundError
from app.gating.identity import Permission, Principal
from app.gating.repository import db_now


def decision_view(row: ReportSignoff) -> SignoffDecisionView:
    return SignoffDecisionView(
        decision_id=row.decision_id,
        report_key=row.report_key,
        version=row.version,
        decision=row.decision,
        actor_id=row.actor_id,
        reason=row.reason,
        bytes_sha256=row.bytes_sha256,
        serialization_version=row.serialization_version,
        policy_version=row.policy_version,
        created_at=isoformat(row.created_at) or "",
    )


def _rights(grant: ReportGrant | None) -> set[str]:
    return set(grant.rights or ()) if grant is not None else set()


async def _summary(
    session: AsyncSession,
    principal: Principal,
    authority: ReportAuthority,
    grant: ReportGrant | None,
) -> SignoffSummary | None:
    run = await session.get(Run, authority.source_run_id)
    if run is None:  # pragma: no cover - FK 保证
        return None
    rights = _rights(grant)
    latest = await session.scalar(
        select(ReportSignoff)
        .where(ReportSignoff.report_key == authority.report_key)
        .order_by(ReportSignoff.version.desc())
        .limit(1)
    )
    can_read = bool(principal.has(Permission.VIEW_REPORT_CONTENT) and "read" in rights)
    can_sign = bool(
        can_read and principal.has(Permission.SIGN_REPORT_CONTENT) and "signoff" in rights
    )
    return SignoffSummary(
        run_id=authority.source_run_id,
        report_key=authority.report_key,
        artifact_id=authority.artifact_id,
        published_sha256=authority.published_sha256,
        bytes_sha256=(latest.bytes_sha256 if latest is not None else authority.published_sha256),
        version=authority.version,
        decision_id=authority.decision_id,
        current_decision=latest.decision if latest is not None else None,
        can_read=can_read,
        can_sign=can_sign,
        read_grant_version=grant.version if grant is not None else None,
        signoff_grant_version=grant.version if grant is not None else None,
        run_status=run.status.value,
        run_kind=run.kind,
        latest=decision_view(latest) if latest is not None else None,
    )


def _blockers(principal: Principal, summary: SignoffSummary) -> list[str]:
    blockers: list[str] = []
    if not summary.can_read:
        blockers.append("当前身份没有该报告的 read 授权，不能审阅正文")
    if not principal.has(Permission.SIGN_REPORT_CONTENT):
        blockers.append("当前主体缺少 sign_report_content 权限")
    if summary.read_grant_version is None:
        blockers.append("当前身份没有报告授权行")
    elif not summary.can_sign:
        blockers.append("当前报告授权不包含 signoff，或缺少阅读前提")
    return blockers


async def signoffs_page(
    session: AsyncSession,
    principal: Principal,
    *,
    offset: int,
    limit: int,
) -> SignoffListPage:
    principal.require(Permission.VIEW)
    now = await db_now(session)
    rows = list(
        (
            await session.scalars(
                select(ReportGrant)
                .where(ReportGrant.principal_id == principal.principal_id)
                .order_by(ReportGrant.report_key)
            )
        ).all()
    )
    visible: list[SignoffSummary] = []
    for grant in rows:
        if not (_rights(grant) & {"read", "signoff"}):
            continue
        authority = await session.get(ReportAuthority, grant.report_key)
        if authority is None:  # pragma: no cover - FK 保证
            continue
        summary = await _summary(session, principal, authority, grant)
        if summary is not None:
            visible.append(summary)
    page = visible[offset : offset + limit]
    return SignoffListPage(
        server_time=isoformat(now) or "",
        items=page,
        next_offset=offset + limit if len(visible) > offset + limit else None,
    )


async def signoff_detail(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID
) -> SignoffDetail:
    principal.require(Permission.VIEW)
    now = await db_now(session)
    authority = await session.scalar(
        select(ReportAuthority).where(ReportAuthority.source_run_id == run_id)
    )
    if authority is None:
        raise NotFoundError("报告不存在")
    grant = await session.get(ReportGrant, (authority.report_key, principal.principal_id))
    if grant is None or not (_rights(grant) & {"read", "signoff"}):
        raise NotFoundError("报告不存在")
    summary = await _summary(session, principal, authority, grant)
    if summary is None:  # pragma: no cover
        raise NotFoundError("报告不存在")
    history = list(
        (
            await session.scalars(
                select(ReportSignoff)
                .where(ReportSignoff.report_key == authority.report_key)
                .order_by(ReportSignoff.version)
            )
        ).all()
    )
    return SignoffDetail(
        server_time=isoformat(now) or "",
        item=summary,
        history=[decision_view(row) for row in history],
        blockers=_blockers(principal, summary),
    )


__all__ = ["decision_view", "signoff_detail", "signoffs_page"]

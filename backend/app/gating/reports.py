"""已发布报告的授权和签核。运维授权与人类决定共享持久状态头，不发送业务动作。"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.report_exports import ReportAuthority, ReportGrant, ReportSignoff
from app.db.models.runs import Run
from app.diligence import store
from app.diligence.analysis import DiligenceAnalysis, render_diligence, verify_diligence
from app.errors import (
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    UnauthorizedError,
    ValidationError,
)
from app.gating.identity import Permission, Principal, load_current_principal
from app.gating.repository import _lock_resource_locked, append_audit
from app.runs.canonical import canonical_json

SERIALIZATION_VERSION = "report-json-canonical-v2"
SIGNOFF_POLICY = "p6-report-signoff-v1"
MAX_REPORT_BYTES = 1_048_576
REPORT_RIGHTS = frozenset({"read", "signoff", "export"})


@dataclass(frozen=True)
class PublishedReport:
    source_run_id: uuid.UUID
    artifact_id: uuid.UUID
    published_sha256: str
    data: bytes

    @property
    def report_key(self) -> str:
        return f"{self.source_run_id}/{self.artifact_id}"

    @property
    def bytes_sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


async def verified_publication(session: AsyncSession, run_id: uuid.UUID) -> PublishedReport:
    """复用 P5 确定性核验和渲染，返回唯一的不可变发送字节。调用前先鉴权。"""
    published = await store.published_report(session, run_id)
    row = await store.artifact(session, run_id, "report/0")
    run = await session.get(Run, run_id)
    if run is None or str(row.artifact_id) != published["artifact_id"]:
        raise RunStateConflictError("发布记录与最终报告身份不一致")
    verified = await store.artifact(session, run_id, "verified-report")
    if verified.payload.get("artifact_sha256") != row.sha256:
        raise RunStateConflictError("报告缺少同版本核验记录")
    inputs = await store.load_inputs(session, run.execution_config["diligence_input_sha256"])
    report = DiligenceAnalysis.model_validate(row.payload["report"])
    verify_diligence(report, inputs)
    rendered = render_diligence(report)
    if row.payload.get("markdown") != rendered.markdown or row.payload.get(
        "grounding"
    ) != rendered.model_dump(mode="json", exclude={"markdown"}):
        raise RunStateConflictError("报告渲染与已核验内容不一致")
    reader = row.payload.get("reader")
    if reader is None:
        if verified.payload.get("reader_required") is True:
            raise RunStateConflictError("报告缺少已校验的业务正文")
    else:
        from app.diligence.report_writing import ReaderDocument, validate_reader_document

        try:
            checked_reader = ReaderDocument.model_validate(reader)
            validate_reader_document(checked_reader, report, inputs)
        except ValueError as exc:
            raise RunStateConflictError("报告正文未通过发布版本校验") from exc
    data = canonical_json(store.checked(row)).encode("utf-8")
    if len(data) > MAX_REPORT_BYTES:
        raise RunStateConflictError("报告超过单产物字节上限")
    return PublishedReport(run_id, row.artifact_id, row.sha256, data)


async def authority_for_run(session: AsyncSession, run_id: uuid.UUID) -> ReportAuthority:
    row = await session.scalar(
        select(ReportAuthority).where(ReportAuthority.source_run_id == run_id)
    )
    if row is None:
        raise NotFoundError("报告不存在")
    return row


async def lock_report(
    session: AsyncSession,
    report_key: str,
    *,
    principals: dict[str, tuple[Permission, ...]],
) -> tuple[ReportAuthority, dict[str, Principal], dict[str, ReportGrant]]:
    """主体 → 授权 → 共享资源 → 状态头。调用方可持自己的 run，不能反向获取其他 run。"""
    current = {
        pid: await load_current_principal(session, pid, required_permissions=principals[pid])
        for pid in sorted(principals)
    }
    grants: dict[str, ReportGrant] = {}
    for pid in sorted(principals):
        grant = await session.get(
            ReportGrant, (report_key, pid), with_for_update=True, populate_existing=True
        )
        if grant is None:
            raise NotFoundError("报告不存在")
        grants[pid] = grant
    await _lock_resource_locked(session, kind="report", resource_id=report_key)
    head = await session.get(
        ReportAuthority, report_key, with_for_update=True, populate_existing=True
    )
    if head is None:
        raise NotFoundError("报告不存在")
    return head, current, grants


def require_rights(grant: ReportGrant, *rights: str, version: int | None = None) -> None:
    if not set(rights).issubset(grant.rights) or (version is not None and grant.version != version):
        raise NotFoundError("报告不存在")


async def read_authorized(
    session: AsyncSession, principal: Principal, run_id: uuid.UUID
) -> PublishedReport:
    head = await authority_for_run(session, run_id)
    try:
        head, _, grants = await lock_report(
            session,
            head.report_key,
            principals={principal.principal_id: (Permission.VIEW_REPORT_CONTENT,)},
        )
        require_rights(grants[principal.principal_id], "read")
    except (ForbiddenError, UnauthorizedError) as exc:
        # 入口认证仍返回 401；已认证但当前全局政策或报告授权不足时，
        # 不用 403 区分已登记报告与不存在的报告。
        raise NotFoundError("报告不存在") from exc
    report = await verified_publication(session, run_id)
    if report.artifact_id != head.artifact_id or report.published_sha256 != head.published_sha256:
        raise RunStateConflictError("已授权报告版本不一致")
    return report


async def set_report_grant(
    session: AsyncSession,
    *,
    source_run_id: uuid.UUID,
    principal_id: str,
    rights: list[str],
    expected_version: int,
    reason: str,
    chain_id: str,
) -> ReportGrant:
    """仅受信任 CLI 调用；无 Web 授权入口。空 rights 显式撤销，永不删除版本行。"""
    if not set(rights).issubset(REPORT_RIGHTS) or not reason.strip() or expected_version < 0:
        raise ValidationError("报告授权的权限、版本或理由非法")
    report = await verified_publication(session, source_run_id)
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": "p6-report-register:" + report.report_key},
    )
    await load_current_principal(session, principal_id)
    grant = await session.get(
        ReportGrant, (report.report_key, principal_id), with_for_update=True, populate_existing=True
    )
    await _lock_resource_locked(session, kind="report", resource_id=report.report_key)
    await session.execute(
        insert(ReportAuthority)
        .values(
            report_key=report.report_key,
            source_run_id=source_run_id,
            artifact_id=report.artifact_id,
            published_sha256=report.published_sha256,
        )
        .on_conflict_do_nothing(index_elements=["report_key"])
    )
    head = await session.get(ReportAuthority, report.report_key, with_for_update=True)
    if head is None or head.published_sha256 != report.published_sha256:
        raise RunStateConflictError("报告授权身份冲突")
    if (grant.version if grant else 0) != expected_version:
        raise RunStateConflictError("报告授权版本已变化")
    if grant is None:
        grant = ReportGrant(report_key=report.report_key, principal_id=principal_id, version=1)
        session.add(grant)
    else:
        grant.version += 1
    grant.rights = sorted(set(rights))
    await append_audit(
        session,
        chain_id=chain_id,
        event_type="report.grant_changed",
        principal_id=principal_id,
        run_id=source_run_id,
        payload={
            "report_key": report.report_key,
            "version": grant.version,
            "rights": grant.rights,
            "reason": reason,
        },
    )
    return grant


def signoff_view(row: ReportSignoff) -> dict[str, Any]:
    return {
        "decision_id": str(row.decision_id),
        "report_key": row.report_key,
        "version": row.version,
        "decision": row.decision,
        "actor_id": row.actor_id,
        "bytes_sha256": row.bytes_sha256,
        "serialization_version": row.serialization_version,
        "policy_version": row.policy_version,
    }


async def decide_signoff(
    session: AsyncSession,
    principal: Principal,
    *,
    source_run_id: uuid.UUID,
    request_id: uuid.UUID,
    expected_version: int,
    published_sha256: str,
    bytes_sha256: str,
    decision: str,
    reason: str,
    chain_id: str,
    operator_withdraw: bool = False,
) -> ReportSignoff:
    # 仅受信任 CLI 能选择此分支；Web 模型禁止该字段，主体和报告权限仍需有效。
    if operator_withdraw and decision != "withdraw":
        raise ValidationError("运维例外仅允许撤回")
    if decision not in {"approve", "reject", "withdraw"} or not reason.strip():
        raise ValidationError("签核决定或理由非法")
    head = await authority_for_run(session, source_run_id)
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"p6-report-decision:{principal.principal_id}:{request_id}"},
    )
    head, current, grants = await lock_report(
        session,
        head.report_key,
        principals={
            principal.principal_id: (Permission.VIEW_REPORT_CONTENT, Permission.SIGN_REPORT_CONTENT)
        },
    )
    actor = current[principal.principal_id]
    grant = grants[principal.principal_id]
    require_rights(grant, "read", "signoff")
    digest = hashlib.sha256(
        canonical_json(
            {
                "run_id": str(source_run_id),
                "version": expected_version,
                "published_sha256": published_sha256,
                "bytes_sha256": bytes_sha256,
                "decision": decision,
                "reason": reason,
                "operator_withdraw": operator_withdraw,
            }
        ).encode()
    ).hexdigest()
    previous = await session.scalar(
        select(ReportSignoff).where(
            ReportSignoff.actor_id == principal.principal_id, ReportSignoff.request_id == request_id
        )
    )
    if previous is not None:
        if previous.request_sha256 != digest:
            raise RunStateConflictError("签核请求身份已绑定不同内容")
        return previous
    if head.version != expected_version:
        raise RunStateConflictError("签核状态版本已变化")
    report = await verified_publication(session, source_run_id)
    if published_sha256 != head.published_sha256 or bytes_sha256 != report.bytes_sha256:
        raise RunStateConflictError("签核内容与发布版本不一致")
    if decision == "withdraw":
        old = await session.get(ReportSignoff, head.decision_id) if head.decision_id else None
        if (
            old is None
            or old.decision != "approve"
            or (not operator_withdraw and old.actor_id != actor.principal_id)
        ):
            raise NotFoundError("不存在当前主体可撤回的签核")
    row = ReportSignoff(
        decision_id=uuid.uuid4(),
        report_key=head.report_key,
        version=head.version + 1,
        actor_id=actor.principal_id,
        request_id=request_id,
        request_sha256=digest,
        decision=decision,
        reason=reason,
        actor_authorization_version=actor.authorization_version,
        grant_version=grant.version,
        policy_version=SIGNOFF_POLICY + ("/operator-withdraw" if operator_withdraw else ""),
        bytes_sha256=bytes_sha256,
        serialization_version=SERIALIZATION_VERSION,
    )
    session.add(row)
    await session.flush()
    head.version = row.version
    head.decision_id = row.decision_id
    await append_audit(
        session,
        chain_id=chain_id,
        event_type="report.signoff_decided",
        principal_id=actor.principal_id,
        run_id=source_run_id,
        payload=signoff_view(row),
    )
    return row

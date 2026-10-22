"""真实报告治理绑定：在持久发送事务中重验授权，网络只接收锁外核验的同一份字节。"""

from __future__ import annotations

import base64
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.governance import ToolCall
from app.db.models.report_exports import ReportCallBinding, ReportSignoff
from app.db.models.runs import Run, RunStep
from app.errors import ForbiddenError, NotFoundError, RunStateConflictError
from app.gating.identity import Permission, Principal
from app.gating.reports import SIGNOFF_POLICY, lock_report, require_rights, verified_publication
from app.mcp.report_types import (
    CAPABILITY,
    MAX_RECEIPT_BYTES,
    SERIALIZATION_VERSION,
    ReportExportIntent,
    ReportResult,
    ReportWire,
    business_scope,
    digest,
    effect_key,
)
from app.runs.canonical import canonical_json, verify_canonical_args


@dataclass(frozen=True)
class ReportAdmission:
    report_key: str
    signoff_id: uuid.UUID
    signoff_version: int
    requester_grant_version: int


async def _authorize(
    session: AsyncSession,
    requester_id: str,
    intent: ReportExportIntent,
    *,
    binding: ReportCallBinding | None = None,
    approver: Principal | None = None,
) -> ReportAdmission:
    decision = await session.get(ReportSignoff, uuid.UUID(intent.signoff_id))
    if decision is None or decision.report_key != intent.report_id:
        raise NotFoundError("报告签核不存在")
    permissions: dict[str, set[Permission]] = {}
    for actor, rights in (
        (requester_id, {Permission.SUBMIT_INTENT}),
        (decision.actor_id, {Permission.VIEW_REPORT_CONTENT, Permission.SIGN_REPORT_CONTENT}),
    ):
        permissions.setdefault(actor, set()).update(rights)
    approver_id = approver.principal_id if approver else (binding.approver_id if binding else None)
    if approver_id is not None:
        permissions.setdefault(approver_id, set()).add(Permission.DECIDE_APPROVAL)
    head, current, grants = await lock_report(
        session,
        intent.report_id,
        principals={pid: tuple(values) for pid, values in permissions.items()},
    )
    require_rights(
        grants[requester_id],
        "read",
        "export",
        version=binding.requester_grant_version if binding else None,
    )
    require_rights(grants[decision.actor_id], "read", "signoff", version=decision.grant_version)
    if (
        head.decision_id != decision.decision_id
        or head.version != intent.signoff_version
        or head.version != decision.version
        or decision.decision != "approve"
        or decision.policy_version != SIGNOFF_POLICY
        or decision.actor_authorization_version != current[decision.actor_id].authorization_version
        or head.published_sha256 != intent.report_sha256
        or str(head.source_run_id) != intent.source_run_id
        or str(head.artifact_id) != intent.artifact_id
        or decision.bytes_sha256 != intent.bytes_sha256
        or decision.serialization_version != intent.serialization_version
        or intent.serialization_version != SERIALIZATION_VERSION
    ):
        raise ForbiddenError("报告签核或授权版本已变化，禁止发送")
    if binding is not None and (
        binding.report_key != intent.report_id
        or binding.signoff_id != decision.decision_id
        or binding.signoff_version != intent.signoff_version
    ):
        raise ForbiddenError("治理调用与冻结签核绑定不一致")
    if approver_id is not None:
        if approver is None and binding is None:
            raise ForbiddenError("报告调用缺少批准者的冻结授权绑定")
        require_rights(
            grants[approver_id],
            "read",
            version=binding.approver_grant_version if approver is None and binding else None,
        )
        if approver is not None and binding is not None:
            binding.approver_id = approver_id
            binding.approver_grant_version = grants[approver_id].version
    return ReportAdmission(
        intent.report_id, decision.decision_id, head.version, grants[requester_id].version
    )


async def admit_report(
    session: AsyncSession, requester_id: str, value: dict[str, Any]
) -> ReportAdmission:
    intent = ReportExportIntent.model_validate(value)
    admission = await _authorize(session, requester_id, intent)
    report = await verified_publication(session, uuid.UUID(intent.source_run_id))
    if report.report_key != intent.report_id or report.bytes_sha256 != intent.bytes_sha256:
        raise ForbiddenError("报告的实际发布字节与申请不一致")
    return admission


def bind_report_call(session: AsyncSession, call_id: uuid.UUID, admission: ReportAdmission) -> None:
    session.add(
        ReportCallBinding(
            call_id=call_id,
            report_key=admission.report_key,
            signoff_id=admission.signoff_id,
            signoff_version=admission.signoff_version,
            requester_grant_version=admission.requester_grant_version,
        )
    )


async def lock_bound_call(
    session: AsyncSession, call: ToolCall, *, approver: Principal | None = None
) -> None:
    if call.capability_family != CAPABILITY:
        return
    binding = await session.get(ReportCallBinding, call.call_id)
    step = await session.get(RunStep, call.step_id)
    if binding is None or step is None:
        raise ForbiddenError("报告治理调用缺少冻结授权绑定")
    if approver is None and binding.approver_id is None:
        raise ForbiddenError("报告尚未取得有报告读取资格的批准")
    if approver is not None and call.principal_id != approver.principal_id:
        raise NotFoundError("审批不存在")
    verify_canonical_args(
        step.canonical_args,
        step.canonical_args_sha256,
        canonicalization_version=step.canonicalization_version,
    )
    intent = ReportExportIntent.model_validate(step.canonical_args["input"])
    await _authorize(session, call.principal_id, intent, binding=binding, approver=approver)


async def prepare_wire(
    session: AsyncSession, call: ToolCall, step: RunStep, run: Run
) -> ReportWire:
    intent = ReportExportIntent.model_validate(step.canonical_args["input"])
    report = await verified_publication(session, uuid.UUID(intent.source_run_id))
    if report.report_key != intent.report_id or report.bytes_sha256 != intent.bytes_sha256:
        raise ForbiddenError("已核验报告字节与冻结意图不一致")
    manifest = run.execution_config["report_export"]
    return ReportWire(
        deployment_id=manifest["deployment_id"],
        storage_id=manifest["storage_id"],
        principal_id=call.principal_id,
        intent=intent,
        effect_key=effect_key(manifest["deployment_id"], call.principal_id, intent),
        business_sha256=digest(business_scope(intent)),
        body_base64=base64.b64encode(report.data).decode(),
    )


def verified_result(
    value: dict[str, Any],
    *,
    call: ToolCall,
    step: RunStep,
    run: Run,
    request_sha: str | None = None,
) -> ReportResult:
    intent = ReportExportIntent.model_validate(step.canonical_args["input"])
    result = ReportResult.model_validate(value)
    manifest = run.execution_config["report_export"]
    expected = {
        "deployment_id": manifest["deployment_id"],
        "storage_id": manifest["storage_id"],
        "call_id": str(call.call_id),
        "request_fingerprint": call.action_fingerprint,
        "request_sha256": request_sha or (call.receipt or {}).get("report_request_sha256"),
        "principal_id": call.principal_id,
        "report_key": intent.report_id,
        "effect_key": effect_key(manifest["deployment_id"], call.principal_id, intent),
        "business_sha256": digest(business_scope(intent)),
        "published_sha256": intent.report_sha256,
        "bytes_sha256": intent.bytes_sha256,
        "serialization_version": intent.serialization_version,
        "target": intent.target,
    }
    material = result.model_dump(mode="json")
    if (
        any(material[key] != expected_value for key, expected_value in expected.items())
        or len(canonical_json(material).encode()) > MAX_RECEIPT_BYTES
    ):
        raise RunStateConflictError("真实报告回执的部署/调用/请求/产物身份不一致")
    return result

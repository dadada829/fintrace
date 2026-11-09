"""Owner-scoped version decisions and bounded continuation of an existing Run."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.acquisition import repository as store
from app.acquisition.contracts import (
    AcquisitionIntent,
    ConfirmRequest,
    ControlRequest,
    DiscoveryResult,
    IssuerRecord,
    ResumeRequest,
    SelectionDecision,
    digest,
    eligible_candidates,
    select_candidate,
)
from app.acquisition.runtime import AcquisitionRuntime
from app.db.models.acquisition import AcquisitionJob
from app.db.models.jobs import IngestJob, JobStatus
from app.db.models.runs import Run, RunEvent, RunStep, StepStatus
from app.errors import NotFoundError, RunStateConflictError, ValidationError
from app.gating.identity import Permission, Principal, load_current_principal
from app.runs import repository as core
from app.runs.actions import registry_version

EVENT = "acquisition_control_accepted"


async def _lock(
    session: AsyncSession, acquisition_id: uuid.UUID, creator: str, principal: Principal
) -> tuple[Run, AcquisitionJob]:
    run_id = await session.scalar(
        select(AcquisitionJob.run_id).where(
            AcquisitionJob.acquisition_id == acquisition_id, AcquisitionJob.creator == creator
        )
    )
    if run_id is None:
        raise NotFoundError("获取任务不存在")
    run = (await session.scalars(select(Run).where(Run.run_id == run_id).with_for_update())).one()
    await load_current_principal(
        session,
        principal.principal_id,
        required_authorization_version=principal.authorization_version,
        required_permissions=(Permission.SUBMIT_INTENT,),
    )
    if run.principal_id != principal.principal_id:
        raise RunStateConflictError("原任务的执行身份与当前映射不一致")
    job = (
        await session.scalars(
            select(AcquisitionJob)
            .where(AcquisitionJob.acquisition_id == acquisition_id)
            .with_for_update()
        )
    ).one()
    return run, job


async def _previous(
    session: AsyncSession, run: Run, body: ControlRequest, operation: str
) -> dict[str, Any] | None:
    event = await session.scalar(
        select(RunEvent).where(
            RunEvent.run_id == run.run_id,
            RunEvent.type == EVENT,
            RunEvent.payload["request_id"].astext == str(body.request_id),
        )
    )
    if event is None:
        return None
    if event.payload["operation"] != operation or event.payload["request_sha256"] != digest(
        body.model_dump(mode="json")
    ):
        raise RunStateConflictError("同一控制请求标识对应不同参数或操作")
    return dict(event.payload["result"])


async def _ready(
    session: AsyncSession,
    run: Run,
    job: AcquisitionJob,
    body: ControlRequest,
    runtime: AcquisitionRuntime,
) -> None:
    if (
        run.status in core.TERMINAL_RUN
        or run.cancel_requested_at is not None
        or run.consumption_stopped
        or job.version != body.expected_version
    ):
        raise RunStateConflictError("任务版本冲突、已取消或已进入终态")
    if run.lease_expires_at is not None and run.lease_expires_at > await core._db_now(session):
        raise RunStateConflictError("工作进程仍在处理本任务，请等待当前步骤收尾")
    if run.execution_config.get("action_registry_version") != registry_version(runtime.registry):
        raise RunStateConflictError("原冻结执行版本当前不可用，不能更换版本恢复")
    await load_current_principal(
        session,
        str(run.principal_id),
        required_authorization_version=run.execution_config[
            "governance_requester_authorization_version"
        ],
        required_permissions=(Permission.SUBMIT_INTENT,),
    )
    if runtime.source is None:
        raise RunStateConflictError("原来源未装配")
    try:
        runtime.source.require_enabled()
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


def _accepted(
    session: AsyncSession,
    run: Run,
    job: AcquisitionJob,
    body: ControlRequest,
    operation: str,
    principal: Principal,
) -> dict[str, Any]:
    job.version += 1
    result = {
        "request_id": str(body.request_id),
        "acquisition_id": str(job.acquisition_id),
        "operation": operation,
        "expected_version": body.expected_version,
        "accepted_version": job.version,
        "stage": job.stage,
        "ingest_job_id": str(job.ingest_job_id) if job.ingest_job_id else None,
    }
    core.append_event(
        session,
        run,
        EVENT,
        {
            "request_id": str(body.request_id),
            "request_sha256": digest(body.model_dump(mode="json")),
            "operation": operation,
            "actor": principal.principal_id,
            "result": result,
        },
    )
    return result


async def confirm(
    runtime: AcquisitionRuntime,
    acquisition_id: uuid.UUID,
    *,
    creator: str,
    principal: Principal,
    body: ConfirmRequest,
) -> dict[str, Any]:
    async with runtime.factory() as session, session.begin():
        run, job = await _lock(session, acquisition_id, creator, principal)
        previous = await _previous(session, run, body, "confirm")
        if previous is not None:
            return previous
        await _ready(session, run, job, body, runtime)
        if (
            job.stage != "awaiting_confirmation"
            or job.binding_id is not None
            or job.discovery is None
            or job.confirmation is not None
        ):
            raise RunStateConflictError("只有未下载且存在版本歧义的任务可以确认候选")
        intent = AcquisitionIntent.model_validate(job.intent)
        discovery = DiscoveryResult.model_validate(job.discovery)
        choices = eligible_candidates(intent, discovery)
        if (
            not discovery.coverage_complete
            or len(choices) < 2
            or select_candidate(intent, discovery).status != "awaiting_confirmation"
        ):
            raise RunStateConflictError("确认不能覆盖检索缺页、时点不足或正文身份冲突")
        matches = [
            c
            for c in choices
            if (c.candidate_id, c.source_record_sha256)
            == (body.candidate_id, body.source_record_sha256)
        ]
        if (
            len(matches) != 1
            or matches[0].org_id != IssuerRecord.model_validate(job.issuer_record).org_id
        ):
            raise RunStateConflictError("候选不属于冻结检索中的唯一合格主体记录")
        decision = SelectionDecision(
            request_id=body.request_id,
            candidate=matches[0],
            discovery_sha256=digest(discovery.model_dump(mode="json")),
            actor=principal.principal_id,
            reason=body.reason,
            confirmed_at=datetime.now(UTC),
        )
        try:
            select_candidate(intent, discovery, decision=decision)
        except ValueError as exc:
            raise RunStateConflictError(str(exc)) from exc
        job.confirmation = decision.model_dump(mode="json")
        job.stage, job.reason = "selection", "version_confirmed"
        return _accepted(session, run, job, body, "confirm", principal)


async def resume(
    runtime: AcquisitionRuntime,
    acquisition_id: uuid.UUID,
    *,
    creator: str,
    principal: Principal,
    body: ResumeRequest,
) -> dict[str, Any]:
    async with runtime.factory() as session, session.begin():
        run, job = await _lock(session, acquisition_id, creator, principal)
        previous = await _previous(session, run, body, "resume")
        if previous is not None:
            return previous
        await _ready(session, run, job, body, runtime)
        if job.stage not in {"paused", "ingest_wait"}:
            raise RunStateConflictError("当前阶段不能恢复；候选歧义需要先确认，未知发送需要先对账")
        steps = (
            await session.scalars(
                select(RunStep).where(RunStep.run_id == run.run_id).order_by(RunStep.step_seq)
            )
        ).all()
        if any(
            s.status in {StepStatus.UNKNOWN, StepStatus.FAILED, StepStatus.DENIED} for s in steps
        ):
            raise RunStateConflictError("存在未知、失败或被拒绝的执行步骤，不能用恢复重发")
        if body.retry_ingest:
            ingest = await session.scalar(
                select(IngestJob)
                .where(IngestJob.job_id == job.ingest_job_id)
                .options(undefer(IngestJob.source_data))
                .with_for_update()
            )
            if ingest is None or ingest.status not in {JobStatus.FAILED, JobStatus.CANCELED}:
                raise RunStateConflictError("只有明确失败或取消的 P1 作业可以登记后继尝试")
            await store.handoff_locked(
                session, run, job, data=ingest.source_data, retry_failed=True
            )
        else:
            if job.reason == "ingest_failed":
                raise RunStateConflictError("P1 已失败，需显式选择 retry_ingest")
            step = next((s for s in steps if s.status != StepStatus.SUCCEEDED), None)
            if step is None:
                raise RunStateConflictError("没有可继续的本地阶段；未知结果不能公开重发")
            job.stage = {
                "select": "selection",
                "download": "download",
                "handoff": "handoff",
                "verify": "ingest_wait",
            }.get(step.logical_step_id, "accepted")
        job.reason = "resume_requested"
        return _accepted(session, run, job, body, "resume", principal)

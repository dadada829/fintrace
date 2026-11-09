"""Acquisition persistence at the existing P4 and P1 transaction boundaries.

No network or parsing runs inside these transactions. The service supplies a
server-built plan and current governance identity; public callers supply neither.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition.availability import source_access
from app.acquisition.contracts import (
    AcquisitionIntent,
    AcquisitionRequest,
    Candidate,
    DiscoveryResult,
    IssuerRecord,
    Selection,
    SelectionDecision,
    SourcePolicy,
    digest,
    select_candidate,
)
from app.db.models.acquisition import AcquisitionJob, ReportDisclosure, ReportDocumentBinding
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus, ProcessingPolicy
from app.db.models.runs import Run
from app.errors import NotFoundError, RunStateConflictError, ValidationError
from app.gating.identity import Permission, Principal, load_current_principal
from app.ingest.jobs import register_job
from app.ingest.store import content_hash
from app.runs import repository as core
from app.runs.actions import ActionRegistry, registry_version

PROFILE = "acquisition-v1"
KIND = "report_acquisition"
OPERATIONS = (
    ("discover", "p6.tool@1"),
    ("select", "acquisition.select@1"),
    ("download", "acquisition.download@1"),
    ("handoff", "acquisition.handoff@1"),
    ("verify", "acquisition.verify@1"),
)


def job_selection(job: AcquisitionJob) -> Selection:
    return select_candidate(
        AcquisitionIntent.model_validate(job.intent),
        DiscoveryResult.model_validate(job.discovery),
        decision=SelectionDecision.model_validate(job.confirmation) if job.confirmation else None,
    )


async def get_acquisition(
    factory: core.Factory, acquisition_id: uuid.UUID, *, creator: str
) -> AcquisitionJob:
    async with factory() as session:
        job = await session.scalar(
            select(AcquisitionJob).where(
                AcquisitionJob.acquisition_id == acquisition_id, AcquisitionJob.creator == creator
            )
        )
        if job is None:
            raise NotFoundError("获取任务不存在")
        return job


async def existing_request(
    factory: core.Factory, *, creator: str, principal: Principal, request: AcquisitionRequest
) -> AcquisitionJob | None:
    """重试先返回原冻结任务，不依赖目录更新或来源当前是否停用。"""
    async with factory() as session:
        row = (
            await session.execute(
                select(AcquisitionJob, Run)
                .join(Run, Run.run_id == AcquisitionJob.run_id)
                .where(
                    AcquisitionJob.creator == creator,
                    AcquisitionJob.request_id == request.request_id,
                )
            )
        ).first()
        if row is None:
            return None
        job: AcquisitionJob = row[0]
        run: Run = row[1]
        if job.request_sha256 != digest(request.model_dump(mode="json")) or (
            run.principal_id != principal.principal_id
        ):
            raise RunStateConflictError("同一获取请求标识的参数或执行身份发生变化")
        return job


async def acquisition_view(
    factory: core.Factory, acquisition_id: uuid.UUID, *, creator: str
) -> dict[str, Any]:
    async with factory() as session:
        row = (
            await session.execute(
                select(AcquisitionJob, Run)
                .join(Run, Run.run_id == AcquisitionJob.run_id)
                .where(
                    AcquisitionJob.acquisition_id == acquisition_id,
                    AcquisitionJob.creator == creator,
                )
            )
        ).first()
        if row is None:
            raise NotFoundError("获取任务不存在")
        job, run = row
        binding = (
            await session.get(ReportDocumentBinding, job.binding_id) if job.binding_id else None
        )
        return _view(job, run, binding)


async def list_acquisitions(
    factory: core.Factory, *, creator: str, limit: int
) -> list[dict[str, Any]]:
    async with factory() as session:
        rows = (
            await session.execute(
                select(AcquisitionJob, Run, ReportDocumentBinding)
                .join(Run, Run.run_id == AcquisitionJob.run_id)
                .outerjoin(
                    ReportDocumentBinding,
                    ReportDocumentBinding.binding_id == AcquisitionJob.binding_id,
                )
                .where(AcquisitionJob.creator == creator)
                .order_by(AcquisitionJob.created_at.desc(), AcquisitionJob.acquisition_id.desc())
                .limit(limit)
            )
        ).all()
        return [_view(job, run, binding) for job, run, binding in rows]


def _view(job: AcquisitionJob, run: Run, binding: ReportDocumentBinding | None) -> dict[str, Any]:
    available, source_reason = source_access(run.execution_config)
    return {
        "acquisition_id": job.acquisition_id,
        "request_id": job.request_id,
        "run_id": job.run_id,
        "intent": job.intent,
        "issuer_name": job.issuer_record["name"],
        "stage": job.stage,
        "reason": job.reason,
        "version": job.version,
        "run_status": run.status,
        "cancel_requested": run.cancel_requested_at is not None,
        "created_at": job.created_at,
        "processing_policy": "parse_only",
        "access_granted": job.access_granted,
        "consumption_allowed": job.access_granted and available,
        "consumption_reason": source_reason,
        "confirmation": job.confirmation,
        "doc_id": binding.doc_id if binding and job.access_granted else None,
        "ingest_job_id": job.ingest_job_id,
        "binding_status": binding.status if binding else None,
        "verification": binding.verification if binding else None,
        "downstream": "事实处理、索引与分析需通过各自入口另行发起并查询就绪状态",
    }


async def create_acquisition(
    factory: core.Factory,
    *,
    creator: str,
    principal: Principal,
    request: AcquisitionRequest,
    policy: SourcePolicy,
    issuer: IssuerRecord,
    registry: ActionRegistry,
    execution_config: dict[str, Any],
    on_create: core.AuditHook,
    trace_id: str | None = None,
) -> AcquisitionJob:
    """Freeze intent once; acquisition, Run, steps and governance bind atomically.

    ``creator`` and ``principal`` must come from the server's explicit identity
    mapping. Their names are not assumed to denote the same identity.
    ``on_create`` binds the discover step to the acquisition Gateway in this
    transaction; it receives the freshly persisted discover step.
    """
    if request.issuer != issuer.issuer:
        raise ValidationError("主体目录与获取要求不一致")
    for _stage, operation in OPERATIONS:
        registry.get(operation)
    request_sha = digest(request.model_dump(mode="json"))
    acquisition_id = uuid.uuid4()
    intent = request.freeze(datetime.now(UTC))
    config = {
        **execution_config,
        "execution_profile": PROFILE,
        "action_registry_version": registry_version(registry),
        "source_policy_sha256": policy.sha256,
        "source_policy": policy.model_dump(mode="json"),
        "issuer_record_sha256": digest(issuer.model_dump(mode="json")),
        "governance_requester_authorization_version": principal.authorization_version,
    }
    plan = [
        core.PlanStep(
            logical_step_id=stage,
            operation=operation,
            canonical_args=(
                {
                    "tool": "search_reports",
                    "input": {
                        "acquisition_id": str(acquisition_id),
                        "intent": intent.model_dump(mode="json"),
                        "issuer": issuer.model_dump(mode="json"),
                        "source_policy_sha256": policy.sha256,
                    },
                }
                if stage == "discover"
                else {"acquisition_id": str(acquisition_id)}
            ),
        )
        for stage, operation in OPERATIONS
    ]

    async def existing(session: AsyncSession) -> Run | None:
        prior = await session.scalar(
            select(AcquisitionJob).where(
                AcquisitionJob.creator == creator, AcquisitionJob.request_id == request.request_id
            )
        )
        if prior is None:
            return None
        run = (await session.scalars(select(Run).where(Run.run_id == prior.run_id))).one()
        if prior.request_sha256 != request_sha or run.principal_id != principal.principal_id:
            raise RunStateConflictError("同一获取请求标识的参数或执行身份发生变化")
        return run

    async def precondition(session: AsyncSession) -> None:
        await load_current_principal(
            session,
            principal.principal_id,
            required_authorization_version=principal.authorization_version,
            required_permissions=(Permission.SUBMIT_INTENT,),
        )

    async def persist(session: AsyncSession, run: Run) -> None:
        run.principal_id = principal.principal_id
        run.authority_run_id = run.run_id
        job = AcquisitionJob(
            acquisition_id=acquisition_id,
            creator=creator,
            request_id=request.request_id,
            request_sha256=request_sha,
            run_id=run.run_id,
            intent=intent.model_dump(mode="json"),
            source_policy=policy.model_dump(mode="json"),
            issuer_record=issuer.model_dump(mode="json"),
        )
        step = (
            await session.scalars(
                select(core.RunStep).where(
                    core.RunStep.run_id == run.run_id, core.RunStep.step_seq == 0
                )
            )
        ).one()
        await on_create(session, run, step)
        # Add last: uniqueness is resolved by create_run's commit/duplicate
        # handling, even if the governance callback flushed its own records.
        session.add(job)

    run = await core.create_run(
        factory,
        kind=KIND,
        plan=plan,
        budget_limits={"tokens": "0", "tool_calls": "6", "replans": "0"},
        execution_config=config,
        trace_id=trace_id,
        existing_request=existing,
        precondition=precondition,
        on_create=persist,
    )
    async with factory() as session:
        return (
            await session.scalars(select(AcquisitionJob).where(AcquisitionJob.run_id == run.run_id))
        ).one()


async def locked_acquisition(
    session: AsyncSession, acquisition_id: uuid.UUID, *, owner: core.LeaseOwner
) -> tuple[Run, AcquisitionJob]:
    run_id = await session.scalar(
        select(AcquisitionJob.run_id).where(AcquisitionJob.acquisition_id == acquisition_id)
    )
    if run_id is None:
        raise NotFoundError("获取任务不存在")
    run = await core.lock_run(session, run_id, **owner)
    core._reject_cancel_and_failure(run)
    job = (
        await session.scalars(
            select(AcquisitionJob)
            .where(AcquisitionJob.acquisition_id == acquisition_id)
            .with_for_update()
        )
    ).one()
    return run, job


async def save_discovery(
    factory: core.Factory,
    acquisition_id: uuid.UUID,
    result: DiscoveryResult,
    *,
    owner: core.LeaseOwner,
) -> None:
    async with factory() as session, session.begin():
        run, job = await locked_acquisition(session, acquisition_id, owner=owner)
        snapshot = result.model_dump(mode="json")
        if job.discovery is not None:
            if job.discovery != snapshot:
                raise RunStateConflictError("已冻结的候选检索结果不能覆盖")
            return
        job.discovery, job.stage = snapshot, "selection"
        job.version += 1
        core.append_event(
            session,
            run,
            "acquisition_discovery_saved",
            {"pages": result.pages, "coverage_complete": result.coverage_complete},
        )


async def bind_download(
    factory: core.Factory,
    acquisition_id: uuid.UUID,
    candidate: Candidate,
    *,
    file_sha256: str,
    byte_count: int,
    receipt: dict[str, Any],
    owner: core.LeaseOwner,
) -> ReportDocumentBinding:
    async with factory() as session, session.begin():
        run, job = await locked_acquisition(session, acquisition_id, owner=owner)
        return await bind_download_locked(
            session,
            run,
            job,
            candidate,
            file_sha256=file_sha256,
            byte_count=byte_count,
            receipt=receipt,
        )


async def bind_download_locked(
    session: AsyncSession,
    run: Run,
    job: AcquisitionJob,
    candidate: Candidate,
    *,
    file_sha256: str,
    byte_count: int,
    receipt: dict[str, Any],
) -> ReportDocumentBinding:
    """Caller holds Run then acquisition locks; binding shares P4 settlement."""

    if job.binding_id is not None:
        binding = (
            await session.scalars(
                select(ReportDocumentBinding).where(
                    ReportDocumentBinding.binding_id == job.binding_id
                )
            )
        ).one()
        if binding.file_sha256 != file_sha256 or binding.byte_count != byte_count:
            raise RunStateConflictError("已冻结的原件绑定不能替换")
        disclosure = (
            await session.scalars(
                select(ReportDisclosure).where(
                    ReportDisclosure.disclosure_id == binding.disclosure_id
                )
            )
        ).one()
        if (
            disclosure.source_id,
            disclosure.candidate_id,
            disclosure.attachment_id,
            disclosure.source_record_sha256,
        ) != (
            candidate.source_id,
            candidate.candidate_id,
            candidate.attachment_id,
            candidate.source_record_sha256,
        ):
            raise RunStateConflictError("已冻结的公告观察版本不能替换")
        return binding
    selection = job_selection(job)
    if selection.status != "selected" or selection.candidate != candidate:
        raise ValidationError("原件不属于当前完整检索所选的合格候选")
    policy = SourcePolicy.model_validate(job.source_policy)
    if byte_count <= 0 or byte_count > policy.max_file_bytes:
        raise ValidationError("原件大小不符合冻结交接容量")
    disclosure_id = uuid.uuid4()
    await session.execute(
        insert(ReportDisclosure)
        .values(
            disclosure_id=disclosure_id,
            source_id=candidate.source_id,
            candidate_id=candidate.candidate_id,
            attachment_id=candidate.attachment_id,
            source_record_sha256=candidate.source_record_sha256,
            candidate=candidate.model_dump(mode="json"),
            observed_at=candidate.observed_at,
        )
        .on_conflict_do_nothing()
    )
    disclosure = (
        await session.scalars(
            select(ReportDisclosure).where(
                ReportDisclosure.source_id == candidate.source_id,
                ReportDisclosure.candidate_id == candidate.candidate_id,
                ReportDisclosure.attachment_id == candidate.attachment_id,
                ReportDisclosure.source_record_sha256 == candidate.source_record_sha256,
            )
        )
    ).one()
    binding = ReportDocumentBinding(
        binding_id=uuid.uuid4(),
        disclosure_id=disclosure.disclosure_id,
        file_sha256=file_sha256,
        byte_count=byte_count,
        download_receipt=receipt,
    )
    session.add(binding)
    await session.flush()
    job.binding_id, job.stage = binding.binding_id, "handoff"
    job.version += 1
    core.append_event(
        session,
        run,
        "acquisition_bytes_verified",
        {
            "binding_id": str(binding.binding_id),
            "file_sha256": file_sha256,
            "byte_count": byte_count,
        },
    )
    return binding


async def handoff_locked(
    session: AsyncSession,
    run: Run,
    job: AcquisitionJob,
    *,
    data: bytes | None = None,
    retry_failed: bool = False,
) -> IngestJob | None:
    """Caller holds Run then acquisition locks; P1 registration shares its commit.

    An existing association is authoritative even when it failed. A successor is
    registered only on an explicit retry, with the prior attempt retained.
    """
    binding = await session.get(ReportDocumentBinding, job.binding_id, with_for_update=True)
    if binding is None:
        raise RunStateConflictError("尚无完成接收的原件绑定")
    if data is not None and (
        content_hash(data) != binding.file_sha256 or len(data) != binding.byte_count
    ):
        raise ValidationError("交接字节与已保存的原件摘要或大小不一致")
    attempt = 1
    history: dict[str, Any]
    if job.ingest_job_id is not None:
        previous = (
            await session.scalars(select(IngestJob).where(IngestJob.job_id == job.ingest_job_id))
        ).one()
        if not retry_failed:
            return previous
        if previous.status not in (JobStatus.FAILED, JobStatus.CANCELED):
            raise RunStateConflictError("仅失败或已取消的摄取交接可以登记后继尝试")
        attempt = previous.attempt + 1
    existing = await session.scalar(
        select(Document).where(Document.file_hash == binding.file_sha256)
    )
    if existing is not None:
        binding.doc_id = existing.doc_id
        job.ingest_job_id = None
        job.stage = "content_verification"
        history = {"doc_id": str(existing.doc_id), "reason": "existing_document"}
        ingest = None
    else:
        if data is None:
            raise RunStateConflictError("原件暂存缺失，尚不能登记新的摄取交接")
        disclosure = (
            await session.scalars(
                select(ReportDisclosure).where(
                    ReportDisclosure.disclosure_id == binding.disclosure_id
                )
            )
        ).one()
        ingest = await register_job(
            session,
            data=data,
            filename=disclosure.attachment_id.rsplit("/", 1)[-1],
            embed=False,
            trace_id=run.trace_id,
            processing_policy=ProcessingPolicy.PARSE_ONLY,
            supersedes_id=job.supersedes_id,
            attempt=attempt,
        )
        job.ingest_job_id, job.stage = ingest.job_id, "ingest_wait"
        history = {
            "ingest_job_id": str(ingest.job_id),
            "reason": "parse_only",
            "attempt": ingest.attempt,
        }
    if history not in job.handoff_history:
        job.handoff_history = [*job.handoff_history, history]
        job.version += 1
        core.append_event(session, run, "acquisition_p1_handoff", history)
    return ingest


async def handoff_to_ingest(
    factory: core.Factory,
    acquisition_id: uuid.UUID,
    *,
    data: bytes | None = None,
    owner: core.LeaseOwner,
    retry_failed: bool = False,
) -> IngestJob | None:
    async with factory() as session, session.begin():
        run, job = await locked_acquisition(session, acquisition_id, owner=owner)
        return await handoff_locked(session, run, job, data=data, retry_failed=retry_failed)


async def yield_waiting_lease(
    factory: core.Factory, run_id: uuid.UUID, *, owner: core.LeaseOwner
) -> None:
    async with factory() as session, session.begin():
        run = await core.lock_run(session, run_id, **owner)
        job = await session.scalar(select(AcquisitionJob).where(AcquisitionJob.run_id == run_id))
        if job is None or job.stage not in ("ingest_wait", "awaiting_confirmation", "paused"):
            return
        run.lease_owner = None
        run.lease_expires_at = None
        core.append_event(
            session, run, "acquisition_waiting", {"stage": job.stage, "reason": job.reason}
        )


async def pause_unavailable_source(
    factory: core.Factory, run_id: uuid.UUID, *, owner: core.LeaseOwner
) -> bool:
    """Stop a new discovery before its governed send; receipt recovery stays separate."""
    async with factory() as session, session.begin():
        run = await core.lock_run(session, run_id, **owner)
        core._reject_cancel_and_failure(run)
        if source_access(run.execution_config)[0]:
            return False
        job = (
            await session.scalars(
                select(AcquisitionJob).where(AcquisitionJob.run_id == run_id).with_for_update()
            )
        ).one()
        job.stage, job.reason = "paused", "source_unavailable"
        job.version += 1
        core.append_event(session, run, "acquisition_paused", {"reason": job.reason})
        return True

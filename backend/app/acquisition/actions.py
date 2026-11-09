"""Fenced acquisition domain actions; HTTP recovery only reads the source journal."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any, cast

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition import repository as store
from app.acquisition.contracts import AcquisitionIntent, DiscoveryResult, digest
from app.acquisition.http import QualifiedReportDownloader
from app.acquisition.source_store import SourceLimitError, SourceUnknownError
from app.acquisition.verification import VERSION, verify_document
from app.db.models.acquisition import AcquisitionJob, ReportDocumentBinding
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob, JobStatus
from app.db.models.runs import BudgetDimension, Run, RunStep, StepStatus
from app.errors import RunStateConflictError
from app.gating.identity import Permission, load_current_principal
from app.gating.results import load_result
from app.runs import repository as core
from app.runs.actions import Action, ActionOutcome, request_fingerprint
from app.runs.canonical import verify_canonical_args
from app.runs.fake_provider import FakeProvider
from app.runs.recovery import _attempt_intent

DOWNLOAD_OPERATION = "acquisition.download@1"
LOCAL_OPERATIONS = ("acquisition.select@1", "acquisition.handoff@1", "acquisition.verify@1")
ZERO_USAGE = {BudgetDimension.TOKENS: Decimal(0), BudgetDimension.TOOL_CALLS: Decimal(0)}


class AcquisitionAction:
    safe_replay = True
    risk_level = "L1"

    def __init__(
        self,
        operation: str,
        downloader: QualifiedReportDownloader,
        *,
        wake_ingest: Callable[[uuid.UUID], None] | None = None,
    ) -> None:
        if operation not in (*LOCAL_OPERATIONS, DOWNLOAD_OPERATION):
            raise ValueError("未登记的获取领域动作")
        self.operation, self.downloader, self.wake_ingest = operation, downloader, wake_ingest
        source = downloader.http.store
        self.execution_fingerprint = digest(
            {
                "version": "acquisition-actions-v2",
                "verification": VERSION,
                "source_deployment": source.manifest.deployment_id,
                "source_manifest": source.expected_sha256,
            }
        )

    def estimate_worst_case(self, canonical_args: dict[str, Any]) -> dict[BudgetDimension, Decimal]:
        # Internal HTTP consumes SourceStore's frozen quota, not an MCP/LLM call.
        return dict(ZERO_USAGE) if self.operation == DOWNLOAD_OPERATION else {}

    async def execute(
        self,
        *,
        canonical_args: dict[str, Any],
        fingerprint: str,
        provider: FakeProvider,
        inject: dict[str, Any] | None = None,
    ) -> ActionOutcome:
        raise RuntimeError("获取领域动作只接受带 fencing 的执行入口")

    async def execute_step(
        self,
        factory: core.Factory,
        run: Run,
        step: RunStep,
        *,
        worker_instance: str,
        fencing_token: int,
        lease_uncertain: asyncio.Event,
    ) -> None:
        verify_canonical_args(
            step.canonical_args,
            step.canonical_args_sha256,
            canonicalization_version=step.canonicalization_version,
        )
        if set(step.canonical_args) != {"acquisition_id"} or run.kind != store.KIND:
            raise ValueError("获取动作不符合冻结计划")
        acquisition_id = uuid.UUID(step.canonical_args["acquisition_id"])
        owner: core.LeaseOwner = {
            "worker_instance": worker_instance,
            "fencing_token": fencing_token,
        }
        if step.status is StepStatus.PENDING:
            step = await core.start_step(factory, run.run_id, step.step_id, **owner)
        if self.operation == DOWNLOAD_OPERATION:
            await self._download(factory, run, step, acquisition_id, owner, lease_uncertain)
            return
        try:
            await self._local(factory, run, step, acquisition_id, owner)
        except SourceLimitError:
            await self._pause(factory, run, acquisition_id, owner, reason="source_unavailable")
        except (ValueError, OSError, RunStateConflictError) as exc:
            await core.fail_step(
                factory, run.run_id, step.step_id, **owner, error=str(exc), confirmed_not_sent=True
            )

    async def _pause(
        self,
        factory: core.Factory,
        run: Run,
        acquisition_id: uuid.UUID,
        owner: core.LeaseOwner,
        *,
        reason: str,
    ) -> None:
        async with factory() as session, session.begin():
            locked = await core.lock_run(session, run.run_id, **owner)
            core._reject_cancel_and_failure(locked)
            job = await self._job(session, locked, acquisition_id)
            job.stage, job.reason = "paused", reason
            job.version += 1
            core.append_event(session, locked, "acquisition_paused", {"reason": reason})

    async def _job(
        self,
        session: AsyncSession,
        run: Run,
        acquisition_id: uuid.UUID,
    ) -> AcquisitionJob:
        job = await session.get(AcquisitionJob, acquisition_id, with_for_update=True)
        if job is None or job.run_id != run.run_id:
            raise ValueError("获取任务不属于当前 Run")
        return job

    async def _local(
        self,
        factory: core.Factory,
        run: Run,
        step: RunStep,
        acquisition_id: uuid.UUID,
        owner: core.LeaseOwner,
    ) -> None:
        data: bytes | None = None
        if self.operation == "acquisition.handoff@1":
            async with factory() as session:
                job = await session.get(AcquisitionJob, acquisition_id)
                if job is not None and job.binding_id is not None and job.ingest_job_id is None:
                    binding = (
                        await session.scalars(
                            select(ReportDocumentBinding).where(
                                ReportDocumentBinding.binding_id == job.binding_id
                            )
                        )
                    ).one()
                    existing = await session.scalar(
                        select(Document.doc_id).where(Document.file_hash == binding.file_sha256)
                    )
                    if binding.doc_id is None and existing is None:
                        data = await asyncio.to_thread(
                            self.downloader.http.read_body, binding.download_receipt
                        )
        ingest_id = None
        async with factory() as session, session.begin():
            locked = await core.lock_run(session, run.run_id, **owner)
            core._reject_cancel_and_failure(locked)
            self.downloader.http.store.require_enabled()
            job = await self._job(session, locked, acquisition_id)
            current = await session.get(RunStep, step.step_id, with_for_update=True)
            if current is None or current.status is not StepStatus.RUNNING:
                raise core.InvalidTransitionError("获取本地步骤必须处于 running")
            if self.operation == "acquisition.select@1":
                discovered = (
                    await session.scalars(
                        select(RunStep).where(
                            RunStep.run_id == run.run_id, RunStep.logical_step_id == "discover"
                        )
                    )
                ).one()
                if discovered.status is not StepStatus.SUCCEEDED:
                    raise ValueError("发现步骤尚未成功")
                payload = await load_result(
                    session, run.run_id, discovered.step_id, cast(dict[str, Any], discovered.result)
                )
                result = DiscoveryResult.model_validate(payload["discovery"])
                snapshot = result.model_dump(mode="json")
                if job.discovery is not None and job.discovery != snapshot:
                    raise RunStateConflictError("原获取候选不能覆盖")
                job.discovery = snapshot
                chosen = store.job_selection(job)
                job.reason = chosen.reason
                if chosen.status in ("awaiting_confirmation", "coverage_incomplete"):
                    job.stage = "awaiting_confirmation"
                    job.version += 1
                    core.append_event(
                        session,
                        locked,
                        "acquisition_selection_blocked",
                        chosen.model_dump(mode="json"),
                    )
                    return
                job.stage = "download" if chosen.status == "selected" else "not_found"
                result_body = chosen.model_dump(mode="json")
            elif job.stage == "not_found":
                result_body = {"status": "not_found", "reason": job.reason}
            elif self.operation == "acquisition.handoff@1":
                ingest = await store.handoff_locked(session, locked, job, data=data)
                ingest_id = ingest.job_id if ingest is not None else None
                result_body = {
                    "ingest_job_id": str(ingest_id) if ingest_id else None,
                    "binding_id": str(job.binding_id),
                    "processing_policy": "parse_only",
                }
            else:
                binding = (
                    await session.scalars(
                        select(ReportDocumentBinding)
                        .where(ReportDocumentBinding.binding_id == job.binding_id)
                        .with_for_update()
                    )
                ).one()
                if job.ingest_job_id is not None:
                    ingest = (
                        await session.scalars(
                            select(IngestJob).where(IngestJob.job_id == job.ingest_job_id)
                        )
                    ).one()
                    if ingest.status in (JobStatus.PENDING, JobStatus.RUNNING):
                        job.stage = "ingest_wait"
                        return
                    if ingest.status is not JobStatus.SUCCEEDED or ingest.doc_id is None:
                        job.stage, job.reason = "paused", "ingest_failed"
                        job.version += 1
                        core.append_event(
                            session,
                            locked,
                            "acquisition_paused",
                            {"reason": "ingest_failed", "ingest_job_id": str(ingest.job_id)},
                        )
                        return
                    binding.doc_id = ingest.doc_id
                document = await session.get(Document, binding.doc_id)
                if document is None or (document.file_hash, document.byte_size) != (
                    binding.file_sha256,
                    binding.byte_count,
                ):
                    raise ValueError("P1 文档与完成下载的原件不一致")
                self.downloader.http.store.require_enabled()
                await self._authorize(session, locked)
                verification = await verify_document(
                    session, document, AcquisitionIntent.model_validate(job.intent)
                )
                binding.verification = verification
                binding.parser_identity = {
                    "source_kind": document.source_kind.value,
                    "extractor": document.extractor.value if document.extractor else None,
                    "page_count": document.page_count,
                    "warnings": document.parse_warnings,
                }
                if not verification["qualified"]:
                    binding.status = "rejected"
                    job.stage, job.reason = (
                        "awaiting_confirmation",
                        ",".join(verification["reasons"]),
                    )
                    job.version += 1
                    core.append_event(
                        session,
                        locked,
                        "acquisition_content_unproven",
                        {"reasons": verification["reasons"]},
                    )
                    return
                binding.status = "content_verified"
                job.stage, job.reason, job.access_granted = "completed", None, True
                result_body = {
                    "status": "completed",
                    "doc_id": str(document.doc_id),
                    "binding_id": str(binding.binding_id),
                    "verification_version": VERSION,
                    "facts_ready": False,
                    "retrieval_ready": False,
                }
                core.append_event(session, locked, "acquisition_published", result_body)
            job.version += 1
            await core._save_step_success_locked(session, locked, current, result_body)
        if ingest_id is not None and self.wake_ingest is not None:
            self.wake_ingest(ingest_id)

    async def _authorize(self, session: AsyncSession, run: Run) -> None:
        await load_current_principal(
            session,
            cast(str, run.principal_id),
            required_authorization_version=run.execution_config[
                "governance_requester_authorization_version"
            ],
            required_permissions=(Permission.SUBMIT_INTENT,),
        )

    async def _download(
        self,
        factory: core.Factory,
        run: Run,
        step: RunStep,
        acquisition_id: uuid.UUID,
        owner: core.LeaseOwner,
        lease_uncertain: asyncio.Event,
    ) -> None:
        async with factory() as session:
            locked = await core.lock_run(session, run.run_id, **owner)
            job = await self._job(session, locked, acquisition_id)
            intent = AcquisitionIntent.model_validate(job.intent)
            chosen = store.job_selection(job)
            prior = await _attempt_intent(session, run.run_id, step.step_id, step.attempt)
        if chosen.status == "not_found":

            async def no_download(session: AsyncSession, run: Run, step: RunStep) -> dict[str, Any]:
                return {"status": "not_found"}

            await core.commit_local_step(
                factory, run.run_id, step.step_id, **owner, write_result=no_download
            )
            return
        if chosen.status != "selected" or chosen.candidate is None:
            raise ValueError("下载只接受完整检索后的唯一获选公告")
        candidate = chosen.candidate
        if prior is None:
            try:
                self.downloader.http.store.require_enabled()
            except SourceLimitError:
                await self._pause(factory, run, acquisition_id, owner, reason="source_unavailable")
                return
        fingerprint = request_fingerprint(
            run_id=str(run.run_id),
            logical_step_id=step.logical_step_id,
            operation=step.operation,
            canonical_args=step.canonical_args,
            canonicalization_version=step.canonicalization_version,
            canonical_args_sha256=step.canonical_args_sha256,
        )
        ref = core.make_ref(step.step_id, step.attempt, fingerprint)

        async def before_send() -> None:
            if lease_uncertain.is_set():
                raise core.LeaseLostError("停止失权后的新下载发送")
            async with factory() as session:
                current = await core.lock_run(session, run.run_id, **owner)
                core._reject_cancel_and_failure(current)
                await self._authorize(session, current)

        try:
            if prior is not None:
                async with self.downloader.http.store.transfer_lock():
                    receipt = self.downloader.http.store.request_receipt(fingerprint)
                if receipt is None:
                    raise SourceUnknownError("原下载无完整来源回执，保留消耗，不重新发送")
                ref = prior["ref"]
                receipt = self.downloader.verify_receipt(receipt, candidate)
            else:
                await before_send()
                await core.reserve_budget(
                    factory,
                    run.run_id,
                    **owner,
                    ref=ref,
                    reservations=ZERO_USAGE,
                    detail={"usage_schema": "internal-http-v1"},
                )
                await core.record_dispatch_intent(
                    factory,
                    run.run_id,
                    step.step_id,
                    **owner,
                    attempt=step.attempt,
                    ref=ref,
                    request_fingerprint={"sha256": fingerprint, "operation": self.operation},
                )
                receipt = await self.downloader.download(
                    str(acquisition_id), fingerprint, intent, candidate, before_send=before_send
                )
        except (ValueError, OSError, httpx.HTTPError, SourceUnknownError, TimeoutError) as exc:
            await core.mark_step_unknown(
                factory, run.run_id, step.step_id, **owner, reason=str(exc)
            )
            return

        async def persist(session: AsyncSession, run: Run, step: RunStep) -> None:
            job = await self._job(session, run, acquisition_id)
            if run.cancel_requested_at is None:
                await store.bind_download_locked(
                    session,
                    run,
                    job,
                    candidate,
                    file_sha256=receipt["sha256"],
                    byte_count=receipt["byte_count"],
                    receipt=receipt,
                )

        await core.settle_and_succeed(
            factory,
            run.run_id,
            step.step_id,
            **owner,
            ref=ref,
            usage=ZERO_USAGE,
            result={"sha256": receipt["sha256"], "byte_count": receipt["byte_count"]},
            receipt={"request_fingerprint": fingerprint, "source": receipt},
            finalizer=persist,
            detail={
                "usage_schema": "internal-http-v1",
                "http_usage": self.downloader.http.store.usage(str(acquisition_id)),
            },
        )


def build_actions(
    downloader: QualifiedReportDownloader, *, wake_ingest: Callable[[uuid.UUID], None] | None = None
) -> list[Action]:
    return [
        AcquisitionAction(operation, downloader, wake_ingest=wake_ingest)
        for _stage, operation in store.OPERATIONS
        if operation != "p6.tool@1"
    ]

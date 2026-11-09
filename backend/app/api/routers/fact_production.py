"""自动事实作业状态、主体确认、独立重试和指定文档补产。"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from app.acquisition.consumption import verified_fact_issuer
from app.api.envelope import make_router
from app.db.models.fact_jobs import FactProductionEvent, FactProductionJob
from app.db.models.ingest import Document
from app.db.models.jobs import IngestJob
from app.errors import NotFoundError, RunStateConflictError, ValidationError
from app.facts.issuer import IdentityNamespace, IssuerIdentity
from app.facts.production import FactProductionRuntime, get_job, job_info
from app.ingest.jobs import IngestRuntime

router = make_router(tags=["facts"])


def _runtime(request: Request) -> FactProductionRuntime:
    runtime = getattr(request.app.state, "facts", None)
    if not isinstance(runtime, FactProductionRuntime):
        raise RunStateConflictError("此实例未启用自动事实生产")
    return runtime


class EntityConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    namespace: IdentityNamespace
    value: str = Field(min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=256)
    entity_id: uuid.UUID | None = None
    actor: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("actor", "reason", mode="before")
    @classmethod
    def trim_confirmation_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


@router.get("/fact-production-jobs/{job_id}", summary="读取独立事实生产状态")
async def fact_job(request: Request, job_id: uuid.UUID) -> dict[str, Any]:
    return job_info(await get_job(_runtime(request).factory, job_id))


@router.get("/fact-production-jobs/{job_id}/events", summary="读取事实作业的持久事件")
async def fact_events(
    request: Request, job_id: uuid.UUID, after: int = Query(default=0, ge=0)
) -> dict[str, Any]:
    runtime = _runtime(request)
    await get_job(runtime.factory, job_id)
    async with runtime.factory() as session:
        events = (
            await session.scalars(
                select(FactProductionEvent)
                .where(FactProductionEvent.job_id == job_id, FactProductionEvent.event_id > after)
                .order_by(FactProductionEvent.event_id)
                .limit(1000)
            )
        ).all()
        return {
            "events": [
                {"event_id": e.event_id, "event_type": e.event_type, "data": e.payload}
                for e in events
            ]
        }


@router.get("/documents/{doc_id}/fact-production", summary="读取文档的事实生产状态")
async def document_facts(request: Request, doc_id: uuid.UUID) -> dict[str, Any]:
    runtime = _runtime(request)
    async with runtime.factory() as session:
        job = await session.scalar(
            select(FactProductionJob).where(
                FactProductionJob.doc_id == doc_id,
                FactProductionJob.producer_version == runtime.producer_version,
            )
        )
        if job is None:
            raise NotFoundError("该文档尚未创建事实作业")
        return job_info(job)


@router.post("/documents/{doc_id}/fact-production", status_code=202, summary="指定历史文档补产事实")
async def produce_document_facts(request: Request, doc_id: uuid.UUID) -> dict[str, Any]:
    runtime = _runtime(request)
    ingest = getattr(request.app.state, "ingest", None)
    if not isinstance(ingest, IngestRuntime):
        raise RunStateConflictError("文档摄取运行时未就绪")
    async with runtime.factory() as session:
        existing = await session.scalar(
            select(FactProductionJob).where(
                FactProductionJob.doc_id == doc_id,
                FactProductionJob.producer_version == runtime.producer_version,
            )
        )
        if existing is not None:
            runtime.start(existing.job_id)
            return job_info(existing)
        doc = await session.get(Document, doc_id)
        if doc is None:
            raise NotFoundError("文档不存在")
        source = (
            await session.execute(
                select(IngestJob.job_id, IngestJob.filename)
                .where(IngestJob.doc_id == doc_id, IngestJob.source_data.is_not(None))
                .order_by(IngestJob.created_at.desc())
                .limit(1)
            )
        ).first()
    if source is None:
        raise RunStateConflictError("旧文档缺少原上传字节，不能猜测或升级旧解析")
    source_id, filename = source
    async with runtime.factory() as session:
        doc = await session.get(Document, doc_id)
        if doc is None:
            raise NotFoundError("文档不存在")
        job = await runtime.enqueue_history(
            session,
            doc,
            source_id,
            filename or "upload",
            ocr_enabled=ingest.config.ocr_enabled,
            issuer_evidence=await verified_fact_issuer(
                session, doc, creator=getattr(request.state, "product_principal", None)
            ),
        )
        await session.commit()
    runtime.start(job.job_id)
    return job_info(job)


@router.post(
    "/fact-production-jobs/{job_id}/confirm-entity", status_code=202, summary="确认主体并自动续跑"
)
async def confirm_entity(
    request: Request, job_id: uuid.UUID, body: EntityConfirmation
) -> dict[str, Any]:
    try:
        job = await _runtime(request).confirm(
            job_id,
            IssuerIdentity(body.namespace, body.value, body.name),
            actor=getattr(request.state, "product_principal", body.actor),
            reason=body.reason,
            entity_id=body.entity_id,
        )
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return job_info(job)


@router.post(
    "/fact-production-jobs/{job_id}/resume", status_code=202, summary="独立重试失败事实作业"
)
async def resume_facts(request: Request, job_id: uuid.UUID) -> dict[str, Any]:
    return job_info(await _runtime(request).retry(job_id))

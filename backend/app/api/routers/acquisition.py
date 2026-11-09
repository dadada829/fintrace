"""Authenticated structured annual-report acquisition, using the fixed P4 profile."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.acquisition import repository
from app.acquisition.contracts import AcquisitionRequest
from app.acquisition.runtime import AcquisitionRuntime
from app.api.envelope import make_router
from app.db.models.acquisition import AcquisitionJob
from app.db.models.runs import Run
from app.errors import ConfigError, ForbiddenError, NotFoundError, ValidationError
from app.gating.identity import Permission, Principal, load_current_principal
from app.observability.context import get_trace_id
from app.runs import repository as core

router = make_router(tags=["report-acquisition"])


def _runtime(request: Request) -> AcquisitionRuntime:
    runtime = getattr(request.app.state, "acquisition", None)
    if not isinstance(runtime, AcquisitionRuntime):
        raise ConfigError("年报获取尚未启用")
    return runtime


def _creator(request: Request) -> str:
    creator = getattr(request.state, "product_principal", None)
    if not creator or not getattr(request.state, "acquisition_principal_id", None):
        raise ForbiddenError("需要部署方登记的年报获取身份")
    return str(creator)


async def _principal(request: Request, permission: Permission) -> Principal:
    _creator(request)
    async with _runtime(request).factory() as session:
        return await load_current_principal(
            session,
            request.state.acquisition_principal_id,
            required_permissions=(permission,),
        )


@router.post("/report-acquisitions", status_code=202, summary="按公司强标识创建年报获取任务")
async def create(request: Request, body: AcquisitionRequest) -> dict[str, Any]:
    principal = await _principal(request, Permission.SUBMIT_INTENT)
    runtime, creator = _runtime(request), _creator(request)
    job = await repository.existing_request(
        runtime.factory, creator=creator, principal=principal, request=body
    )
    if job is None:
        if runtime.source is None or runtime.directory is None:
            raise ConfigError("获取来源或主体目录尚未装配")
        try:
            runtime.source.require_enabled()
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        job = await runtime.create_request(
            creator=creator,
            principal=principal,
            request=body,
            issuer=runtime.directory.resolve(body.issuer),
            trace_id=get_trace_id(),
        )
    return await repository.acquisition_view(runtime.factory, job.acquisition_id, creator=creator)


@router.get("/report-acquisitions/{acquisition_id}", summary="查询本人年报获取与原件核对状态")
async def get(request: Request, acquisition_id: uuid.UUID) -> dict[str, Any]:
    await _principal(request, Permission.VIEW)
    return await repository.acquisition_view(
        _runtime(request).factory, acquisition_id, creator=_creator(request)
    )


@router.post(
    "/report-acquisitions/{acquisition_id}/cancel", status_code=202, summary="取消本人年报获取"
)
async def cancel(request: Request, acquisition_id: uuid.UUID) -> dict[str, Any]:
    principal = await _principal(request, Permission.SUBMIT_INTENT)
    runtime, creator = _runtime(request), _creator(request)
    job = await repository.get_acquisition(runtime.factory, acquisition_id, creator=creator)

    async def guard(session: AsyncSession, run: Run) -> None:
        owned = await session.scalar(
            select(AcquisitionJob.acquisition_id).where(
                AcquisitionJob.acquisition_id == acquisition_id,
                AcquisitionJob.run_id == run.run_id,
                AcquisitionJob.creator == creator,
            )
        )
        if owned is None:
            raise NotFoundError("获取任务不存在")
        await load_current_principal(
            session,
            principal.principal_id,
            required_authorization_version=principal.authorization_version,
            required_permissions=(Permission.SUBMIT_INTENT,),
        )

    await core.request_cancel(runtime.factory, job.run_id, precondition=guard)
    runtime.wake_worker(job.run_id)
    return await repository.acquisition_view(runtime.factory, acquisition_id, creator=creator)

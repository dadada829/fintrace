"""真实报告原文与内容签核 API；没有授予报告权限的 Web 入口。"""

from __future__ import annotations

import json
import uuid
from typing import Any, Literal

from fastapi import Depends, Request
from pydantic import Field

from app.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.gating.api import FrozenRequest, _runtime, current_principal, same_origin
from app.gating.identity import Principal
from app.gating.reports import (
    authority_for_run,
    decide_signoff,
    read_authorized,
    signoff_view,
)


class SignoffRequest(FrozenRequest):
    request_id: uuid.UUID
    expected_version: int = Field(strict=True, ge=0)
    published_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["approve", "reject", "withdraw"]
    reason: str = Field(min_length=1, max_length=2000)


def enabled(request: Request) -> None:
    if _runtime(request).config.report_export is None:
        raise NotFoundError("报告能力未启用")


async def report_content(
    request: Request,
    run_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
    _enabled: None = Depends(enabled),
) -> dict[str, Any]:
    async with _runtime(request).factory() as session:
        report = await read_authorized(session, principal, run_id)
        head = await authority_for_run(session, run_id)
        return {
            "source_run_id": str(run_id),
            "artifact_id": str(report.artifact_id),
            "published_sha256": report.published_sha256,
            "bytes_sha256": report.bytes_sha256,
            "byte_size": len(report.data),
            "version": head.version,
            "decision_id": str(head.decision_id) if head.decision_id else None,
            "payload": json.loads(report.data),
        }


async def signoff(
    request: Request,
    run_id: uuid.UUID,
    body: SignoffRequest,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
    _enabled: None = Depends(enabled),
) -> dict[str, Any]:
    async with _runtime(request).factory() as session:
        row = await decide_signoff(
            session,
            principal,
            source_run_id=run_id,
            **body.model_dump(),
            chain_id=_runtime(request).config.audit_chain_id,
        )
        await session.commit()
        return signoff_view(row)


async def protect_legacy_report(request: Request, run_id: uuid.UUID) -> None:
    """真实配置下旧 report/findings/citations 路由使用同一授权，不能旁路。"""
    runtime = getattr(request.app.state, "governance", None)
    if runtime is None or runtime.config.report_export is None:
        return
    try:
        principal = await current_principal(request)
        async with runtime.factory() as session:
            await read_authorized(session, principal, run_id)
    except (ForbiddenError, UnauthorizedError) as exc:
        raise NotFoundError("报告不存在") from exc

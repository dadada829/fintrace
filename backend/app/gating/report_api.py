"""真实报告原文与内容签核 API；没有授予报告权限的 Web 入口。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import uuid
from typing import Any, Literal

from fastapi import Depends, Request
from pydantic import Field
from starlette.responses import Response

from app.errors import ConfigError, ForbiddenError, NotFoundError, UnauthorizedError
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
        try:
            row = await decide_signoff(
                session,
                principal,
                source_run_id=run_id,
                **body.model_dump(),
                chain_id=_runtime(request).config.audit_chain_id,
            )
        except (ForbiddenError, UnauthorizedError) as exc:
            raise NotFoundError("报告不存在") from exc
        await session.commit()
        return signoff_view(row)


async def protect_legacy_report(request: Request, run_id: uuid.UUID) -> None:
    """旧 report/findings/citations 路由使用同一授权，不能旁路。

    P7 开启时使用 P7 的“读权限与导出开关解耦”路径；未开启时保持 P6
    原有语义（只有配置了 report_export 才保护旧入口）。
    """
    if bool(getattr(request.app.state, "p7_enabled", False)):
        from app.gating.run_guards import protect_legacy_report as p7_protect

        await p7_protect(request, run_id)
        return
    runtime = getattr(request.app.state, "governance", None)
    if runtime is None or runtime.config.report_export is None:
        return
    try:
        principal = await current_principal(request)
        async with runtime.factory() as session:
            await read_authorized(session, principal, run_id)
    except (ForbiddenError, UnauthorizedError) as exc:
        raise NotFoundError("报告不存在") from exc


async def export_content(
    request: Request,
    run_id: uuid.UUID,
    artifact_ref: str,
    principal: Principal = Depends(current_principal),
    _enabled: None = Depends(enabled),
) -> Response:
    from app.mcp.report_store import ReportArtifactNotFound, ReportStore, ReportStoreError

    runtime = _runtime(request)
    manifest = runtime.report_manifest
    if manifest is None:
        raise NotFoundError("报告能力未启用")
    if len(artifact_ref) != 64 or any(c not in "0123456789abcdef" for c in artifact_ref):
        raise NotFoundError("导出不存在")
    async with runtime.factory() as session:
        report = await read_authorized(session, principal, run_id)

    def read() -> bytes:
        return ReportStore(manifest, readonly=True).read(
            artifact_ref,
            principal.principal_id,
            report.report_key,
        )

    try:
        data = await asyncio.wait_for(asyncio.to_thread(read), timeout=manifest["call_timeout_s"])
    except ReportArtifactNotFound as exc:
        raise NotFoundError("导出不存在") from exc
    except (ReportStoreError, TimeoutError, sqlite3.Error) as exc:
        raise ConfigError("导出存储不可用，禁止返回未经核验的字节") from exc
    if hashlib.sha256(data).hexdigest() != report.bytes_sha256:
        raise ConfigError("导出字节与发布版本不一致")
    return Response(
        data,
        media_type="application/json",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="report-{report.bytes_sha256[:12]}.json"',
        },
    )

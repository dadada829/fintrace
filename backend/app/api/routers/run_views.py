"""运行与报告读取 API，以及经授权的取消、恢复入口。

边界：

- 所有入口先认证，再按 run/报告资源授权；缺少 P6 治理运行时直接 fail-closed。
- 读取事务显式 `REPEATABLE READ, READ ONLY`；报告读取也不创建治理资源行。
- 取消/恢复仍走既有 P4/P4-B 命令入口，P7 只做授权、展示“命令已登记”。
- SSE 每批读取前重验身份与资源范围；撤权后发送失效信号并停止流。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from anyio import CancelScope
from fastapi import Depends, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from starlette.responses import Response, StreamingResponse

from app.api.envelope import make_router
from app.api.schemas.read_models import (
    DEFAULT_EVENT_LIMIT,
    DEFAULT_PAGE_SIZE,
    MAX_APPROVAL_PAGE_SIZE,
    MAX_EVENT_LIMIT,
    MAX_PAGE_SIZE,
    MAX_REPLAY_PAGE_SIZE,
    RUN_EVENT_SCHEMA,
    TERMINAL_RUN_STATUSES,
    ApprovalDetail,
    ApprovalListPage,
    CitationView,
    ClaimDocument,
    ContextAuditPage,
    CostView,
    EventPage,
    InputListPage,
    OperationAccepted,
    ReplayAttemptsPage,
    ReplayPage,
    ReplayView,
    ReportDocument,
    RunListPage,
    RunSnapshot,
    SignoffDecisionView,
    SignoffDetail,
    SignoffListPage,
    SourceHtmlView,
    SourcePdfView,
    SourceTextView,
    isoformat,
)
from app.api.schemas.runs import CreateRunRequest, RunView
from app.db.models.runs import Run, RunStatus
from app.diligence import context_audit as context
from app.diligence import report_reader as report
from app.diligence import source_reader as sources
from app.diligence.report_writing import writer_settings
from app.diligence.upload_input import (
    UploadedDocumentRequest,
    UploadedInputReview,
    register_uploaded_input,
)
from app.errors import (
    ConfigError,
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    UnauthorizedError,
    ValidationError,
)
from app.gating.api import current_principal, same_origin
from app.gating.approval_read import approval_detail, approvals_page
from app.gating.identity import Permission, Principal
from app.gating.report_api import SignoffRequest
from app.gating.reports import decide_signoff
from app.gating.run_access import (
    load_run_for_operate,
    load_run_for_view,
    operate_precondition,
)
from app.gating.runtime import GovernanceRuntime
from app.gating.signoff_read import decision_view, signoff_detail, signoffs_page
from app.observability.logging import get_logger
from app.observability.sse import SSE_MEDIA_TYPE, format_comment, format_sse
from app.runs import cost_view as cost
from app.runs import read_model
from app.runs import repository as runs_repository
from app.runs.cursor import CursorError

router = make_router(tags=["p7"])
_logger = get_logger("fintrace.api.run_views")

_RUN_KINDS = frozenset({"linear_audit", "due_diligence", "governed_tools"})


class ResumeBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    request_id: uuid.UUID = Field(strict=False)
    expected_version: int = Field(strict=True, ge=0)


def _runtime(request: Request) -> GovernanceRuntime:
    if not bool(getattr(request.app.state, "p7_enabled", False)):
        raise ConfigError("P7 读取面未启用（需要 p7.enabled 与 P6 治理运行时）")
    runtime = getattr(request.app.state, "governance", None)
    if not isinstance(runtime, GovernanceRuntime):
        raise ConfigError("P7 读取面未启用：缺少 P6 治理运行时")
    return runtime


@asynccontextmanager
async def _read_transaction(
    runtime: GovernanceRuntime,
) -> AsyncIterator[Any]:
    async with runtime.factory() as session:
        # 必须是事务内第一条语句；之后所有查询共享同一已提交版本。
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        yield session


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError("缺少 Bearer 操作者令牌")
    return token.strip()


def _status(value: str | None) -> RunStatus | None:
    if value is None:
        return None
    try:
        return RunStatus(value)
    except ValueError as exc:
        raise ValidationError(
            "未知 run 状态",
            details={"allowed": sorted(item.value for item in RunStatus)},
        ) from exc


def _kind(value: str | None) -> str | None:
    if value is None:
        return None
    if value not in _RUN_KINDS:
        raise ValidationError("未知 run 类型", details={"allowed": sorted(_RUN_KINDS)})
    return value


def _cursor_from(last_event_id: str | None, after: int, watermark: int) -> int:
    cursor = after
    if last_event_id is not None:
        try:
            cursor = int(last_event_id)
        except ValueError as exc:
            raise ValidationError("Last-Event-ID 必须是非负事件序号") from exc
    if cursor < 0 or cursor > watermark:
        raise ValidationError(
            "事件序号超出当前 run 范围", details={"after": cursor, "watermark": watermark}
        )
    return cursor


@router.post("/p7/runs", status_code=202, summary="P7 创建服务端已登记输入的尽调")
async def create_p7_run(
    request: Request,
    body: CreateRunRequest,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> RunView:
    _runtime(request)
    principal.require(Permission.CREATE_RUN)
    if body.kind != "due_diligence" or body.diligence is None:
        raise ValidationError("P7 创建只接受服务端已登记输入的尽调引用")
    from app.api.routers.runs import create_run as create_legacy

    # 复用 P4/P5 创建事务与准入；旧入口 guard 会再做一次输入登记与权限复核。
    return await create_legacy(request, body)


@router.get("/p7/inputs", summary="P7 当前主体可用的已登记输入与预算天花板")
async def list_inputs_endpoint(
    request: Request,
    principal: Principal = Depends(current_principal),
) -> InputListPage:
    runtime = _runtime(request)
    from app.diligence import input_access

    async with _read_transaction(runtime) as session:
        return await input_access.list_authorized_inputs(session, principal)


@router.get("/p7/report-writer", summary="P7 成文是否已配置")
async def report_writer_endpoint(
    request: Request,
    principal: Principal = Depends(current_principal),
) -> dict[str, bool]:
    _runtime(request)
    principal.require(Permission.CREATE_RUN)
    return {"configured": writer_settings(request.app.state.config) is not None}


@router.post("/p7/inputs/from-document", summary="登记同一份已授权并通过审核的上传年报")
async def uploaded_input_endpoint(
    request: Request,
    body: UploadedDocumentRequest,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> UploadedInputReview:
    runtime = _runtime(request)
    principal.require(Permission.CREATE_RUN)
    async with runtime.factory() as session, session.begin():
        return await register_uploaded_input(session, request, principal, body)


@router.get("/p7/runs", summary="P7 可见运行列表（键集分页）")
async def list_runs_endpoint(
    request: Request,
    kind: str | None = Query(default=None, max_length=64),
    status: str | None = Query(default=None, max_length=32),
    report_available: bool | None = Query(default=None),
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    principal: Principal = Depends(current_principal),
) -> RunListPage:
    runtime = _runtime(request)
    try:
        async with _read_transaction(runtime) as session:
            return await read_model.list_runs(
                session,
                principal,
                kind=_kind(kind),
                status=_status(status),
                report_available=report_available,
                cursor=cursor,
                limit=limit,
            )
    except CursorError as exc:
        raise ValidationError(str(exc)) from exc


@router.get("/p7/runs/{run_id}", summary="P7 运行快照（当前状态 + 事件水位）")
async def get_run_snapshot(
    request: Request,
    run_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> RunSnapshot:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await read_model.run_snapshot(session, principal, run_id)


@router.get("/p7/runs/{run_id}/events", summary="P7 事件分页（run 内游标）")
async def get_run_events(
    request: Request,
    run_id: uuid.UUID,
    after: int = Query(default=0, ge=0),
    limit: int = Query(default=DEFAULT_EVENT_LIMIT, ge=1, le=MAX_EVENT_LIMIT),
    principal: Principal = Depends(current_principal),
) -> EventPage:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await read_model.events_page(session, principal, run_id, after=after, limit=limit)


@router.get("/p7/runs/{run_id}/replay", summary="P7 历史回放（冻结水位，零执行）")
async def get_run_replay(
    request: Request,
    run_id: uuid.UUID,
    watermark: int | None = Query(default=None, ge=0),
    principal: Principal = Depends(current_principal),
) -> ReplayView:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await read_model.replay(session, principal, run_id, watermark=watermark)


@router.get(
    "/p7/runs/{run_id}/replay/page",
    summary="P7 冻结水位回放分页（游标绑定 run/过滤/schema/水位）",
)
async def get_replay_page(
    request: Request,
    run_id: uuid.UUID,
    cursor: str | None = Query(default=None, max_length=1024),
    watermark: int | None = Query(default=None, ge=0),
    after: int | None = Query(default=None, ge=0),
    limit: int = Query(default=100, ge=1, le=MAX_REPLAY_PAGE_SIZE),
    type: str | None = Query(default=None, max_length=128),
    step_id: uuid.UUID | None = Query(default=None),
    principal: Principal = Depends(current_principal),
) -> ReplayPage:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await read_model.replay_page(
            session,
            principal,
            run_id,
            cursor=cursor,
            watermark=watermark,
            after=after,
            limit=limit,
            type_=type,
            step_id=step_id,
        )


@router.get(
    "/p7/runs/{run_id}/replay/attempts",
    summary="P7 冻结水位内的全部历史尝试重建",
)
async def get_replay_attempts(
    request: Request,
    run_id: uuid.UUID,
    watermark: int | None = Query(default=None, ge=0),
    principal: Principal = Depends(current_principal),
) -> ReplayAttemptsPage:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await read_model.replay_attempts(session, principal, run_id, watermark=watermark)


@router.get("/p7/approvals", summary="P7 工具动作许可列表（当前主体请求范围）")
async def list_p7_approvals(
    request: Request,
    statuses: str = Query(default="pending", max_length=200),
    run_id: uuid.UUID | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=MAX_APPROVAL_PAGE_SIZE),
    principal: Principal = Depends(current_principal),
) -> ApprovalListPage:
    runtime = _runtime(request)
    parsed = tuple(item.strip() for item in statuses.split(",") if item.strip())
    allowed = {"pending", "approved", "denied", "expired", "invalidated"}
    if not parsed or set(parsed) - allowed:
        raise ValidationError("审批状态过滤非法", details={"allowed": sorted(allowed)})
    async with _read_transaction(runtime) as session:
        return await approvals_page(
            session,
            principal,
            statuses=parsed,
            run_id=run_id,
            offset=offset,
            limit=limit,
        )


@router.get("/p7/approvals/{approval_id}", summary="P7 审批详情与历史决定")
async def get_p7_approval(
    request: Request,
    approval_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> ApprovalDetail:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await approval_detail(session, principal, approval_id)


@router.get("/p7/signoffs", summary="P7 当前主体可审阅/签核的报告列表")
async def list_p7_signoffs(
    request: Request,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=MAX_APPROVAL_PAGE_SIZE),
    principal: Principal = Depends(current_principal),
) -> SignoffListPage:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await signoffs_page(session, principal, offset=offset, limit=limit)


@router.get("/p7/signoffs/{run_id}", summary="P7 报告签核状态与不可变历史")
async def get_p7_signoff(
    request: Request,
    run_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> SignoffDetail:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await signoff_detail(session, principal, run_id)


@router.post(
    "/p7/runs/{run_id}/signoff",
    summary="P7 报告内容签核（复用 P6 版本与幂等语义，不依赖导出开关）",
)
async def post_p7_signoff(
    request: Request,
    run_id: uuid.UUID,
    body: SignoffRequest,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> SignoffDecisionView:
    runtime = _runtime(request)
    async with runtime.factory() as session:
        try:
            row = await decide_signoff(
                session,
                principal,
                source_run_id=run_id,
                **body.model_dump(),
                chain_id=runtime.config.audit_chain_id,
            )
        except (ForbiddenError, UnauthorizedError) as exc:
            raise NotFoundError("报告不存在") from exc
        await session.commit()
        return decision_view(row)


@router.get("/p7/runs/{run_id}/cost", summary="P7 用量、费用与预算敞口")
async def get_run_cost(
    request: Request,
    run_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> CostView:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await cost.cost_view(session, principal, run_id)


@router.get(
    "/p7/runs/{run_id}/contexts/{step_id}",
    summary="P7 步骤上下文组装/压缩审计",
)
async def get_context_audits(
    request: Request,
    run_id: uuid.UUID,
    step_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> ContextAuditPage:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await context.load_context_audits(session, principal, run_id, step_id)


@router.get(
    "/p7/runs/{run_id}/sources/{doc_id}/file",
    summary="P7 原件字节（Range；仅限报告引用到的来源）",
)
async def get_source_file(
    request: Request,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    range_header: str | None = Header(default=None, alias="Range"),
    principal: Principal = Depends(current_principal),
) -> Response:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        document, data = await sources.load_source_bytes(session, principal, run_id, doc_id)
    parsed = sources.parse_range(range_header, len(data))
    if parsed is None:
        start, end = 0, len(data) - 1
        status_code = 200
        body = data
    else:
        start, end = parsed
        status_code = 206
        body = data[start : end + 1]
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": (
            f"{sources.source_disposition(document)}; "
            f'filename="{sources.source_filename(document)}"'
        ),
        "ETag": f'"{document.file_hash}"',
    }
    if parsed is not None:
        headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
    return Response(
        body,
        status_code=status_code,
        media_type=sources.source_content_type(document),
        headers=headers,
    )


@router.get(
    "/p7/runs/{run_id}/sources/{doc_id}/text",
    summary="P7 原件安全块文本（HTML/PDF 段落定位）",
)
async def get_source_text(
    request: Request,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=sources.MAX_SOURCE_TEXT_BLOCKS),
    principal: Principal = Depends(current_principal),
) -> SourceTextView:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await sources.source_text(
            session, principal, run_id, doc_id, offset=offset, limit=limit
        )


@router.get(
    "/p7/runs/{run_id}/sources/{doc_id}/html",
    summary="P7 HTML 来源安全阅读表示与精确引用目标（F1b）",
)
async def get_source_html(
    request: Request,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    citation: int = Query(..., ge=1, description="报告内 1 起的引用序号"),
    principal: Principal = Depends(current_principal),
) -> SourceHtmlView:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await sources.source_html(session, principal, run_id, doc_id, citation_no=citation)


@router.get(
    "/p7/runs/{run_id}/sources/{doc_id}/pdf",
    summary="P7 PDF 来源页/区域定位（F1c）",
)
async def get_source_pdf(
    request: Request,
    run_id: uuid.UUID,
    doc_id: uuid.UUID,
    citation: int = Query(..., ge=1, description="报告内 1 起的引用序号"),
    principal: Principal = Depends(current_principal),
) -> SourcePdfView:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await sources.source_pdf(session, principal, run_id, doc_id, citation_no=citation)


@router.get("/p7/runs/{run_id}/report", summary="P7 已发布报告（固定发布版本）")
async def get_run_report(
    request: Request,
    run_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> ReportDocument:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await report.report_document(session, principal, run_id)


@router.get(
    "/p7/runs/{run_id}/citations/{citation_id}",
    summary="P7 引用与计算依赖展开",
)
async def get_citation(
    request: Request,
    run_id: uuid.UUID,
    citation_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> CitationView:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await report.citation_detail(session, principal, run_id, citation_id)


@router.get("/p7/runs/{run_id}/claims/{claim_id}", summary="P7 数字声明与输入来源")
async def get_claim(
    request: Request,
    run_id: uuid.UUID,
    claim_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
) -> ClaimDocument:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        return await report.claim_detail(session, principal, run_id, claim_id)


@router.post(
    "/p7/runs/{run_id}/cancel",
    status_code=202,
    summary="登记 P7 取消意图（不等待终态）",
)
async def cancel_run_endpoint(
    request: Request,
    run_id: uuid.UUID,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> OperationAccepted:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        run = await load_run_for_operate(session, principal, run_id)
        status = run.status.value
        already = run.cancel_requested_at is not None
        requested_at = isoformat(run.cancel_requested_at)
    if status in TERMINAL_RUN_STATUSES:
        raise RunStateConflictError("终态 run 不可取消", details={"status": status})
    if already:
        return OperationAccepted(
            run_id=run_id,
            accepted=True,
            status=status,
            duplicate=True,
            cancel_requested_at=requested_at,
        )
    await runs_repository.request_cancel(
        runtime.factory, run_id, precondition=operate_precondition(principal)
    )
    runtime.wake(run_id)
    async with runtime.factory() as session:
        current = await session.get(Run, run_id)
        if current is None:  # pragma: no cover - 刚登记的命令不会删除 run
            raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    return OperationAccepted(
        run_id=run_id,
        accepted=True,
        status=current.status.value,
        cancel_requested_at=isoformat(current.cancel_requested_at),
        detail={"command": "cancel", "note": "命令已登记，由 worker 对账收敛"},
    )


@router.post(
    "/p7/runs/{run_id}/resume",
    status_code=202,
    summary="登记 P7 恢复意图（复用 P4-B 命令语义）",
)
async def resume_run_endpoint(
    request: Request,
    run_id: uuid.UUID,
    body: ResumeBody,
    principal: Principal = Depends(current_principal),
    _origin: None = Depends(same_origin),
) -> OperationAccepted:
    runtime = _runtime(request)
    async with _read_transaction(runtime) as session:
        run = await load_run_for_operate(session, principal, run_id)
        if run.kind != "due_diligence":
            raise ValidationError("只有尽调工作流支持恢复")
    from app.workflow.repository import resume

    accepted = await resume(
        runtime.factory,
        run_id,
        request_id=body.request_id,
        expected_version=body.expected_version,
        precondition=operate_precondition(principal),
    )
    runtime.wake(run_id)
    async with runtime.factory() as session:
        current = await session.get(Run, run_id)
        if current is None:  # pragma: no cover
            raise NotFoundError("任务不存在", details={"run_id": str(run_id)})
    return OperationAccepted(
        run_id=run_id,
        accepted=True,
        status=current.status.value,
        detail={"command": "resume", **accepted},
    )


@router.get(
    "/p7/runs/{run_id}/stream",
    summary="P7 认证 SSE（每批重验权限，终态追平后收流）",
)
async def stream_run_events(
    request: Request,
    run_id: uuid.UUID,
    last_event_id: str | None = Header(default=None),
    after: int = Query(default=0, ge=0),
    principal: Principal = Depends(current_principal),
) -> StreamingResponse:
    runtime = _runtime(request)
    token = _bearer_token(request)
    async with _read_transaction(runtime) as session:
        run = await load_run_for_view(session, principal, run_id)
        start = _cursor_from(last_event_id, after, run.event_seq)

    async def stream() -> AsyncIterator[str]:
        current = start
        heartbeat_at = time.monotonic()
        while not await request.is_disconnected():
            try:
                # 长连接必须逐批重验：撤权/禁用在下一次授权检查后生效。
                # Finish returning the batch's DB connections if ASGI cancels on disconnect.
                with CancelScope(shield=True):
                    fresh = await runtime.principal_for_token(token)
                    async with _read_transaction(runtime) as session:
                        current_run = await load_run_for_view(session, fresh, run_id)
                        watermark = current_run.event_seq
                        terminal = (
                            current_run.status.value in TERMINAL_RUN_STATUSES
                            and current >= watermark
                        )
                        events = (
                            await read_model.raw_events_after(session, run_id, current)
                            if current <= watermark
                            else []
                        )
            except (UnauthorizedError, ForbiddenError, NotFoundError):
                yield format_sse(
                    "authorization_changed",
                    {"schema_version": RUN_EVENT_SCHEMA, "action": "clear_view"},
                )
                return
            except Exception:
                _logger.exception("P7 事件流读取失败")
                yield format_sse(
                    "stream_error",
                    {"schema_version": RUN_EVENT_SCHEMA, "retry": "manual"},
                )
                return
            if current > watermark:
                yield format_sse(
                    "cursor_out_of_range",
                    {"schema_version": RUN_EVENT_SCHEMA, "watermark": watermark},
                )
                return
            for event in events:
                yield format_sse(
                    event.type,
                    {"schema_version": RUN_EVENT_SCHEMA, **dict(event.payload or {})},
                    event_id=str(event.event_id),
                    include_context=False,
                )
                current = event.event_id
            if terminal and current >= watermark:
                yield format_comment("terminal")
                return
            if not events:
                if time.monotonic() - heartbeat_at >= runtime.runs_config.sse_heartbeat_s:
                    yield format_comment("heartbeat")
                    heartbeat_at = time.monotonic()
                await asyncio.sleep(runtime.runs_config.sse_poll_s)

    return StreamingResponse(
        stream(),
        media_type=SSE_MEDIA_TYPE,
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


__all__ = ["router"]

"""P6 认证治理 API 与最小审批页（ADR-0057 D4/D9/D10）。

所有治理入口都经过认证、主体/范围检查和严格参数校验；调用方不能填写可信
actor 或给自己授予权限。审批 HTTP 请求不直接发送工具请求；它只提交决策与
唤醒意图，执行仍由 worker 在重新取得 lease 后完成。
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, Literal

from fastapi import Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.responses import HTMLResponse, StreamingResponse

from app.api.envelope import make_router
from app.config.settings import resolve_backend_path
from app.errors import (
    ConfigError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from app.gating.identity import Permission, Principal
from app.gating.page import new_nonce, render_approval_page
from app.gating.runtime import GovernanceRuntime
from app.observability.context import get_trace_id
from app.observability.logging import get_logger
from app.runs import repository as core
from app.runs.canonical import canonical_json

router = make_router(tags=["governance"])

_DEFAULT_BUDGET = {"tokens": "0", "tool_calls": "1", "replans": "0"}
_SSE_POLL_S = 1.0
_SSE_HEARTBEAT_S = 10.0
_logger = get_logger("fintrace.gating.api")


class FrozenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateGovernanceRequest(FrozenRequest):
    create_request_id: uuid.UUID
    tool: str = Field(min_length=1, max_length=100)
    input: dict[str, Any]
    budget_limits: dict[str, str] = Field(default_factory=lambda: dict(_DEFAULT_BUDGET))


class DecisionRequest(FrozenRequest):
    decision_request_id: uuid.UUID
    expected_version: int = Field(ge=1)
    intent_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["approve", "deny"]
    reason: str = Field(min_length=1, max_length=2000)
    confirm_target: str | None = Field(default=None, max_length=300)


class RenewalRequest(FrozenRequest):
    renewal_request_id: uuid.UUID
    expected_call_version: int = Field(ge=1)


class ReconciliationRequest(FrozenRequest):
    decision: Literal["completed", "not_executed", "unknown"]
    evidence_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    evidence_scope: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(min_length=1, max_length=2000)


class AuditVerifyRequest(FrozenRequest):
    max_events: int | None = Field(default=None, ge=1, le=100_000)


def _runtime(request: Request) -> GovernanceRuntime:
    runtime = getattr(request.app.state, "governance", None)
    if not isinstance(runtime, GovernanceRuntime):
        raise ConfigError("P6 治理运行时尚未启用")
    return runtime


def _bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError("缺少 Bearer 操作者令牌")
    return token.strip()


async def current_principal(request: Request) -> Principal:
    return await _runtime(request).principal_for_token(_bearer(request))


def same_origin(request: Request) -> None:
    """浏览器跨来源写请求必须被拒绝；无 Origin 的命令行客户端照常可用。

    审批页只发送同源请求；令牌在 Authorization header，不能靠 Cookie 自动携带。
    """
    origin = request.headers.get("origin")
    if origin is None:
        return
    host = request.headers.get("host", "")
    if not host:
        raise ForbiddenError("缺少 Host，拒绝跨来源请求")
    if origin not in (f"http://{host}", f"https://{host}"):
        raise ForbiddenError("跨来源请求被拒绝")


def require(
    permission: Permission,
) -> Callable[[Principal], Awaitable[Principal]]:
    async def dependency(principal: Principal = Depends(current_principal)) -> Principal:
        principal.require(permission)
        return principal

    return dependency


@router.post("/governance/requests", status_code=202, summary="提交治理工具意图")
async def create_governance_request(
    request: Request,
    body: CreateGovernanceRequest,
    principal: Principal = Depends(require(Permission.SUBMIT_INTENT)),
    _origin: None = Depends(same_origin),
) -> dict[str, Any]:
    runtime = _runtime(request)
    budgets = body.budget_limits
    if runtime.report_manifest is not None and "budget_limits" not in body.model_fields_set:
        from app.mcp.types import MAX_RECEIPT_QUERIES

        budgets = {"tokens": "0", "tool_calls": str(1 + MAX_RECEIPT_QUERIES), "replans": "0"}
    raw = canonical_json(body.model_dump(mode="json")).encode("utf-8")
    if len(raw) > runtime.config.max_request_bytes:
        raise ValidationError("请求体超过治理字节上限")
    result = await runtime.create_request(
        principal,
        create_request_id=body.create_request_id,
        tool=body.tool,
        tool_input=body.input,
        budget_limits=budgets,
        trace_id=get_trace_id(),
    )
    return result.public_view()


@router.get("/approvals", summary="分页读取待办/历史审批")
async def list_approvals_endpoint(
    request: Request,
    statuses: str = Query(default="pending", max_length=200),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    principal: Principal = Depends(require(Permission.VIEW)),
) -> list[dict[str, Any]]:
    parsed = tuple(item.strip() for item in statuses.split(",") if item.strip())
    allowed = {"pending", "approved", "denied", "expired", "invalidated"}
    if not parsed or set(parsed) - allowed:
        raise ValidationError("审批状态过滤非法", details={"allowed": sorted(allowed)})
    return await _runtime(request).approvals(principal, statuses=parsed, offset=offset, limit=limit)


@router.get("/runs/{run_id}/tool-calls", summary="读取 run 的治理工具调用")
async def list_tool_calls_endpoint(
    request: Request,
    run_id: uuid.UUID,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    principal: Principal = Depends(require(Permission.VIEW)),
) -> dict[str, Any]:
    runtime = _runtime(request)
    run = await core.get_run(runtime.factory, run_id)
    if run.principal_id is not None and run.principal_id != principal.principal_id:
        raise NotFoundError("任务不存在")
    items = await runtime.tool_calls(run_id, offset=offset, limit=limit)
    return {"total": len(items), "items": items}


@router.post("/approvals/{approval_id}/decisions", summary="提交批准/拒绝决定（原子单终态）")
async def decide_approval_endpoint(
    request: Request,
    approval_id: uuid.UUID,
    body: DecisionRequest,
    principal: Principal = Depends(require(Permission.DECIDE_APPROVAL)),
    _origin: None = Depends(same_origin),
) -> dict[str, Any]:
    return await _runtime(request).decide(
        principal,
        approval_id=approval_id,
        decision=body.decision,
        reason=body.reason,
        expected_version=body.expected_version,
        intent_sha256=body.intent_sha256,
        decision_request_id=body.decision_request_id,
        confirm_target=body.confirm_target,
    )


@router.post(
    "/tool-calls/{call_id}/approval-requests",
    status_code=202,
    summary="内容未变且旧许可未消费时的显式续批",
)
async def renew_approval_endpoint(
    request: Request,
    call_id: uuid.UUID,
    body: RenewalRequest,
    principal: Principal = Depends(require(Permission.SUBMIT_INTENT)),
    _origin: None = Depends(same_origin),
) -> dict[str, Any]:
    return await _runtime(request).renew(
        principal,
        call_id=call_id,
        renewal_request_id=body.renewal_request_id,
        expected_call_version=body.expected_call_version,
    )


@router.post(
    "/tool-calls/{call_id}/reconciliations",
    summary="提交人工对账证据（不直接发送/增加预算）",
)
async def reconcile_endpoint(
    request: Request,
    call_id: uuid.UUID,
    body: ReconciliationRequest,
    principal: Principal = Depends(require(Permission.RECONCILE_DECIDE)),
    _origin: None = Depends(same_origin),
) -> dict[str, Any]:
    return await _runtime(request).reconcile(
        principal,
        call_id=call_id,
        decision=body.decision,
        evidence_digest=body.evidence_digest,
        evidence_scope=body.evidence_scope,
        reason=body.reason,
    )


@router.post("/audit/verify", summary="按独立锚点校验 hash 链")
async def verify_audit_endpoint(
    request: Request,
    body: AuditVerifyRequest,
    principal: Principal = Depends(require(Permission.VERIFY_AUDIT)),
    _origin: None = Depends(same_origin),
) -> dict[str, Any]:
    return await _runtime(request).verify_audit(max_events=body.max_events)


@router.get("/governance/tools", summary="读取冻结的工具/风险政策")
async def list_tools_endpoint(
    request: Request,
    principal: Principal = Depends(require(Permission.VIEW)),
) -> dict[str, Any]:
    runtime = _runtime(request)
    return {
        "policy_version": runtime.registry.policy_version,
        "fingerprint": runtime.registry.fingerprint,
        "tools": runtime.registry.descriptors(),
    }


@router.get("/governance/events", summary="治理审批 SSE（认证 header，非 query token）")
async def governance_events(
    request: Request,
    principal: Principal = Depends(require(Permission.VIEW)),
) -> StreamingResponse:
    runtime = _runtime(request)

    async def stream() -> AsyncIterator[str]:
        last_signature = ""
        heartbeat_at = time.monotonic()
        token = _bearer(request)
        while not await request.is_disconnected():
            try:
                # 长连接必须逐轮认证，令牌轮换、主体禁用或撤销查看权限后停止披露。
                current = await runtime.principal_for_token(token)
                current.require(Permission.VIEW)
            except (UnauthorizedError, ForbiddenError):
                return
            except Exception:
                _logger.exception("治理事件流身份复核失败，关闭连接")
                return
            try:
                rows = await runtime.approvals(current, statuses=("pending",), offset=0, limit=100)
                signature = json.dumps(
                    [(row["approval_id"], row["status"], row["expires_at"]) for row in rows],
                    sort_keys=True,
                )
            except Exception:
                _logger.exception("治理事件流读取审批失败")
                rows = []
                signature = ""
            if signature != last_signature:
                last_signature = signature
                payload = json.dumps(
                    {"approvals": rows, "count": len(rows)},
                    ensure_ascii=False,
                    sort_keys=True,
                )
                yield f"event: approvals\ndata: {payload}\n\n"
                heartbeat_at = time.monotonic()
            elif time.monotonic() - heartbeat_at >= _SSE_HEARTBEAT_S:
                yield ": heartbeat\n\n"
                heartbeat_at = time.monotonic()
            await asyncio.sleep(_SSE_POLL_S)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/governance/ui", include_in_schema=False)
async def approval_page(request: Request) -> HTMLResponse:
    runtime = _runtime(request)
    if not runtime.config.page_enabled:
        raise NotFoundError("审批页面未启用")
    nonce = new_nonce()
    csp = (
        "default-src 'none'; "
        f"script-src 'nonce-{nonce}'; "
        f"style-src 'nonce-{nonce}'; "
        "connect-src 'self'; "
        "img-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    return HTMLResponse(
        render_approval_page(nonce=nonce),
        headers={
            "Content-Security-Policy": csp,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
        },
    )


def _register_report_routes() -> None:
    from app.gating.report_api import export_content, report_content, signoff
    from app.gating.report_page import report_page

    router.add_api_route(
        "/governance/reports/ui", report_page, methods=["GET"], include_in_schema=False
    )
    router.add_api_route("/governance/reports/{run_id}", report_content, methods=["GET"])
    router.add_api_route("/governance/reports/{run_id}/signoffs", signoff, methods=["POST"])
    router.add_api_route(
        "/governance/reports/{run_id}/exports/{artifact_ref}", export_content, methods=["GET"]
    )


_register_report_routes()

__all__ = ["router"]


def _resolve_path(value: str) -> str:  # pragma: no cover - 兼容引用
    return str(resolve_backend_path(value))

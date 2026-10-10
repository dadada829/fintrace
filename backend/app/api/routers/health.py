"""健康检查路由。

注意 /healthz 与 /readyz 挂在根路径（不带 /api/v1 前缀）：探针配置是基础设施
关注点，不应该随业务 API 版本变化。版本化的是业务接口。

readyz 失败时返回 503 —— 这是 readiness 语义的核心：让负载均衡器摘流量。
"""

from __future__ import annotations

import time

from fastapi import Request, Response
from starlette.responses import JSONResponse

from app.api.envelope import make_router
from app.api.schemas.response import ApiResponse, fail, ok
from app.errors.codes import ErrorCode
from app.health.registry import HealthReport, OverallStatus
from app.health.service import HealthService

router = make_router(tags=["health"])


def _service(request: Request) -> HealthService:
    service: HealthService = request.app.state.health_service
    return service


def _uptime(request: Request) -> float:
    """从 monotonic 起点算运行时长。

    用 monotonic 而非 wall clock：系统时间被 NTP 调整或手动改动时，
    wall clock 会算出负数或跳变，而 uptime 属于监控指标，不能受时间同步影响。
    """
    started = getattr(request.app.state, "started_at_monotonic", None)
    return time.monotonic() - started if started is not None else 0.0


@router.get(
    "/healthz",
    summary="存活探针",
    description="只判断进程是否存活，不检查任何外部依赖。始终返回 200。",
    response_model=ApiResponse[HealthReport],
)
async def healthz(request: Request) -> HealthReport:
    return _service(request).liveness(uptime_s=_uptime(request))


@router.get(
    "/readyz",
    summary="就绪探针",
    description=(
        "检查数据库 / 缓存 / 模型 / 磁盘。critical 检查失败时返回 503（应摘流量）；"
        "非 critical 失败时返回 200 但 status=degraded。"
    ),
    response_model=ApiResponse[HealthReport],
    responses={503: {"description": "关键依赖不可用，不应接收流量"}},
)
async def readyz(request: Request) -> Response:
    report = await _service(request).readiness(uptime_s=_uptime(request))
    # 失败时必须让信封的 code 也变成失败码。以前这里失败分支仍用 `ok()`，
    # 于是 503 响应带着 `code="OK"`——违反"错误码是结构化字符串"的契约，
    # 任何按 code 分派的客户端都会把"服务不就绪"当成功处理（监控告警直接失效）。
    # 手工构造 JSONResponse 而不是 raise HTTPException：否则会丢掉 checks 明细，
    # 而排障时恰恰最需要知道"是哪个依赖挂了"。
    if report.status is OverallStatus.FAILED:
        envelope = fail(
            code=str(ErrorCode.DB_UNAVAILABLE),
            message=f"readiness={report.status}",
            data=report,
        )
        return JSONResponse(status_code=503, content=envelope.model_dump(mode="json"))
    envelope = ok(report, message=f"readiness={report.status}")
    return JSONResponse(status_code=200, content=envelope.model_dump(mode="json"))


@router.get(
    "/healthz/error-codes",
    summary="错误码清单",
    description="返回系统全部错误码及默认文案/HTTP 状态，供前端与文档生成使用。",
    include_in_schema=False,
)
async def list_error_codes() -> dict[str, dict[str, object]]:
    from app.errors import ErrorCode, default_message, http_status_for

    return {
        str(code): {
            "category": code.category,
            "message": default_message(code),
            "http_status": http_status_for(code),
        }
        for code in ErrorCode
    }


__all__ = ["router"]

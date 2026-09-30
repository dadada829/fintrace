"""全局异常处理。

目标：任何异常路径都返回同一个信封结构，且不泄露内部细节。

几个刻意的取舍：
1. 不把 RequestValidationError 的 `input` 回显出来。FastAPI 默认会把出错字段的
   原始输入放进 errors()，而财报上传/查询参数里可能带 token、数据库连接串等
   敏感值；一旦回显，错误响应就变成了泄露通道。调试信息只进日志。
2. 未捕获异常统一转成 SYS_1000，message 用固定文案，堆栈只写日志。把堆栈返回
   给调用方是典型的越权信息泄露（暴露内部路径、依赖版本、SQL 结构）。
3. AppError 的 details 视为"已由抛出方脱敏"，再统一过一次 redact_mapping 兜底。
4. **message 也必须过 redact_text**（见下方 _public_message）。防线原来是两层
   （键名 + 值模式）却只挂在日志出口上，响应出口仅覆盖 details；结果是同一个
   字符串"日志里被盖住、响应里原样回显"。任何把 DSN 写进 AppError message 的
   代码（本地排障时非常自然）都会把密码直接交给调用方。
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Any, cast

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.api.schemas.response import fail
from app.errors import AppError, ErrorCode, default_message
from app.observability.logging import get_logger
from app.observability.redaction import redact_mapping, redact_text

_logger = get_logger("fintrace.error")

# 校验错误进日志/响应的最大条数（2026-09-21 优化审查 O-20）。
# 20 条足够定位"哪个字段、什么类型不对"；超出的条数只报数量。
MAX_VALIDATION_ISSUES = 20

# HTTP 状态码 → 错误码。Starlette/FastAPI 内部抛的 HTTPException 只有状态码，
# 这里补上结构化错误码，保证调用方永远只需要看 code 字段。
_STATUS_TO_CODE: dict[int, ErrorCode] = {
    400: ErrorCode.VALIDATION_ERROR,
    401: ErrorCode.UNAUTHORIZED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    409: ErrorCode.RUN_STATE_CONFLICT,
    413: ErrorCode.PAYLOAD_TOO_LARGE,
    415: ErrorCode.DOCUMENT_TYPE_UNSUPPORTED,
    422: ErrorCode.VALIDATION_ERROR,
    429: ErrorCode.RATE_LIMITED,
    501: ErrorCode.NOT_IMPLEMENTED,
    504: ErrorCode.REQUEST_TIMEOUT,
}


def _public_message(message: str) -> str:
    """对外文案的统一出口：过一遍值级脱敏。

    与日志出口共用同一套规则（redact_text），避免"日志盖住了、响应没盖"的缺口。
    只做值级（DSN 密码 / sk- / Bearer / JWT / AKIA）替换，不改写正常文案。
    """
    return redact_text(message)


def _is_framework_phrase(status_code: int, detail: str) -> bool:
    """detail 是否只是 HTTP 标准原因短语（框架自动填的英文默认值）。

    用标准库的 phrase 表比对而不是硬编码 "Not Found"：这样 405 等其他
    状态码同样能被识别，不会只修一半。
    """
    try:
        phrase = HTTPStatus(status_code).phrase
    except ValueError:
        return False
    return detail == phrase


def _trace_id_of(request: Request) -> str | None:
    """取 trace_id。

    优先用 contextvar（正常情况下一定可用），scope["state"] 作为兜底。
    兜底不是多余的：由 ServerErrorMiddleware 处理的未捕获异常，其响应是在
    我们的 TraceIdMiddleware **之外**生成的，此时 contextvar 已被 reset，
    只能靠 scope["state"] 把 trace_id 捞回来。
    """
    from app.observability.context import get_trace_id

    trace_id = get_trace_id()
    if trace_id is not None:
        return trace_id
    state = getattr(request, "state", None)
    return getattr(state, "trace_id", None) if state is not None else None


def _json(request: Request, envelope: Any, status_code: int, trace_id: str | None) -> JSONResponse:
    """构造信封响应，并在这里就把 trace 头写好。

    为什么异常处理器要自己写头，而不是依赖 TraceIdMiddleware：
    Starlette 的 ServerErrorMiddleware 位于所有 user middleware **之外**，
    未捕获异常产生的 500 响应不会流经我们的中间件，于是 trace 头会丢失 ——
    而这恰恰是最需要 trace_id 的场景（用户报"500 了"，你却没有线索）。
    中间件侧用 upsert（见 trace.upsert_header），因此两条路径同时写也不会重复。
    """
    response = JSONResponse(status_code=status_code, content=envelope.model_dump(mode="json"))
    if trace_id:
        from app.api.middleware.trace import resolve_trace_header_name

        response.headers[resolve_trace_header_name(request)] = trace_id
    return response


async def handle_app_error(request: Request, exc: Exception) -> JSONResponse:
    # 处理器是按异常类型注册的（见 register_exception_handlers），所以这里的
    # 类型收窄用 cast 而不是 assert：生产代码里的 assert 会被 `python -O` 剥掉，
    # 而全局豁免 S101 会让这类断言长期无人管辖（ruff 已改为只豁免 tests/）。
    error = cast(AppError, exc)
    trace_id = _trace_id_of(request)
    # 脱敏只算一次：`redact_mapping` 是全递归（键名判定 + 值预筛），实测 50 条
    # details 单次 388.5 us。日志与响应信封要的是同一份数据，算两遍纯属白付
    # （2026-09-21 优化审查 O-19）。
    safe_details = redact_mapping(error.details) if error.details else None

    # 4xx 是可预期的调用方问题，用 warning；5xx 是我们的问题，用 error
    log = _logger.error if error.http_status_value >= 500 else _logger.warning
    log(
        "app_error",
        extra={
            "error_code": str(error.error_code),
            "error_message": error.message,
            "http_status": error.http_status_value,
            "retryable": error.retryable,
            "path": request.url.path,
            "details": safe_details,
        },
    )
    return _json(
        request,
        fail(
            code=str(error.error_code),
            message=_public_message(error.message),
            details=safe_details,
            trace_id=trace_id,
        ),
        error.http_status_value,
        trace_id,
    )


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    error = cast(RequestValidationError, exc)
    trace_id = _trace_id_of(request)

    # 只保留定位所需字段，不回显 input（见模块 docstring 第 1 点）
    #
    # 条数**封顶**（2026-09-21 优化审查 O-20）：issue 条数完全由请求体决定，
    # 而每条都要过日志出口的脱敏（实测约 7.8 us/条）再序列化进响应 ——
    # 一个畸形 body 就能把单次请求的 CPU 放大成 O(错误数)，且这条路径无需认证。
    # 截断数量必须显式报告：定位信息少几条可以接受，"以为就这些错误"不行。
    raw_issues = error.errors()
    issues = [
        {
            "loc": [str(part) for part in err.get("loc", ())],
            "type": err.get("type"),
            "msg": err.get("msg"),
        }
        for err in raw_issues[:MAX_VALIDATION_ISSUES]
    ]
    details: dict[str, object] = {"issues": issues}
    truncated = len(raw_issues) - len(issues)
    if truncated > 0:
        details["issues_truncated"] = truncated
    _logger.warning(
        "validation_error",
        extra={"path": request.url.path, "issues": issues, "issues_truncated": truncated},
    )
    return _json(
        request,
        fail(
            code=str(ErrorCode.VALIDATION_ERROR),
            message=default_message(ErrorCode.VALIDATION_ERROR),
            details=details,
            trace_id=trace_id,
        ),
        422,
        trace_id,
    )


async def handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    error = cast(StarletteHTTPException, exc)
    trace_id = _trace_id_of(request)
    code = _STATUS_TO_CODE.get(error.status_code)
    if code is None:
        code = ErrorCode.INTERNAL_ERROR if error.status_code >= 500 else ErrorCode.NOT_FOUND

    message = (
        error.detail if isinstance(error.detail, str) and error.detail else default_message(code)
    )
    if _is_framework_phrase(error.status_code, message):
        # Starlette 内部抛的 404 / 405 用的是英文状态短语（"Not Found"），
        # 会把 default_message 的中文文案覆盖掉，破坏"对外文案统一"。
        # 换回统一文案；调用方自己写的 detail（自定义 404 说明）保持不动。
        message = default_message(code)
    message = _public_message(message)
    if error.status_code >= 500:
        _logger.error(
            "http_exception",
            extra={"path": request.url.path, "http_status": error.status_code, "detail": message},
        )
    response = _json(
        request,
        fail(code=str(code), message=message, trace_id=trace_id),
        error.status_code,
        trace_id,
    )
    for name, value in (error.headers or {}).items():
        if name.lower() not in {"content-length", "content-type", "x-trace-id"}:
            response.headers[name] = value
    return response


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    trace_id = _trace_id_of(request)
    # 堆栈只进日志。调用方拿到的是固定文案 + trace_id，可凭 trace_id 找后端定位。
    _logger.exception(
        "unhandled_exception",
        extra={"path": request.url.path, "error_type": type(exc).__name__},
    )
    return _json(
        request,
        fail(
            code=str(ErrorCode.INTERNAL_ERROR),
            message=default_message(ErrorCode.INTERNAL_ERROR),
            trace_id=trace_id,
        ),
        500,
        trace_id,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """注册全部异常处理器。顺序无关，Starlette 按异常类型精确匹配。"""
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(Exception, handle_unexpected_error)

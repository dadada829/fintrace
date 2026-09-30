"""TraceID 中间件（纯 ASGI）。

为什么不用 BaseHTTPMiddleware：Starlette 的 BaseHTTPMiddleware 会为每个请求
额外起一个 Task，contextvar 在父子 Task 间不自动继承，导致中间件里 set 的
trace_id 在端点里读不到（这是很常见的坑）。纯 ASGI 中间件与端点在同一个 Task
内执行，contextvar 自然可见。

职责：
1. 解析或生成 trace_id，写入 contextvar + scope["state"]（供 request.state 读取）
2. 在响应头上回写 trace_id，让调用方能拿它来报障
3. 输出结构化访问日志（uvicorn 自带 access log 已关闭，避免格式不一致）
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from typing import Any

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.observability.context import reset_trace_id, set_trace_id
from app.observability.logging import get_logger
from app.utils.ids import new_trace_id, sanitize_trace_id
from app.utils.paths import matches_path_prefix

_access_logger = get_logger("fintrace.access")

DEFAULT_TRACE_HEADER = "X-Trace-Id"


def upsert_header(headers: list[tuple[bytes, bytes]], name: str, value: str) -> None:
    """设置响应头（存在则覆盖，不存在则追加）。

    必须是 upsert 而不是 append：trace 头可能已经被更内层的异常处理器写好了
    （见 app/api/middleware/errors.py 的说明），盲追加会产生两个同名头，
    客户端拿到哪个取决于解析实现，属于"偶发不一致"类问题。
    """
    key = name.lower().encode("latin-1")
    encoded = value.encode("latin-1")
    for index, (existing_key, _) in enumerate(headers):
        if existing_key.lower() == key:
            headers[index] = (key, encoded)
            return
    headers.append((key, encoded))


def resolve_trace_header_name(request: Any) -> str:
    """取配置里的 trace 头名，取不到时回落到默认值。

    异常处理器需要在中间件之外写这个头，所以必须有一种"不依赖中间件状态"
    的读取方式，并且不能因为配置没初始化就抛异常 —— 那会把 500 变成崩溃。
    """
    try:
        app = request.app
        return str(app.state.config.file.http.trace_header)
    except Exception:  # noqa: BLE001 -- 异常响应路径必须在任何应用状态下回落到默认头名
        return DEFAULT_TRACE_HEADER


class TraceIdMiddleware:
    """为每个 HTTP 请求建立 trace 上下文。"""

    def __init__(
        self,
        app: ASGIApp,
        *,
        header_name: str = DEFAULT_TRACE_HEADER,
        access_log: bool = True,
        skip_paths: Iterable[str] = (),
        config: Any = None,
    ) -> None:
        self.app = app
        self.header_name = header_name
        self.access_log = access_log
        self.skip_paths = tuple(skip_paths)
        self.config = config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get(self.header_name)
        trace_id = sanitize_trace_id(incoming) or new_trace_id()

        # 同时写进 scope["state"]，这样 request.state.trace_id 在任何地方都可用
        # （异常处理器里 contextvar 可能已不可靠，用它做兜底）
        scope.setdefault("state", {})
        scope["state"]["trace_id"] = trace_id

        token = set_trace_id(trace_id)
        started = time.perf_counter()
        status_code: int | None = None
        logged = False
        access_log = (
            self.config.file.http.access_log if self.config is not None else self.access_log
        )

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, logged
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = message.setdefault("headers", [])
                upsert_header(headers, self.header_name, trace_id)
                # 在响应头发出时记一次访问日志，而不是等 body 结束。
                # 对 SSE 这类长连接，等 body 结束意味着日志会在几分钟后才出现，
                # 观测价值归零；因此这里的耗时语义是"到首字节"（TTFB）。
                if access_log and not logged and not self._skip(scope):
                    logged = True
                    self._log(scope, status_code, started)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # 未走到 response.start 就抛了（例如未捕获异常）。
            # 这里只补一条访问日志，异常本身由异常处理器/上层日志负责，
            # 避免同一错误被记两遍。
            if access_log and not logged and not self._skip(scope):
                logged = True
                self._log(scope, status_code or 500, started, failed=True)
            raise
        finally:
            reset_trace_id(token)

    def _skip(self, scope: Scope) -> bool:
        # 前缀匹配（不是精确匹配）：/healthz 必须同时覆盖 /healthz/error-codes，
        # 否则每加一个子路径都要回来补配置，而漏补是静默的（访问日志被探针刷屏）
        return matches_path_prefix(str(scope.get("path", "")), self.skip_paths)

    def _log(self, scope: Scope, status_code: int, started: float, *, failed: bool = False) -> None:
        client: Any = scope.get("client")
        payload: dict[str, Any] = {
            "http_method": scope.get("method"),
            "http_path": scope.get("path"),
            "http_status": status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            "client_ip": client[0] if client else None,
        }
        if failed:
            payload["access_log_aborted"] = True
        if status_code >= 500:
            _access_logger.error("request", extra=payload)
        elif status_code >= 400:
            _access_logger.warning("request", extra=payload)
        else:
            _access_logger.info("request", extra=payload)

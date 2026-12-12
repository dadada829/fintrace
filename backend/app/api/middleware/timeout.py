"""请求级超时（纯 ASGI）。

为什么需要它：`http.request_timeout_s` 曾经是**死配置** —— 定义在
HttpSection、写在 config.yaml、还进了动态覆盖白名单，但全仓没有任何消费者。
危险的不是"少一个功能"，而是白名单让运维以为改它能生效（日志里还会打印
`overrides_applied: ["http.request_timeout_s"]`），实际行为毫无变化。
这正是本项目反复批判的假安全感：防线看起来在，实际没接上。

实现要点（三个坑，改之前先读完）：

1. **用 asyncio.timeout_at 在当前 Task 上就地生效，不要换成
   `create_task + wait_for`**。后者会为每个请求额外起一个 Task，而 contextvar
   只在新 Task 创建时被拷贝、Task 内的写入不会回流，TraceIdMiddleware 建立的
   上下文就会在端点里读不到（trace.py 的模块注释记的是同一个坑）。
2. **超时响应必须走统一信封**（SYS_1010 / HTTP 504），不能返回裸 504：
   前端只需要一套解析逻辑，多一个裸状态码就多一条分支。
3. P1 的 `ingest-events` 随实际 API 前缀自动豁免；其他 SSE / 长连接端点须列进
   `http.request_timeout_skip_paths`。它们可以正常持续几分钟，不能用普通请求的
   总时长上限截断。

为什么超时中间件要装在中间件栈的**最内层**（在 main.py 的 _register_middleware
里第一个 add，因为 Starlette 的 add_middleware 是 insert(0)，最后 add 的最外层）：
它自己生成的 504 需要往外流经 CORS 才能被跨域浏览器读到真实错误，流经 Trace
才能补上 trace 头、记上访问日志。装在它外侧的中间件都能看到这个 504，反之看不到。
"""

from __future__ import annotations

import asyncio
import re

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.schemas.response import fail
from app.config.manager import ConfigManager
from app.errors import ErrorCode, default_message
from app.observability.context import get_trace_id
from app.observability.logging import get_logger
from app.utils.paths import matches_path_prefix

_logger = get_logger("fintrace.http")


class RequestTimeoutMiddleware:
    """给每个 HTTP 请求加一个处理时长上限。

    超时时长与豁免路径**每条请求都从配置管理器现读**，不在 `__init__` 里缓存：
    中间件是在 `create_app()` 阶段装配的，而 `dynamic_config` 的覆盖是在 lifespan
    里才应用的 —— 把值固化在构造期，会让"运维改了配置、日志也显示覆盖生效、
    但真实行为不变"这个假安全感以另一种形式重现（这正是 R-04 要修的东西）。

    读的是 pydantic 字段属性（不是 `model_dump`），单次开销可忽略，
    也就不需要为"配置变更后失效缓存"再引入一套机制。

    配置层的 `gt=0` 已经禁止 0 / 负数；这里的 `<= 0` 是防御：万一有人绕过配置层
    直接构造，宁可"不超时"也不能让所有请求瞬间 504。
    """

    def __init__(self, app: ASGIApp, *, config: ConfigManager) -> None:
        self.app = app
        self._config = config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        http_cfg = self._config.file.http
        timeout_s = http_cfg.request_timeout_s
        # P1 自带的持久事件流随 api_prefix 变化；普通 job/status/resume 仍有超时。
        api_prefix = self._config.file.app.api_prefix.rstrip("/")
        stream_prefix = api_prefix + "/ingest-events"
        path = str(scope.get("path", ""))
        question_stream = (
            self._config.file.runs.annual_question_enabled
            and scope.get("method") == "GET"
            and re.fullmatch(re.escape(api_prefix) + r"/question-runs/[^/]+/events", path)
        )
        if (
            timeout_s <= 0
            or path == stream_prefix
            or path.startswith(stream_prefix + "/")
            or question_stream
            or matches_path_prefix(path, http_cfg.request_timeout_skip_paths)
        ):
            await self.app(scope, receive, send)
            return

        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        timeout = asyncio.timeout_at(deadline)
        try:
            async with timeout:
                await self.app(scope, receive, send_wrapper)
        except TimeoutError:
            # 必须区分"我们的 deadline 到了"与"应用自己抛了 TimeoutError"：
            # 后者是业务代码的 bug（例如调用方的 httpx 超时被直接抛上来），
            # 把它美化成 504 会让真实的异常路径静默消失。
            # 事件循环允许定时器在一个时钟分辨率内提前调度（Windows 3.11 实测）。
            # 时钟比较无法证明异常归属；expired() 才表示本次 timer 触发了取消。
            if not timeout.expired():
                raise
            if response_started:
                # 响应已经开始（例如流式响应发到一半卡住），无法再补一个信封。
                # 交给上层关闭连接 —— 否则调用方会一直等下去。
                _logger.error(
                    "request_timeout_after_response_start",
                    extra={
                        "path": scope.get("path"),
                        "http_method": scope.get("method"),
                        "timeout_s": timeout_s,
                    },
                )
                raise
            await self._send_timeout_response(scope, receive, send, timeout_s)

    async def _send_timeout_response(
        self, scope: Scope, receive: Receive, send: Send, timeout_s: float
    ) -> None:
        _logger.warning(
            "request_timeout",
            extra={
                "path": scope.get("path"),
                "http_method": scope.get("method"),
                "timeout_s": timeout_s,
            },
        )
        envelope = fail(
            code=str(ErrorCode.REQUEST_TIMEOUT),
            message=default_message(ErrorCode.REQUEST_TIMEOUT),
            trace_id=get_trace_id(),
        )
        response = JSONResponse(status_code=504, content=envelope.model_dump(mode="json"))
        await response(scope, receive, send)

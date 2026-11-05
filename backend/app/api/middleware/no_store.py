"""认证 JSON 响应禁止共享缓存。

只处理携带 `Authorization` 的请求，且响应实际是 JSON；SSE（`text/event-stream`）与
二进制原件保持各自已有的 `Cache-Control` 契约，不会被改写成可缓存。
"""

from __future__ import annotations

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class NoStoreAuthenticatedJsonMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not Headers(scope=scope).get("authorization"):
            await self.app(scope, receive, send)
            return

        async def send_with_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                content_type = headers.get("content-type", "").lower()
                if "application/json" in content_type:
                    headers["Cache-Control"] = "no-store"
                    vary = headers.get("vary")
                    if vary is None:
                        headers["Vary"] = "Authorization"
                    elif "authorization" not in vary.lower():
                        headers["Vary"] = f"{vary}, Authorization"
            await send(message)

        await self.app(scope, receive, send_with_no_store)


__all__ = ["NoStoreAuthenticatedJsonMiddleware"]

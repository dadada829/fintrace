"""模型客户端的可选逐次发送入口；逻辑请求绑定一次，重试复用同一绑定。"""

from collections.abc import Mapping
from typing import Any, Protocol

import httpx


class BoundModelRequest(Protocol):
    async def __call__(
        self, client: httpx.AsyncClient, *, headers: Mapping[str, str]
    ) -> httpx.Response: ...


class ModelRequestSender(Protocol):
    """bind 区分逻辑批次；每次调用返回的绑定都代表一次实际发送尝试。"""

    def bind(self, url: str, body: Mapping[str, Any]) -> BoundModelRequest: ...

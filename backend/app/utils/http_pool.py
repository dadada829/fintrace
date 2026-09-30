"""进程级 HTTP 客户端复用（2026-09-21 优化审查 O-11 第 2 步）。

**问题**：三个模型通道（llm / embedding / rerank）此前每次调用都是
`async with httpx.AsyncClient(...)` —— 每次新建连接池、SSL 上下文、TCP+TLS 握手，
调用结束即销毁，连接一条都不复用。本机实测构造+关闭一次 **38.4 ms**（timeit）：

- 摄取一轮 = 每批一次调用 → 160 批 = 160 次建连（约 6 s 白付）；
- **检索路径每个用户查询要建两次**（`embed_query` + `rerank`）≈ 77 ms，
  直接叠在交互延迟上，而这条路径是 P3 的门面。

**做法**：按需创建、跨调用复用、由 lifespan 关闭。三个通道共用这一个实现 ——
三份各自演化正是本项目反复踩过的坑（R-20 的 key 回显、O-27 的脚本重复）。

**为什么不在 `__init__` 里建**：构造函数可能在事件循环之外执行（测试、
一次性脚本直接 `EmbeddingClient(...)`），而连接池的生命周期应绑定到真正
使用它的那个 loop。懒加载 + `asyncio.Lock` 保证并发首用时只建一个。
"""

from __future__ import annotations

import asyncio

import httpx


class SharedHttpClient:
    """按需创建、可复用、可关闭的 `httpx.AsyncClient` 持有者。

    用法（三个客户端的模式一致）：

        client = await self._http.get()      # 取（必要时创建）
        ...                                  # 用，但**不要**关闭它
        await self._http.aclose()            # 只在 lifecycle 关闭时
    """

    def __init__(
        self, *, timeout_s: float, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._timeout_s = timeout_s
        # 只为测试注入（stub transport）；生产路径下由 httpx 自建连接池
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()

    @property
    def created(self) -> bool:
        """连接池是否已经建过（可观测性 / 测试用；不代表"当前可用"）。"""
        return self._client is not None

    def set_timeout(self, timeout_s: float) -> None:
        self._timeout_s = timeout_s
        if self._client is not None:
            self._client.timeout = httpx.Timeout(timeout_s)

    async def get(self) -> httpx.AsyncClient:
        """取共享客户端；首次调用时创建。并发首用只会创建一个。"""
        if self._client is None:
            async with self._lock:
                if self._client is None:
                    self._client = httpx.AsyncClient(
                        timeout=self._timeout_s, transport=self._transport
                    )
        return self._client

    async def aclose(self) -> None:
        """关闭并丢弃连接池（幂等）。之后再用会重新创建 —— 换 loop 的场景靠它。"""
        client, self._client = self._client, None
        if client is not None:
            await client.aclose()


__all__ = ["SharedHttpClient"]

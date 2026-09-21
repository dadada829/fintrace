"""`SharedHttpClient` 的单测（2026-09-21 优化审查 O-11 第 2 步）。

这组测试守的是"连接池复用"这件事本身 —— 它是个**性能**属性，坏掉不会报错，
只会让每次调用白付一次建连（实测 38.4 ms/次，检索路径每查询两次）：

1. 连续取用只创建一个客户端；
2. `aclose()` 之后能重建（换事件循环的场景依赖它）；
3. 并发首用也只创建一个（摄取流水线化后会真的并发）；
4. 注入的 transport 真的被用上（测试全靠它，坏了会变成"偷偷发真请求"）。
"""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.utils.http_pool import SharedHttpClient


class TestReuse:
    async def test_get_reuses_one_client(self) -> None:
        pool = SharedHttpClient(timeout_s=5.0)

        first = await pool.get()
        second = await pool.get()

        assert first is second
        assert pool.created is True
        await pool.aclose()

    async def test_close_releases_and_allows_recreate(self) -> None:
        pool = SharedHttpClient(timeout_s=5.0)
        first = await pool.get()

        await pool.aclose()

        assert pool.created is False
        second = await pool.get()
        assert second is not first
        await pool.aclose()

    async def test_close_is_idempotent(self) -> None:
        pool = SharedHttpClient(timeout_s=5.0)
        await pool.get()

        await pool.aclose()
        await pool.aclose()  # 不抛异常

        assert pool.created is False

    async def test_concurrent_first_use_creates_one_client(self) -> None:
        pool = SharedHttpClient(timeout_s=5.0)

        clients = await asyncio.gather(*(pool.get() for _ in range(5)))

        assert len({id(client) for client in clients}) == 1
        await pool.aclose()


class TestTransportInjection:
    async def test_injected_transport_is_used(self) -> None:
        seen: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(str(request.url))
            return httpx.Response(200, json={"ok": True})

        pool = SharedHttpClient(timeout_s=5.0, transport=httpx.MockTransport(handler))
        client = await pool.get()

        response = await client.get("https://example.invalid/models")
        await pool.aclose()

        assert response.json() == {"ok": True}
        assert seen == ["https://example.invalid/models"]

    async def test_no_transport_by_default(self) -> None:
        """不注入时必须走 httpx 自己的连接池（不是"忘了传 transport 就没人管"）。"""
        pool = SharedHttpClient(timeout_s=5.0)
        client = await pool.get()

        assert isinstance(client, httpx.AsyncClient)
        await pool.aclose()


class TestTimeout:
    async def test_timeout_is_applied(self) -> None:
        pool = SharedHttpClient(timeout_s=7.5)
        client = await pool.get()

        assert client.timeout.read == pytest.approx(7.5)
        await pool.aclose()

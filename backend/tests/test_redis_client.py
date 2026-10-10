"""Redis 客户端的 socket 超时（2026-09-21 优化审查 O-18）。

Redis 在本项目里是**可选加速层**（短期记忆 / 事件总线 / checkpoint），
所以"Redis 出问题"的正确表现是快速降级，而不是把请求拖住：
不设 socket 超时时，黑洞地址（SYN 无响应）会让调用挂到 OS 级超时（分钟级），
而并发的就绪探针又因 `health.timeout_s=2` 一律报"检查超时"，
把"认证失败 / 连不上"这些真正有用的原因丢掉。

这里不连真 Redis（CI 上没有），只钉住"超时参数确实传给了 from_url"。
"""

from __future__ import annotations

from typing import Any

import pytest

from app.cache.redis import REDIS_SOCKET_CONNECT_TIMEOUT_S, REDIS_SOCKET_TIMEOUT_S, RedisClient


class _FakeRedis:
    """只实现 connect() 用到的那一个方法。"""

    def __init__(self) -> None:
        self.pinged = False

    async def ping(self) -> bool:
        self.pinged = True
        return True

    async def aclose(self) -> None:
        return None


@pytest.fixture
def recorded_kwargs(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """拦下 `redis.asyncio.from_url`，返回它收到的 kwargs。"""
    import redis.asyncio as redis_async

    recorded: dict[str, Any] = {}

    def fake_from_url(url: str, **kwargs: Any) -> _FakeRedis:
        recorded.update(kwargs)
        recorded["url"] = url
        return _FakeRedis()

    monkeypatch.setattr(redis_async, "from_url", fake_from_url)
    return recorded


class TestSocketTimeouts:
    async def test_connect_passes_socket_timeouts(self, recorded_kwargs: dict[str, Any]) -> None:
        client = RedisClient("redis://127.0.0.1:6379/0")

        ok = await client.connect()

        assert ok is True, "桩客户端应当连接成功"
        assert recorded_kwargs["socket_connect_timeout"] == REDIS_SOCKET_CONNECT_TIMEOUT_S
        assert recorded_kwargs["socket_timeout"] == REDIS_SOCKET_TIMEOUT_S

    async def test_existing_options_are_kept(self, recorded_kwargs: dict[str, Any]) -> None:
        """别在加超时时把既有选项挤掉（解码与健康探测间隔是功能性的）。"""
        client = RedisClient("redis://127.0.0.1:6379/0")

        await client.connect()

        assert recorded_kwargs["decode_responses"] is True
        assert recorded_kwargs["health_check_interval"] == 30

    def test_timeouts_are_short_enough_to_degrade_fast(self) -> None:
        """可选加速层的超时必须远小于请求超时（默认 300 s），否则它会拖住请求。"""
        assert 0 < REDIS_SOCKET_CONNECT_TIMEOUT_S <= 3.0
        assert 0 < REDIS_SOCKET_TIMEOUT_S <= 5.0
        assert REDIS_SOCKET_TIMEOUT_S >= REDIS_SOCKET_CONNECT_TIMEOUT_S


class TestRuntimeFailureDoesNotLeakRawException:
    """ "连上之后又挂了"必须和"从未连上"同样降级，不能抛裸异常。

    模块 docstring 第 2 条承诺"Redis 挂了不应该让请求直接 500"，但三个方法
    以前只判 `self._client is None`——那只覆盖"从未连上"。connect() 成功后
    Redis 重启 / 被丢包 / 触发 socket_timeout=3s 时，裸 ConnectionError 会
    直接穿透到请求层。
    """

    @pytest.mark.asyncio
    async def test_get_json_after_connection_loss_returns_none(self):
        client = RedisClient("redis://127.0.0.1:1/0")

        class _Broken:
            async def get(self, _key):
                raise ConnectionError("connection lost")

        client._client = _Broken()
        assert await client.get_json("k") is None

    @pytest.mark.asyncio
    async def test_set_json_after_connection_loss_returns_false(self):
        client = RedisClient("redis://127.0.0.1:1/0")

        class _Broken:
            async def set(self, *_args, **_kwargs):
                raise ConnectionError("connection lost")

        client._client = _Broken()
        assert await client.set_json("k", {"a": 1}) is False

    @pytest.mark.asyncio
    async def test_publish_after_connection_loss_returns_false(self):
        client = RedisClient("redis://127.0.0.1:1/0")

        class _Broken:
            async def publish(self, *_args, **_kwargs):
                raise ConnectionError("connection lost")

        client._client = _Broken()
        assert await client.publish("ch", {"a": 1}) is False

    @pytest.mark.asyncio
    async def test_runtime_failure_records_reason_for_readyz(self):
        """故障原因要写进 _last_error，否则 /readyz 只能报"连接未建立"。"""
        client = RedisClient("redis://127.0.0.1:1/0")

        class _Broken:
            async def get(self, _key):
                raise ConnectionError("connection lost")

        client._client = _Broken()
        await client.get_json("k")
        assert client._last_error is not None
        assert "运行期" in client._last_error

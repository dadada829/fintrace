"""Redis 客户端包装。

为什么要包一层而不是到处用 redis.asyncio.from_url：
1. 连接必须延迟建立且只建一次，否则每个请求都会新建连接池；
2. Redis 在本项目里是"可选加速层"（短期记忆 / 事件总线 / 步骤级 checkpoint），
   它挂了不应该让请求直接 500，而应该降级。包装层让这个策略集中在一处；
3. 业务代码不应该 import redis 的类型，方便以后替换（如换成 Valkey）。

与 DB 的差异：DB 不可用时写接口确实无法工作（返回 503），而 Redis 不可用时
多数路径仍可继续，所以这里提供 available() 让调用方自己决定降级策略。
"""

from __future__ import annotations

import json
from typing import Any

from redis.exceptions import RedisError

from app.observability.logging import get_logger

_logger = get_logger("fintrace.redis")

# socket 级超时（秒）。见 connect() 里的理由：不设就让"可选加速层"变成
# 能把请求拖住的组件（2026-09-21 优化审查 O-18）。
REDIS_SOCKET_CONNECT_TIMEOUT_S = 2.0
REDIS_SOCKET_TIMEOUT_S = 3.0

# 运行期故障面：redis-py 自己的异常体系 + 传输层 OSError 一族。
# 两者**互不覆盖**（redis.exceptions.ConnectionError 不继承 OSError，
# 而 socket 超时走 TimeoutError→OSError），所以必须并列声明。
_REDIS_FAILURES = (RedisError, OSError)


class RedisClient:
    """轻量 Redis 封装。所有方法在连接不可用时按策略返回而非抛裸异常。"""

    def __init__(self, url: str, *, enabled: bool = True) -> None:
        self._url = url
        self._enabled = enabled
        self._client: Any | None = None
        # 记录最近一次连接失败的原因。没有它，健康检查只能报"连接未建立"，
        # 而运维真正需要区分的是"连不上"、"被禁用"还是"认证失败"。
        self._last_error: str | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def client(self) -> Any | None:
        return self._client

    @property
    def last_error(self) -> str | None:
        return self._last_error

    async def connect(self) -> bool:
        """建立连接池。返回是否可用，不抛异常（启动不应因 Redis 失败而中断）。"""
        if not self._enabled:
            _logger.info("redis_disabled")
            self._last_error = "已被配置禁用（redis_enabled=false）"
            return False
        if self._client is not None:
            return True
        try:
            # 延迟导入，保证未安装/未启用 redis 时其他模块仍可导入
            # 使用动态导入，保持 Redis 为可选依赖，同时避免静态导入检查在未安装
            # redis 时将整个模块标记为无法解析。
            import importlib

            from_url = importlib.import_module("redis.asyncio").from_url

            self._client = from_url(
                self._url,
                encoding="utf-8",
                decode_responses=True,
                health_check_interval=30,
                # socket 级超时（2026-09-21 优化审查 O-18）：不设的话 Redis 变黑洞
                # （SYN 无响应）时会挂到 OS 级超时（分钟级），而 Redis 在本项目里是
                # "可选加速层"，本应快速降级。连接超时与健康检查的 2 s 对齐；
                # 读超时略长，给大 value 留余量。
                socket_connect_timeout=REDIS_SOCKET_CONNECT_TIMEOUT_S,
                socket_timeout=REDIS_SOCKET_TIMEOUT_S,
            )
            await self._client.ping()
        except Exception as exc:  # noqa: BLE001 -- 可选依赖边界把导入与驱动错误统一降级
            # 只保留异常类型 + 截断描述：原始异常文本可能带 DSN（含密码）
            self._last_error = f"{type(exc).__name__}: {str(exc)[:200]}"
            _logger.warning(
                "redis_connect_failed",
                extra={"reason": type(exc).__name__, "detail": str(exc)[:200]},
            )
            self._client = None
            return False
        self._last_error = None
        _logger.info("redis_connected")
        return True

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:  # noqa: BLE001 -- 关闭边界只记录错误，不能阻断进程退出
                # 关闭失败不应影响进程退出，记一条日志即可
                _logger.warning("redis_close_failed")
            self._client = None

    async def ping(self) -> None:
        """探活。不可用时抛 RuntimeError，由健康检查归类为 degraded。

        失败信息带上 last_error，否则只能报"连接未建立"——
        这对排障几乎没用（是没启动？认证失败？还是被禁用？）。
        """
        if not self._enabled:
            raise RuntimeError("Redis 已被配置禁用")
        if self._client is None:
            raise RuntimeError(f"Redis 不可用（{self._last_error or '连接未建立'}）")
        await self._client.ping()

    # ---- 常用操作（不可用时返回 None，调用方据此降级） ----

    async def get_json(self, key: str) -> Any | None:
        if self._client is None:
            return None
        try:
            raw = await self._client.get(key)
        except _REDIS_FAILURES:
            # "从未连上"和"连上之后又挂了"是两种状态，但**对调用方是同一个语义**：
            # 可选加速层不可用，降级即可。只判 `self._client is None` 的话，
            # connect() 成功之后 Redis 重启 / 被丢包 / 触发 socket_timeout=3s
            # 时，裸异常会直接穿透到请求层——那正是模块 docstring 第 2 条承诺
            # 不会发生的事（"它挂了不应该让请求直接 500"）。
            #
            # 捕 `(RedisError, OSError)` 而不是只捕 RedisError：redis-py 自己的
            # `redis.exceptions.ConnectionError` **不是**内建 ConnectionError，
            # 也不继承 OSError（实测确认），而传输层故障（连接被重置、socket
            # 超时）走的是 OSError/TimeoutError 一族。只捕一边就会漏另一边。
            self._note_failure("redis_get_failed")
            return None
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            _logger.warning("redis_invalid_json", extra={"key": key})
            return None

    async def set_json(self, key: str, value: Any, *, ttl_s: int | None = None) -> bool:
        if self._client is None:
            return False
        payload = json.dumps(value, ensure_ascii=False, default=str)
        try:
            if ttl_s is not None:
                await self._client.set(key, payload, ex=ttl_s)
            else:
                await self._client.set(key, payload)
        except _REDIS_FAILURES:
            self._note_failure("redis_set_failed")
            return False
        return True

    async def publish(self, channel: str, payload: Any) -> bool:
        """发布事件（事件总线，P4 的节点状态推送会用到）。"""
        if self._client is None:
            return False
        message = (
            payload
            if isinstance(payload, str)
            else json.dumps(payload, ensure_ascii=False, default=str)
        )
        try:
            await self._client.publish(channel, message)
        except _REDIS_FAILURES:
            self._note_failure("redis_publish_failed")
            return False
        return True

    def _note_failure(self, event: str) -> None:
        """记录一次运行期故障（不抛、不重连、不清空 _client）。

        不清空 `_client`：连接对象本身可能还好，只是这一次调用失败；真正该
        重连的判定交给 `connect()` 与健康检查。但要把原因写进 `_last_error`，
        否则 `/readyz` 只能报"连接未建立"，而实际是"连上后又挂了"。
        """
        self._last_error = "运行期调用失败（连接可能已失效）"
        _logger.warning(event, extra={"url": self._url})


_client: RedisClient | None = None


def init_redis(url: str, *, enabled: bool = True) -> RedisClient:
    global _client
    _client = RedisClient(url, enabled=enabled)
    return _client


def get_redis() -> RedisClient:
    """取全局 Redis 客户端。未初始化时返回一个"禁用"的实例而不是抛异常，
    这样可选依赖的调用方不必到处写 None 判断。"""
    global _client
    if _client is None:
        _client = RedisClient("", enabled=False)
    return _client


def get_redis_or_none() -> RedisClient | None:
    """取当前全局客户端，未初始化时返回 None（**不会**构造替代实例）。

    用于 owner 判定：关闭 app 时要能回答"这个全局客户端是不是我建的"。
    不能复用 get_redis() —— 它会在未初始化时**造**一个实例出来，
    于是身份比较永远为假或永远为真，判定形同虚设。
    """
    return _client


async def reset_redis() -> None:
    """关闭并清空全局客户端（应用关闭 / 测试使用）。"""
    global _client
    if _client is not None:
        await _client.close()
    _client = None

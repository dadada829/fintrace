"""请求超时中间件测试（R-04）。

`http.request_timeout_s` 曾经是死配置：有定义、有配置值、还进了动态覆盖白名单，
却没有消费者 —— 运维改它会看到"覆盖生效"的日志而真实行为毫无变化。这一组测试
就是把它钉成"真的会生效"，同时守住两个已知的坑：

1. 超时响应必须走统一信封（不是裸 504），且带上 trace 头 —— 后者证明 504 确实
   流经了 TraceIdMiddleware（中间件顺序装错时这条会失败）。
2. SSE / 长连接端点必须能被豁免，否则一条正常的长流会被掐断。
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.envelope import make_router
from app.api.middleware.timeout import RequestTimeoutMiddleware
from app.config.manager import ConfigManager, is_overridable
from app.config.models import AppSection, ConfigFile, HttpSection, StorageSection
from tests.conftest import build_app, reset_config

TRACE_HEADER = "X-Trace-Id"


@pytest.mark.parametrize(
    "path,expected",
    [
        ("/custom/ingest-events/job", 200),
        ("/custom/ingest-jobs/job", 504),
        ("/custom/ingest-events-extra/job", 504),
    ],
)
async def test_ingest_stream_timeout_exemption_tracks_actual_api_prefix(path, expected):
    messages = []

    async def slow(scope, receive, send):
        await asyncio.sleep(0.04)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"done"})

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    middleware = RequestTimeoutMiddleware(
        slow,
        config=_manager(
            ConfigFile(
                app=AppSection(api_prefix="/custom"),
                http=HttpSection(request_timeout_s=0.01, request_timeout_skip_paths=[]),
            )
        ),
    )
    await middleware({"type": "http", "path": path, "method": "GET"}, receive, send)
    assert messages[0]["status"] == expected


def _slow_router(delay_s: float) -> Any:
    """一个"处理很慢"的端点：用来触发超时。"""
    router = make_router(prefix="/__slow__")

    @router.get("/sleep")
    async def _sleep() -> dict[str, str]:
        await asyncio.sleep(delay_s)
        return {"state": "finished"}

    @router.get("/raises-timeout")
    async def _raises_timeout() -> dict[str, str]:
        # 应用自己抛的 TimeoutError（例如 httpx 超时被直接向上抛）：
        # 它是业务异常，不该被中间件美化成一个 504
        raise TimeoutError("上游调用超时")

    return router


def _build(tmp_path, *, timeout_s: float, delay_s: float, skip: list[str] | None = None):
    config_file = ConfigFile(
        http=HttpSection(
            request_timeout_s=timeout_s,
            request_timeout_skip_paths=list(skip or []),
        ),
        storage=StorageSection(data_dir=str(tmp_path), min_free_mb=0),
    )
    return build_app(tmp_path, config_file=config_file, extra_router=_slow_router(delay_s))


def _manager(file_config: ConfigFile):
    """构造一个独立的配置管理器（用于直接构造中间件的单元测试）。"""
    from tests.conftest import make_env

    return ConfigManager(make_env(), file_config=file_config)


class TestTimeoutResponse:
    def test_timeout_returns_envelope_504(self, tmp_path):
        app = _build(tmp_path, timeout_s=0.05, delay_s=0.5)
        with TestClient(app) as client:
            response = client.get("/__slow__/sleep")

        assert response.status_code == 504
        body = response.json()
        assert body["code"] == "SYS_1010"
        assert body["message"] == "请求处理超时"
        assert body["data"] is None
        assert body["trace_id"]
        # 关键：504 必须流经 TraceIdMiddleware（中间件顺序装错时这条会挂），
        # 否则排障时拿到一个没有 trace_id 的超时响应，等于没有线索
        assert response.headers[TRACE_HEADER] == body["trace_id"]
        reset_config()

    def test_fast_request_is_untouched(self, tmp_path):
        """超时中间件不能给正常请求增加可观测的行为变化。"""
        app = _build(tmp_path, timeout_s=5.0, delay_s=0.0)
        with TestClient(app) as client:
            response = client.get("/__slow__/sleep")

        assert response.status_code == 200
        assert response.json()["data"] == {"state": "finished"}
        reset_config()

    def test_app_raised_timeout_error_is_not_rewritten(self, tmp_path):
        """应用自己抛的 TimeoutError 不能被当成"中间件超时"。

        否则业务里真实的超时异常会静默变成一个 504 信封（丢掉了 500 +
        堆栈日志），排查时完全找不到北。
        """
        app = _build(tmp_path, timeout_s=5.0, delay_s=0.0)
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get("/__slow__/raises-timeout")

        assert response.status_code == 500
        assert response.json()["code"] == "SYS_1000"
        reset_config()


class TestResponseAlreadyStarted:
    """超时发生在响应已经开始之后（流式响应中途卡住）。

    这是 ASGI 的结构性限制：此时**无法**再补一个信封 —— 响应头早就发出去了，
    再发一次 response.start 只会让客户端收到一个畸形响应。正确行为是记一条
    error 日志并把异常交给上层关闭连接。

    这条分支必须被测到：否则"不往半截响应里再塞一个 504"永远只是假设。用直接
    构造的 ASGI app 而不是 httpx 客户端来测，因为后者在连接被掐断时只会抛错，
    看不到"到底发出了哪些消息"。
    """

    @pytest.mark.asyncio
    async def test_timeout_after_response_start_sends_no_second_response(self):
        sent: list[dict[str, Any]] = []

        async def inner(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"first", "more_body": True})
            await asyncio.sleep(30)  # 卡住，等中间件把它切断

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            sent.append(message)

        manager = _manager(ConfigFile(http=HttpSection(request_timeout_s=0.05)))
        middleware = RequestTimeoutMiddleware(inner, config=manager)

        with pytest.raises(TimeoutError):
            await middleware({"type": "http", "path": "/stream", "method": "GET"}, receive, send)

        # 只允许"已开始的那半截响应"的消息；不能出现第二个 response.start
        assert [m["type"] for m in sent] == ["http.response.start", "http.response.body"]
        assert all(b"SYS_1010" not in m.get("body", b"") for m in sent)


class TestSkipPaths:
    def test_skipped_path_is_not_cut(self, tmp_path):
        """豁免路径（SSE / 长连接）必须能跑完，且前缀匹配生效。

        用前缀而不是精确匹配：真实的长连接路径带路径参数
        （/api/v1/runs/{id}/events），精确匹配会永远对不上。
        """
        app = _build(tmp_path, timeout_s=0.05, delay_s=0.3, skip=["/__slow__"])
        with TestClient(app) as client:
            response = client.get("/__slow__/sleep")

        assert response.status_code == 200
        assert response.json()["data"] == {"state": "finished"}
        reset_config()

    def test_unskipped_path_still_times_out(self, tmp_path):
        """反向确认：豁免清单不是"全局关闭超时"。"""
        app = _build(tmp_path, timeout_s=0.05, delay_s=0.3, skip=["/some/other/path"])
        with TestClient(app) as client:
            response = client.get("/__slow__/sleep")

        assert response.status_code == 504
        reset_config()


@pytest.mark.asyncio
async def test_non_positive_timeout_disables_middleware():
    """timeout_s <= 0 视为不启用（防御性：配置层已用 gt=0 拦住）。"""
    sent: list[dict[str, object]] = []

    async def inner(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    config_file = ConfigFile(http=HttpSection(request_timeout_s=5.0))
    manager = _manager(config_file)
    # 绕过配置层校验，专门验证中间件自己的防御分支
    manager.file.http.request_timeout_s = 0

    middleware = RequestTimeoutMiddleware(inner, config=manager)
    await middleware({"type": "http", "path": "/x", "method": "GET"}, receive, send)

    assert sent[0]["status"] == 200


def test_dynamic_override_takes_effect_without_restart(tmp_path):
    """R-04 的闭环：动态覆盖改掉 request_timeout_s，行为必须立刻跟着变。

    这是 R-04 的核心抱怨 —— 旧实现里运维改了配置、日志还显示覆盖生效，
    但真实行为毫无变化。所以超时时长必须**每条请求现读**，而不是在
    create_app() 装配中间件时固化（覆盖是在 lifespan 里才应用的）。
    """
    from tests.conftest import make_env, make_registry

    config_file = ConfigFile(
        http=HttpSection(request_timeout_s=5.0),
        storage=StorageSection(data_dir=str(tmp_path), min_free_mb=0),
    )
    app = build_app(
        tmp_path,
        env=make_env(),
        config_file=config_file,
        registry=make_registry(),
        extra_router=_slow_router(0.3),
    )
    manager: ConfigManager = app.state.config

    with TestClient(app) as client:
        assert client.get("/__slow__/sleep").status_code == 200  # 5s 上限，跑得完

        manager.apply_overrides({"http.request_timeout_s": 0.05})
        assert client.get("/__slow__/sleep").status_code == 504  # 立刻就生效

    reset_config()


def test_timeout_key_is_overridable():
    """白名单条目必须与真实消费者对齐，否则又回到"改了不生效"。"""
    assert is_overridable("http.request_timeout_s")


def test_http_section_rejects_zero_timeout():
    """配置层 fail-fast：0 或负数不合法 —— 一个手滑的 0 会让所有请求瞬间 504。"""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        HttpSection(request_timeout_s=0)
    with pytest.raises(ValidationError):
        HttpSection(request_timeout_s=-1)


@pytest.mark.asyncio
async def test_expired_timer_is_recognised_even_before_clock_deadline(monkeypatch):
    """Windows 3.11 真实探针复现了 timer 已过期但 loop.time() 仍小于 deadline。

    用真实 asyncio.Timeout 提前触发取消，确定性固定该状态，不依赖机器时钟精度。
    """
    manager = _manager(ConfigFile(http=HttpSection(request_timeout_s=5.0)))
    original_timeout_at = asyncio.timeout_at
    monkeypatch.setattr(
        asyncio,
        "timeout_at",
        lambda deadline: original_timeout_at(asyncio.get_running_loop().time()),
    )
    sent = []

    async def inner(scope, receive, send):
        await asyncio.sleep(30)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    middleware = RequestTimeoutMiddleware(inner, config=manager)
    await middleware({"type": "http", "path": "/early", "method": "GET"}, receive, send)
    assert sent[0]["status"] == 504
    assert b"SYS_1010" in sent[1]["body"]


@pytest.mark.asyncio
async def test_app_timeout_after_deadline_is_not_middleware_expiry():
    """阻塞应用耗过 deadline 后自行报错，timer 尚未调度，不能被改写为 504。"""
    manager = _manager(ConfigFile(http=HttpSection(request_timeout_s=0.01)))

    def blocked_application():
        time.sleep(0.03)
        raise TimeoutError("fixture application timeout")

    async def inner(scope, receive, send):
        blocked_application()

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        pytest.fail("应用 TimeoutError 不应由请求超时中间件生成响应")

    middleware = RequestTimeoutMiddleware(inner, config=manager)
    with pytest.raises(TimeoutError, match="fixture application timeout"):
        await middleware({"type": "http", "path": "/blocked", "method": "GET"}, receive, send)

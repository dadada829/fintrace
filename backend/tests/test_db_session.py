"""DB 引擎与会话层的门（2026-09-21 优化审查 O-16 / O-17）。

两件事都属于"配错了不报错、只在压力下变成难查的症状"：

- **O-17 连接池等待上限**：不显式设就吃 SQLAlchemy 默认 30 s。池被慢查询占满时，
  第 16 个请求静默等 30 s 才抛 `TimeoutError`，而客户端按 `request_timeout_s`
  （默认 300 s）才看到 504 —— 症状是"偶发 30 s 卡顿"而不是可解释的错误。
  这里钉住"显式设了"且"远小于请求超时"。
- **O-16 就绪探针只打一条语句**：`pool_pre_ping` 已在取连接时探过一次，
  `ping()` 再显式发 `SELECT 1` 只是把每次 `/readyz` 的往返翻倍。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config.loader import load_config_file
from app.config.settings import BACKEND_DIR, EnvSettings
from app.db import session as db_session


class _FakeConnection:
    """假的连接上下文：记录"进了 with"与"发过哪些语句"。"""

    def __init__(self, log: list[str]) -> None:
        self._log = log

    async def __aenter__(self) -> _FakeConnection:
        self._log.append("enter")
        return self

    async def __aexit__(self, *exc: object) -> None:
        self._log.append("exit")

    async def execute(self, *args: object, **kwargs: object) -> None:
        self._log.append("execute")


class _FakeEngine:
    def __init__(self, log: list[str]) -> None:
        self._log = log

    def connect(self) -> _FakeConnection:
        return _FakeConnection(self._log)


@pytest.fixture
def engine_log(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """把模块级引擎换成假的，返回事件日志（`enter` / `execute` / `exit`）。"""
    log: list[str] = []
    monkeypatch.setattr(db_session, "get_engine", lambda: _FakeEngine(log))
    return log


class TestPingIssuesNoQueryOfItsOwn:
    async def test_ping_only_borrows_a_connection(self, engine_log: list[str]) -> None:
        await db_session.ping()

        assert engine_log == ["enter", "exit"], (
            "ping() 应该只借一条连接（pre_ping 已在取连接时探过），不该再发查询"
        )

    async def test_ping_failure_propagates(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """取连接失败必须抛出去 —— 由健康检查归类成 failed，而不是被吞成 ok。"""

        class _Boom:
            def connect(self) -> Any:
                raise OSError("connection refused")

        monkeypatch.setattr(db_session, "get_engine", lambda: _Boom())

        with pytest.raises(OSError, match="refused"):
            await db_session.ping()


class TestPoolTimeout:
    def test_engine_is_built_with_explicit_pool_timeout(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        recorded: dict[str, Any] = {}

        def fake_create(url: str, **kwargs: Any) -> AsyncEngine:
            recorded.update(kwargs)
            recorded["url"] = url
            return object()  # type: ignore[return-value]

        monkeypatch.setattr(db_session, "create_async_engine", fake_create)
        monkeypatch.setattr(db_session, "async_sessionmaker", lambda **kwargs: object())

        db_session.init_engine("postgresql+asyncpg://u:p@h:5432/db")

        assert recorded["pool_timeout"] == db_session.DEFAULT_POOL_TIMEOUT_S
        assert recorded["pool_pre_ping"] is True, (
            "pre_ping 是刻意的可靠性取舍，不能被这次改动顺手丢掉"
        )

    def test_pool_timeout_is_shorter_than_sqlalchemy_default(self) -> None:
        assert 0 < db_session.DEFAULT_POOL_TIMEOUT_S < 30.0

    def test_pool_timeout_is_shorter_than_the_request_timeout(self) -> None:
        """池等待必须在请求超时之前结束，否则症状是"客户端等到 504"而不是"池满"。

        读的是**随仓库发布的** config.yaml（同 test_embedding_client 的做法），
        所以"改了请求超时、忘了看池超时"会被这条拦住。
        """
        config = load_config_file(Path(BACKEND_DIR) / "config.yaml")
        settings = EnvSettings()

        assert config.http.request_timeout_s > db_session.DEFAULT_POOL_TIMEOUT_S
        assert config.http.request_timeout_s > settings.db_pool_timeout_s

"""数据库引擎与会话管理。

设计要点：
1. 延迟创建引擎。模块导入时不连数据库 —— 否则任何 import app.db 的测试都会
   需要真实数据库；也让 create_app() 能在 DB 不可用时仍然启动（健康检查会
   报 degraded，而不是进程起不来）。
2. pool_pre_ping=True。长连接被中间件/数据库掐断是必然事件，pre_ping 让
   "拿到坏连接"变成"自动重连"，而不是偶发的诡异报错。
3. session_scope 是写操作的推荐入口（自动 commit/rollback）。读操作可以用
   get_session 依赖，避免手动管理。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session

from app.observability.logging import get_logger

_logger = get_logger("fintrace.db")

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def init_engine(
    database_url: str,
    *,
    echo: bool = False,
    pool_size: int = 10,
    max_overflow: int = 5,
) -> AsyncEngine:
    """初始化（或重建）全局引擎。由应用 lifespan 调用。"""
    global _engine, _session_factory

    _engine = create_async_engine(
        database_url,
        echo=echo,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_pre_ping=True,
        # 连接回收：避免长时间空闲后被数据库侧单方面断开
        pool_recycle=1800,
    )
    _session_factory = async_sessionmaker(
        bind=_engine,
        expire_on_commit=False,
        autoflush=False,
    )
    _logger.info("db_engine_initialized", extra={"pool_size": pool_size})
    return _engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        raise RuntimeError("数据库引擎尚未初始化，请先调用 init_engine()")
    return _engine


def get_engine_or_none() -> AsyncEngine | None:
    """取当前全局引擎，未初始化时返回 None（用于 lifespan 的 owner 判定）。

    不能复用 get_engine()：它抛异常，而 owner 判定要的是"是不是我建的那一个"。
    少了这个判定，先关闭的 app 会把另一个 app 正在用的连接池 dispose 掉，
    症状是另一个 app 报"数据库引擎尚未初始化" —— 与"连接池坏了"是完全不同的
    排查方向，属于最费时间的那类误导。
    """
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        raise RuntimeError("数据库会话工厂尚未初始化，请先调用 init_engine()")
    return _session_factory


async def dispose_engine() -> None:
    """释放连接池。应用关闭时调用，避免测试进程挂住不退出。"""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _logger.info("db_engine_disposed")
    _engine = None
    _session_factory = None


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖：提供一个请求级会话。

    这里不做 commit —— 读接口不需要，写接口请显式 commit 或用 session_scope。
    隐式 commit 会让"哪些操作真的落盘了"变得不可推理。
    """
    factory = get_session_factory()
    async with factory() as session:
        yield session


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """事务作用域：正常退出 commit，异常 rollback 后向上抛。"""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def ping() -> None:
    """轻量连通性检查（供 /readyz 使用）。失败直接抛异常，由调用方归类。"""
    engine = get_engine()
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))


__all__ = [
    "Session",
    "dispose_engine",
    "get_engine",
    "get_session",
    "get_session_factory",
    "init_engine",
    "ping",
    "session_scope",
]

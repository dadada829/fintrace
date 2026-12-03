"""动态配置的持久化访问。

单独成文件是为了让依赖方向保持单向：config 层只依赖这里的函数签名，
不需要知道表结构；store 依赖 db 层。这样 config 层可以脱离数据库单测
（store 函数可被 monkeypatch）。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.db.models.dynamic_config import CONVERSATION_ADMISSIONS_PAUSED, DynamicConfig
from app.db.session import session_scope
from app.observability.logging import get_logger

_logger = get_logger("fintrace.config")


class DynamicConfigUnavailableError(RuntimeError):
    """动态配置存储暂时不可读。"""


async def fetch_active_overrides() -> dict[str, Any]:
    """读取启用的动态配置覆盖项。

    DB 不可用/未初始化时返回空 dict：配置读取失败不应该让整个服务起不来，
    静态配置已经是可用的兜底。这也是"降级而非失败"的一致原则。
    """
    try:
        async with session_scope() as session:
            result = await session.execute(
                select(DynamicConfig).where(
                    DynamicConfig.is_active.is_(True),
                    DynamicConfig.key != CONVERSATION_ADMISSIONS_PAUSED,
                )
            )
            return {row.key: row.value for row in result.scalars().all()}
    except (SQLAlchemyError, OSError) as exc:
        # OSError 必须一起捕获：数据库没启动时，asyncpg 抛的是
        # ConnectionRefusedError（OSError 子类），而不是 SQLAlchemyError。
        # 只捕 SQLAlchemyError 会让"本地没起数据库"这种最常见的场景
        # 冒出一整个 ERROR 堆栈 —— 于是"启动时有 ERROR"变成常态，
        # 真正的故障反而被淹没。这里只留一条可读的 warning。
        _logger.warning(
            "dynamic_config_unavailable",
            extra={
                "reason": type(exc).__name__,
                "detail": str(exc)[:200],
                "impact": "由调用方保留当前动态配置快照",
            },
        )
        raise DynamicConfigUnavailableError from exc
    except RuntimeError as exc:
        # session_scope 在未配置 engine 时会抛 RuntimeError
        _logger.warning("dynamic_config_skipped", extra={"reason": str(exc)})
        raise DynamicConfigUnavailableError from exc

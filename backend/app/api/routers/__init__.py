"""路由模块汇总。

所有业务路由都用 app.api.envelope.make_router 创建（自带信封化）。
"""

from __future__ import annotations

from app.api.routers import governance, health, meta

__all__ = ["governance", "health", "meta"]

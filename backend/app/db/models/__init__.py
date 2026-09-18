"""ORM 模型的导入汇总点。

Alembic 的 autogenerate 通过导入 Base.metadata 来发现表，所以新增模型
必须在这里 import 一次，否则迁移脚本会"看不到"新表。
"""

from __future__ import annotations

from app.db.base import Base
from app.db.models.dynamic_config import DynamicConfig

__all__ = ["Base", "DynamicConfig"]

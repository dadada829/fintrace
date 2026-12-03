"""动态配置表。

存的是"运行时可调的配置覆盖项"，key 使用点号路径（如 logging.level），
value 存原生 JSON 标量/对象。真正的白名单校验在 config 层（manager.is_overridable），
这一层只负责存储。

关于 append-only：这里用 upsert + version 自增，而不是纯 append-only。
原因是动态配置的语义是"当前生效值"，保留全历史会让读取路径变复杂；审计需求
由 audit_logs（P6）承担 —— 谁改了哪个键、改成什么，写审计而不是堆在这张表里。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CONVERSATION_ADMISSIONS_PAUSED = "conversations.admissions_paused"


class DynamicConfig(Base):
    __tablename__ = "dynamic_config"

    key: Mapped[str] = mapped_column(
        String(200), primary_key=True, comment="点号路径，如 logging.level"
    )
    value: Mapped[Any] = mapped_column(JSONB, nullable=False, comment="JSON 值（标量或对象）")
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true", index=True
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1", comment="每次修改自增"
    )
    updated_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"<DynamicConfig key={self.key!r} active={self.is_active} v{self.version}>"

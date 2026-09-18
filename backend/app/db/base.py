"""SQLAlchemy 声明式基类与命名约定。

为什么显式定义 naming_convention：不定义的话，索引/约束名由数据库自动生成，
在不同环境（甚至不同 PostgreSQL 小版本）可能不一致，导致 Alembic autogenerate
每次跑都产生"假 diff"。这是把迁移纳入版本管理时最容易踩的坑之一，所以在
第一张表之前就把约定固定下来。
"""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# schema 名固定，便于以后拆库或多 schema 共存
SCHEMA = "public"


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""

    metadata = MetaData(naming_convention=NAMING_CONVENTION, schema=None)

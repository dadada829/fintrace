"""SQLAlchemy 声明式基类与命名约定。

为什么显式定义 naming_convention：不定义的话，索引/约束名由数据库自动生成，
在不同环境（甚至不同 PostgreSQL 小版本）可能不一致，导致 Alembic autogenerate
每次跑都产生"假 diff"。这是把迁移纳入版本管理时最容易踩的坑之一，所以在
第一张表之前就把约定固定下来。
"""

from __future__ import annotations

from enum import StrEnum

import sqlalchemy as sa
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


def enum_column(enum_cls: type[StrEnum], name: str) -> sa.Enum:
    """枚举列的统一构造：`VARCHAR(32) + CHECK`（`native_enum=False`）。

    不用 PG 原生 ENUM 的理由：原生类型加成员要 `ALTER TYPE ... ADD VALUE`，
    而 `statement_kind` / `job_status` 这类枚举会随阶段长出新成员。
    约束力与原生类型相同（脏值进不来），但改起来只是一次普通的约束替换。

    `values_callable` 让库里存的是枚举的 **value**（`balance_sheet`）而不是成员名
    （`BALANCE_SHEET`）—— 落库值必须与文档、API 以及迁移脚本里写的一致。

    放在 base 层而不是某个模型文件里：它是**所有**枚举列的公共约定，
    两个模型文件（ingest / jobs）都要用；复制一份就会漂移。
    """
    return sa.Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=32,
        values_callable=lambda cls: [member.value for member in cls],
    )


__all__ = ["NAMING_CONVENTION", "SCHEMA", "Base", "enum_column"]

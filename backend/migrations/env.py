"""Alembic 迁移环境。

三个刻意的设计：

1. **连接串从应用配置读取**，而不是写在 alembic.ini 里。
   否则很容易出现"alembic 连的是本地库、应用连的是另一个库"，迁移跑完却
   发现表没生效。这里复用 EnvSettings，保证只有一个事实来源。

2. **用同步驱动跑迁移**。asyncpg 不能直接被 Alembic 的同步 engine 使用。
   做法是把 DSN 的 `+asyncpg` 换掉，用 psycopg 建同步连接。
   迁移是运维动作、不需要并发，同步实现更简单也更少坑。
   psycopg 未安装时给出明确提示，并支持用 FINTRACE_MIGRATION_DATABASE_URL 覆盖。

3. **alembic.ini 必须保持纯 ASCII**。Alembic 用 encoding="locale" 读它
   （见 alembic/util/compat.py），而中文 Windows 的 locale 是 GBK ——
   只要该文件里有 UTF-8 中文注释，`alembic upgrade head` 会在读到任何迁移
   之前就抛 UnicodeDecodeError。所以中文说明只能放在本文件（Python 按 UTF-8 读）。
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# 让 `alembic` 命令能找到 app 包
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import EnvSettings
from app.db.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# These projections deliberately use raw SQL. Mapping their nullable columns onto
# the V1 ORM would make a switched-off application depend on the new migration.
_MEMORY_COLUMNS = {
    "conversation_sessions": {"memory_epoch", "active_focus_id"},
    "conversation_turns": {"memory_epoch", "memory_focus"},
}
_MEMORY_DATABASE_OBJECTS = {
    "conversation_focuses",
    "memory_episodes",
    "fk_conversation_sessions_active_focus",
    "uq_conversation_turns_session_epoch_seq",
    "ck_conversation_sessions_memory_epoch",
    "ck_conversation_turns_memory_epoch",
    "ck_conversation_turns_memory_focus",
}


def _include_object(obj, name, kind, reflected, compare_to):
    if not reflected or compare_to is not None:
        return True
    if kind == "column":
        return name not in _MEMORY_COLUMNS.get(obj.table.name, set())
    return name not in _MEMORY_DATABASE_OBJECTS


def _sync_database_url() -> str:
    """取得同步驱动的 DSN。"""
    override = os.getenv("FINTRACE_MIGRATION_DATABASE_URL")
    if override:
        return override

    async_url = EnvSettings().database_url
    # asyncpg → psycopg：Alembic 用同步 engine，不需要 async 驱动
    return async_url.replace("+asyncpg", "+psycopg")


def run_migrations_offline() -> None:
    """离线模式：只生成 SQL，不连接数据库。"""
    context.configure(
        url=_sync_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：直连数据库执行迁移。"""
    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        context.configure(
            connection=supplied_connection,
            target_metadata=target_metadata,
            include_object=_include_object,
            compare_type=True,
            compare_server_default=True,
            version_table_schema=config.attributes.get("version_table_schema"),
        )
        with context.begin_transaction():
            context.run_migrations()
        return
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _sync_database_url()

    try:
        connectable = engine_from_config(
            section,
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "迁移需要同步驱动 psycopg。请安装：\n"
            "    pip install 'psycopg[binary]'\n"
            "或用 FINTRACE_MIGRATION_DATABASE_URL 指定一个可用的同步 DSN。\n"
            f"原始错误：{exc}"
        ) from exc

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=_include_object,
            # 打开这两项，才能检测到"改了字段类型/默认值"这类需要迁移的变更
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

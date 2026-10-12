"""P3 冗余索引删除迁移的集成测试：隔离 schema 双向执行（不降级开发库）。

模式同 `test_p3_blocks_anchor_migration_integration.py`：在随机 schema 里搭一个
最小 blocks 表（带 `20261005_1200` 收敛后的索引形态），跑 upgrade/downgrade
往返，结束 rollback。共享库不被改动——本文件只证明迁移本身可逆。
"""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from app.config.settings import EnvSettings

pytestmark = pytest.mark.integration

_MIGRATION = Path(__file__).parents[1] / "migrations/versions/20261011_0200_p3_drop_dup_idx.py"

_SCHEMA_DDL = """
CREATE TABLE blocks (
    block_id uuid PRIMARY KEY,
    doc_id uuid NOT NULL,
    page_no integer,
    block_type text NOT NULL,
    bbox jsonb,
    order_index integer NOT NULL,
    source_table_ordinal integer,
    parent_block_id uuid,
    text text,
    source_anchor text
)
"""

# 20261005_1200 收敛后的形态：非唯一索引与唯一索引键集逐字相同（本迁移要消除的
# 正是这个状态）。
_SCHEMA_INDEX_DDL = (
    "CREATE INDEX ix_blocks_doc_id_page_no_order_index ON blocks (doc_id, order_index); "
    "CREATE UNIQUE INDEX uq_blocks_doc_order ON blocks (doc_id, order_index)"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("p3_drop_dup_idx", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _index_names(conn) -> set[str]:
    """当前 schema 里 blocks 的索引名（限定 namespace，避免命中 public 同名索引）。"""
    return {
        row[0]
        for row in conn.execute(
            text(
                "SELECT i.relname FROM pg_class i "
                "JOIN pg_index ix ON ix.indexrelid = i.oid "
                "WHERE i.relkind = 'i' "
                "AND ix.indrelid = ("
                "  SELECT c.oid FROM pg_class c "
                "  JOIN pg_namespace n ON n.oid = c.relnamespace "
                "  WHERE c.relname = 'blocks' AND n.nspname = current_schema()"
                ")"
            )
        )
    }


def _index_columns(conn, name: str) -> list[str]:
    return [
        row[0]
        for row in conn.execute(
            text(
                "SELECT a.attname FROM pg_class i "
                "JOIN pg_index ix ON ix.indexrelid = i.oid "
                "JOIN pg_attribute a ON a.attrelid = ix.indrelid "
                "AND a.attnum = ANY(ix.indkey) "
                "WHERE i.relname = :name AND i.relkind = 'i' "
                "AND i.relnamespace = ("
                "SELECT oid FROM pg_namespace WHERE nspname = current_schema()"
                ") "
                "ORDER BY a.attnum"
            ),
            {"name": name},
        )
    ]


def test_redundant_index_drop_and_restore_round_trip_in_isolated_schema():
    module = _load_migration()
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    schema = "p3_dedup_" + uuid.uuid4().hex
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            conn.execute(text(_SCHEMA_DDL))
            conn.execute(text(_SCHEMA_INDEX_DDL))
            conn.execute(
                text(
                    "INSERT INTO blocks (block_id, doc_id, block_type, order_index, text) "
                    "VALUES (gen_random_uuid(), gen_random_uuid(), 'para', 1, '块')"
                )
            )
            # 前置状态：两个索引键集相同
            assert _index_columns(conn, "ix_blocks_doc_id_page_no_order_index") == [
                "doc_id",
                "order_index",
            ]
            assert _index_columns(conn, "uq_blocks_doc_order") == ["doc_id", "order_index"]

            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                # 冗余索引消失，唯一索引与数据都在
                assert "ix_blocks_doc_id_page_no_order_index" not in _index_names(conn)
                assert "uq_blocks_doc_order" in _index_names(conn)
                assert conn.execute(text("SELECT count(*) FROM blocks")).scalar_one() == 1
                # 唯一约束仍然生效：同 (doc_id, order_index) 第二行必须被拒。
                # 用 begin_nested() 把失败语句关在 SAVEPOINT 里——PG 中一条语句
                # 失败会中止整个事务，不隔离的话后面的 downgrade 会全部报
                # "current transaction is aborted"。
                doc = conn.execute(text("SELECT doc_id FROM blocks LIMIT 1")).scalar_one()
                with (
                    pytest.raises(Exception, match=r"uq_blocks_doc_order|unique"),
                    conn.begin_nested(),
                ):
                    conn.execute(
                        text(
                            "INSERT INTO blocks (block_id, doc_id, block_type, order_index) "
                            "VALUES (gen_random_uuid(), :doc, 'para', 1)"
                        ),
                        {"doc": doc},
                    )

                module.downgrade()
                # 往返闭合：索引按收敛后的键集回来
                assert _index_columns(conn, "ix_blocks_doc_id_page_no_order_index") == [
                    "doc_id",
                    "order_index",
                ]
            transaction.rollback()
    finally:
        engine.dispose()

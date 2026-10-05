"""P3 blocks.source_anchor 迁移集成测试：隔离 schema 双向执行（不降级开发库）。"""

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

_MIGRATION = Path(__file__).parents[1] / "migrations/versions/20261005_1200_p3_blocks_anchor.py"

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
    text text
)
"""

# P1 基线索引：迁移的 upgrade/downgrade 要在 (doc_id, page_no, order_index)
# 与收敛后的 (doc_id, order_index) 之间往返，隔离 schema 必须带基线形态。
_SCHEMA_INDEX_DDL = (
    "CREATE INDEX ix_blocks_doc_id_page_no_order_index ON blocks (doc_id, page_no, order_index)"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("p3_blocks_anchor", _MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _index_columns(conn) -> list[str]:
    """当前 schema 里该索引的列（按索引序；限定 namespace，避免命中 public 同名索引）。"""
    return [
        row[0]
        for row in conn.execute(
            text(
                "SELECT a.attname FROM pg_class i "
                "JOIN pg_index ix ON ix.indexrelid = i.oid "
                "JOIN pg_attribute a ON a.attrelid = ix.indrelid "
                "AND a.attnum = ANY(ix.indkey) "
                "WHERE i.relname = 'ix_blocks_doc_id_page_no_order_index' "
                "AND i.relkind = 'i' "
                "AND i.relnamespace = ("
                "SELECT oid FROM pg_namespace WHERE nspname = current_schema()"
                ") "
                "ORDER BY a.attnum"
            )
        )
    ]


def test_blocks_source_anchor_upgrade_downgrade_in_isolated_schema():
    module = _load_migration()
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    schema = "p3_anchor_" + uuid.uuid4().hex
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            conn.execute(text(_SCHEMA_DDL))
            conn.execute(text(_SCHEMA_INDEX_DDL))
            assert _index_columns(conn) == ["doc_id", "page_no", "order_index"]
            conn.execute(
                text(
                    "INSERT INTO blocks (block_id, doc_id, block_type, order_index, text) "
                    "VALUES (gen_random_uuid(), gen_random_uuid(), 'para', 1, '旧块无锚点')"
                )
            )
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                columns = {
                    row[0]
                    for row in conn.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = current_schema() AND table_name = 'blocks'"
                        )
                    )
                }
                assert "source_anchor" in columns
                nullable = conn.execute(
                    text(
                        "SELECT is_nullable FROM information_schema.columns "
                        "WHERE table_schema = current_schema() AND table_name = 'blocks' "
                        "AND column_name = 'source_anchor'"
                    )
                ).scalar_one()
                assert nullable == "YES"
                # 索引收敛：P1 的 (doc_id, page_no, order_index) → (doc_id, order_index)
                assert _index_columns(conn) == ["doc_id", "order_index"]
                # 存量行不受影响（新列可空，无应用侧 UPDATE）
                count = conn.execute(text("SELECT count(*) FROM blocks")).scalar_one()
                assert count == 1
                # 新写入可以带锚点
                conn.execute(
                    text(
                        "INSERT INTO blocks (block_id, doc_id, block_type, order_index, text, "
                        "source_anchor) VALUES (gen_random_uuid(), gen_random_uuid(), 'para', 2, "
                        "'新块', 'html[1]>body[1]>div[1]>p[1]#1')"
                    )
                )
                module.downgrade()
                columns_after = {
                    row[0]
                    for row in conn.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = current_schema() AND table_name = 'blocks'"
                        )
                    )
                }
                assert "source_anchor" not in columns_after
                assert "text" in columns_after
                # 往返闭合：索引回到 P1 基线三列
                assert _index_columns(conn) == ["doc_id", "page_no", "order_index"]
            transaction.rollback()
    finally:
        engine.dispose()

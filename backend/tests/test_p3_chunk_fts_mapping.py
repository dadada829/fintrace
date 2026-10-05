"""P3-1 FTS ORM 映射单测：generated column 契约不漂移（不连库）。

钉死三件事（ADR-0030 §2）：
- `Chunk.content_tsv` 是 persisted stored generated column；
- 生成表达式与迁移 `20261004_1500_p3_chunk_fts` 的常量**逐字一致**；
- ORM INSERT 不含 `content_tsv`（写入路径只写 text，双写由数据库拒绝）。
"""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

from sqlalchemy import insert
from sqlalchemy.dialects import postgresql

from app.db.models.chunks import Chunk

_MIGRATION_PATH = Path(__file__).parents[1] / "migrations/versions/20261004_1500_p3_chunk_fts.py"


def _load_migration():
    spec = importlib.util.spec_from_file_location("p3_chunk_fts", _MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestContentTsvMapping:
    def test_column_is_persisted_generated(self) -> None:
        column = Chunk.__table__.c.content_tsv
        assert column.computed is not None
        assert column.computed.persisted is True

    def test_expression_matches_migration_verbatim(self) -> None:
        migration = _load_migration()
        column = Chunk.__table__.c.content_tsv
        assert str(column.computed.sqltext) == migration.CONTENT_TSV_EXPRESSION

    def test_orm_insert_excludes_generated_column(self) -> None:
        # 真实写入形态：insert(Chunk, row_dicts) / insert().values(...) ——
        # 生成列由数据库产生，ORM 不得把它带进 INSERT（双写防线）。
        stmt = insert(Chunk).values(
            doc_id=uuid.uuid4(), chunk_type="text", text="营业收入 416,161 百万元"
        )
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        assert "content_tsv" not in sql
        assert "text" in sql  # 基础列照常写入

    def test_migration_function_is_immutable_in_fts_schema(self) -> None:
        migration = _load_migration()
        assert "IMMUTABLE" in migration.FTS_NORM_FUNCTION_SQL
        assert "fts.ft_norm_numbers_v1" in migration.FTS_NORM_FUNCTION_SQL

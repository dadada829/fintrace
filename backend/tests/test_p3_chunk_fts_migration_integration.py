"""P3-1 FTS 迁移集成测试：隔离 schema 内双向执行 + 派生/golden（ADR-0030 验证计划）。

模式与 `test_facts_migration_integration.py` 相同：事务内临时 schema，
upgrade → 断言 → downgrade → 断言 → 整体 rollback，不降级开发库。
覆盖：stored generated 标志、写入自动派生与 golden token、GIN 匹配、
生成列双写被拒（SAVEPOINT 隔离失败语句）、downgrade 只删本 ADR 新增对象。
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

_MIGRATION_PATH = Path(__file__).parents[1] / "migrations/versions/20261004_1500_p3_chunk_fts.py"

_GOLDEN_ROWS = [
    # jieba 把复合词切开（营业收入 → 营业 + 收入），token 期望以实测为准
    ("营业收入 416,161 百万元", ["416161", "营业", "收入", "百万元"]),
    ("Total revenue 2024", ["total", "revenue", "2024"]),
    ("毛利率下降 1,234,567.89 元", ["1234567", "89", "毛利率"]),
]


def _load_migration():
    spec = importlib.util.spec_from_file_location("p3_chunk_fts_it", _MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fts_function_exists(conn) -> bool:
    """全局 fts schema 里的归一化函数是否已存在（= 目标库升过本迁移）。"""
    return bool(
        conn.execute(
            text(
                "SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = 'fts' AND p.proname = 'ft_norm_numbers_v1'"
            )
        ).first()
    )


def test_p3_chunk_fts_upgrade_downgrade_in_isolated_schema():
    module = _load_migration()
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    schema = "p3_migration_" + uuid.uuid4().hex
    with engine.connect() as probe:
        if _fts_function_exists(probe):
            pytest.skip(
                "目标库已 upgrade 过本迁移（fts.ft_norm_numbers_v1 已提交存在）："
                "downgrade 要 DROP 该函数，而 public.chunks.content_tsv 依赖它，"
                "PG 拒绝 drop 被依赖的函数（CASCADE 会连带删掉生成列）。"
                "隔离 schema 往返只在'共享库从未升过本迁移'时成立。"
                "2026-10-11 起共享库已升到 head，故跳过；"
                "见 docs/adr/0031 §4 的 2026-10-11 更新块"
            )
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            conn.execute(
                text(
                    "CREATE TABLE chunks ("
                    "chunk_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), "
                    "doc_id uuid NOT NULL, "
                    "chunk_type text NOT NULL, "
                    "text text NOT NULL)"
                )
            )
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()

                # ① stored generated 标志（attgenerated='s'）
                generated = conn.execute(
                    text(
                        "SELECT attgenerated FROM pg_attribute "
                        "WHERE attrelid = 'chunks'::regclass AND attname = 'content_tsv'"
                    )
                ).scalar_one()
                assert generated == "s"

                # ② 写入 text 后自动派生，golden token 命中
                for body, _tokens in _GOLDEN_ROWS:
                    conn.execute(
                        text(
                            "INSERT INTO chunks (doc_id, chunk_type, text) VALUES "
                            "(gen_random_uuid(), 'text', :b)"
                        ),
                        {"b": body},
                    )
                for body, tokens in _GOLDEN_ROWS:
                    tsv = conn.execute(
                        text("SELECT content_tsv::text FROM chunks WHERE text = :b"),
                        {"b": body},
                    ).scalar_one()
                    for token in tokens:
                        assert token in tsv, f"{body} 缺少 token {token}: {tsv}"

                # ③ GIN 匹配：归一化词项与 jieba 词项各命中一次
                # （jieba 切词：营业收入 → 营业+收入。regconfig 显式限定
                # public.jiebacfg——隔离 schema 下 search_path 不含 public，
                # 未限定名解析不到，这正是 ADR-0030 不依赖 search_path 的纪律）
                hits = conn.execute(
                    text(
                        "SELECT count(*) FROM chunks "
                        "WHERE content_tsv @@ to_tsquery('simple', '416161')"
                    )
                ).scalar_one()
                assert hits == 1
                hits = conn.execute(
                    text(
                        "SELECT count(*) FROM chunks "
                        "WHERE content_tsv @@ to_tsquery('public.jiebacfg', '营业')"
                    )
                ).scalar_one()
                assert hits == 1
                assert (
                    conn.execute(
                        text(
                            "SELECT count(*) FROM chunks "
                            "WHERE content_tsv @@ to_tsquery('simple', 'zzzz')"
                        )
                    ).scalar_one()
                    == 0
                )

                # ④ 生成列双写被数据库拒绝（SAVEPOINT 隔离失败语句）
                conn.execute(text("SAVEPOINT sp_double_write"))
                with pytest.raises(Exception):  # noqa: B017 — 具体异常类型随驱动
                    conn.execute(
                        text(
                            "INSERT INTO chunks (doc_id, chunk_type, text, content_tsv) "
                            "VALUES (gen_random_uuid(), 'text', 'x', to_tsvector('simple', 'x'))"
                        )
                    )
                conn.execute(text("ROLLBACK TO SAVEPOINT sp_double_write"))

                # ⑤ downgrade 只删本 ADR 新增对象
                module.downgrade()
                columns = (
                    conn.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = current_schema() AND table_name = 'chunks'"
                        )
                    )
                    .scalars()
                    .all()
                )
                assert "content_tsv" not in columns
                assert "text" in columns  # 既有列不动（ADR-0030 §5）
                assert (
                    conn.execute(
                        text("SELECT count(*) FROM pg_namespace WHERE nspname = 'fts'")
                    ).scalar_one()
                    == 0
                )
            transaction.rollback()
    finally:
        engine.dispose()

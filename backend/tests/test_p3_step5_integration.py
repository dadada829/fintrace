"""P3 步骤 5 集成测试：隔离 schema 内验证 Lexical + Vector + RRF（不降级开发库）。

模式同 `test_facts_migration_integration.py`：事务内临时 schema，
应用 FTS 迁移（generated column + 函数 + GIN），灌入最小 chunks /
chunk_embeddings 数据，跑两条真库通道 + RRF 融合，结束整体 rollback。
HNSW 索引不建也能查（顺序扫描 + 排序），隔离 schema 只验行为不验计划。

同步引擎 + async 通道之间用 `_AsyncSessionAdapter` 桥接（execute 转
async、begin_nested 转 SAVEPOINT）。
"""

from __future__ import annotations

import asyncio
import importlib.util
import random
import uuid
from collections.abc import Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import EnvSettings
from app.embed.constants import EMBEDDING_DIM
from app.rag.lexical import retrieve_lexical_channel
from app.rag.rrf import NARRATIVE_LEXICAL, NARRATIVE_VECTOR, RankedCandidate, fuse_channels
from app.rag.vector import EvidenceSpace, retrieve_vector_channel

pytestmark = pytest.mark.integration

_FTS_MIGRATION = Path(__file__).parents[1] / "migrations/versions/20261004_1500_p3_chunk_fts.py"

_SCHEMA_DDL = """
CREATE TABLE chunks (
    chunk_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_id uuid NOT NULL,
    table_id uuid,
    block_id uuid,
    chunk_type text NOT NULL,
    text text NOT NULL,
    row_idx integer,
    min_block_order integer,
    max_block_order integer,
    has_header_path boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE chunk_embeddings (
    chunk_id uuid PRIMARY KEY,
    model text NOT NULL,
    embedding public.vector(1024) NOT NULL
);
"""

# 灌入数据：两份文档 × 三类切片；数字 416,161 同时出现在 text 与 row 片
_ROWS = [
    ("doc-a", "text", "营业收入 416,161 百万元，同比增长稳定"),
    ("doc-a", "text", "管理层认为毛利率下降主要受原材料价格影响"),
    ("doc-a", "row", "营业收入 | 416,161 | 2024"),
    ("doc-a", "intro", "合并利润表 单位：百万元"),
    ("doc-b", "text", "另一家公司的营业收入为 999,999 千元"),  # 范围外文档
]


class _AsyncSessionAdapter:
    """把同步 connection 包成通道所需的 async 会话面。"""

    def __init__(self, conn) -> None:
        self._conn = conn

    async def execute(self, stmt, params=None):
        return _ResultAdapter(self._conn.execute(stmt, params or {}))

    def begin_nested(self):
        @asynccontextmanager
        async def _cm():
            # 正常退出 = RELEASE SAVEPOINT（SET 保留）；异常 = 回滚到保存点
            with self._conn.begin_nested():
                yield

        return _cm()


class _ResultAdapter:
    def __init__(self, result) -> None:
        self._result = result

    def all(self):
        return self._result.fetchall()

    def scalar_one(self):
        return self._result.scalar_one()

    def __iter__(self):
        return iter(self._result.fetchall())


def _load_fts_migration():
    spec = importlib.util.spec_from_file_location("p3_fts_step5", _FTS_MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _query_vector() -> list[float]:
    rng = random.Random(20261005)  # noqa: S311 — 固定种子可复现
    return [rng.uniform(-1.0, 1.0) for _ in range(EMBEDDING_DIM)]


async def _lexical(conn, doc_id: uuid.UUID, query: str, space: EvidenceSpace):
    return await retrieve_lexical_channel(
        cast("AsyncSession", _AsyncSessionAdapter(conn)),
        query,
        allowed_doc_ids={doc_id},
        space=space,
        limit=10,
    )


async def _vector(conn, doc_id: uuid.UUID, model: str):
    return await retrieve_vector_channel(
        cast("AsyncSession", _AsyncSessionAdapter(conn)),
        _query_vector(),
        model=model,
        allowed_doc_ids={doc_id},
        space=EvidenceSpace.NARRATIVE,
        limit=10,
    )


def _fts_function_exists(conn) -> bool:
    """全局 fts schema 里的归一化函数是否已存在（= 目标库升过 FTS 迁移）。"""
    return bool(
        conn.execute(
            text(
                "SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = 'fts' AND p.proname = 'ft_norm_numbers_v1'"
            )
        ).first()
    )


def test_lexical_vector_rrf_in_isolated_schema():
    engine = create_engine(EnvSettings().database_url.replace("+asyncpg", "+psycopg"))
    schema = "p3_step5_" + uuid.uuid4().hex
    fts = _load_fts_migration()
    with engine.connect() as probe:
        if _fts_function_exists(probe):
            # 同 test_p3_chunk_fts_migration_integration：全局 fts 函数已存在时
            # upgrade 仍可重放（迁移用 CREATE OR REPLACE），但本测试末尾的
            # fts.downgrade() 会 drop 它，而 public.chunks.content_tsv 依赖它。
            pytest.skip(
                "目标库已 upgrade 过 FTS 迁移，隔离往返不成立（downgrade 会 drop 被 "
                "public.chunks.content_tsv 依赖的函数）。见 docs/adr/0031 §4 的 "
                "2026-10-11 更新块"
            )
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            # 临时 schema 优先、public 仍在（生产 search_path 含 public；
            # pgvector 的 <=> 运算符按 search_path 解析，排除 public 会
            # operator does not exist——真实环境的形态就是 public 在路径里）
            conn.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
            conn.execute(text(_SCHEMA_DDL))
            with Operations.context(MigrationContext.configure(conn)):
                fts.upgrade()

            doc_a, doc_b = uuid.uuid4(), uuid.uuid4()
            chunk_ids: list[uuid.UUID] = []
            for doc, chunk_type, body in _ROWS:
                doc_id = doc_a if doc == "doc-a" else doc_b
                chunk_id = (
                    conn.execute(
                        text(
                            "INSERT INTO chunks (doc_id, chunk_type, text) "
                            "VALUES (:d, :t, :b) RETURNING chunk_id"
                        ),
                        {"d": doc_id, "t": chunk_type, "b": body},
                    )
                ).scalar_one()
                chunk_ids.append(chunk_id)

            # 向量：前两维有差异、其余相同（距离可区分且可复现）
            for index, chunk_id in enumerate(chunk_ids[:3]):
                conn.execute(
                    text(
                        "INSERT INTO chunk_embeddings (chunk_id, model, embedding) VALUES "
                        "(:c, 'test-model', "
                        "(:a || ',1.0,' || repeat('0.5,', 1021) || '0.5]')::public.vector)"
                    ),
                    {"c": chunk_id, "a": f"[{0.1 * (index + 1)}"},
                )

            def types_of(result_candidates: Sequence) -> set[str]:
                return {
                    row[0]
                    for row in conn.execute(
                        text("SELECT chunk_type FROM chunks WHERE chunk_id = ANY(:ids)"),
                        {"ids": [str(c.chunk_id) for c in result_candidates]},
                    )
                }

            # ① Lexical 正文空间：只回 text 片
            narrative = asyncio.run(
                _lexical(conn, doc_a, "营业收入 416,161", EvidenceSpace.NARRATIVE)
            )
            assert narrative.returned >= 1
            assert narrative.jieba_branch and narrative.numeric_branch
            assert types_of(narrative.candidates) <= {"text"}

            # ② Lexical 表格空间 + 数字词项：row 片被归一化词项命中，text 片不进
            table = asyncio.run(_lexical(conn, doc_a, "416161", EvidenceSpace.TABLE))
            assert "row" in types_of(table.candidates)
            assert "text" not in types_of(table.candidates)

            # ③ 两支均空：不触库、无全库匹配
            empty = asyncio.run(_lexical(conn, doc_a, "。。。", EvidenceSpace.NARRATIVE))
            assert empty.returned == 0

            # ④ 文档范围：doc-b 的内容绝不出现在 doc_a 范围
            scoped = asyncio.run(_lexical(conn, doc_a, "营业收入", EvidenceSpace.NARRATIVE))
            for candidate in scoped.candidates:
                assert (
                    conn.execute(
                        text("SELECT doc_id FROM chunks WHERE chunk_id = :c"),
                        {"c": candidate.chunk_id},
                    ).scalar_one()
                    == doc_a
                )

            # ⑤ Vector 通道：契约核对 + 候选（隔离 schema 无 HNSW，走顺序扫描）
            vector_result = asyncio.run(_vector(conn, doc_a, "test-model"))
            assert vector_result.contract.index_dim == EMBEDDING_DIM
            assert vector_result.returned >= 1
            for candidate in vector_result.candidates:
                assert (
                    conn.execute(
                        text("SELECT doc_id FROM chunks WHERE chunk_id = :c"),
                        {"c": candidate.chunk_id},
                    ).scalar_one()
                    == doc_a
                )

            # ⑥ RRF：两路命中同一 chunk 保留双路 rank；顺序确定；无截断
            merged = {
                NARRATIVE_LEXICAL: [
                    RankedCandidate(
                        chunk_id=c.chunk_id, text=c.text, score=c.score, channel=NARRATIVE_LEXICAL
                    )
                    for c in narrative.candidates
                ],
                NARRATIVE_VECTOR: [
                    RankedCandidate(
                        chunk_id=c.chunk_id, text=c.text, score=c.distance, channel=NARRATIVE_VECTOR
                    )
                    for c in vector_result.candidates
                ],
            }
            fused = fuse_channels(merged)
            assert fused.total_before_truncation >= len(merged[NARRATIVE_LEXICAL])
            for candidate in fused.candidates:
                assert candidate.channel_ranks
            ids_first = [c.chunk_id for c in fused.candidates]
            assert [c.chunk_id for c in fuse_channels(merged).candidates] == ids_first
            assert fused.truncated == 0

            # ⑦ downgrade 只删本 ADR 新增对象
            with Operations.context(MigrationContext.configure(conn)):
                fts.downgrade()
            columns = {
                row[0]
                for row in conn.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = current_schema() AND table_name = 'chunks'"
                    )
                )
            }
            assert "content_tsv" not in columns
            assert "text" in columns
            assert (
                conn.execute(text("SELECT count(*) FROM pg_namespace WHERE nspname = 'fts'"))
            ).scalar_one() == 0
            transaction.rollback()
    finally:
        engine.dispose()

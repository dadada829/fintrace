"""向量落库的纯函数与空输入路径（不碰数据库、不碰网络）。

真库行为（anti-join、upsert 幂等、HNSW）在 tests/test_embedding_store_integration.py，
默认不跑；这里覆盖的是"不需要库就能钉死"的那部分。
"""

from __future__ import annotations

import uuid
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.embed.store import (
    ChunkNeighbour,
    build_embedding_rows,
    delete_embeddings,
    upsert_embeddings,
)

MODEL = "BAAI/bge-m3"


class TestBuildEmbeddingRows:
    def test_maps_ids_and_vectors_one_to_one(self):
        ids = [uuid.uuid4(), uuid.uuid4()]
        rows = build_embedding_rows(ids, [[0.1, 0.2], [0.3, 0.4]], model=MODEL)

        assert [row["chunk_id"] for row in rows] == ids
        assert rows[0]["model"] == MODEL
        assert rows[0]["embedding"] == [0.1, 0.2]
        assert rows[1]["embedding"] == [0.3, 0.4]

    def test_length_mismatch_raises(self):
        """错位写入是静默错误：检索会返回"别的切片"，且没有任何报错。"""
        with pytest.raises(ValueError, match="不一致"):
            build_embedding_rows([uuid.uuid4()], [[0.1], [0.2]], model=MODEL)

    def test_vectors_are_copied_not_aliased(self):
        vector = [0.1, 0.2]
        rows = build_embedding_rows([uuid.uuid4()], [vector], model=MODEL)
        vector[0] = 9.9
        assert rows[0]["embedding"] == [0.1, 0.2]


class TestEmptyPaths:
    """空输入提前返回：既省一次数据库往返，也避免拼出非法 SQL。"""

    async def test_upsert_with_no_rows_is_a_noop(self):
        session = cast(AsyncSession, None)
        assert await upsert_embeddings(session, []) == 0

    async def test_delete_with_no_ids_is_a_noop(self):
        session = cast(AsyncSession, None)
        assert await delete_embeddings(session, chunk_ids=[]) == 0


class TestChunkNeighbour:
    def test_similarity_is_one_minus_distance(self):
        neighbour = ChunkNeighbour(chunk_id=uuid.uuid4(), text="x", distance=0.25)
        assert neighbour.similarity == pytest.approx(0.75)

    def test_similarity_of_identical_vector(self):
        neighbour = ChunkNeighbour(chunk_id=uuid.uuid4(), text="x", distance=0.0)
        assert neighbour.similarity == pytest.approx(1.0)

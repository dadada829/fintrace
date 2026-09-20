"""向量落库的纯函数与空输入路径（不碰数据库、不碰网络）。

真库行为（anti-join、upsert 幂等、HNSW）在 tests/test_embedding_store_integration.py，
默认不跑；这里覆盖的是"不需要库就能钉死"的那部分。
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.embed.store import (
    ChunkNeighbour,
    build_embedding_rows,
    delete_embeddings,
    nearest_chunks,
    upsert_embeddings,
)

MODEL = "BAAI/bge-m3"


class _FakeRow:
    def __init__(self, chunk_id: uuid.UUID, text: str, distance: float) -> None:
        self.chunk_id = chunk_id
        self.text = text
        self.distance = distance


class _FakeResult:
    def __init__(self, rows: list[_FakeRow]) -> None:
        self._rows = rows

    def __iter__(self):
        return iter(self._rows)


class _FakeSession:
    """记录 execute 顺序的假会话：第一次是 SET LOCAL，第二次才是 SELECT。"""

    def __init__(self, rows: list[_FakeRow]) -> None:
        self.executed: list[Any] = []
        self._rows = rows

    async def execute(self, statement: Any) -> _FakeResult:
        self.executed.append(statement)
        return _FakeResult([]) if len(self.executed) == 1 else _FakeResult(self._rows)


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


class TestNearestCandidateContract:
    """`nearest_chunks` 的候选集契约（2026-09-20 GS 实测：LIMIT 100 默认只返 35）。

    后过滤（doc_id/model）之后 LIMIT 要的条数可能凑不齐，而缺额是静默的 ——
    所以 ef_search 必须显式抬、实返不足必须响。这两条在这里钉死。
    """

    @staticmethod
    def _rows(count: int) -> list[_FakeRow]:
        return [_FakeRow(uuid.uuid4(), f"t{i}", 0.1 * i) for i in range(count)]

    async def test_ef_search_is_set_explicitly_before_the_query(self):
        session = _FakeSession(self._rows(8))

        await nearest_chunks(cast(AsyncSession, session), [0.0] * 1024, limit=8)

        assert len(session.executed) == 2  # SET LOCAL 在前，SELECT 在后
        set_stmt = str(session.executed[0])
        assert set_stmt.startswith("SET LOCAL hnsw.ef_search = 100")  # max(2*8, 100)

    async def test_explicit_ef_search_is_honored(self):
        session = _FakeSession(self._rows(8))

        await nearest_chunks(cast(AsyncSession, session), [0.0] * 1024, limit=8, ef_search=40)

        assert str(session.executed[0]) == "SET LOCAL hnsw.ef_search = 40"

    async def test_ef_search_above_pg_max_is_clamped_with_warning(
        self, caplog: pytest.LogCaptureFixture
    ):
        """PG 的 hnsw.ef_search 上界是 1000，超界会被数据库拒绝（一句业务外错误）。

        钳制到上限并告警：调用方要"尽量大"时给到上限，但不静默。
        """
        session = _FakeSession(self._rows(8))

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            await nearest_chunks(cast(AsyncSession, session), [0.0] * 1024, limit=8, ef_search=5000)

        assert str(session.executed[0]) == "SET LOCAL hnsw.ef_search = 1000"
        assert "nearest_chunks_ef_search_clamped" in caplog.text

    async def test_full_return_is_silent(self, caplog: pytest.LogCaptureFixture):
        session = _FakeSession(self._rows(5))

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            results = await nearest_chunks(cast(AsyncSession, session), [0.0] * 1024, limit=5)

        assert len(results) == 5
        assert "candidate_shortfall" not in caplog.text

    async def test_shortfall_warns_with_diagnostics(self, caplog: pytest.LogCaptureFixture):
        """要 100 只返 35：不响的话上游只会看到"结果少了几条"，真相是探索宽度不够。"""
        session = _FakeSession(self._rows(35))

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            results = await nearest_chunks(cast(AsyncSession, session), [0.0] * 1024, limit=100)

        assert len(results) == 35
        warning = next(
            record
            for record in caplog.records
            if record.getMessage() == "nearest_chunks_candidate_shortfall"
        )
        # extra 的字段是 LogRecord 上的动态属性：直接点开会过不了 ruff（B009），
        # getattr 常量又过不了 mypy（attr-defined）—— 用 vars() 字典访问两边都干净
        fields = vars(warning)
        assert fields["requested"] == 100
        assert fields["returned"] == 35
        assert fields["ef_search"] == 200

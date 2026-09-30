"""向量落库的纯函数与空输入路径（不碰数据库、不碰网络）。

真库行为（anti-join、upsert 幂等、HNSW）在 tests/test_embedding_store_integration.py，
默认不跑；这里覆盖的是"不需要库就能钉死"的那部分。
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.embed.store import (
    ChunkNeighbour,
    _pending_stmt,
    build_embedding_rows,
    delete_embeddings,
    nearest_chunks,
    upsert_embeddings,
)

MODEL = "BAAI/bge-m3"
VECTOR_A = [1.0] + [0.0] * 1023
VECTOR_B = [0.0, 1.0] + [0.0] * 1022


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


class _FakeSavepoint:
    """begin_nested() 的假实现：进出都成功（失败路径由 execute 抛异常模拟）。"""

    async def __aenter__(self) -> _FakeSavepoint:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> bool:
        return False  # 不吞异常：与真实 SAVEPOINT 的"回滚并上抛"一致


class _FakeSession:
    """记录 execute 顺序的假会话：SET LOCAL 在前（ef_search → iterative_scan），SELECT 在后。

    `fail_iterative_scan` 注入"数据库不认识该 GUC"的失败：模拟 pgvector < 0.8 的库，
    用来验证降级路径既留了 WARNING、又没有把后续 SELECT 带崩。
    """

    def __init__(
        self,
        rows: list[_FakeRow],
        *,
        fail_iterative_scan: Exception | None = None,
    ) -> None:
        self.executed: list[Any] = []
        self.savepoints = 0
        self._rows = rows
        self._fail_iterative_scan = fail_iterative_scan

    async def execute(self, statement: Any) -> _FakeResult:
        rendered = str(statement)
        self.executed.append(statement)
        if "hnsw.iterative_scan" in rendered and self._fail_iterative_scan is not None:
            raise self._fail_iterative_scan
        if rendered.startswith("SET LOCAL"):
            return _FakeResult([])
        return _FakeResult(self._rows)

    def begin_nested(self) -> _FakeSavepoint:
        self.savepoints += 1
        return _FakeSavepoint()


class TestBuildEmbeddingRows:
    def test_maps_ids_and_vectors_one_to_one(self):
        ids = [uuid.uuid4(), uuid.uuid4()]
        rows = build_embedding_rows(ids, [VECTOR_A, VECTOR_B], model=MODEL)

        assert [row["chunk_id"] for row in rows] == ids
        assert rows[0]["model"] == MODEL
        assert rows[0]["embedding"] == VECTOR_A
        assert rows[1]["embedding"] == VECTOR_B

    def test_length_mismatch_raises(self):
        """错位写入是静默错误：检索会返回"别的切片"，且没有任何报错。"""
        with pytest.raises(ValueError, match="不一致"):
            build_embedding_rows([uuid.uuid4()], [[0.1], [0.2]], model=MODEL)

    def test_vectors_are_copied_not_aliased(self):
        vector = VECTOR_A.copy()
        rows = build_embedding_rows([uuid.uuid4()], [vector], model=MODEL)
        vector[0] = 9.9
        assert rows[0]["embedding"] == VECTOR_A

    @pytest.mark.parametrize(
        "vector, message",
        [
            ([1.0], "维度"),
            ([float("nan")] + [0.0] * 1023, "有限数值"),
            ([float("inf")] + [0.0] * 1023, "有限数值"),
            ([0.0] * 1024, "零向量"),
        ],
    )
    def test_invalid_vector_is_rejected_before_database(self, vector, message):
        with pytest.raises(ValueError, match=message):
            build_embedding_rows([uuid.uuid4()], [vector], model=MODEL)

    def test_blank_model_is_rejected(self):
        with pytest.raises(ValueError, match="模型名"):
            build_embedding_rows([uuid.uuid4()], [VECTOR_A], model="  ")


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


class TestPendingStatement:
    """`_pending_stmt` 的编译断言（不连库）：游标条件确实拼进了 WHERE。

    2026-09-21 审查 R-16：待办挑选每批一次全表 anti-join + Sort（实测
    22~62 ms/次且不随进度变便宜）。修法是 keyset 游标 —— 但"游标参数接了"
    不等于"游标条件进了 SQL"，这里把编译结果钉死。
    """

    @staticmethod
    def _compile(stmt: Any) -> str:
        from sqlalchemy.dialects import postgresql

        return str(stmt.compile(dialect=postgresql.dialect()))

    def test_anti_join_and_order_are_always_present(self):
        sql = self._compile(_pending_stmt(model=MODEL, doc_id=None, limit=None, after=None))

        assert "LEFT OUTER JOIN chunk_embeddings" in sql
        assert "chunk_embeddings.chunk_id IS NULL" in sql
        assert "ORDER BY chunks.created_at, chunks.chunk_id" in sql

    def test_cursor_compiles_to_row_value_comparison(self):
        """行值比较（与 ORDER BY 同形）：PG 才能把它变成索引上的范围扫描。"""
        ts = datetime(2026, 9, 21, 12, 0, 0, tzinfo=UTC)
        chunk_id = uuid.uuid4()

        sql = self._compile(_pending_stmt(model=MODEL, doc_id=None, limit=32, after=(ts, chunk_id)))

        assert "(chunks.created_at, chunks.chunk_id) >" in sql
        # 值是绑定参数，不是拼进 SQL 文本的字面量
        assert str(ts) not in sql and str(chunk_id) not in sql
        assert "LIMIT" in sql

    def test_no_cursor_has_no_row_comparison(self):
        sql = self._compile(_pending_stmt(model=MODEL, doc_id=None, limit=None, after=None))

        assert "(chunks.created_at, chunks.chunk_id) >" not in sql
        assert "LIMIT" not in sql

    def test_doc_filter_and_limit_are_optional(self):
        doc_id = uuid.uuid4()

        sql = self._compile(_pending_stmt(model=MODEL, doc_id=doc_id, limit=32, after=None))

        assert "chunks.doc_id" in sql
        assert "LIMIT" in sql


class TestNearestCandidateContract:
    """`nearest_chunks` 的候选集契约（2026-09-21 GS 实测：LIMIT 50 默认只返 38）。

    后过滤（doc_id/model）之后 LIMIT 要的条数可能凑不齐，而缺额是静默的 ——
    所以 ef_search 必须显式抬、iterative_scan 必须开、实返不足必须响。
    这三条在这里钉死。
    """

    @staticmethod
    def _rows(count: int) -> list[_FakeRow]:
        return [_FakeRow(uuid.uuid4(), f"t{i}", 0.1 * i) for i in range(count)]

    async def test_ef_search_is_set_explicitly_before_the_query(self):
        session = _FakeSession(self._rows(8))

        await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=8)

        # SET ef_search → SET iterative_scan（包在 SAVEPOINT 里）→ SELECT
        assert len(session.executed) == 3
        assert str(session.executed[0]) == "SET LOCAL hnsw.ef_search = 100"  # max(2*8, 100)
        assert str(session.executed[1]) == "SET LOCAL hnsw.iterative_scan = relaxed_order"
        assert session.savepoints == 1
        assert not str(session.executed[2]).startswith("SET LOCAL")

    async def test_explicit_ef_search_is_honored(self):
        session = _FakeSession(self._rows(8))

        await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=8, ef_search=40)

        assert str(session.executed[0]) == "SET LOCAL hnsw.ef_search = 40"

    async def test_iterative_scan_defaults_to_relaxed_order(self):
        """候选集生成器的默认档：要"够不够"，不要严格距离序。"""
        session = _FakeSession(self._rows(8))

        await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=8)

        assert str(session.executed[1]) == "SET LOCAL hnsw.iterative_scan = relaxed_order"

    async def test_strict_order_is_honored(self):
        """向量序直接作为最终排名时（P3 的 vector 通道）必须能切严格序。"""
        session = _FakeSession(self._rows(8))

        await nearest_chunks(
            cast(AsyncSession, session),
            VECTOR_A,
            limit=8,
            iterative_scan="strict_order",
        )

        assert str(session.executed[1]) == "SET LOCAL hnsw.iterative_scan = strict_order"

    async def test_off_skips_the_guc_entirely(self):
        """off = 旧行为：只设 ef_search，留给 A/B 对比。"""
        session = _FakeSession(self._rows(8))

        await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=8, iterative_scan="off")

        assert len(session.executed) == 2
        assert session.savepoints == 0
        assert all("iterative_scan" not in str(stmt) for stmt in session.executed)

    async def test_unknown_mode_is_rejected_before_any_statement(self) -> None:
        """该值会拼进 SET 语句：白名单外的一律拒绝，且不能已经发出过语句。"""
        session = _FakeSession(self._rows(8))

        with pytest.raises(ValueError, match="iterative_scan"):
            await nearest_chunks(
                cast(AsyncSession, session),
                VECTOR_A,
                limit=8,
                iterative_scan="bogus",  # type: ignore[arg-type]
            )

        assert session.executed == []

    @pytest.mark.parametrize(
        ("vector", "limit", "ef_search", "message"),
        [
            ([1.0], 8, None, "维度"),
            ([float("nan")] + [0.0] * 1023, 8, None, "有限数值"),
            ([0.0] * 1024, 8, None, "零向量"),
            (VECTOR_A, 0, None, "limit"),
            (VECTOR_A, 8, 0, "ef_search"),
        ],
    )
    async def test_invalid_query_contract_fails_before_sql(
        self, vector, limit, ef_search, message
    ) -> None:
        session = _FakeSession(self._rows(8))

        with pytest.raises(ValueError, match=message):
            await nearest_chunks(
                cast(AsyncSession, session), vector, limit=limit, ef_search=ef_search
            )

        assert session.executed == []

    async def test_unsupported_guc_degrades_without_losing_the_query(
        self, caplog: pytest.LogCaptureFixture
    ):
        """pgvector < 0.8：SET 报错不能把事务拖死，检索照常返回，且必须留痕。

        没有 SAVEPOINT 的话，失败会让整个事务进入"已中止"，后面的 SELECT 跟着
        失败 —— 症状是一次检索整体 500。这里断言：告警响了、SELECT 仍然执行、
        结果仍然返回。
        """
        session = _FakeSession(
            self._rows(8),
            fail_iterative_scan=SQLAlchemyError("unrecognized configuration parameter"),
        )

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            results = await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=8)

        assert len(results) == 8
        assert "nearest_chunks_iterative_scan_unsupported" in caplog.text
        # ef_search 的设置不受影响；SELECT 在失败的 SET 之后仍然发出了
        assert str(session.executed[0]) == "SET LOCAL hnsw.ef_search = 100"
        assert len(session.executed) == 3

    async def test_ef_search_above_pg_max_is_clamped_with_warning(
        self, caplog: pytest.LogCaptureFixture
    ):
        """PG 的 hnsw.ef_search 上界是 1000，超界会被数据库拒绝（一句业务外错误）。

        钳制到上限并告警：调用方要"尽量大"时给到上限，但不静默。
        """
        session = _FakeSession(self._rows(8))

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=8, ef_search=5000)

        assert str(session.executed[0]) == "SET LOCAL hnsw.ef_search = 1000"
        assert "nearest_chunks_ef_search_clamped" in caplog.text

    async def test_full_return_is_silent(self, caplog: pytest.LogCaptureFixture):
        session = _FakeSession(self._rows(5))

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            results = await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=5)

        assert len(results) == 5
        assert "candidate_shortfall" not in caplog.text

    async def test_shortfall_warns_with_diagnostics(self, caplog: pytest.LogCaptureFixture):
        """要 100 只返 35：不响的话上游只会看到"结果少了几条"，真相是探索宽度不够。"""
        session = _FakeSession(self._rows(35))

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            results = await nearest_chunks(cast(AsyncSession, session), VECTOR_A, limit=100)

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
        assert fields["iterative_scan"] == "relaxed_order"

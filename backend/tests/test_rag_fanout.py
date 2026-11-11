"""P3 fan-out 执行器单测（F-08 要求 3 / §十三 隔离纪律）：不连库。

用假会话工厂 + 假通道函数钉死：每路独立会话、查询嵌入两路共用且只算
一次、单路 SQL 故障隔离、embedding 失败只拖倒 vector 两路、model 缺失
= skipped、空文档集/未知 limits 拒绝。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from typing import cast
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.rag import fanout
from app.rag.fanout import DEFAULT_LIMITS, run_four_channels
from app.rag.lexical import LexicalCandidate, LexicalChannelResult, channel_name
from app.rag.rrf import ALL_CHANNELS, NARRATIVE_VECTOR, TABLE_VECTOR
from app.rag.vector import (
    SHORTFALL_ANN_SCAN,
    SHORTFALL_CORPUS_EXHAUSTED,
    EmbeddingModelMismatchError,
    EvidenceSpace,
    VectorCandidate,
    VectorChannelResult,
)

_DOC = uuid.uuid4()
_CHUNK = uuid.uuid4()


class _CountingFactory:
    """记录会话构造次数的假 async_sessionmaker。"""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self):
        self.calls += 1

        @asynccontextmanager
        async def _ctx() -> AsyncIterator[object]:
            yield object()

        return _ctx()


def _lexical_result(space: EvidenceSpace) -> LexicalChannelResult:
    return LexicalChannelResult(
        channel=channel_name(space),
        space=space,
        candidates=(
            LexicalCandidate(chunk_id=_CHUNK, text="t", score=0.5, channel=channel_name(space)),
        ),
        requested=DEFAULT_LIMITS[channel_name(space)],
        returned=1,
        rule_version="v1",
        scoring_source="lexical_bm25",
        jieba_branch=True,
        numeric_branch=False,
        shortfall_reason=None,
    )


def _vector_result(space: EvidenceSpace) -> VectorChannelResult:
    from app.rag.vector import ContractReport

    return VectorChannelResult(
        space=space,
        model="m",
        candidates=(
            VectorCandidate(chunk_id=_CHUNK, text="t", distance=0.2, space=space, model="m"),
        ),
        requested=DEFAULT_LIMITS[
            NARRATIVE_VECTOR if space is EvidenceSpace.NARRATIVE else TABLE_VECTOR
        ],
        returned=1,
        shortfall=False,
        shortfall_reason=None,
        scoring_source="vector_cosine",
        ef_search=100,
        iterative_scan="strict_order",
        contract=ContractReport(
            requested_model="m",
            models_in_scope=(("m", 1),),
            requested_rows_in_space=1,
            index_dim=1024,
            in_scope_total=1,
        ),
    )


def _patch_channels(monkeypatch, *, lexical_error=None, vector_error=None) -> dict:
    calls = {"lexical": 0, "vector": 0}

    async def fake_lexical(session, query, **kwargs):
        calls["lexical"] += 1
        space = kwargs["space"]
        if lexical_error is not None and space is EvidenceSpace.TABLE:
            raise lexical_error
        return _lexical_result(space)

    async def fake_vector(session, vector, **kwargs):
        calls["vector"] += 1
        space = kwargs["space"]
        if vector_error is not None:
            raise vector_error
        return _vector_result(space)

    monkeypatch.setattr(fanout, "retrieve_lexical_channel", fake_lexical)
    monkeypatch.setattr(fanout, "retrieve_vector_channel", fake_vector)
    return calls


class TestHappyPath:
    @pytest.mark.asyncio
    async def test_lexical_expansion_does_not_change_the_shared_embedding(self, monkeypatch):
        lexical_queries = []
        embedding_queries = []
        _patch_channels(monkeypatch)

        async def lexical(session, query, **kwargs):
            lexical_queries.append((query, kwargs["allowed_doc_ids"]))
            return _lexical_result(kwargs["space"])

        async def embed(query):
            embedding_queries.append(query)
            return [0.0] * 1024

        monkeypatch.setattr(fanout, "retrieve_lexical_channel", lexical)
        result = await run_four_channels(
            cast("async_sessionmaker", _CountingFactory()),
            query="保修条款是什么？",
            lexical_query="保修条款是什么？ warranty warranties",
            query_vector=None,
            model="m",
            allowed_doc_ids={_DOC},
            embed=embed,
        )
        assert embedding_queries == ["保修条款是什么？"]
        assert lexical_queries == [("保修条款是什么？ warranty warranties", frozenset({_DOC}))] * 2
        assert all(run.status == "ok" for run in result.runs)

    @pytest.mark.asyncio
    async def test_four_channels_independent_sessions(self, monkeypatch) -> None:
        factory = _CountingFactory()
        calls = _patch_channels(monkeypatch)
        embed_calls = {"n": 0}

        async def fake_embed(query: str):
            embed_calls["n"] += 1
            return [0.0] * 1024

        result = await run_four_channels(
            cast("async_sessionmaker", factory),
            query="营业收入 416,161",
            query_vector=None,
            model="m",
            allowed_doc_ids={_DOC},
            embed=fake_embed,
        )
        assert factory.calls == 4  # 每路独立会话
        assert calls == {"lexical": 2, "vector": 2}
        assert embed_calls["n"] == 1  # 两路 vector 共用一次嵌入
        assert result.embedding_shared is True
        assert {run.channel for run in result.runs} == set(ALL_CHANNELS)
        assert all(run.status == "ok" for run in result.runs)
        assert len(result.ok_channels()) == 4

    @pytest.mark.asyncio
    async def test_passed_vector_skips_embedding(self, monkeypatch) -> None:
        _patch_channels(monkeypatch)
        factory = _CountingFactory()

        async def fake_embed(query: str):
            raise AssertionError("传入 query_vector 时不得再调 embed")

        result = await run_four_channels(
            cast("async_sessionmaker", factory),
            query="营业收入",
            query_vector=[0.0] * 1024,
            model="m",
            allowed_doc_ids={_DOC},
            embed=fake_embed,
        )
        # 调用方预嵌入的向量同样被两路 vector 共用（只是嵌入发生在本模块外）
        assert result.embedding_shared is True
        assert factory.calls == 4
        assert all(run.status == "ok" for run in result.runs)


class TestDegradation:
    @pytest.mark.asyncio
    async def test_embedding_failure_only_kills_vector(self, monkeypatch) -> None:
        _patch_channels(monkeypatch)
        factory = _CountingFactory()

        async def failing_embed(query: str):
            raise RuntimeError("embedding timeout")

        result = await run_four_channels(
            cast("async_sessionmaker", factory),
            query="营业收入 416,161",
            query_vector=None,
            model="m",
            allowed_doc_ids={_DOC},
            embed=failing_embed,
        )
        by_channel = result.by_channel()
        for channel in ("narrative_vector", "table_vector"):
            assert by_channel[channel].status == "failed"
            assert by_channel[channel].reason_code == "embedding_unavailable"
        for channel in ("narrative_lexical", "table_lexical"):
            assert by_channel[channel].status == "ok"

    @pytest.mark.asyncio
    async def test_single_channel_sql_error_isolated(self, monkeypatch) -> None:
        _patch_channels(monkeypatch, lexical_error=RuntimeError("fts column missing"))
        factory = _CountingFactory()
        result = await run_four_channels(
            cast("async_sessionmaker", factory),
            query="营业收入",
            query_vector=[0.0] * 1024,
            model="m",
            allowed_doc_ids={_DOC},
        )
        by_channel = result.by_channel()
        assert by_channel["table_lexical"].status == "failed"
        assert by_channel["table_lexical"].reason_code == "lexical_unavailable"
        assert by_channel["narrative_lexical"].status == "ok"
        assert by_channel["narrative_vector"].status == "ok"
        assert by_channel["table_vector"].status == "ok"

    @pytest.mark.asyncio
    async def test_model_mismatch_is_explicit(self, monkeypatch) -> None:
        _patch_channels(monkeypatch, vector_error=EmbeddingModelMismatchError("缺模型"))
        factory = _CountingFactory()
        result = await run_four_channels(
            cast("async_sessionmaker", factory),
            query="营业收入",
            query_vector=[0.0] * 1024,
            model="m",
            allowed_doc_ids={_DOC},
        )
        by_channel = result.by_channel()
        for channel in ("narrative_vector", "table_vector"):
            assert by_channel[channel].reason_code == "embedding_model_mismatch"

    @pytest.mark.asyncio
    async def test_missing_model_skips_vector(self, monkeypatch) -> None:
        _patch_channels(monkeypatch)
        result = await run_four_channels(
            cast("async_sessionmaker", _CountingFactory()),
            query="营业收入",
            query_vector=[0.0] * 1024,
            model=None,
            allowed_doc_ids={_DOC},
        )
        by_channel = result.by_channel()
        for channel in ("narrative_vector", "table_vector"):
            assert by_channel[channel].status == "skipped"
            assert by_channel[channel].reason_code == "embedding_model_unspecified"


class TestGuards:
    @pytest.mark.asyncio
    async def test_empty_doc_scope_rejected(self) -> None:
        with pytest.raises(ValueError, match="allowed_doc_ids"):
            await run_four_channels(
                cast("async_sessionmaker", _CountingFactory()),
                query="营业收入",
                query_vector=[0.0] * 1024,
                model="m",
                allowed_doc_ids=set(),
            )

    @pytest.mark.asyncio
    async def test_unknown_limits_channel_rejected(self) -> None:
        with pytest.raises(ValueError, match="未知通道"):
            await run_four_channels(
                cast("async_sessionmaker", _CountingFactory()),
                query="营业收入",
                query_vector=[0.0] * 1024,
                model="m",
                allowed_doc_ids={_DOC},
                limits={"narrative_lexical": 5, "bogus_channel": 5},
            )

    @pytest.mark.asyncio
    async def test_no_vector_and_no_embed_fails_both_vector(self, monkeypatch) -> None:
        _patch_channels(monkeypatch)
        result = await run_four_channels(
            cast("async_sessionmaker", _CountingFactory()),
            query="营业收入",
            query_vector=None,
            model="m",
            allowed_doc_ids={_DOC},
        )
        by_channel = result.by_channel()
        for channel in ("narrative_vector", "table_vector"):
            assert by_channel[channel].status == "failed"
            assert by_channel[channel].reason_code == "embedding_unavailable"


class TestEmbeddingConcurrency:
    """F-08：词法两路与 embedding 同批启动；模型卡住不阻塞健康词法路。"""

    @pytest.mark.asyncio
    async def test_lexical_starts_while_embedding_stalls(self, monkeypatch) -> None:
        events: list[str] = []

        async def hanging_embed(_query):
            events.append("embedding_started")
            await asyncio.Event().wait()  # 永不返回

        async def fake_lexical(_session, **kwargs):
            events.append("lexical_started")
            return _lexical_result(kwargs["space"])

        monkeypatch.setattr(fanout, "_run_lexical", fake_lexical)
        with suppress(TimeoutError):
            await asyncio.wait_for(
                run_four_channels(
                    cast("async_sessionmaker", _CountingFactory()),
                    query="风险",
                    query_vector=None,
                    model="m",
                    allowed_doc_ids={_DOC},
                    embed=hanging_embed,
                ),
                timeout=0.05,
            )
        # 词法路在 embedding 卡住时已经开跑（此前要先等完整嵌入）
        assert "embedding_started" in events
        assert "lexical_started" in events

    @pytest.mark.asyncio
    async def test_embedding_subdeadline_degrades_only_vector(self, monkeypatch) -> None:
        _patch_channels(monkeypatch)

        async def slow_embed(_query):
            await asyncio.sleep(0.5)
            return [0.0] * 1024

        started = time.monotonic()
        result = await run_four_channels(
            cast("async_sessionmaker", _CountingFactory()),
            query="营业收入",
            query_vector=None,
            model="m",
            allowed_doc_ids={_DOC},
            embed=slow_embed,
            deadline_monotonic=time.monotonic() + 0.02,  # 20ms 子预算
        )
        elapsed = time.monotonic() - started
        by_channel = result.by_channel()
        assert elapsed < 0.4  # 子预算到期即取消，没有真等 500ms
        assert by_channel["narrative_lexical"].status == "ok"  # 词法结果保留
        for channel in ("narrative_vector", "table_vector"):
            assert by_channel[channel].status == "failed"
            assert by_channel[channel].reason_code == "embedding_unavailable"


class TestVectorShortfallPropagation:
    """F-09：vector 缺额诊断透传到 ChannelRun（不在 fan-out 转换处丢失）。"""

    async def _run_with_shortfall(self, monkeypatch, reason: str | None):
        result = replace(
            _vector_result(EvidenceSpace.NARRATIVE),
            shortfall=reason is not None,
            shortfall_reason=reason,
        )
        monkeypatch.setattr(fanout, "retrieve_vector_channel", AsyncMock(return_value=result))
        return await fanout._run_vector(
            cast("async_sessionmaker", _CountingFactory()),
            query_vector=[1.0] * 1024,
            model="m",
            allowed_doc_ids=frozenset({_DOC}),
            space=EvidenceSpace.NARRATIVE,
            limit=40,
        )

    @pytest.mark.asyncio
    async def test_ann_scan_shortfall_reaches_channel_run(self, monkeypatch) -> None:
        run = await self._run_with_shortfall(monkeypatch, SHORTFALL_ANN_SCAN)
        assert run.status == "ok"  # 合法交付
        assert run.shortfall_reason == SHORTFALL_ANN_SCAN
        assert run.reason_code == SHORTFALL_ANN_SCAN  # 质量告警码可见（不静默）
        assert run.scan_config["ef_search"] == 100
        assert run.scan_config["iterative_scan"] == "strict_order"

    @pytest.mark.asyncio
    async def test_corpus_exhausted_is_informational(self, monkeypatch) -> None:
        run = await self._run_with_shortfall(monkeypatch, SHORTFALL_CORPUS_EXHAUSTED)
        assert run.status == "ok"
        assert run.shortfall_reason == SHORTFALL_CORPUS_EXHAUSTED
        assert run.reason_code is None  # 合法耗尽：ok 且不占原因码


class TestSafeChannelError:
    """F-12：通道异常的对外安全摘要（原始异常只进脱敏内部日志）。"""

    @pytest.mark.asyncio
    async def test_lexical_error_does_not_leak_raw_exception(self, monkeypatch) -> None:
        async def boom(_session, _query, **_kwargs):
            raise RuntimeError("provider failed; password=synthetic-secret")

        monkeypatch.setattr(fanout, "retrieve_lexical_channel", boom)
        run = await fanout._run_lexical(
            cast("async_sessionmaker", _CountingFactory()),
            query="q",
            allowed_doc_ids=frozenset({_DOC}),
            space=EvidenceSpace.NARRATIVE,
            limit=40,
        )
        assert run.status == "failed"
        assert run.reason_code == "lexical_unavailable"
        assert "synthetic-secret" not in (run.error or "")
        assert "RuntimeError" in (run.error or "")  # 稳定摘要：异常类型 + 原因码指引

    @pytest.mark.asyncio
    async def test_embedding_error_summary_is_sanitized(self, monkeypatch) -> None:
        async def embed_error(_query):
            raise RuntimeError("upstream 502; credential=review-fixture-synthetic-marker")

        result = await fanout.run_four_channels(
            cast("async_sessionmaker", _CountingFactory()),
            query="风险",
            query_vector=None,
            model="m",
            allowed_doc_ids={_DOC},
            embed=embed_error,
        )
        by_channel = result.by_channel()
        for channel in ("narrative_vector", "table_vector"):
            error = by_channel[channel].error or ""
            assert "review-fixture-synthetic-marker" not in error
            assert "RuntimeError" in error


class TestFourWayConcurrency:
    """R-05：四路在同一个汇合点并发——词法不等 embedding，向量不等词法。

    顺序等待会把延迟从并发最大值变成两阶段累加：慢词法可把健康的向量
    查询挡在启动线后，请求预算耗尽时向量一路还没开始。
    """

    @pytest.mark.asyncio
    @pytest.mark.parametrize("use_embedding", [True, False])
    async def test_vector_starts_before_lexical_completes(
        self, monkeypatch, use_embedding: bool
    ) -> None:
        lexical_ready = asyncio.Event()
        embedding_ready = asyncio.Event()
        release = asyncio.Event()
        calls = {"lexical": 0, "vector": 0}

        async def blocking_lexical(_session, _query, **kwargs):
            calls["lexical"] += 1
            if calls["lexical"] == 2:
                lexical_ready.set()
            await release.wait()  # 两路词法都挂起，等外面放行
            return _lexical_result(kwargs["space"])

        async def immediate_vector(_session, _vector, **kwargs):
            calls["vector"] += 1
            return _vector_result(kwargs["space"])

        async def embed(_query):
            embedding_ready.set()
            return [0.0]

        monkeypatch.setattr(fanout, "retrieve_lexical_channel", blocking_lexical)
        monkeypatch.setattr(fanout, "retrieve_vector_channel", immediate_vector)
        task = asyncio.create_task(
            run_four_channels(
                cast("async_sessionmaker", _CountingFactory()),
                query="风险",
                allowed_doc_ids={_DOC},
                model="m",
                query_vector=None if use_embedding else [0.0],
                embed=embed if use_embedding else None,
            )
        )
        try:
            await asyncio.wait_for(lexical_ready.wait(), timeout=1)
            if use_embedding:
                await asyncio.wait_for(embedding_ready.wait(), timeout=1)
            await asyncio.sleep(0.02)
            before_release = dict(calls)
        finally:
            release.set()
            result = await asyncio.wait_for(task, timeout=1)
        # 词法两路仍被屏障挂起时，向量两路必须已经启动
        assert before_release["lexical"] == 2
        assert before_release["vector"] == 2
        assert calls["vector"] == 2
        assert len(result.runs) == 4
        # 两种依赖方向下两路 vector 都共用同一向量（经 embed 或调用方预嵌入）
        assert result.embedding_shared is True

    @pytest.mark.asyncio
    async def test_embedding_gate_releases_both_vector_channels(self, monkeypatch) -> None:
        """向量两路只依赖共享 embedding：嵌入一到位两路同时开跑。"""
        embedding_done = asyncio.Event()
        release_lexical = asyncio.Event()
        started = {"vector": 0}

        async def gated_embed(_query):
            await asyncio.sleep(0.01)
            embedding_done.set()
            return [0.0] * 1024

        async def slow_lexical(_session, _query, **_kwargs):
            await release_lexical.wait()
            return _lexical_result(EvidenceSpace.NARRATIVE)

        async def counted_vector(_session, _vector, **kwargs):
            started["vector"] += 1
            return _vector_result(kwargs["space"])

        monkeypatch.setattr(fanout, "retrieve_lexical_channel", slow_lexical)
        monkeypatch.setattr(fanout, "retrieve_vector_channel", counted_vector)
        task = asyncio.create_task(
            run_four_channels(
                cast("async_sessionmaker", _CountingFactory()),
                query="风险",
                allowed_doc_ids={_DOC},
                model="m",
                query_vector=None,
                embed=gated_embed,
            )
        )
        try:
            await asyncio.wait_for(embedding_done.wait(), timeout=1)
            await asyncio.sleep(0.02)
            before_release = started["vector"]
        finally:
            release_lexical.set()
            result = await asyncio.wait_for(task, timeout=1)
        assert before_release == 2  # 嵌入完成即两路齐发，不等词法
        assert len(result.runs) == 4
        assert {run.status for run in result.runs} == {"ok"}

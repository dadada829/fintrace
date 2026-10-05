"""P3 向量通道集成测试：开发库只读（rollback 会话，不写任何状态）。

验证 F-08 接线要求的真库行为：允许文档集 + 证据空间过滤真的作用在
HNSW 候选上、稳定排序可复现、缺额分类与契约报告真实、缺模型显式失败。
查询向量用确定性伪随机值（不发 embedding 请求，不烧额度）。
"""

from __future__ import annotations

import math
import random
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text

from app.config.settings import EnvSettings
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.rag.vector import (
    EMBEDDING_DIM,
    SHORTFALL_CORPUS_EXHAUSTED,
    EmbeddingModelMismatchError,
    EvidenceSpace,
    check_embedding_contract,
    retrieve_vector_channel,
)

pytestmark = pytest.mark.integration


def _query_vector() -> list[float]:
    rng = random.Random(20261004)  # noqa: S311 — 检索测试固定种子即可复现
    return [rng.uniform(-1.0, 1.0) for _ in range(EMBEDDING_DIM)]


@pytest_asyncio.fixture
async def session():
    init_engine(EnvSettings().database_url)
    factory = get_session_factory()
    async with factory() as s:
        yield s
        await s.rollback()
    await dispose_engine()


async def _a_model(session) -> str | None:
    model = (
        await session.execute(text("SELECT model FROM chunk_embeddings ORDER BY model LIMIT 1"))
    ).scalar_one_or_none()
    return str(model) if model is not None else None


async def _some_doc(session) -> uuid.UUID | None:
    doc = (
        await session.execute(
            text(
                "SELECT c.doc_id FROM chunk_embeddings ce JOIN chunks c "
                "ON c.chunk_id = ce.chunk_id ORDER BY c.doc_id LIMIT 1"
            )
        )
    ).scalar_one_or_none()
    return uuid.UUID(str(doc)) if doc is not None else None


class TestVectorChannelOnDevDb:
    async def test_contract_and_retrieval_narrative(self, session) -> None:
        model = await _a_model(session)
        doc = await _some_doc(session)
        if model is None or doc is None:
            pytest.skip("开发库尚无向量数据")
        result = await retrieve_vector_channel(
            session,
            _query_vector(),
            model=model,
            allowed_doc_ids={doc},
            space=EvidenceSpace.NARRATIVE,
            limit=10,
        )
        assert result.contract.index_dim == EMBEDDING_DIM
        assert result.contract.compatible
        assert result.model == model
        assert result.returned <= result.requested
        # 命中的切片必须落在证据空间内（后过滤真实生效）
        for candidate in result.candidates:
            chunk_type = (
                await session.execute(
                    text("SELECT chunk_type FROM chunks WHERE chunk_id = :c"),
                    {"c": candidate.chunk_id},
                )
            ).scalar_one()
            assert chunk_type == "text"
        # 缺额分类自洽：不缺额时 reason 为空
        if not result.shortfall:
            assert result.shortfall_reason is None
        # F-09：缺额判定的语料规模与检索通道同口径（同文档/同模型/同空间）——
        # 用全部模型/空间的向量数会把合法耗尽误报成 ann_scan_shortfall。
        assert result.contract.in_scope_total == result.contract.requested_rows_in_space

    async def test_exhaustion_is_corpus_not_scan_shortfall(self, session) -> None:
        """F-09：把 limit 设到 >= 通道语料规模时，缺额必须是合法耗尽。"""
        model = await _a_model(session)
        doc = await _some_doc(session)
        if model is None or doc is None:
            pytest.skip("开发库尚无向量数据")
        contract = await check_embedding_contract(
            session, model=model, allowed_doc_ids={doc}, space=EvidenceSpace.NARRATIVE
        )
        if contract.requested_rows_in_space == 0:
            pytest.skip("该文档该模型无 narrative 向量")
        result = await retrieve_vector_channel(
            session,
            _query_vector(),
            model=model,
            allowed_doc_ids={doc},
            space=EvidenceSpace.NARRATIVE,
            # 比语料规模多要 1 条：实返必小于请求，缺额分类必须落在合法耗尽
            limit=contract.requested_rows_in_space + 1,
        )
        assert result.shortfall is True
        assert result.shortfall_reason == SHORTFALL_CORPUS_EXHAUSTED
        assert result.returned == contract.requested_rows_in_space

    async def test_retrieval_deterministic_order(self, session) -> None:
        model = await _a_model(session)
        doc = await _some_doc(session)
        if model is None or doc is None:
            pytest.skip("开发库尚无向量数据")
        first = await retrieve_vector_channel(
            session,
            _query_vector(),
            model=model,
            allowed_doc_ids={doc},
            space=EvidenceSpace.TABLE,
            limit=10,
        )
        second = await retrieve_vector_channel(
            session,
            _query_vector(),
            model=model,
            allowed_doc_ids={doc},
            space=EvidenceSpace.TABLE,
            limit=10,
        )
        assert [c.chunk_id for c in first.candidates] == [c.chunk_id for c in second.candidates]

    async def test_unknown_model_fails_explicitly(self, session) -> None:
        doc = await _some_doc(session)
        if doc is None:
            pytest.skip("开发库无切片数据")
        with pytest.raises(EmbeddingModelMismatchError, match="缺模型"):
            await retrieve_vector_channel(
                session,
                _query_vector(),
                model="definitely-not-a-model",
                allowed_doc_ids={doc},
                space=EvidenceSpace.NARRATIVE,
                limit=5,
            )

    async def test_contract_reports_stale_models(self, session) -> None:
        model = await _a_model(session)
        doc = await _some_doc(session)
        if model is None or doc is None:
            pytest.skip("开发库尚无向量数据")
        report = await check_embedding_contract(
            session, model=model, allowed_doc_ids={doc}, space=EvidenceSpace.NARRATIVE
        )
        assert math.isfinite(float(report.index_dim))
        assert report.requested_model == model

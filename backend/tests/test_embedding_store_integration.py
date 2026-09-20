"""真实 PostgreSQL 上的向量落库集成测试（**不需要网络**）。

**默认不跑**（标记 `integration`，与 README 的质量门口径一致）：

```bash
.venv/Scripts/python.exe -m pytest -m integration tests/test_embedding_store_integration.py
```

为什么值得单独一组：向量通道有三个行为**只在真库上**才成立或不成立 ——
anti-join 挑待办（换模型后要能重新挑出全部切片）、`ON CONFLICT` 幂等、
HNSW 索引真的被规划器采用。假库或 mock 只能验证"我调用了哪个函数"。

两条约定（同 test_ingest_store_integration.py）：

1. 全程在**一个事务**里，结束时 rollback —— 不给开发库留数据。
2. 向量是**手造的确定性向量**（基向量，两两正交）而不是调外部 API：
   集成测试一旦依赖网络就会变成"时快时慢、失败不可复现"，
   而这里要验的是"表与语句"，不是模型质量。
"""

from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import delete, func, select, text

from app.config.settings import EnvSettings
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.ingest import Document
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.embed.client import EMBEDDING_DIM
from app.embed.store import (
    build_embedding_rows,
    nearest_chunks,
    select_pending_chunks,
    upsert_embeddings,
)
from app.ingest import parse_document
from app.ingest.store import store_document

pytestmark = pytest.mark.integration

MODEL_A = "test-model-a"
MODEL_B = "test-model-b"

# 内联 HTML 申报（不读 var/samples：样本目录是本地拉取的数据，CI 上不一定存在，
# 让测试依赖它会变成"在我机器上能跑"）
FILING = (
    b"<html><body><h1>CONSOLIDATED BALANCE SHEETS</h1><table>"
    b"<tr><td></td><td>September 27, 2025</td><td>September 28, 2024</td></tr>"
    b"<tr><td>Cash and cash equivalents</td><td>29,943</td><td>30,737</td></tr>"
    b"<tr><td>Accounts receivable</td><td>1,234</td><td>1,100</td></tr>"
    b"<tr><td>Total assets</td><td>364,980</td><td>352,583</td></tr>"
    b"</table></body></html>"
)

# 第二份申报：内容不同 → 内容哈希不同 → 是另一份文档（同内容会命中去重）
FILING_B = (
    b"<html><body><h1>CONSOLIDATED STATEMENTS OF INCOME</h1><table>"
    b"<tr><td></td><td>Year Ended December 31, 2025</td></tr>"
    b"<tr><td>Net sales</td><td>416,161</td></tr>"
    b"</table></body></html>"
)


@pytest_asyncio.fixture
async def session():
    """真实库上的会话；结束时 rollback，不留数据。"""
    try:
        url = EnvSettings().database_url
    except Exception as exc:  # 没有 .env / 缺变量
        pytest.skip(f"未配置 FINTRACE_DATABASE_URL：{exc}")

    init_engine(url)
    factory = get_session_factory()
    async with factory() as db:
        try:
            yield db
        finally:
            await db.rollback()
    await dispose_engine()


def _basis(index: int) -> list[float]:
    """第 index 维为 1 的基向量：两两正交 → 近邻排序是确定性的。"""
    vector = [0.0] * EMBEDDING_DIM
    vector[index] = 1.0
    return vector


async def _seed(
    session, *, html: bytes = FILING, filename: str = "bs.htm"
) -> tuple[uuid.UUID, list[uuid.UUID]]:
    """落一份文档并取回它的切片 id（顺序确定，便于断言）。"""
    result = parse_document(html, filename=filename)
    outcome = await store_document(session, data=html, result=result, filename=filename)

    chunk_ids = (
        (
            await session.execute(
                select(Chunk.chunk_id)
                .where(Chunk.doc_id == outcome.doc_id)
                .order_by(Chunk.created_at, Chunk.chunk_id)
            )
        )
        .scalars()
        .all()
    )
    assert chunk_ids, "落库后应有切片"
    return outcome.doc_id, list(chunk_ids)

async def _count_embeddings(
    session, chunk_ids: list[uuid.UUID], *, model: str | None = None
) -> int:
    stmt = (
        select(func.count())
        .select_from(ChunkEmbedding)
        .where(ChunkEmbedding.chunk_id.in_(chunk_ids))
    )
    if model is not None:
        stmt = stmt.where(ChunkEmbedding.model == model)
    return int(await session.scalar(stmt) or 0)


class TestPendingSelection:
    async def test_pending_excludes_chunks_already_embedded_with_that_model(self, session):
        """anti-join 的两个方向都要成立：本模型已做 → 不挑；换模型 → 全部重挑。

        第二条是"换 embedding 模型后全量重建"的实现基础。若写成
        `NOT IN (SELECT chunk_id FROM chunk_embeddings)`，换模型后会一条都挑不出来，
        而且症状是"任务跑完了但什么都没做"—— 静默且难查。

        挑取按 doc_id 圈定：开发库里有链路评测落的真实年报全量切片，
        全局口径下"挑出来的集合"取决于库里还有什么，测试会跟着时好时坏。
        """
        doc_id, chunk_ids = await _seed(session)
        pending_before = await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id)
        assert {chunk_id for chunk_id, _ in pending_before} == set(chunk_ids)

        vectors = [_basis(index) for index in range(len(chunk_ids))]
        rows = build_embedding_rows(chunk_ids, vectors, model=MODEL_A)
        assert await upsert_embeddings(session, rows) == len(chunk_ids)

        assert await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id) == []
        pending_model_b = await select_pending_chunks(session, model=MODEL_B, doc_id=doc_id)
        assert {chunk_id for chunk_id, _ in pending_model_b} == set(chunk_ids)

    async def test_limit_and_doc_filter(self, session):
        doc_id, chunk_ids = await _seed(session)
        limited = await select_pending_chunks(session, model=MODEL_A, limit=2)
        assert len(limited) == 2

        by_doc = await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id)
        assert {chunk_id for chunk_id, _ in by_doc} == set(chunk_ids)
        missing = await select_pending_chunks(session, model=MODEL_A, doc_id=uuid.uuid4())
        assert missing == []


class TestUpsertIdempotency:
    async def test_second_upsert_updates_instead_of_inserting(self, session):
        _, chunk_ids = await _seed(session)
        first = [_basis(index) for index in range(len(chunk_ids))]
        await upsert_embeddings(session, build_embedding_rows(chunk_ids, first, model=MODEL_A))
        assert await _count_embeddings(session, chunk_ids) == len(chunk_ids)

        # 全部改写成"第 0 维"的向量：覆盖必须生效
        replacement = [_basis(0) for _ in chunk_ids]
        await upsert_embeddings(
            session, build_embedding_rows(chunk_ids, replacement, model=MODEL_A)
        )
        assert await _count_embeddings(session, chunk_ids) == len(chunk_ids)

        neighbours = await nearest_chunks(session, _basis(0), limit=2, model=MODEL_A)
        assert neighbours[0].chunk_id in set(chunk_ids)
        assert neighbours[0].similarity == pytest.approx(1.0)

    async def test_model_column_is_updated_on_conflict(self, session):
        """同一 chunk 换模型重算：仍然是一行，但 model 要跟着变。"""
        _, chunk_ids = await _seed(session)
        one = chunk_ids[:1]
        await upsert_embeddings(session, build_embedding_rows(one, [_basis(0)], model=MODEL_A))
        await upsert_embeddings(session, build_embedding_rows(one, [_basis(1)], model=MODEL_B))

        assert await _count_embeddings(session, one) == 1
        assert await _count_embeddings(session, one, model=MODEL_B) == 1
        assert await _count_embeddings(session, one, model=MODEL_A) == 0


class TestNearestAndIndex:
    async def test_nearest_orders_by_cosine(self, session):
        _, chunk_ids = await _seed(session)
        vectors = [_basis(index) for index in range(len(chunk_ids))]
        await upsert_embeddings(session, build_embedding_rows(chunk_ids, vectors, model=MODEL_A))

        target_index = len(chunk_ids) - 1
        neighbours = await nearest_chunks(session, _basis(target_index), limit=1, model=MODEL_A)

        assert neighbours[0].chunk_id == chunk_ids[target_index]
        assert neighbours[0].similarity == pytest.approx(1.0, abs=1e-6)
        assert neighbours[0].text

    async def test_hnsw_index_is_usable(self, session):
        """禁用 SeqScan 后规划器必须能用上 HNSW 索引。

        不禁用时小表会走 Seq Scan（几行数据顺序扫更便宜），那不算缺陷；
        但"索引存在且可用"必须可验证 —— 否则它可能是一个建失败/建错算子的索引，
        而查询照样能返回结果（退化成全表扫描），直到数据量上来才暴露。
        """
        _, chunk_ids = await _seed(session)
        vectors = [_basis(index) for index in range(len(chunk_ids))]
        await upsert_embeddings(session, build_embedding_rows(chunk_ids, vectors, model=MODEL_A))

        literal = "[" + ",".join("0" for _ in range(EMBEDDING_DIM)) + "]"
        statement = text(
            "EXPLAIN (COSTS OFF) SELECT chunk_id FROM chunk_embeddings "
            "ORDER BY embedding <=> CAST(:vec AS vector) LIMIT 5"
        )
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        plan = [row[0] for row in await session.execute(statement, {"vec": literal})]

        assert any("hnsw" in line for line in plan), plan


class TestNearestDocFilter:
    async def test_doc_filter_scopes_candidates_to_one_document(self, session):
        """按 doc_id 圈定：别的文档里更近的向量不许漏进来。

        两条断言方向相反、合起来才证明"圈定"真的在起作用：
        不圈定时 B 的条目必须是全局第一（否则测试只是碰巧通过）；
        圈定到 A 时结果只能全部来自 A。
        """
        doc_id_a, chunks_a = await _seed(session)
        doc_id_b, chunks_b = await _seed(session, html=FILING_B, filename="bs_b.htm")

        # B 的第一条切片持有与查询同向的向量；A 的切片全部正交
        await upsert_embeddings(
            session, build_embedding_rows([chunks_b[0]], [_basis(0)], model=MODEL_A)
        )
        await upsert_embeddings(
            session,
            build_embedding_rows(
                chunks_a, [_basis(i + 1) for i in range(len(chunks_a))], model=MODEL_A
            ),
        )

        unscoped = await nearest_chunks(session, _basis(0), limit=8, model=MODEL_A)
        assert unscoped[0].chunk_id == chunks_b[0]

        scoped = await nearest_chunks(
            session, _basis(0), limit=50, model=MODEL_A, doc_id=doc_id_a
        )
        assert {n.chunk_id for n in scoped} == set(chunks_a)
        assert all(n.similarity < unscoped[0].similarity for n in scoped)

        only_b = await nearest_chunks(
            session, _basis(1), limit=50, model=MODEL_A, doc_id=doc_id_b
        )
        assert [n.chunk_id for n in only_b] == [chunks_b[0]]

    async def test_doc_filter_with_no_vectors_is_empty_not_global(self, session):
        """不存在的 doc_id 返回空，而不是悄悄退化成全局检索。"""
        doc_id_a, chunks_a = await _seed(session)
        await upsert_embeddings(
            session,
            build_embedding_rows(
                chunks_a, [_basis(i + 1) for i in range(len(chunks_a))], model=MODEL_A
            ),
        )
        assert doc_id_a  # 本文档有向量，排除"库里没数据"的干扰解释
        assert await nearest_chunks(
            session, _basis(0), limit=8, model=MODEL_A, doc_id=uuid.uuid4()
        ) == []


class TestCascade:
    async def test_deleting_document_removes_vectors(self, session):
        """切片可重建，向量跟随删除（FK ON DELETE CASCADE）。

        少了这条约束，"重跑摄取"会留下指向已删切片的孤儿向量；
        而孤儿向量的表现是"检索命中的 chunk 查不到正文"。
        """
        doc_id, chunk_ids = await _seed(session)
        vectors = [_basis(index) for index in range(len(chunk_ids))]
        await upsert_embeddings(session, build_embedding_rows(chunk_ids, vectors, model=MODEL_A))

        await session.execute(delete(Document).where(Document.doc_id == doc_id))

        assert await session.scalar(
            select(func.count()).select_from(Chunk).where(Chunk.doc_id == doc_id)
        ) == 0
        assert await _count_embeddings(session, chunk_ids) == 0


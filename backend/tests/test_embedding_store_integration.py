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

import logging
import math
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
import pytest_asyncio
from pydantic import ValidationError
from pydantic_settings import SettingsError
from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.exc import SQLAlchemyError

from app.config.settings import EnvSettings
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.db.models.ingest import Document
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.embed.client import EMBEDDING_DIM
from app.embed.store import (
    EF_SEARCH_MAX,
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
    except (ValidationError, SettingsError) as exc:  # 没有 .env / 缺变量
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
        assert {item.chunk_id for item in pending_before} == set(chunk_ids)

        vectors = [_basis(index) for index in range(len(chunk_ids))]
        rows = build_embedding_rows(chunk_ids, vectors, model=MODEL_A)
        assert await upsert_embeddings(session, rows) == len(chunk_ids)

        assert await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id) == []
        pending_model_b = await select_pending_chunks(session, model=MODEL_B, doc_id=doc_id)
        assert {item.chunk_id for item in pending_model_b} == set(chunk_ids)

    async def test_limit_and_doc_filter(self, session):
        doc_id, chunk_ids = await _seed(session)
        limited = await select_pending_chunks(session, model=MODEL_A, limit=2)
        assert len(limited) == 2

        by_doc = await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id)
        assert {item.chunk_id for item in by_doc} == set(chunk_ids)
        missing = await select_pending_chunks(session, model=MODEL_A, doc_id=uuid.uuid4())
        assert missing == []

    async def test_cursor_pages_through_pending_without_gaps(self, session):
        """keyset 游标翻页：拼起来与一次全量挑选完全一致，不重不漏。

        这是 R-16 的安全底线 —— 游标改的是"怎么翻页"，不许改"挑哪些"。
        """
        doc_id, _ = await _seed(session)
        full = await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id)

        paged: list = []
        cursor = None
        while batch := await select_pending_chunks(
            session, model=MODEL_A, doc_id=doc_id, limit=2, after=cursor
        ):
            paged.extend(batch)
            cursor = (batch[-1].created_at, batch[-1].chunk_id)

        assert [item.chunk_id for item in paged] == [item.chunk_id for item in full]
        assert len(paged) == len({item.chunk_id for item in paged})  # 不重

    async def test_cursor_resumes_after_processed_prefix(self, session):
        """断点续跑语义：处理完前 N 条后带游标续挑，只返回剩下的。

        对应正式向量化任务的中断恢复：已写向量的切片不该再进待办。
        """
        doc_id, chunk_ids = await _seed(session)
        first = await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id, limit=2)
        await upsert_embeddings(
            session,
            build_embedding_rows(
                [item.chunk_id for item in first], [_basis(0), _basis(1)], model=MODEL_A
            ),
        )

        rest = await select_pending_chunks(
            session,
            model=MODEL_A,
            doc_id=doc_id,
            after=(first[-1].created_at, first[-1].chunk_id),
        )

        assert {item.chunk_id for item in rest} == set(chunk_ids) - {
            item.chunk_id for item in first
        }
        # 不带游标时 anti-join 自然跳过已写向量的片，返回接下来的待办 ——
        # 与带游标的结果一致：游标是翻页优化，不是另一套挑取逻辑
        plain = await select_pending_chunks(session, model=MODEL_A, doc_id=doc_id, limit=2)
        assert {item.chunk_id for item in plain} == {item.chunk_id for item in rest[:2]}

    async def test_pending_query_uses_the_cursor_index(self, session):
        """计划断言（R-16）：游标条件下不许再走 Seq Scan on chunks。

        小表上规划器天然选 Seq Scan（几行顺序扫更便宜），那不算缺陷；
        用 enable_seqscan=off 把"索引可用"确定性地钉出来 —— 与 HNSW 那组
        测试同一手法（见 TestCandidateSetContract 的注释）。EXPLAIN 跑的是
        `_pending_stmt` 现编译出来的语句，不是手写副本，不会与实现漂移。

        两种形态分别断言：不带 doc_id 时只有 (created_at, chunk_id) 索引能
        同时满足游标范围与排序，必须选它；带 doc_id 时规划器可能选
        ix_chunks_doc_id + Sort（先圈文档再排，小表上更便宜）—— 那也是
        索引路径，同样不许退化成全表扫。
        """
        from sqlalchemy.dialects import postgresql

        from app.embed.store import _pending_stmt

        doc_id, _ = await _seed(session)
        await session.execute(text("SET LOCAL enable_seqscan = off"))

        async def _plan(stmt: Any) -> list[str]:
            compiled = str(
                stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
            )
            return [
                row[0] for row in await session.execute(text(f"EXPLAIN (COSTS OFF) {compiled}"))
            ]

        cursor = (datetime(2020, 1, 1, tzinfo=UTC), uuid.uuid4())
        global_plan = await _plan(_pending_stmt(model=MODEL_A, doc_id=None, limit=32, after=cursor))
        assert not any("Seq Scan on chunks" in line for line in global_plan), global_plan
        assert any("ix_chunks_created_id" in line for line in global_plan), global_plan

        doc_plan = await _plan(_pending_stmt(model=MODEL_A, doc_id=doc_id, limit=32, after=cursor))
        assert not any("Seq Scan on chunks" in line for line in doc_plan), doc_plan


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

        scoped = await nearest_chunks(session, _basis(0), limit=50, model=MODEL_A, doc_id=doc_id_a)
        assert {n.chunk_id for n in scoped} == set(chunks_a)
        assert all(n.similarity < unscoped[0].similarity for n in scoped)

        only_b = await nearest_chunks(session, _basis(1), limit=50, model=MODEL_A, doc_id=doc_id_b)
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
        assert (
            await nearest_chunks(session, _basis(0), limit=8, model=MODEL_A, doc_id=uuid.uuid4())
            == []
        )


def _diverse_vector(first: float, seed: str) -> list[float]:
    """确定性的"看似随机"向量：第一维固定，其余维按哈希三角函数取微小抖动。

    "多样"是必须的：完全相同的向量在 HNSW 图里形成全连通团，遍历不受
    ef_search 约束（实测：100 条相同向量在 ef_search=5 下仍能取满 100 条，
    测试会变成"修不修都过"的假断言）。用哈希+三角函数而不是 `random`：
    同样确定性（不依赖 PYTHONHASHSEED），且不引入 S311 的安全规则误报
    （这里要的是数据的离散度，不是密码学随机）。
    """
    seed_value = sum(ord(char) * (31**position) for position, char in enumerate(seed))
    vector = [first] + [
        math.sin(seed_value + index * 12.9898) * 0.02 for index in range(EMBEDDING_DIM - 1)
    ]
    norm = sum(value * value for value in vector) ** 0.5
    return [value / norm for value in vector]


async def _seed_near_chunks(session, doc_id: uuid.UUID, *, count: int) -> list[uuid.UUID]:
    """插 count 条合成切片，向量全部靠近 `_QUERY`（第一维 0.9，多样）。"""
    chunk_ids = [uuid.uuid4() for _ in range(count)]
    await session.execute(
        insert(Chunk),
        [
            {
                "chunk_id": chunk_id,
                "doc_id": doc_id,
                "chunk_type": "row",
                "text": f"synthetic near chunk {index}",
            }
            for index, chunk_id in enumerate(chunk_ids)
        ],
    )
    vectors = [_diverse_vector(0.9, f"candidate-{index}") for index in range(count)]
    await upsert_embeddings(session, build_embedding_rows(chunk_ids, vectors, model=MODEL_A))
    return chunk_ids


# 与 _diverse_vector(0.9, ...) 同向的查询：全部合成切片都是它的近邻
_QUERY = [1.0] + [0.0] * (EMBEDDING_DIM - 1)


class TestCandidateSetContract:
    """HNSW 候选集契约（2026-09-21 GS 实测：ef_search=100 下 LIMIT 50 实返 38）。

    执行计划是"索引扫描（全局距离序）→ 后过滤 doc_id → LIMIT"：探索宽度不够时
    LIMIT 就要不满，且缺额是静默的。两层防线：

    1. **机制保证** `hnsw.iterative_scan`（默认 relaxed_order）：索引扫描在过滤后
       继续探索直到凑满 LIMIT —— 见 `test_iterative_scan_fills_the_limit...`；
    2. **告警兜底**（含 iterative_scan="off" 的旧行为）：实返不足打 WARNING。

    `enable_seqscan` 与 `enable_sort` **两个都要关**：只关 seqscan 时规划器会选
    "普通索引扫描 + Sort"（EXPLAIN 实证），那条路径上 ef_search 根本不参与，
    测的就成了假断言；两个都关后 ORDER BY 只能走 HNSW。生产路径在万行级自然
    选 HNSW（EXPLAIN 实证见 docs/reviews/2026-09-20-p3-reranker-ab.md §2.2），
    这里用 GUC 把同一条计划在小数据上确定性地钉出来。
    """

    async def _prepare(self, session) -> uuid.UUID:
        # 200 条候选、LIMIT 100：ef=200 的遍历只需覆盖过半就能取满，不受建图
        # 随机性影响（100 条图的实测覆盖率为 98%，会把断言变成偶发失败）
        doc_id, _ = await _seed(session)
        await _seed_near_chunks(session, doc_id, count=200)
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        await session.execute(text("SET LOCAL enable_sort = off"))
        return doc_id

    async def test_adequate_ef_search_returns_full_limit(self, session):
        doc_id = await self._prepare(session)

        results = await nearest_chunks(
            session, _QUERY, limit=100, model=MODEL_A, doc_id=doc_id, ef_search=EF_SEARCH_MAX
        )

        # 探索宽度充足时候选集取满 —— 这是"ef_search 确实在控制候选集规模"的正侧
        assert len(results) == 100
        assert all(n.similarity > 0.8 for n in results)

    async def test_auto_parameters_return_full_limit(self, session):
        """自动参数（ef_search=max(2*limit,100) + 默认 relaxed_order）必须取满。

        这条是 2026-09-21 审查 R-11 的核心断言：修法之前自动值在真实库上
        实测只返 38/50（缺额与查询相关、间歇性），测试却只敢断言单调关系；
        iterative_scan 落地后它可以变成硬断言 —— 缺额不允许再悄悄通过。
        """
        doc_id = await self._prepare(session)

        results = await nearest_chunks(session, _QUERY, limit=100, model=MODEL_A, doc_id=doc_id)

        assert len(results) == 100

    async def test_ef_search_bounds_the_candidate_set_without_iterative_scan(self, session, caplog):
        """旧行为（iterative_scan=off）钉死：ef_search 确实在控制探索宽度。

        同一构造三个档位：极小 → 严重缺额（且告警）；自动值介于两者之间。
        显式传 off 才有这个意义 —— 默认档下 iterative_scan 会绕过 ef_search
        继续探索（见下一条测试），那时 ef_search 只是起点不是上界。

        不断言自动值的绝对覆盖率：HNSW 建图有随机性，小图上 ef=200 的实测覆盖率
        在 75~98/200 之间波动（真实万行级库上 ef=200 对 LIMIT 100 是满的，
        见 docs/reviews/2026-09-20-p3-reranker-ab.md §2.2）。
        """
        doc_id = await self._prepare(session)

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            tiny = await nearest_chunks(
                session,
                _QUERY,
                limit=100,
                model=MODEL_A,
                doc_id=doc_id,
                ef_search=5,
                iterative_scan="off",
            )
        auto = await nearest_chunks(
            session, _QUERY, limit=100, model=MODEL_A, doc_id=doc_id, iterative_scan="off"
        )
        generous = await nearest_chunks(
            session,
            _QUERY,
            limit=100,
            model=MODEL_A,
            doc_id=doc_id,
            ef_search=EF_SEARCH_MAX,
            iterative_scan="off",
        )

        # ef=5 实测返回 0~5 条（pgvector 建图随机性：偶尔从入口点一条都扩不到），
        # 所以不断言"非零"——缺额本身（<100）就是要钉的契约
        assert len(tiny) < 100
        assert len(generous) == 100
        assert len(tiny) < len(auto) <= len(generous)
        assert "nearest_chunks_candidate_shortfall" in caplog.text

    async def test_iterative_scan_fills_the_limit_where_ef_search_alone_cannot(
        self, session, caplog
    ):
        """R-11 的机制证明：同一构造、同一 ef_search，off 缺额、relaxed 取满。

        ef_search=40 时索引扫描最多探索 40 个候选，LIMIT 100 必然凑不齐；
        iterative_scan 让扫描在过滤后继续，直到凑满。两个断言方向相反、
        合起来才证明"继续探索"真的是 iterative_scan 的功劳。
        """
        doc_id = await self._prepare(session)

        with caplog.at_level(logging.WARNING, logger="fintrace.embed.store"):
            without = await nearest_chunks(
                session,
                _QUERY,
                limit=100,
                model=MODEL_A,
                doc_id=doc_id,
                ef_search=40,
                iterative_scan="off",
            )
            with_it = await nearest_chunks(
                session, _QUERY, limit=100, model=MODEL_A, doc_id=doc_id, ef_search=40
            )

        assert len(without) < 100  # 探索宽度 40 就是硬上界
        assert len(with_it) == 100  # iterative_scan 探索到凑满
        # 缺额告警仍然兜底：off 那次响了
        assert "nearest_chunks_candidate_shortfall" in caplog.text

    async def test_iterative_scan_guc_is_in_effect(self, session):
        """SET LOCAL 真的被数据库接受了（不是"发了语句但 GUC 不存在"）。

        `current_setting` 在同一事务里读回刚设的值：这是"机制生效"与
        "语句发了但数据库不认"在数据上的分界线。
        """
        doc_id = await self._prepare(session)

        await nearest_chunks(
            session,
            _QUERY,
            limit=10,
            model=MODEL_A,
            doc_id=doc_id,
            iterative_scan="strict_order",
        )

        current = await session.scalar(text("SELECT current_setting('hnsw.iterative_scan')"))
        assert current == "strict_order"

    async def test_failed_set_inside_savepoint_does_not_poison_the_transaction(self, session):
        """降级路径依赖的机制：嵌套事务里的失败 SET 不会把外层事务拖死。

        PG 里事务内的错误会让整个事务进入"已中止"，后续语句全部失败 ——
        `_set_iterative_scan` 因此把 SET 包在 SAVEPOINT 里。这里用必然失败的
        SET（给整数 GUC 传非整数值）验证：回滚的只是嵌套事务，外层事务随后
        的查询照常工作。

        注意"库不支持该 GUC"本身**不会**走到这里：带点的名字不存在时 PG 只会
        建一个无害占位符（见 store.py 的 `_set_iterative_scan` docstring），
        所以这条测试证的是 except 分支真正依赖的那半机制。
        """
        with pytest.raises(SQLAlchemyError):
            async with session.begin_nested():
                # 用内置 GUC（必然已定义）构造必然失败的 SET：库未加载时
                # hnsw.* 也只是占位符，拿它构造不出失败
                await session.execute(text("SET LOCAL enable_seqscan = 'maybe'"))

        # 事务仍然可用：计数查询能执行本身就说明没被拖死
        count = await session.scalar(select(func.count()).select_from(ChunkEmbedding))
        assert count >= 0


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

        assert (
            await session.scalar(
                select(func.count()).select_from(Chunk).where(Chunk.doc_id == doc_id)
            )
            == 0
        )
        assert await _count_embeddings(session, chunk_ids) == 0

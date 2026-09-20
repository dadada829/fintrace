"""向量落库与近邻查询（`chunk_embeddings`）。

分工：`client.py` 只负责"文本 → 向量"，本模块只负责"向量 ↔ 数据库"。
这样分工的原因是两者的失败处置完全不同 —— 编码失败要重试（EmbeddingUnavailable），
写入失败要回滚；混在一起就很难回答"某个 chunk_id 到底写进去了没有"。

三条设计约定：

1. **幂等靠 `chunk_id` 主键 upsert**，不靠"先查再写"。断点续跑（P3 的向量化任务）
   随时可能在上次跑到一半的位置重新开始，`ON CONFLICT` 让它天然可重入；
   而"先查再写"在并发/中断下会漏行，且漏行是静默的。
2. **待办用 anti-join 挑**（`LEFT JOIN ... IS NULL`），不用 `NOT IN`：切片数可到
   六位数，`NOT IN (SELECT ...)` 在 PG 上既低效又对 NULL 敏感。`model` 参与 JOIN
   条件而不是过滤已有行 —— 换模型后要能挑出**全部**切片重算，而不是"有向量的都跳过"。
3. **本模块不 commit**（同 `app/ingest/store.py`）：事务边界由调用方给，
   这样"向量与它引用的切片"能落在同一个事务语义里。

距离算子：本模块用 `cosine_distance`（与 HNSW 索引的 `vector_cosine_ops` 对应）。
过滤条件（`model` / `doc_id`）是**后过滤**：HNSW 索引只对 `ORDER BY <距离>` 生效，
`WHERE` 是在候选集上再筛 —— 所以"按 model 过滤 + HNSW"在小候选集下没问题，
在"表里同时存在多套模型向量"时应该先把旧模型删干净再查（P3 的检索侧注意点）。
后过滤还有一个直接后果：**索引扫描的探索宽度（`hnsw.ef_search`）必须大于过滤后
要的条数**，否则 LIMIT 凑不齐且缺额静默 —— 契约与实测见 `nearest_chunks` docstring。
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import CursorResult, and_, delete, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.observability.logging import get_logger

_logger = get_logger("fintrace.embed.store")

# PG 的 hnsw.ef_search 合法上界（超出会被数据库直接拒绝，见 nearest_chunks）。
# 公开是因为它是 nearest_chunks 入参契约的一部分，调用方与测试都需要知道。
EF_SEARCH_MAX = 1000


@dataclass(frozen=True, slots=True)
class ChunkNeighbour:
    """一次近邻查询的命中项。"""

    chunk_id: uuid.UUID
    text: str
    distance: float

    @property
    def similarity(self) -> float:
        """余弦相似度（pgvector 返回的是**距离**，即 1 - 相似度）。"""
        return 1.0 - self.distance


async def select_pending_chunks(
    session: AsyncSession,
    *,
    model: str,
    doc_id: uuid.UUID | None = None,
    limit: int | None = None,
) -> list[tuple[uuid.UUID, str]]:
    """挑出"还没有该模型向量"的切片（幂等 / 断点续跑的入口）。

    返回 `(chunk_id, text)`，顺序按写入时间 —— 确定性顺序让"跑了一半中断"之后
    续跑的进度可复现（同样的数据总是挑出同样的前 N 条）。
    """
    stmt = (
        select(Chunk.chunk_id, Chunk.text)
        .outerjoin(
            ChunkEmbedding,
            and_(
                ChunkEmbedding.chunk_id == Chunk.chunk_id,
                ChunkEmbedding.model == model,
            ),
        )
        .where(ChunkEmbedding.chunk_id.is_(None))
        .order_by(Chunk.created_at, Chunk.chunk_id)
    )
    if doc_id is not None:
        stmt = stmt.where(Chunk.doc_id == doc_id)
    if limit is not None:
        stmt = stmt.limit(limit)

    rows = await session.execute(stmt)
    return [(row.chunk_id, row.text) for row in rows]

def build_embedding_rows(
    chunk_ids: Sequence[uuid.UUID],
    vectors: Sequence[Sequence[float]],
    *,
    model: str,
) -> list[dict[str, Any]]:
    """纯函数：切片 id + 向量 → `chunk_embeddings` 的行。

    条数不一致**直接报错**而不是截断/补齐：向量与切片错位的后果是"检索返回了
    结果、只是匹配到了别的切片"—— 这类静默错误在评测里会表现为"召回率莫名偏低"，
    排查方向会被完全带偏。
    """
    if len(chunk_ids) != len(vectors):
        raise ValueError(
            f"切片数 {len(chunk_ids)} 与向量数 {len(vectors)} 不一致："
            "错位写入会让向量挂在别的切片上，且检索时看不出来"
        )
    return [
        {"chunk_id": chunk_id, "model": model, "embedding": list(vector)}
        for chunk_id, vector in zip(chunk_ids, vectors, strict=True)
    ]


async def upsert_embeddings(session: AsyncSession, rows: Sequence[Mapping[str, Any]]) -> int:
    """写入/覆盖向量（按 `chunk_id` 幂等）。返回影响的行数。

    不 commit：见模块 docstring 第 3 条。
    """
    if not rows:
        return 0

    stmt = pg_insert(ChunkEmbedding).values(list(rows))
    stmt = stmt.on_conflict_do_update(
        index_elements=[ChunkEmbedding.chunk_id],
        set_={
            "model": stmt.excluded.model,
            "embedding": stmt.excluded.embedding,
            # 重算时间要刷新，否则"这条向量是什么时候算的"会停留在第一次写入
            "created_at": func.now(),
        },
    )
    await session.execute(stmt)
    _logger.info("embeddings_upserted", extra={"rows": len(rows)})
    return len(rows)


async def delete_embeddings(
    session: AsyncSession,
    *,
    chunk_ids: Sequence[uuid.UUID],
) -> int:
    """删除指定切片的向量（探针脚本的清理口；换模型时的"清旧"也走它）。"""
    if not chunk_ids:
        return 0
    result = cast(
        CursorResult[Any],
        await session.execute(
            delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_(list(chunk_ids)))
        ),
    )
    # rowcount 只在 CursorResult 上（`Result` 的静态类型里没有），所以显式 cast
    return int(result.rowcount or 0)


async def nearest_chunks(
    session: AsyncSession,
    vector: Sequence[float],
    *,
    limit: int = 8,
    model: str | None = None,
    doc_id: uuid.UUID | None = None,
    ef_search: int | None = None,
) -> list[ChunkNeighbour]:
    """余弦近邻 top-k（走 `ix_chunk_embeddings_embedding_hnsw`）。

    这是**向量通道的原语**，不是完整检索：RRF 融合、重排、结构化优先路由属于
    `app/rag/`（P3）。放在这里是因为它只依赖一张表 + 一个距离算子，
    而它"是否真的用上索引"必须能用 EXPLAIN 一眼看到（scripts/check_embedding.py 会验）。

    `doc_id` 把候选圈定到一份文档：库里有多份申报时，"全局最近邻"会把别家
    公司财报里的相似段落顶到前面，症状是"检索有结果、内容却是另一家公司的"
    —— 静默错。与 `model` 一样是后过滤（见模块 docstring 的距离算子说明）。

    `ef_search` 是**候选集契约**，不是性能旋钮。执行计划是"HNSW 索引扫描（全局
    距离序）→ 后过滤 doc_id/model → LIMIT"，而索引扫描的探索宽度由
    `hnsw.ef_search` 决定（默认 40）。过滤把大部分行滤掉后，LIMIT 要的条数可能
    凑不齐——实测（2026-09-20，GS 文档 LIMIT 100）：默认 40 下**实返 35 条**，
    且缺额是静默的（"要 100 返 35"不报错）。因此本函数总是在同一个事务里显式
    `SET LOCAL hnsw.ef_search`，并在实返不足时打 WARNING。

    不传 `ef_search` 时取 `max(2 * limit, 100)`：这是**启发式起点，不是保证** ——
    充足宽度还取决于图结构与过滤幸存率（小图上 ef=200 的实测覆盖率会波动），
    真正的保证是缺额告警：调用方（尤其 P3 的重排上游）看到 WARNING 就知道
    "候选集可能没取够"，该调大 ef_search 或改候选策略，而不是把 35 条当 100 条用。

    注意 `SET LOCAL` 只在事务内有效：调用方若已 commit 过，本函数的两次 execute
    仍在同一个（自动开始的）事务里，设置生效到该事务结束为止。
    """
    distance = ChunkEmbedding.embedding.cosine_distance(list(vector)).label("distance")
    stmt = (
        select(ChunkEmbedding.chunk_id, Chunk.text, distance)
        .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
        .order_by(distance)
        .limit(limit)
    )
    if model is not None:
        stmt = stmt.where(ChunkEmbedding.model == model)
    if doc_id is not None:
        stmt = stmt.where(Chunk.doc_id == doc_id)

    effective_ef_search = ef_search if ef_search is not None else max(2 * limit, 100)
    # PG 的 hnsw.ef_search 合法范围是 1..1000（超界是 InvalidParameterValueError，
    # 一句与业务无关的数据库错误）。钳制并告警：调用方要"尽量大"时给到上限，
    # 但不静默——钳制过的事实必须能在日志里看到。
    if not 1 <= effective_ef_search <= EF_SEARCH_MAX:
        clamped = min(max(int(effective_ef_search), 1), EF_SEARCH_MAX)
        _logger.warning(
            "nearest_chunks_ef_search_clamped",
            extra={"requested": int(effective_ef_search), "clamped_to": clamped},
        )
        effective_ef_search = clamped
    # PG 不允许给 SET 传参数，这里 int() 强转后拼字面量：入参不是字符串，
    # 不存在注入面（与"把用户输入拼进 SQL"是两件事）
    await session.execute(text(f"SET LOCAL hnsw.ef_search = {effective_ef_search}"))
    rows = await session.execute(stmt)
    results = [
        ChunkNeighbour(chunk_id=row.chunk_id, text=row.text, distance=float(row.distance))
        for row in rows
    ]
    if len(results) < limit:
        # 候选集缺额是静默失败：不响的话，上游（重排/检索）只会看到"结果少了几条"，
        # 而真相是索引探索宽度不够、答案片可能根本没进候选集
        _logger.warning(
            "nearest_chunks_candidate_shortfall",
            extra={
                "requested": limit,
                "returned": len(results),
                "ef_search": effective_ef_search,
                "doc_id": str(doc_id) if doc_id is not None else None,
                "model": model,
            },
        )
    return results


__all__ = [
    "ChunkNeighbour",
    "build_embedding_rows",
    "delete_embeddings",
    "nearest_chunks",
    "select_pending_chunks",
    "upsert_embeddings",
]


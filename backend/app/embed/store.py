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
过滤条件（`model`）是**后过滤**：HNSW 索引只对 `ORDER BY <距离>` 生效，
`WHERE` 是在候选集上再筛 —— 所以"按 model 过滤 + HNSW"在小候选集下没问题，
在"表里同时存在多套模型向量"时应该先把旧模型删干净再查（P3 的检索侧注意点）。
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import CursorResult, and_, delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.observability.logging import get_logger

_logger = get_logger("fintrace.embed.store")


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
) -> list[ChunkNeighbour]:
    """余弦近邻 top-k（走 `ix_chunk_embeddings_embedding_hnsw`）。

    这是**向量通道的原语**，不是完整检索：RRF 融合、重排、结构化优先路由属于
    `app/rag/`（P3）。放在这里是因为它只依赖一张表 + 一个距离算子，
    而它"是否真的用上索引"必须能用 EXPLAIN 一眼看到（scripts/check_embedding.py 会验）。

    `doc_id` 把候选圈定到一份文档：库里有多份申报时，"全局最近邻"会把别家
    公司财报里的相似段落顶到前面，症状是"检索有结果、内容却是另一家公司的"
    —— 静默错。与 `model` 一样是后过滤（见模块 docstring 的距离算子说明）。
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

    rows = await session.execute(stmt)
    return [
        ChunkNeighbour(chunk_id=row.chunk_id, text=row.text, distance=float(row.distance))
        for row in rows
    ]


__all__ = [
    "ChunkNeighbour",
    "build_embedding_rows",
    "delete_embeddings",
    "nearest_chunks",
    "select_pending_chunks",
    "upsert_embeddings",
]


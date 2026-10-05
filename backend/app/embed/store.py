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
   挑选按 `(created_at, chunk_id)` 排序 + keyset 游标翻页（2026-09-21 R-16）：
   无游标时每批都是全表扫 + 排序（实测 22~62 ms/次且不随进度变便宜）。
3. **本模块不 commit**（同 `app/ingest/store.py`）：事务边界由调用方给，
   这样"向量与它引用的切片"能落在同一个事务语义里。

距离算子：本模块用 `cosine_distance`（与 HNSW 索引的 `vector_cosine_ops` 对应）。
过滤条件（`model` / `doc_id`）是**后过滤**：HNSW 索引只对 `ORDER BY <距离>` 生效，
`WHERE` 是在候选集上再筛 —— 所以"按 model 过滤 + HNSW"在小候选集下没问题，
在"表里同时存在多套模型向量"时应该先把旧模型删干净再查（P3 的检索侧注意点）。
后过滤还有一个直接后果：**索引扫描的探索宽度（`hnsw.ef_search`）与扫描策略
（`hnsw.iterative_scan`）必须配合**，否则 LIMIT 凑不齐且缺额静默 ——
契约与实测见 `nearest_chunks` docstring。
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, cast

from sqlalchemy import (
    CursorResult,
    DateTime,
    Select,
    and_,
    bindparam,
    delete,
    func,
    select,
    text,
    tuple_,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking.tables import ChunkType
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.embed.constants import EMBEDDING_DIM
from app.observability.logging import get_logger

_logger = get_logger("fintrace.embed.store")

# PG 的 hnsw.ef_search 合法上界（超出会被数据库直接拒绝，见 nearest_chunks）。
# 公开是因为它是 nearest_chunks 入参契约的一部分，调用方与测试都需要知道。
EF_SEARCH_MAX = 1000

# hnsw.iterative_scan 的合法取值（pgvector >= 0.8.0 引入的 GUC）。
# "off" = 不设置该 GUC —— 2026-09-21 之前的旧行为，也是库不支持时的降级形态。
# 取值会拼进 SET 语句，所以必须在代码侧做白名单校验（入参类型只是第一道）。
ITERATIVE_SCAN_MODES: tuple[str, ...] = ("off", "relaxed_order", "strict_order")


def _validated_vector(vector: Sequence[float], *, label: str) -> list[float]:
    """把数据库边界上的向量校验成 pgvector 可安全消费的值。"""
    if len(vector) != EMBEDDING_DIM:
        raise ValueError(f"{label}维度必须是 {EMBEDDING_DIM}，实际 {len(vector)}")
    values: list[float] = []
    for position, value in enumerate(vector):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{label}第 {position} 维必须是有限数值")
        values.append(float(value))
    if not any(values):
        raise ValueError(f"{label}不能是零向量：余弦距离没有定义且 HNSW 不会索引")
    return values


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


@dataclass(frozen=True, slots=True)
class PendingChunk:
    """一条待向量化切片。

    `created_at` 是 keyset 游标的材料：排序键是 `(created_at, chunk_id)`，
    调用方把最后一条的这两个值传给下一批的 `after`（见 `select_pending_chunks`）。
    """

    chunk_id: uuid.UUID
    text: str
    created_at: datetime


def _pending_stmt(
    *,
    model: str,
    doc_id: uuid.UUID | None,
    limit: int | None,
    after: tuple[datetime, uuid.UUID] | None,
) -> Select:
    """待办挑选的语句（纯函数：拆出来为了能编译断言，见 tests/test_embed_store.py）。

    游标条件用**行值比较** `(created_at, chunk_id) > (:ts, :id)`：与
    `ORDER BY created_at, chunk_id` 同形，PG 能直接把它变成索引上的范围扫描
    （配合迁移 20260921_2000_chunks_cursor 建的索引）。
    """
    stmt = (
        select(Chunk.chunk_id, Chunk.text, Chunk.created_at)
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
    if after is not None:
        last_created_at, last_chunk_id = after
        # 显式 bindparam + 类型：值走绑定参数（不拼 SQL 文本），类型显式给出
        # （DateTime/UUID 的渲染与 literal_binds 都靠它）
        stmt = stmt.where(
            tuple_(Chunk.created_at, Chunk.chunk_id)
            > tuple_(
                bindparam("after_created_at", last_created_at, type_=DateTime(timezone=True)),
                bindparam("after_chunk_id", last_chunk_id, type_=UUID(as_uuid=True)),
            )
        )
    if limit is not None:
        stmt = stmt.limit(limit)
    return stmt


async def select_pending_chunks(
    session: AsyncSession,
    *,
    model: str,
    doc_id: uuid.UUID | None = None,
    limit: int | None = None,
    after: tuple[datetime, uuid.UUID] | None = None,
) -> list[PendingChunk]:
    """挑出"还没有该模型向量"的切片（幂等 / 断点续跑的入口）。

    返回 `PendingChunk`（chunk_id / text / created_at），顺序按写入时间 ——
    确定性顺序让"跑了一半中断"之后续跑的进度可复现（同样的数据总是挑出同样的前 N 条）。

    `after` 是 keyset 游标：传上一批最后一条的 `(created_at, chunk_id)`，只挑
    排序键在它之后的行。为什么需要它（2026-09-21 审查 R-16 实测）：anti-join
    每次调用都是"全表 Seq Scan + Hash Anti Join + Sort"，11.6k 行上约 22~62 ms，
    **且代价不随"已完成数量"下降**（计划一样、扫的行一样）。每批调一次的正式
    向量化任务在六位数切片量下会把分钟到十分钟级的纯数据库开销叠在按量计费的
    关键路径上。游标把每批降到 O(log N + batch)，续跑语义不变。

    调用方典型用法：

        cursor = None
        while pending := await select_pending_chunks(..., after=cursor):
            ...处理这一批...
            cursor = (pending[-1].created_at, pending[-1].chunk_id)

    不传 `after` 时行为与从前一致（从头挑前 N 条）—— 新环境第一次跑、
    或调用方就是想全量重挑时用它。
    """
    stmt = _pending_stmt(model=model, doc_id=doc_id, limit=limit, after=after)

    rows = await session.execute(stmt)
    return [
        PendingChunk(chunk_id=row.chunk_id, text=row.text, created_at=row.created_at)
        for row in rows
    ]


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
    if not model.strip():
        raise ValueError("向量模型名不能为空")
    return [
        {
            "chunk_id": chunk_id,
            "model": model,
            "embedding": _validated_vector(vector, label=f"第 {position} 条向量"),
        }
        for position, (chunk_id, vector) in enumerate(zip(chunk_ids, vectors, strict=True))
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


async def _set_iterative_scan(session: AsyncSession, mode: str) -> bool:
    """在同一事务里 `SET LOCAL hnsw.iterative_scan`；SET 被拒绝时降级返回 False。

    为什么包 SAVEPOINT：PG 里事务内的任何错误都会把整个事务拖进"已中止"状态 ——
    紧跟其后的 SELECT 会跟着失败，症状是一次检索整体 500，而不是"少了个优化"。
    SAVEPOINT 把失败限制在嵌套事务里：回滚的只是这次 SET，外层事务与后续查询
    毫发无伤（同 `store_document` 处理并发去重竞态的做法）。

    **pgvector < 0.8 走不到这个 except**：不带点的 GUC 名不存在时报语法错误，
    而 `hnsw.iterative_scan` 带点 —— PG 会把不认识的带点名字当成自定义占位符
    静默接受（2026-09-21 实测）。旧版库上这个 SET 因此是无害的空操作：
    iterative scan 不会发生，候选集缺额由 `nearest_chunks_candidate_shortfall`
    告警暴露（兜底层，见 nearest_chunks docstring）。实测同时确认：先 SET 再走
    第一个向量操作时，pgvector 库加载后会把占位值采纳为正式定义（ef_search=7
    在全新 backend 上生效），所以"SET 先于库加载"不会让设置静默丢失。

    返回 False 时调用方按"只有 ef_search"的旧行为继续 —— 缺额告警仍在，
    所以退化是可观测的，不是静默的。
    """
    try:
        async with session.begin_nested():
            # 值已由调用方按 ITERATIVE_SCAN_MODES 白名单校验，不存在注入面
            await session.execute(text(f"SET LOCAL hnsw.iterative_scan = {mode}"))
    except SQLAlchemyError as exc:
        _logger.warning(
            "nearest_chunks_iterative_scan_unsupported",
            extra={"mode": mode, "error": str(exc)[:200]},
        )
        return False
    return True


async def nearest_chunks(
    session: AsyncSession,
    vector: Sequence[float],
    *,
    limit: int = 8,
    model: str | None = None,
    doc_id: uuid.UUID | None = None,
    doc_ids: Collection[uuid.UUID] | None = None,
    chunk_types: Collection[str] | None = None,
    ef_search: int | None = None,
    iterative_scan: Literal["off", "relaxed_order", "strict_order"] = "relaxed_order",
) -> list[ChunkNeighbour]:
    """余弦近邻 top-k（走 `ix_chunk_embeddings_embedding_hnsw`）。

    这是**向量通道的原语**，不是完整检索：RRF 融合、重排、结构化优先路由属于
    `app/rag/`（P3）。放在这里是因为它只依赖一张表 + 一个距离算子，
    而它"是否真的用上索引"必须能用 EXPLAIN 一眼看到（scripts/check_embedding.py 会验）。

    `doc_id` 把候选圈定到一份文档：库里有多份申报时，"全局最近邻"会把别家
    公司财报里的相似段落顶到前面，症状是"检索有结果、内容却是另一家公司的"
    —— 静默错。与 `model` 一样是后过滤（见模块 docstring 的距离算子说明）。

    `doc_ids` / `chunk_types`（P3 接线，F-01/F-08）：允许**文档集**与**证据
    空间**（chunk_type 白名单）的后过滤。空集合一律拒绝——空集合不是"全库"
    （同 `QueryConstraints` 纪律）。多文档 + 多空间叠加后过滤选择性更高，
    缺额概率随之上升，告警字段随之带上这两个维度。

    `ef_search` 与 `iterative_scan` 合起来是**候选集契约**，不是性能旋钮。
    执行计划是"HNSW 索引扫描（全局距离序）→ 后过滤 doc_id/model → LIMIT"，
    索引扫描的探索宽度由 `hnsw.ef_search` 决定（默认 40）。过滤把大部分行
    滤掉后，LIMIT 要的条数可能凑不齐 —— 实测（2026-09-21，GS 文档 LIMIT 50）：
    ef_search=100 下**实返 38 条**，同一份文档换个查询又满 50 条。缺额是
    **查询相关**的，也就是间歇性、静默的（"要 50 返 38"不报错）。

    两层防线，机制优先、告警兜底：

    1. **机制保证**：`iterative_scan`（pgvector 0.8.0+ 的 `hnsw.iterative_scan`）
       让索引扫描在过滤后按需继续探索，直到凑满 LIMIT —— 实测同一查询
       ef_search=40 + iterative_scan 即 50/50 取满（开发库 pgvector 0.8.6）。
       默认 `relaxed_order`：本函数是**候选集生成器**（下游还有 rerank / RRF），
       候选集要的是"够不够"，不是严格距离序；若向量序直接作为最终排名
       （P3 的 vector 通道），传 `strict_order`。传 `off` 则不设置该 GUC
       （旧行为，留作 A/B 对比）。
    2. **告警兜底**：实返不足时打 `nearest_chunks_candidate_shortfall` WARNING
       （requested / returned / ef_search / iterative_scan / doc_id / model）
       —— 机制之外再留一道可观测性，防止"以为取满了其实没有"。

    不传 `ef_search` 时取 `max(2 * limit, 100)`：这是**启发式起点，不是保证** ——
    配合 iterative_scan 后它对取满率的影响已很小，但"倍数"仍然估不出安全值
    （缺额由查询与图结构共同决定，实测换查询同参数 38/50 ↔ 50/50）。

    数据库是 pgvector < 0.8 时（没有 `hnsw.iterative_scan` 这个 GUC）不会报错：
    PG 把不认识的带点名字当自定义占位符静默接受，这个 SET 成为无害空操作 ——
    iterative scan 不发生，行为回落到"只有 ef_search"，缺额由下面第 2 条告警
    暴露（2026-09-21 实测占位符行为）。SET 真的被数据库拒绝时（异常路径）
    见 `_set_iterative_scan`：打 WARNING 后同样回落到旧行为。

    注意 `SET LOCAL` 只在事务内有效：调用方若已 commit 过，本函数的 execute
    仍在同一个（自动开始的）事务里，设置生效到该事务结束为止。
    """
    if type(limit) is not int or limit < 1:
        raise ValueError("limit 必须是正整数")
    if ef_search is not None and (type(ef_search) is not int or ef_search < 1):
        raise ValueError("ef_search 必须是正整数")
    if model is not None and not model.strip():
        raise ValueError("model 不能是空字符串")
    if iterative_scan not in ITERATIVE_SCAN_MODES:
        raise ValueError(
            f"iterative_scan 只能是 {ITERATIVE_SCAN_MODES} 之一，收到 {iterative_scan!r}："
            "该值会拼进 SET 语句，白名单外的一律拒绝"
        )
    # doc_ids / chunk_types（P3 接线，F-01/F-08）：与 doc_id/model 同为**后过滤**，
    # 空集合不是"全库"而是调用方参数错误（QueryConstraints 同一条纪律）。
    if doc_ids is not None and not doc_ids:
        raise ValueError("doc_ids 为空：空集合不是全库，请显式给出允许文档集")
    if chunk_types is not None and not chunk_types:
        raise ValueError("chunk_types 为空：空集合不过滤任何空间，请显式给出证据空间")
    if chunk_types is not None:
        allowed_types = {member.value for member in ChunkType}
        unknown = sorted(set(chunk_types) - allowed_types)
        if unknown:
            raise ValueError(
                f"chunk_types 含未知切片类型 {unknown}：合法值 {sorted(allowed_types)}"
            )
    query_vector = _validated_vector(vector, label="查询向量")
    distance = ChunkEmbedding.embedding.cosine_distance(query_vector).label("distance")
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
    if doc_ids is not None:
        stmt = stmt.where(Chunk.doc_id.in_(list(doc_ids)))
    if chunk_types is not None:
        stmt = stmt.where(Chunk.chunk_type.in_(list(chunk_types)))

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
    if iterative_scan != "off":
        await _set_iterative_scan(session, iterative_scan)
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
                "iterative_scan": iterative_scan,
                "doc_id": str(doc_id) if doc_id is not None else None,
                "doc_ids": len(doc_ids) if doc_ids is not None else None,
                "chunk_types": sorted(chunk_types) if chunk_types is not None else None,
                "model": model,
            },
        )
    return results


__all__ = [
    "ChunkNeighbour",
    "PendingChunk",
    "build_embedding_rows",
    "delete_embeddings",
    "nearest_chunks",
    "select_pending_chunks",
    "upsert_embeddings",
]

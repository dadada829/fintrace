"""P3 向量通道（v1.3 方案 §九 / F-08 接线要求）。

复用 P1 的向量原语（BGE-M3 + HNSW + cosine），叠加 P3 契约：

1. **允许文档集 + 证据空间过滤**（F-01/F-08）：Narrative Vector 只检索
   `chunk_type='text'`，Table Vector 只检索 `('row','intro')`；空集合
   一律拒绝（不是全库）。过滤是后过滤，选择性更高，缺额必须显式分类；
2. **模型契约显式校验**：所请求 model 在允许范围内没有向量即
   `EmbeddingModelMismatchError`——不静默回退到别的模型，也不把"缺
   模型"伪装成"没结果"。列的维度契约（atttypmod）一并核对；
3. **RRF 前严格距离序**（F-08 要求 2）：默认 `strict_order`，候选再按
   `(distance, chunk_id)` 稳定排序——RRF 消费排名，不能把 relaxed
   顺序当排名输入；
4. **缺额三分**（F-08 要求 1）：语料合法耗尽 / ANN 扫描不足 / 模型
   覆盖缺口分别记录，不因"少于 LIMIT"就一律断言故障；
5. 一路一个 `VectorChannelResult`：requested/returned、评分来源、
   扫描配置、契约报告都随结果返回——降级与诊断不用猜。

一次查询向量由调用方嵌入后供两路共用（F-08 要求 3）；本模块不发起
embedding 调用。
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from sqlalchemy import Select, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking.tables import ChunkType
from app.db.models.chunk_embeddings import ChunkEmbedding
from app.db.models.chunks import Chunk
from app.embed.constants import EMBEDDING_DIM
from app.embed.store import EF_SEARCH_MAX, nearest_chunks
from app.rag.models import NARRATIVE_DEFAULT_LIMIT, TABLE_DEFAULT_LIMIT


class EvidenceSpace(StrEnum):
    """概率检索的两个证据空间（方案 §六）。"""

    NARRATIVE = "narrative"
    TABLE = "table"

    @property
    def chunk_types(self) -> tuple[str, ...]:
        if self is EvidenceSpace.NARRATIVE:
            return (ChunkType.TEXT.value,)
        return (ChunkType.ROW.value, ChunkType.INTRO.value)


class EmbeddingModelMismatchError(Exception):
    """所请求 embedding 模型与索引契约不一致（缺模型 / 维度不符）。

    显式受控失败：不降级、不回退到其他模型（ADR-0029 §6；
    ADR-0030 §6 的同类纪律）。
    """


# 缺额原因码（F-09：三分各自可观测，不与故障混同）
SHORTFALL_CORPUS_EXHAUSTED = "corpus_exhausted"  # 语料合法耗尽（非故障）
SHORTFALL_ANN_SCAN = "ann_scan_shortfall"  # 索引扫描没探到（质量告警）


@dataclass(frozen=True, slots=True)
class ContractReport:
    """一次模型契约核对的结果（含混用模型的观测数据）。

    `requested_rows_in_space` 与 `in_scope_total` 是同口径的两个读数
    （同文档集、同模型、同空间）：前者供契约兼容判定，后者供缺额分类
    （`classify_shortfall`）——语料规模必须与检索通道同口径，否则合法
    耗尽会被误报成扫描不足（F-09）。范围内**其他模型**的计数只在
    `models_in_scope` 观测，不进耗尽判断。
    """

    requested_model: str
    models_in_scope: tuple[tuple[str, int], ...]  # (model, rows) 排序确定
    requested_rows_in_space: int
    index_dim: int
    in_scope_total: int  # = requested_rows_in_space（同文档/同模型/同空间）

    @property
    def compatible(self) -> bool:
        return self.requested_rows_in_space > 0

    @property
    def stale_models(self) -> tuple[str, ...]:
        """范围内存在但未参与本次检索的模型（观测项，不阻断）。"""
        return tuple(
            model for model, _count in self.models_in_scope if model != self.requested_model
        )


@dataclass(frozen=True, slots=True)
class VectorCandidate:
    """一路向量召回的候选（带通道归属，供 RRF 保存每路 rank）。"""

    chunk_id: uuid.UUID
    text: str
    distance: float
    space: EvidenceSpace
    model: str

    @property
    def similarity(self) -> float:
        return 1.0 - self.distance

    @property
    def sort_key(self) -> tuple[float, uuid.UUID]:
        """稳定排序键：距离优先、chunk_id 兜底（F-09 确定性并列）。"""
        return (self.distance, self.chunk_id)


@dataclass(frozen=True, slots=True)
class VectorChannelResult:
    """一路向量通道的完整产出（含诊断，降级不静默）。"""

    space: EvidenceSpace
    model: str
    candidates: tuple[VectorCandidate, ...]
    requested: int
    returned: int
    shortfall: bool
    shortfall_reason: str | None
    scoring_source: Literal["vector_cosine"]
    ef_search: int | None
    iterative_scan: str
    contract: ContractReport


def sort_candidates(candidates: Sequence[VectorCandidate]) -> tuple[VectorCandidate, ...]:
    """按 (distance, chunk_id) 稳定排序（F-08 要求 2 / F-09）。"""
    return tuple(sorted(candidates, key=lambda candidate: candidate.sort_key))


def classify_shortfall(
    *, requested: int, returned: int, in_scope_total: int
) -> tuple[bool, str | None]:
    """缺额分类（F-08 要求 1：区分语料不足与扫描不足）。

    - `returned >= requested`：无缺额；
    - 该通道语料（同文档/同模型/同空间，`in_scope_total`）≤ 实返：语料
      合法耗尽（`corpus_exhausted`），只记录；
    - 否则：索引扫描没探到（`ann_scan_shortfall`），质量告警级缺额。
    """
    if returned >= requested:
        return False, None
    if in_scope_total <= returned:
        return True, SHORTFALL_CORPUS_EXHAUSTED
    return True, SHORTFALL_ANN_SCAN


def _require_doc_scope(allowed_doc_ids: Collection[uuid.UUID]) -> frozenset[uuid.UUID]:
    docs = frozenset(allowed_doc_ids)
    if not docs:
        raise ValueError("allowed_doc_ids 为空：空集合不是全库（方案 F-01）")
    return docs


def _contract_stmt(
    *, allowed_doc_ids: frozenset[uuid.UUID], model: str, space: EvidenceSpace
) -> Select[tuple[int]]:
    return (
        select(func.count())
        .select_from(ChunkEmbedding)
        .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
        .where(
            ChunkEmbedding.model == model,
            Chunk.doc_id.in_(list(allowed_doc_ids)),
            Chunk.chunk_type.in_(list(space.chunk_types)),
        )
    )


async def check_embedding_contract(
    session: AsyncSession,
    *,
    model: str,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
) -> ContractReport:
    """核对模型契约（维度 + 覆盖）。只读，不写任何状态。"""
    docs = _require_doc_scope(allowed_doc_ids)
    if not model.strip():
        raise ValueError("model 不能是空字符串")
    models_rows = (
        await session.execute(
            select(ChunkEmbedding.model, func.count())
            .select_from(ChunkEmbedding)
            .join(Chunk, Chunk.chunk_id == ChunkEmbedding.chunk_id)
            .where(Chunk.doc_id.in_(list(docs)))
            .group_by(ChunkEmbedding.model)
            .order_by(ChunkEmbedding.model)
        )
    ).all()
    models_in_scope = tuple((str(row[0]), int(row[1])) for row in models_rows)
    requested_rows = int(
        (
            await session.execute(_contract_stmt(allowed_doc_ids=docs, model=model, space=space))
        ).scalar_one()
    )
    # 缺额判定的语料规模必须与检索通道同口径：同文档集、同模型、同空间
    # （F-09）。用全部模型/空间的向量数判断本通道是否耗尽时，合法耗尽
    # （该空间该模型的向量已全部返回）会被误报成 ann_scan_shortfall，
    # 真实缺额反而可能在诊断里看不见。范围内其他模型的计数只作
    # models_in_scope 观测（stale 模型），不进耗尽判断。
    #
    # `in_scope_total` 与 `requested_rows_in_space` 是**同一个数**（同一条
    # count 查询），`ContractReport` 保留两个字段是为了让契约判定与缺额分类
    # 各自引用、互不改名。以前这里写了一句 `total_rows = requested_rows`
    # 又把它传给 in_scope_total，读起来像两个独立读数——删掉这行自赋值，
    # 直接传 requested_rows，别再暗示存在第二次 count。
    # 维度契约：pgvector 的维度在 pg_attribute.atttypmod 上（vector(N)）
    index_dim = int(
        (
            await session.execute(
                text(
                    "SELECT atttypmod FROM pg_attribute "
                    "WHERE attrelid = 'chunk_embeddings'::regclass AND attname = 'embedding'"
                )
            )
        ).scalar_one()
    )
    return ContractReport(
        requested_model=model,
        models_in_scope=models_in_scope,
        requested_rows_in_space=requested_rows,
        index_dim=index_dim,
        in_scope_total=requested_rows,
    )


async def retrieve_vector_channel(
    session: AsyncSession,
    query_vector: Sequence[float],
    *,
    model: str,
    allowed_doc_ids: Collection[uuid.UUID],
    space: EvidenceSpace,
    limit: int | None = None,
    ef_search: int | None = None,
    iterative_scan: Literal["off", "relaxed_order", "strict_order"] = "strict_order",
) -> VectorChannelResult:
    """一路向量召回（Narrative 或 Table 空间）。

    顺序：契约核对 → HNSW 近邻（严格序）→ 稳定重排 → 缺额分类。
    契约不符抛 `EmbeddingModelMismatchError`（显式失败，不静默）。

    `limit` 不给时按空间取默认值（`models.py` 与 `fanout.DEFAULT_LIMITS` 同源）。
    """
    if limit is None:
        limit = TABLE_DEFAULT_LIMIT if space is EvidenceSpace.TABLE else NARRATIVE_DEFAULT_LIMIT
    docs = _require_doc_scope(allowed_doc_ids)
    if len(query_vector) != EMBEDDING_DIM:
        raise ValueError(f"查询向量维度必须是 {EMBEDDING_DIM}，实际 {len(query_vector)}")
    contract = await check_embedding_contract(
        session, model=model, allowed_doc_ids=docs, space=space
    )
    if contract.index_dim != EMBEDDING_DIM:
        raise EmbeddingModelMismatchError(
            f"chunk_embeddings 列维度 {contract.index_dim} 与客户端契约 "
            f"{EMBEDDING_DIM} 不一致：索引与客户端不是同一契约，拒绝检索"
        )
    if not contract.compatible:
        raise EmbeddingModelMismatchError(
            f"允许文档集内没有模型 {model!r} 的 {space.value} 空间向量"
            f"（现有模型覆盖：{contract.models_in_scope}）："
            "缺模型是契约错误，不回退到其他模型"
        )
    neighbours = await nearest_chunks(
        session,
        query_vector,
        limit=limit,
        model=model,
        doc_ids=docs,
        chunk_types=space.chunk_types,
        ef_search=ef_search,
        iterative_scan=iterative_scan,
    )
    candidates = sort_candidates(
        [
            VectorCandidate(
                chunk_id=neighbour.chunk_id,
                text=neighbour.text,
                distance=neighbour.distance,
                space=space,
                model=model,
            )
            for neighbour in neighbours
        ]
    )
    shortfall, reason = classify_shortfall(
        requested=limit, returned=len(candidates), in_scope_total=contract.in_scope_total
    )
    effective_ef_search = ef_search if ef_search is not None else max(2 * limit, 100)
    if not 1 <= effective_ef_search <= EF_SEARCH_MAX:
        effective_ef_search = min(max(int(effective_ef_search), 1), EF_SEARCH_MAX)
    return VectorChannelResult(
        space=space,
        model=model,
        candidates=candidates,
        requested=limit,
        returned=len(candidates),
        shortfall=shortfall,
        shortfall_reason=reason,
        scoring_source="vector_cosine",
        ef_search=effective_ef_search,
        iterative_scan=iterative_scan,
        contract=contract,
    )


__all__ = [
    "EF_SEARCH_MAX",
    "SHORTFALL_ANN_SCAN",
    "SHORTFALL_CORPUS_EXHAUSTED",
    "ContractReport",
    "EmbeddingModelMismatchError",
    "EvidenceSpace",
    "VectorCandidate",
    "VectorChannelResult",
    "check_embedding_contract",
    "classify_shortfall",
    "retrieve_vector_channel",
    "sort_candidates",
]

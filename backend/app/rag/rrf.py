"""P3 RRF 融合（v1.3 方案 §十～§十一 / F-09）。

四路召回（Narrative/Table × Lexical/Vector）经本模块融合为单一的
first-stage ranking：

- **每路 rank/score 全保留**：去重按 chunk 粒度合并，同一候选在每路
  最多计一次，未出现的路贡献 0（F-09——去重不能把另一路命中丢掉）；
- **score = Σ 1/(60 + rank_i)**，k 与四路等权 1 为初始参数
  （§十一：不在一开始设计“精确权重”）；
- **并列确定性**：RRF 分并列按固定 candidate key（chunk_id）稳定排序，
  不依赖字典/输入顺序（F-09 / F-08 要求 2）；
- **Top-100 是正式的 first-stage ranking**：截断数与截断前总数随结果
  返回并落 manifest/日志——非静默（§十）；上游结构保证 Reranker 输入
  ≤100（硬契约，ADR-0029 §4）。

运行时 candidate key = chunk_id（主键，请求内唯一）。冻结 gold 的稳定
身份是 document hash + 切片版本 + chunk_id（§十八）——两者层级不同，
不要混用。
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from app.rag.lexical import NARRATIVE_LEXICAL, TABLE_LEXICAL

NARRATIVE_VECTOR: Final = "narrative_vector"
TABLE_VECTOR: Final = "table_vector"
DISCLOSURE_NARRATIVE: Final = "disclosure_narrative"

ALL_CHANNELS: Final = (NARRATIVE_LEXICAL, TABLE_LEXICAL, NARRATIVE_VECTOR, TABLE_VECTOR)

# 初始参数（§十一）：k=60、四路等权。调参只允许在冻结 train/dev 上进行
# 并绑定配置版本——不在代码里写死“精确权重”。
RRF_K: Final = 60
TOP_N: Final = 100


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    """一路通道的候选（通道无关输入；`score` 是该路的原始分）。"""

    chunk_id: uuid.UUID
    text: str
    score: float
    channel: str

    # 曾经有个 `space` property 从通道名推断 NARRATIVE/TABLE。它是死的：没有任何
    # 调用方（`fuse_channels` 只看 channel_ranks 的键），而"从名字猜语义"正是
    # 本模块在 `fuse_channels` 里明文禁止的做法（写错通道名 = 静默少一路）。
    # 需要空间信息的地方直接传 `EvidenceSpace`，不要从一个字符串反推。


@dataclass(slots=True)
class _MergeEntry:
    """跨路合并的中间态（内部类型，不进公开 API）。"""

    text: str
    ranks: dict[str, int] = field(default_factory=dict)
    scores: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class FusedCandidate:
    """融合后的候选：RRF 分 + 每路原始 rank/score 全保留。"""

    chunk_id: uuid.UUID
    text: str
    rrf_score: float
    channel_ranks: Mapping[str, int] = field(default_factory=dict)
    channel_scores: Mapping[str, float] = field(default_factory=dict)

    @property
    def channels(self) -> tuple[str, ...]:
        return tuple(self.channel_ranks)

    # 曾经有个 `best_rank` property（`min(channel_ranks.values(), default=0)`）。
    # 两个理由删掉：一是没有任何调用方；二是 `default=0` 的语义是反的——本模块
    # 的 rank 从 1 起，0 会被读成"比第一名还前"，而它实际想表达的是"没排名"。
    # 需要判断有无命中时看 `channels`，需要具体名次时遍历 `channel_ranks`。


@dataclass(frozen=True, slots=True)
class RrfResult:
    """融合产出（含可观测的截断信息，非静默）。"""

    candidates: tuple[FusedCandidate, ...]
    k: int
    top_n: int
    total_before_truncation: int
    truncated: int
    per_channel_counts: Mapping[str, int]


def _dedup_with_ranks(
    candidates: Sequence[RankedCandidate],
) -> dict[uuid.UUID, tuple[str, int, float]]:
    """路内去重并编 rank（输入顺序 = 该路排名，从 1 起）。

    同一 chunk 在一路里重复出现只保留第一次（排名最前）；这不是
    “丢命中”——同一路的重复是同一条证据，RRF 对同路同候选只计一次。
    """
    ranked: dict[uuid.UUID, tuple[str, int, float]] = {}
    for position, candidate in enumerate(candidates, start=1):
        if candidate.chunk_id in ranked:
            continue
        ranked[candidate.chunk_id] = (candidate.text, position, candidate.score)
    return ranked


def fuse_channels(
    channels: Mapping[str, Sequence[RankedCandidate]],
    *,
    k: int = RRF_K,
    top_n: int = TOP_N,
) -> RrfResult:
    """把多路候选融合为 RRF first-stage ranking（纯函数，单测直接喂数据）。

    `channels` 的键是基础通道或披露补召回，值是**已按该路
    排名排好**的候选序列。缺失的通道不出现在映射里——该路贡献 0，
    不等于错误（可能是 embedding 挂了只剩 lexical，§十三）。
    """
    if k < 1:
        raise ValueError("RRF k 必须为正整数")
    if top_n < 1:
        raise ValueError("top_n 必须为正整数")
    merged: dict[uuid.UUID, _MergeEntry] = {}
    per_channel_counts: dict[str, int] = {}
    for channel, candidates in channels.items():
        if channel not in (*ALL_CHANNELS, DISCLOSURE_NARRATIVE):
            raise ValueError(
                f"未知通道 {channel!r}：合法值 {[*ALL_CHANNELS, DISCLOSURE_NARRATIVE]}"
                "（通道词汇表冻结，写错名 = 静默少一路）"
            )
        ranked = _dedup_with_ranks(candidates)
        per_channel_counts[channel] = len(ranked)
        for chunk_id, (chunk_text, rank, score) in ranked.items():
            entry = merged.setdefault(chunk_id, _MergeEntry(text=chunk_text))
            entry.ranks[channel] = rank
            entry.scores[channel] = score

    fused: list[FusedCandidate] = []
    for chunk_id, entry in merged.items():
        rrf_score = sum(1.0 / (k + rank) for rank in entry.ranks.values())
        fused.append(
            FusedCandidate(
                chunk_id=chunk_id,
                text=entry.text,
                rrf_score=rrf_score,
                channel_ranks=dict(entry.ranks),
                channel_scores=dict(entry.scores),
            )
        )
    # 稳定并列：(-rrf, chunk_id)。UUID 全序，不依赖插入/字典顺序。
    fused.sort(key=lambda candidate: (-candidate.rrf_score, candidate.chunk_id))
    total = len(fused)
    truncated = max(total - top_n, 0)
    selected = fused[:top_n]
    # Keep at most one disclosure supplement in the reranker input. Its position
    # cannot bypass the rerank, hydration or quote-coverage gates.
    if channels.get(DISCLOSURE_NARRATIVE) and not any(
        DISCLOSURE_NARRATIVE in item.channel_ranks for item in selected
    ):
        for item in fused[top_n:]:
            if DISCLOSURE_NARRATIVE in item.channel_ranks:
                selected[-1] = item
                break
    return RrfResult(
        candidates=tuple(selected),
        k=k,
        top_n=top_n,
        total_before_truncation=total,
        truncated=truncated,
        per_channel_counts=dict(per_channel_counts),
    )


__all__ = [
    "ALL_CHANNELS",
    "NARRATIVE_VECTOR",
    "RRF_K",
    "TABLE_VECTOR",
    "TOP_N",
    "FusedCandidate",
    "RankedCandidate",
    "RrfResult",
    "fuse_channels",
]

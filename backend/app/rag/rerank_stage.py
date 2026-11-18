"""P3 Reranker 接入（v1.3 方案 §十二 / ADR-0029 §4 / F-09）。

把 RRF 的 first-stage ranking 变成可交付的最终排名，并产出**三层排名
同源记录**（评测接口的地基）：

```text
RRF Top-100（pre-rerank）
   │  同一次 rerank 请求（top_n=10）
   ▼
Reranked Top-10（评测口径：Recall@10 / MRR@10 / nDCG@8）
   │  API 默认只交付前 8
   ▼
Delivered Top-8（最终 Recall@8）
```

契约要点（ADR-0029 §4）：

- 空候选**不调用外部模型**，直接 `insufficient`（rrf-only 空链）；
- 非空时候选 ≤100（RRF Top-100 结构保证；客户端 `max_documents`
  超限直接报错，不静默截断）；
- 返回条数必须等于 `min(top_n, 候选数)`——**客户端接受缺条响应，这里
  补上条数校验**：缺条 = `rerank_invalid_response`，按原 RRF 序受控
  降级，绝不把缺条当正常 Top-8（F-09）；
- 输入 index → candidate key 映射由本层保留，不重编号（index 就是
  RRF 名次）；
- 每条 item 保留每路原始 score/rank、RRF 分、rerank 分与实际
  `scoring_source`；
- 失败分类：超时/不可达 → `rerank_timeout`，限流 → `rerank_rate_limited`，
  契约错误 → `rerank_invalid_response`；全部降级为 RRF 序并显式标记，
  不静默（§十三 / ADR-0029 §6）。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Final, Literal, Protocol

from app.errors import RateLimitedError, RerankUnavailableError
from app.rag.rrf import DISCLOSURE_NARRATIVE, RrfResult
from app.rerank.client import RerankItem


class RerankClientProtocol(Protocol):
    """rerank 阶段所需的最小客户端面（`app.rerank.client.RerankClient` 结构满足）。

    用 Protocol 而不是具体类：测试传假客户端即可覆盖全部分支，不必为了
    HTTP 桩把契约测试绑死在真实客户端上。
    """

    @property
    def max_documents(self) -> int: ...

    @property
    def model(self) -> str: ...

    async def rerank(
        self, query: str, documents: Sequence[str], *, top_n: int | None = None
    ) -> Sequence[RerankItem]: ...


# 排名口径（ADR-0029 §4 / 方案 §十二）：同次请求 Top-10 供评测，
# API 默认交付 Top-8；两者来自同一次 rerank，不揭榜时另调。
RERANK_TOP_N: Final = 10
DELIVER_TOP_N: Final = 8

ScoringSource = Literal["rrf", "rerank"]


@dataclass(frozen=True, slots=True)
class RankedItem:
    """排名链上的一条证据（pre-rerank / reranked / delivered 共用）。"""

    chunk_id: object
    text: str
    pre_rerank_rank: int  # RRF Top-100 内名次（1 起）
    rrf_score: float
    channel_ranks: Mapping[str, int] = field(default_factory=dict)
    channel_scores: Mapping[str, float] = field(default_factory=dict)
    rerank_score: float | None = None
    rerank_rank: int | None = None  # 同次 rerank 内的名次（1 起；None = 未进 reranked）
    scoring_source: ScoringSource = "rrf"

    @property
    def final_rank(self) -> int:
        """最终名次：rerank 生效时取 rerank 名次，否则回落 RRF 名次。"""
        return self.rerank_rank if self.rerank_rank is not None else self.pre_rerank_rank


@dataclass(frozen=True, slots=True)
class RankingChain:
    """一次检索的完整排名链（三层同源，评测按层切片）。"""

    query: str
    items: tuple[RankedItem, ...]  # 全量（RRF Top-100 截断后）
    reranked_ids: tuple[object, ...]  # 同次 rerank Top-N 的 chunk_id 顺序
    delivered_ids: tuple[object, ...]  # 水合前的交付计划，最多 8 条
    degraded: bool
    reason_code: str | None
    model: str | None
    config_ref: Mapping[str, object] = field(default_factory=dict)
    disclosure_context_id: object | None = None

    @property
    def pre_rerank(self) -> tuple[RankedItem, ...]:
        return self.items

    @property
    def reranked(self) -> tuple[RankedItem, ...]:
        order = {chunk_id: position for position, chunk_id in enumerate(self.reranked_ids)}
        return tuple(
            sorted(
                (item for item in self.items if item.chunk_id in order),
                key=lambda item: order[item.chunk_id],
            )
        )

    @property
    def delivered(self) -> tuple[RankedItem, ...]:
        order = {chunk_id: position for position, chunk_id in enumerate(self.delivered_ids)}
        return tuple(
            sorted(
                (item for item in self.items if item.chunk_id in order),
                key=lambda item: order[item.chunk_id],
            )
        )

    @property
    def scoring_source(self) -> ScoringSource:
        return "rrf" if self.degraded or not self.reranked_ids else "rerank"

    @property
    def effective_top(self) -> tuple[RankedItem, ...]:
        """装载同次重排的回填窗口及披露上下文。降级时沿原 RRF 前十回查。"""
        if self.reranked_ids:
            ranked = self.reranked
            if not any(DISCLOSURE_NARRATIVE in item.channel_ranks for item in ranked):
                return ranked
            # The additional scores establish the original rank. Only hydrate
            # the normal refill window and the one reserved context candidate.
            leading = ranked[: max(RERANK_TOP_N, len(self.delivered_ids))]
            extra = tuple(
                item
                for item in ranked[len(leading) :]
                if item.chunk_id == self.disclosure_context_id
            )
            return (*leading, *extra)
        return tuple(self.items[:RERANK_TOP_N])


@dataclass(frozen=True, slots=True)
class RerankStageResult:
    """rerank 阶段产出（链 + 诊断）。"""

    chain: RankingChain
    skipped: bool  # 空候选：未调用外部模型
    requested_top_n: int
    returned: int
    error: str | None


def build_ranking_chain(
    rrf: RrfResult,
    *,
    query: str,
    rerank_items: Sequence[tuple[int, float]] | None,
    deliver_n: int = DELIVER_TOP_N,
    top_n: int = RERANK_TOP_N,
    model: str | None = None,
    degraded: bool = False,
    reason_code: str | None = None,
) -> RankingChain:
    """由 RRF 结果（+ 可选 rerank 下标/分数）组装排名链（纯函数）。

    `rerank_items` 是 `(输入下标, 分数)` 序列——下标即 RRF 名次减一
    （客户端原样返回，不重编号）。为 None = 降级路径，排名保持 RRF 序。
    """
    items = [
        RankedItem(
            chunk_id=candidate.chunk_id,
            text=candidate.text,
            pre_rerank_rank=position,
            rrf_score=candidate.rrf_score,
            channel_ranks=dict(candidate.channel_ranks),
            channel_scores=dict(candidate.channel_scores),
        )
        for position, candidate in enumerate(rrf.candidates, start=1)
    ]
    reranked_ids: tuple[object, ...] = ()
    if rerank_items is not None:
        # 稳定并列：分数降序，同分按输入下标升序（= RRF 名次升序）
        ordered = sorted(rerank_items, key=lambda pair: (-pair[1], pair[0]))
        # 下标过滤**只做一次，两个消费点共用同一份结果**。真实客户端在
        # `rerank/client.py:328` 已做三道硬校验，这里是对"假客户端/契约被破坏"
        # 的兜底。早先版本只在写回循环里 `continue`、`reranked_ids` 却重新索引
        # 未过滤的 `ordered`：负下标会静默回绕到错误的候选（比崩掉更糟），
        # 越界下标则直接 IndexError 逃逸全部受控降级分支。
        valid = [
            (index, score)
            for index, score in ordered
            if isinstance(index, int) and not isinstance(index, bool) and 0 <= index < len(items)
        ]
        # 有条目被过滤掉 = 这次外调的结果**部分或全部不可用**，必须和"缺条"同等
        # 对待：显式降级并记原因码。少了这一段，全越界的响应会产出
        # `reranked_ids=()`、`degraded=False`、`reason_code=None` 的链——对外貌
        # 似"rerank 没跑"，而 `RerankStageResult` 还报告成功；部分越界更糟：
        # `effective_deliver` 按过滤后的条数收缩，F-02"失败回退原 RRF 前十"
        # 静默失效，少交付 6 条证据却看似成功。上一轮只修了"不要崩"，把响亮的
        # IndexError 换成了静默的短交付——那才是更坏的结果。
        if len(valid) != len(ordered):
            degraded = True
            if reason_code is None:
                reason_code = "rerank_invalid_response"
        for rank, (index, score) in enumerate(valid, start=1):
            items[index] = replace(
                items[index], rerank_score=score, rerank_rank=rank, scoring_source="rerank"
            )
        reranked_ids = tuple(items[index].chunk_id for index, _score in valid)
    frozen_items = tuple(items)
    effective_deliver = min(deliver_n, len(reranked_ids) if reranked_ids else len(frozen_items))
    delivered_ids = (
        reranked_ids[:effective_deliver]
        if reranked_ids
        else tuple(item.chunk_id for item in frozen_items[:effective_deliver])
    )
    disclosure_context_id = None
    if reranked_ids and not degraded:
        for item in items:
            if DISCLOSURE_NARRATIVE in item.channel_ranks and (
                item.rerank_rank is not None and item.rerank_rank > effective_deliver
            ):
                disclosure_context_id = item.chunk_id
                delivered_ids = (*delivered_ids[:-1], disclosure_context_id)
                break
    config_ref = {
        "rrf_k": rrf.k,
        "rrf_top_n": rrf.top_n,
        "rerank_top_n": top_n,
        "deliver_top_n": deliver_n,
        "model": model,
    }
    return RankingChain(
        query=query,
        items=frozen_items,
        reranked_ids=reranked_ids,
        delivered_ids=delivered_ids,
        degraded=degraded,
        reason_code=reason_code,
        model=model,
        config_ref=config_ref,
        disclosure_context_id=disclosure_context_id,
    )


def _reason_for(exc: Exception) -> str:
    """把客户端异常映射到冻结的原因码词汇表（ADR-0029 §6）。"""
    if isinstance(exc, RateLimitedError):
        return "rerank_rate_limited"
    if isinstance(exc, RerankUnavailableError):
        return "rerank_timeout"
    # RerankError（条数不符 / index 越界 / JSON 缺字段）、ValueError（候选超量、
    # 空文档等参数契约错误）与其余未分类异常共享同一个出口语义："这次外调的结果
    # 不可用，按原 RRF 序交付"。三者不该分成三个 return——那只会让人误以为
    # 这里做了区分，从而在别处按原因码写不同逻辑（实际没有任何分支不同）。
    return "rerank_invalid_response"


async def run_rerank_stage(
    client: RerankClientProtocol,
    rrf: RrfResult,
    query: str,
    *,
    top_n: int = RERANK_TOP_N,
    deliver_n: int = DELIVER_TOP_N,
    deadline_monotonic: float | None = None,
) -> RerankStageResult:
    """执行 rerank 阶段（外部调用只在这里发生一次）。

    `client` 是 `RerankClient`（duck-typed：测试传假客户端）。
    `deadline_monotonic` 是 `time.monotonic()` 口径的截止时刻：

    - 剩余预算不足就跳过外调并显式降级（ADR-0013 子预算纪律）；
    - **已发起的外调同样受该 deadline 约束**（F-07）：只在调用前判断的
      话，客户端的重试与退避可以数倍超出子预算，把给 hydration/序列化
      预留的时间吃光——可选重排反而拖掉全部已有证据。到期即取消并沿原
      RRF 降级（`rerank_timeout`）。
    """
    if not rrf.candidates:
        chain = build_ranking_chain(
            rrf, query=query, rerank_items=None, model=None, degraded=False, reason_code=None
        )
        return RerankStageResult(
            chain=chain, skipped=True, requested_top_n=0, returned=0, error=None
        )
    candidates = list(rrf.candidates)
    if len(candidates) > client.max_documents:
        # 结构上不可达（RRF Top-100 ≤ max_documents=100）；真出现就是契约被破坏
        raise ValueError(
            f"候选数 {len(candidates)} 超过 rerank 契约 {client.max_documents}："
            "RRF Top-100 应保证不触达，请检查上游截断"
        )
    remaining: float | None = None
    if deadline_monotonic is not None:
        remaining = deadline_monotonic - time.monotonic()
        if remaining <= 0:
            chain = build_ranking_chain(
                rrf,
                query=query,
                rerank_items=None,
                model=client.model,
                degraded=True,
                reason_code="rerank_deadline_exhausted",
            )
            return RerankStageResult(
                chain=chain,
                skipped=True,
                requested_top_n=0,
                returned=0,
                error="剩余预算不足，跳过 rerank 外调（ADR-0013）",
            )

    # Request the context candidate's true score even beyond the normal
    # refill window. Keep the configured window stable in the calibration binding.
    has_context = any(DISCLOSURE_NARRATIVE in item.channel_ranks for item in candidates)
    expected = len(candidates) if has_context else min(top_n, len(candidates))
    documents = [candidate.text for candidate in candidates]
    try:
        if remaining is None:
            items = await client.rerank(query, documents, top_n=expected)
        else:
            # 同一单调时钟覆盖完整调用（客户端内部的重试/退避都在其中）
            async with asyncio.timeout(remaining):
                items = await client.rerank(query, documents, top_n=expected)
    except TimeoutError:
        # 子预算到期：取消进行中的外调（asyncio.timeout 保证协程被取消、
        # 资源释放），沿原 RRF 序受控降级——不等总超时才失去已有证据。
        chain = build_ranking_chain(
            rrf,
            query=query,
            rerank_items=None,
            model=client.model,
            degraded=True,
            reason_code="rerank_timeout",
        )
        return RerankStageResult(
            chain=chain,
            skipped=False,
            requested_top_n=expected,
            returned=0,
            error=(
                f"rerank 外调超出子预算 {remaining:.3f}s：已取消并按 RRF 序降级"
                "（ADR-0013，回查/序列化预算不受挤占）"
            ),
        )
    except Exception as exc:  # noqa: BLE001 — 客户端异常统一降级为 RRF 序（显式、不静默）
        chain = build_ranking_chain(
            rrf,
            query=query,
            rerank_items=None,
            model=client.model,
            degraded=True,
            reason_code=_reason_for(exc),
        )
        return RerankStageResult(
            chain=chain,
            skipped=False,
            requested_top_n=expected,
            returned=0,
            error=str(exc)[:200],
        )

    # F-09 适配层补的条数校验：客户端接受缺条，这里不接受。
    # 缺条 = 契约错误 → 按原 RRF 序受控降级，不把缺条当正常 Top-8。
    if len(items) != expected:
        chain = build_ranking_chain(
            rrf,
            query=query,
            rerank_items=None,
            model=client.model,
            degraded=True,
            reason_code="rerank_invalid_response",
        )
        return RerankStageResult(
            chain=chain,
            skipped=False,
            requested_top_n=expected,
            returned=len(items),
            error=f"rerank 返回 {len(items)} 条，期望 {expected} 条（缺条不当正常排名）",
        )

    chain = build_ranking_chain(
        rrf,
        query=query,
        rerank_items=[(item.index, item.score) for item in items],
        model=client.model,
        top_n=top_n,
        deliver_n=deliver_n,
    )
    # 条数对得上不代表下标都对：`build_ranking_chain` 会自己把"有条目被过滤"
    # 标记成降级（见那里的注释）。这里必须把同一个事实反映到 result 上，
    # 否则上层看到 `returned == expected` 且 `error=None`，会认为 rerank 完全成功。
    if chain.degraded:
        return RerankStageResult(
            chain=chain,
            skipped=False,
            requested_top_n=expected,
            returned=len(chain.reranked_ids),
            error=(
                f"rerank 返回 {len(items)} 条，其中 {len(items) - len(chain.reranked_ids)} 条"
                "下标越界或非法：按可映射部分降级（ADR-0029 §6）"
            ),
        )
    return RerankStageResult(
        chain=chain, skipped=False, requested_top_n=expected, returned=len(items), error=None
    )


__all__ = [
    "DELIVER_TOP_N",
    "RERANK_TOP_N",
    "RankedItem",
    "RankingChain",
    "RerankClientProtocol",
    "RerankStageResult",
    "build_ranking_chain",
    "run_rerank_stage",
]

"""P3 rerank 阶段单测（v1.3 方案 §十二 / ADR-0029 §4 / F-09）：不连库。

假rerank 客户端钉死：同次 Top-10 / 交付 Top-8 三层链、**缺条降级**
（F-09：客户端接受缺条，适配层不接受）、分类原因码、预算跳过、空
候选不调用、超量契约、并列稳定。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import replace

import pytest

from app.errors import RateLimitedError, RerankError, RerankUnavailableError
from app.rag.rerank_stage import (
    DELIVER_TOP_N,
    RERANK_TOP_N,
    build_ranking_chain,
    run_rerank_stage,
)
from app.rag.rrf import (
    DISCLOSURE_NARRATIVE,
    NARRATIVE_LEXICAL,
    RankedCandidate,
    RrfResult,
    fuse_channels,
)


def _rrf(n: int, *, top_n: int = 100) -> RrfResult:
    candidates = [
        RankedCandidate(
            chunk_id=uuid.UUID(int=i), text=f"t{i}", score=1.0 - i / 1000, channel=NARRATIVE_LEXICAL
        )
        for i in range(1, n + 1)
    ]
    return fuse_channels({NARRATIVE_LEXICAL: candidates}, top_n=top_n)


class _FakeRerankClient:
    """按脚本返回 (index, score) 或抛异常的假客户端。"""

    def __init__(
        self, *, items=None, error=None, max_documents: int = 100, model: str = "fake-rerank"
    ) -> None:
        self._items = items
        self._error = error
        self._max_documents = max_documents
        self._model = model
        self.calls: list[tuple[str, int]] = []

    @property
    def max_documents(self) -> int:
        return self._max_documents

    @property
    def model(self) -> str:
        return self._model

    async def rerank(self, query: str, documents, *, top_n=None):
        self.calls.append((query, len(documents)))
        if self._error is not None:
            raise self._error
        return self._items


class _Item:
    def __init__(self, index: int, score: float) -> None:
        self.index = index
        self.score = score


class TestHappyPath:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("full_response", [True, False])
    async def test_disclosure_context_requires_actual_score_and_keeps_rank(self, full_response):
        rrf = _rrf(14)
        context = replace(rrf.candidates[-1], channel_ranks={DISCLOSURE_NARRATIVE: 1})
        rrf = replace(rrf, candidates=(*rrf.candidates[:-1], context))
        items = [_Item(index=i, score=1.0 - i / 100) for i in range(14 if full_response else 10)]
        result = await run_rerank_stage(_FakeRerankClient(items=items), rrf, "营业收入为何下降")
        chain = result.chain
        assert result.requested_top_n == 14
        if full_response:
            assert chain.disclosure_context_id == context.chunk_id
            assert [item.final_rank for item in chain.delivered] == [*range(1, 8), 14]
            assert chain.delivered[-1].rerank_score == items[-1].score
            assert len(chain.effective_top) == 11
            assert chain.config_ref["rerank_top_n"] == RERANK_TOP_N
        else:
            assert chain.degraded
            assert chain.disclosure_context_id is None
            assert chain.delivered_ids == tuple(item.chunk_id for item in rrf.candidates[:8])

    @pytest.mark.asyncio
    async def test_same_run_top10_deliver_top8(self) -> None:
        rrf = _rrf(50)
        # 客户端对 50 个候选返回 Top-10（下标原样）
        items = [_Item(index=i, score=1.0 - i / 100) for i in range(10)]
        client = _FakeRerankClient(items=items)
        result = await run_rerank_stage(client, rrf, "营业收入 416,161")
        chain = result.chain
        assert result.returned == 10
        assert chain.degraded is False
        assert len(chain.reranked) == RERANK_TOP_N
        assert len(chain.delivered) == DELIVER_TOP_N
        assert chain.scoring_source == "rerank"
        # delivered 是 reranked 的前 8（同一次排名）
        assert chain.delivered_ids == chain.reranked_ids[:8]
        # pre-rerank 层完整保留（RRF Top-100 截断后=50）
        assert len(chain.pre_rerank) == 50
        # rerank 分与名次按输入下标挂在对应 item 上（不重编号）
        first = chain.reranked[0]
        assert first.rerank_rank == 1
        assert first.pre_rerank_rank == 1  # 假客户端按下标 0 排序
        assert first.scoring_source == "rerank"
        assert result.skipped is False

    @pytest.mark.asyncio
    async def test_fewer_candidates_than_top_n(self) -> None:
        rrf = _rrf(5)
        items = [_Item(index=i, score=1.0 - i / 100) for i in range(5)]
        result = await run_rerank_stage(_FakeRerankClient(items=items), rrf, "q")
        assert result.requested_top_n == 5  # min(10, 5)
        assert result.returned == 5
        assert len(result.chain.delivered) == 5  # 不足 8 有几条交付几条，不填充
        assert result.chain.degraded is False


class TestMissingItemsDegrade:
    @pytest.mark.asyncio
    async def test_missing_items_is_contract_error(self) -> None:
        rrf = _rrf(50)
        items = [_Item(index=i, score=1.0 - i / 100) for i in range(10)]
        broken = _FakeRerankClient(items=items[:5])  # 要求 10 条只返 5 条
        result = await run_rerank_stage(broken, rrf, "q")
        assert result.chain.degraded is True
        assert result.chain.reason_code == "rerank_invalid_response"
        assert result.chain.scoring_source == "rrf"  # 回落 RRF 序
        assert len(result.chain.delivered) == 8  # 仍按 RRF 序交付，不当正常 Top-8
        assert result.error is not None and "缺条" in result.error

    @pytest.mark.asyncio
    async def test_empty_candidates_never_calls_client(self) -> None:
        rrf = fuse_channels({})
        client = _FakeRerankClient(items=[])
        result = await run_rerank_stage(client, rrf, "q")
        assert result.skipped is True
        assert client.calls == []  # 空候选不调用外部模型
        assert result.chain.delivered_ids == ()


class TestFailureTaxonomy:
    @pytest.mark.asyncio
    async def test_rate_limited(self) -> None:
        rrf = _rrf(10)
        result = await run_rerank_stage(_FakeRerankClient(error=RateLimitedError("429")), rrf, "q")
        assert result.chain.degraded is True
        assert result.chain.reason_code == "rerank_rate_limited"
        assert result.chain.scoring_source == "rrf"

    @pytest.mark.asyncio
    async def test_unavailable_maps_to_timeout_code(self) -> None:
        rrf = _rrf(10)
        result = await run_rerank_stage(
            _FakeRerankClient(error=RerankUnavailableError("503")), rrf, "q"
        )
        assert result.chain.reason_code == "rerank_timeout"

    @pytest.mark.asyncio
    async def test_rerank_error(self) -> None:
        rrf = _rrf(10)
        result = await run_rerank_stage(_FakeRerankClient(error=RerankError("bad json")), rrf, "q")
        assert result.chain.reason_code == "rerank_invalid_response"

    @pytest.mark.asyncio
    async def test_value_error_is_contract_error(self) -> None:
        rrf = _rrf(10)
        result = await run_rerank_stage(
            _FakeRerankClient(error=ValueError("候选文档数超过 max_documents")), rrf, "q"
        )
        assert result.chain.reason_code == "rerank_invalid_response"


class TestBudget:
    @pytest.mark.asyncio
    async def test_deadline_exhausted_skips_call(self) -> None:
        rrf = _rrf(10)
        client = _FakeRerankClient(items=[_Item(0, 0.9)])
        result = await run_rerank_stage(
            client,
            rrf,
            "q",
            deadline_monotonic=0.0,  # 早已过期
        )
        assert client.calls == []
        assert result.skipped is True
        assert result.chain.degraded is True
        assert result.chain.reason_code == "rerank_deadline_exhausted"
        assert result.chain.scoring_source == "rrf"

    @pytest.mark.asyncio
    async def test_inflight_call_cancelled_at_subdeadline(self) -> None:
        """F-07：子 deadline 约束**进行中**的外调，到期取消并沿 RRF 降级。

        只在调用前判 deadline 时，客户端的重试/退避可数倍超出子预算，
        把 hydration/序列化的预留时间吃光——可选重排反而拖掉全部证据。
        """
        rrf = _rrf(10)
        released = {"cancelled": False}

        class _SlowForever:
            max_documents = 100
            model = "slow"

            async def rerank(self, _query, _docs, *, top_n=None):
                try:
                    await asyncio.sleep(5.0)
                finally:
                    released["cancelled"] = True  # 取消必须真的到达协程（资源释放）
                raise AssertionError("子预算 20ms 远早于它，不应走到这里")

        deadline = time.monotonic() + 0.02
        started = time.monotonic()
        result = await run_rerank_stage(_SlowForever(), rrf, "q", deadline_monotonic=deadline)
        elapsed = time.monotonic() - started
        assert elapsed < 1.0  # 没有真等 5 秒（被 deadline 取消）
        assert released["cancelled"] is True
        assert result.chain.degraded is True
        assert result.chain.reason_code == "rerank_timeout"
        assert result.chain.scoring_source == "rrf"
        assert len(result.chain.delivered) == DELIVER_TOP_N  # 仍按 RRF 序交付
        assert result.error is not None and "子预算" in result.error


class TestEffectiveTop:
    """F-02：降级链的 effective_top（装载/水合/排名记录同源的最终候选）。"""

    def test_degraded_chain_falls_back_to_rrf_top_n(self) -> None:
        rrf = _rrf(12)
        chain = build_ranking_chain(
            rrf, query="q", rerank_items=None, degraded=True, reason_code="rerank_timeout"
        )
        assert chain.reranked_ids == ()
        assert chain.reranked == ()
        assert len(chain.effective_top) == RERANK_TOP_N
        assert [item.pre_rerank_rank for item in chain.effective_top] == list(
            range(1, RERANK_TOP_N + 1)
        )
        assert tuple(item.chunk_id for item in chain.effective_top) == tuple(
            candidate.chunk_id for candidate in rrf.candidates[:RERANK_TOP_N]
        )

    def test_normal_chain_effective_top_is_reranked(self) -> None:
        rrf = _rrf(50)
        items = [_Item(index=i, score=1.0 - i / 100) for i in range(10)]
        chain = build_ranking_chain(
            rrf, query="q", rerank_items=[(item.index, item.score) for item in items]
        )
        assert len(chain.effective_top) == RERANK_TOP_N
        assert chain.effective_top[0].rerank_rank == 1
        assert chain.effective_top[0].scoring_source == "rerank"


class TestContractGuards:
    @pytest.mark.asyncio
    async def test_over_max_documents_is_structural_error(self) -> None:
        rrf = _rrf(10)
        client = _FakeRerankClient(items=[], max_documents=5)
        with pytest.raises(ValueError, match="超过 rerank 契约"):
            await run_rerank_stage(client, rrf, "q")

    def test_tie_break_follows_rrf_order(self) -> None:
        rrf = _rrf(10)
        # 三个候选同分：应按输入下标（RRF 名次）升序
        items = [(_Item(3, 0.5)), (_Item(1, 0.5)), (_Item(0, 0.5))]
        chain = build_ranking_chain(
            rrf, query="q", rerank_items=[(i.index, i.score) for i in items]
        )
        assert chain.reranked_ids[:3] == tuple(rrf.candidates[i].chunk_id for i in (0, 1, 3))

    def test_config_ref_records_versions(self) -> None:
        rrf = _rrf(10)
        chain = build_ranking_chain(
            rrf, query="q", rerank_items=[(i, 0.5) for i in range(10)], model="m"
        )
        assert chain.config_ref["rerank_top_n"] == RERANK_TOP_N
        assert chain.config_ref["deliver_top_n"] == DELIVER_TOP_N
        assert chain.config_ref["model"] == "m"
        assert chain.model == "m"


class TestMalformedClientIndices:
    """契约被破坏时不许逃逸受控降级（假客户端 / 供应商返坏响应）。

    真实 `RerankClient` 在 `client.py:328` 已做三道硬校验，所以这些用例守的是
    **本层的兜底口径**：`build_ranking_chain` 的下标过滤必须让"写回名次"和
    "reranked_ids"共用同一份结果。修复前只有写回循环 `continue`，而
    `reranked_ids` 重新索引未过滤的 ordered——负下标静默回绕到错误的候选
    （比崩掉更糟），越界下标直接 IndexError。
    """

    def test_out_of_range_index_is_dropped_not_raised(self) -> None:
        rrf = _rrf(3)
        chain = build_ranking_chain(rrf, query="q", rerank_items=[(0, 0.9), (99, 0.8)])
        assert chain.reranked_ids == (rrf.candidates[0].chunk_id,)

    def test_negative_index_does_not_wrap_around(self) -> None:
        rrf = _rrf(3)
        # -1 若被 Python 语义接受会回绕成最后一个候选，名次就错位到别人身上
        chain = build_ranking_chain(rrf, query="q", rerank_items=[(-1, 0.9), (1, 0.5)])
        assert chain.reranked_ids == (rrf.candidates[1].chunk_id,)

    def test_non_int_index_is_dropped(self) -> None:
        rrf = _rrf(3)
        chain = build_ranking_chain(rrf, query="q", rerank_items=[("0", 0.9), (2, 0.5)])  # type: ignore[list-item]
        assert chain.reranked_ids == (rrf.candidates[2].chunk_id,)

    def test_rerank_rank_matches_reranked_ids_order(self) -> None:
        rrf = _rrf(4)
        chain = build_ranking_chain(
            rrf, query="q", rerank_items=[(3, 0.1), (0, 0.9), (77, 0.95), (1, 0.5)]
        )
        # 过滤后剩 (0,0.9) 与 (1,0.5) 与 (3,0.1)：名次 1/2/3 与顺序一一对应
        assert chain.reranked_ids == tuple(rrf.candidates[i].chunk_id for i in (0, 1, 3))
        for rank, chunk_id in enumerate(chain.reranked_ids, start=1):
            item = next(one for one in chain.items if one.chunk_id == chunk_id)
            assert item.rerank_rank == rank

    def test_bool_index_is_not_a_valid_position(self) -> None:
        rrf = _rrf(3)
        chain = build_ranking_chain(rrf, query="q", rerank_items=[(True, 0.9), (2, 0.5)])
        assert chain.reranked_ids == (rrf.candidates[2].chunk_id,)

    def test_all_invalid_indices_degrade_instead_of_silent_short_delivery(self) -> None:
        """全越界时必须显式降级，不能产出"看似没跑 rerank"的成功链。

        上一轮只修了"不要崩"：过滤后 `reranked_ids=()`、`degraded=False`、
        `reason_code=None`，而 result 还报告 `returned=3, error=None`——一次
        完全失败的外调对外貌是"rerank 没配置"。响亮的 IndexError 换成了静默的
        短交付，那才是更坏的结果。
        """
        rrf = _rrf(3)
        chain = build_ranking_chain(rrf, query="q", rerank_items=[(7, 0.9), (8, 0.8), (9, 0.7)])
        assert chain.reranked_ids == ()
        assert chain.degraded is True
        assert chain.reason_code == "rerank_invalid_response"
        # 降级链的 effective_top 必须回退到原 RRF 前十（F-02），不是空
        assert len(chain.effective_top) == 3

    def test_partial_invalid_indices_degrade_and_keep_mappable_part(self) -> None:
        rrf = _rrf(4)
        chain = build_ranking_chain(
            rrf, query="q", rerank_items=[(0, 0.9), (99, 0.8), (1, 0.7), (98, 0.6)]
        )
        assert chain.reranked_ids == tuple(rrf.candidates[i].chunk_id for i in (0, 1))
        assert chain.degraded is True
        assert chain.reason_code == "rerank_invalid_response"

    @pytest.mark.asyncio
    async def test_stage_reports_error_when_indices_were_filtered(self) -> None:
        """result 层必须反映同一次降级，否则上层看到 returned==expected 就认为成功。"""
        rrf = _rrf(3)
        client = _FakeRerankClient(items=[_Item(7, 0.9), _Item(8, 0.8), _Item(9, 0.7)])
        result = await run_rerank_stage(client, rrf, "q")
        assert result.chain.degraded is True
        assert result.error is not None
        assert "越界或非法" in result.error
        assert result.returned == 0

    @pytest.mark.asyncio
    async def test_all_valid_indices_still_report_clean_success(self) -> None:
        rrf = _rrf(3)
        client = _FakeRerankClient(items=[_Item(2, 0.9), _Item(0, 0.5), _Item(1, 0.3)])
        result = await run_rerank_stage(client, rrf, "q")
        assert result.chain.degraded is False
        assert result.error is None
        assert result.returned == 3
        assert result.chain.scoring_source == "rerank"

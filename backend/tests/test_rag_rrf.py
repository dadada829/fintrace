"""P3 RRF 融合单测（v1.3 方案 §十～§十一 / F-09）：纯函数，不连库。

钉死：RRF 分计算、每路 rank 保留、去重不丢另一路命中、缺失通道贡献 0、
稳定并列按固定 key、Top-100 截断可观测、通道词汇表拒绝错名。
"""

from __future__ import annotations

import uuid

import pytest

from app.rag.rrf import (
    ALL_CHANNELS,
    DISCLOSURE_NARRATIVE,
    NARRATIVE_LEXICAL,
    NARRATIVE_VECTOR,
    RRF_K,
    TABLE_LEXICAL,
    TABLE_VECTOR,
    TOP_N,
    RankedCandidate,
    fuse_channels,
)

_A = uuid.UUID(int=1)
_B = uuid.UUID(int=2)
_C = uuid.UUID(int=3)
_D = uuid.UUID(int=4)


def _cand(chunk_id: uuid.UUID, score: float, channel: str) -> RankedCandidate:
    return RankedCandidate(chunk_id=chunk_id, text=f"t-{chunk_id}", score=score, channel=channel)


class TestRrfMath:
    def test_single_channel_scores_match_formula(self) -> None:
        result = fuse_channels({NARRATIVE_LEXICAL: [_cand(_A, 0.9, NARRATIVE_LEXICAL)]})
        assert len(result.candidates) == 1
        expected = 1.0 / (RRF_K + 1)
        assert result.candidates[0].rrf_score == pytest.approx(expected)
        assert result.candidates[0].channel_ranks == {NARRATIVE_LEXICAL: 1}
        assert result.candidates[0].channel_scores == {NARRATIVE_LEXICAL: 0.9}

    def test_cross_channel_hit_keeps_both_ranks(self) -> None:
        result = fuse_channels(
            {
                NARRATIVE_LEXICAL: [
                    _cand(_A, 0.9, NARRATIVE_LEXICAL),
                    _cand(_B, 0.5, NARRATIVE_LEXICAL),
                ],
                NARRATIVE_VECTOR: [
                    _cand(_B, 0.2, NARRATIVE_VECTOR),
                    _cand(_A, 0.4, NARRATIVE_VECTOR),
                ],
            }
        )
        # A：lex 第 1 + vec 第 2；B：lex 第 2 + vec 第 1 —— 两路命中都保留
        a = next(c for c in result.candidates if c.chunk_id == _A)
        b = next(c for c in result.candidates if c.chunk_id == _B)
        assert a.channel_ranks == {NARRATIVE_LEXICAL: 1, NARRATIVE_VECTOR: 2}
        assert b.channel_ranks == {NARRATIVE_LEXICAL: 2, NARRATIVE_VECTOR: 1}
        assert a.rrf_score == pytest.approx(1 / (RRF_K + 1) + 1 / (RRF_K + 2))
        # 两者总分相同（rank 互补）→ 并列按 chunk_id 升序，A 在前
        assert a.rrf_score == b.rrf_score
        assert [c.chunk_id for c in result.candidates] == [_A, _B]

    def test_missing_channel_contributes_zero(self) -> None:
        only = fuse_channels({NARRATIVE_LEXICAL: [_cand(_A, 0.9, NARRATIVE_LEXICAL)]})
        both = fuse_channels(
            {
                NARRATIVE_LEXICAL: [_cand(_A, 0.9, NARRATIVE_LEXICAL)],
                TABLE_VECTOR: [_cand(_A, 0.1, TABLE_VECTOR)],
            }
        )
        assert both.candidates[0].rrf_score > only.candidates[0].rrf_score
        assert only.candidates[0].channel_ranks == {NARRATIVE_LEXICAL: 1}

    def test_within_channel_dedup_keeps_first(self) -> None:
        result = fuse_channels(
            {
                NARRATIVE_LEXICAL: [
                    _cand(_A, 0.9, NARRATIVE_LEXICAL),
                    _cand(_A, 0.4, NARRATIVE_LEXICAL),
                ]
            }
        )
        assert result.per_channel_counts[NARRATIVE_LEXICAL] == 1
        assert result.candidates[0].channel_ranks[NARRATIVE_LEXICAL] == 1

    def test_unknown_channel_name_rejected(self) -> None:
        with pytest.raises(ValueError, match="未知通道"):
            fuse_channels({"narrative_semantic": [_cand(_A, 0.1, "narrative_semantic")]})


class TestTruncation:
    def test_disclosure_candidate_keeps_one_rerank_slot(self) -> None:
        result = fuse_channels(
            {
                NARRATIVE_LEXICAL: [_cand(_A, 0.9, NARRATIVE_LEXICAL)],
                NARRATIVE_VECTOR: [_cand(_A, 0.2, NARRATIVE_VECTOR)],
                DISCLOSURE_NARRATIVE: [_cand(_B, 0.5, DISCLOSURE_NARRATIVE)],
            },
            top_n=1,
        )
        assert [candidate.chunk_id for candidate in result.candidates] == [_B]
        assert result.candidates[0].channel_ranks == {DISCLOSURE_NARRATIVE: 1}
        assert result.total_before_truncation == 2
        assert result.truncated == 1

    def test_top_n_truncation_is_observable(self) -> None:
        candidates = [
            _cand(uuid.UUID(int=i), 1.0 - i / 1000, NARRATIVE_LEXICAL) for i in range(1, 6)
        ]
        result = fuse_channels({NARRATIVE_LEXICAL: candidates}, top_n=3)
        assert len(result.candidates) == 3
        assert result.total_before_truncation == 5
        assert result.truncated == 2

    def test_default_top_n_is_100(self) -> None:
        assert TOP_N == 100

    def test_under_limit_no_truncation(self) -> None:
        result = fuse_channels({NARRATIVE_LEXICAL: [_cand(_A, 0.5, NARRATIVE_LEXICAL)]}, top_n=10)
        assert result.truncated == 0
        assert result.total_before_truncation == 1


class TestDeterminism:
    def test_order_independent_of_input_mapping(self) -> None:
        # 通道内部顺序 = 该路排名（不得动）；要换的只是映射（dict）键序
        first = fuse_channels(
            {
                NARRATIVE_LEXICAL: [
                    _cand(_A, 0.9, NARRATIVE_LEXICAL),
                    _cand(_B, 0.8, NARRATIVE_LEXICAL),
                ],
                TABLE_LEXICAL: [_cand(_B, 0.7, TABLE_LEXICAL), _cand(_C, 0.6, TABLE_LEXICAL)],
            }
        )
        second = fuse_channels(
            {
                TABLE_LEXICAL: [_cand(_B, 0.7, TABLE_LEXICAL), _cand(_C, 0.6, TABLE_LEXICAL)],
                NARRATIVE_LEXICAL: [
                    _cand(_A, 0.9, NARRATIVE_LEXICAL),
                    _cand(_B, 0.8, NARRATIVE_LEXICAL),
                ],
            }
        )
        assert [c.chunk_id for c in first.candidates] == [c.chunk_id for c in second.candidates]

    def test_vocabulary_is_frozen(self) -> None:
        assert set(ALL_CHANNELS) == {
            NARRATIVE_LEXICAL,
            TABLE_LEXICAL,
            NARRATIVE_VECTOR,
            "table_vector",
        }


class TestInputValidation:
    def test_empty_channels_returns_empty(self) -> None:
        result = fuse_channels({})
        assert result.candidates == ()
        assert result.per_channel_counts == {}

    def test_bad_k_and_top_n_rejected(self) -> None:
        with pytest.raises(ValueError, match="k"):
            fuse_channels({}, k=0)
        with pytest.raises(ValueError, match="top_n"):
            fuse_channels({}, top_n=0)

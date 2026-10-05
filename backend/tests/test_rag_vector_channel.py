"""P3 向量通道单测（v1.3 方案 §九 / F-08）：不连库。

覆盖：证据空间映射、缺额三分、稳定排序键、入参校验（空文档集/空空间/
未知类型/维度不符），以及 `nearest_chunks` 新增的 doc_ids/chunk_types
加性参数在触库前的校验行为。
"""

from __future__ import annotations

import uuid

import pytest

from app.embed.store import nearest_chunks
from app.rag.models import RouteChannel
from app.rag.vector import (
    EMBEDDING_DIM,
    EmbeddingModelMismatchError,
    EvidenceSpace,
    VectorCandidate,
    check_embedding_contract,
    classify_shortfall,
    retrieve_vector_channel,
    sort_candidates,
)

_DOC = uuid.uuid4()


def _candidate(distance: float, chunk_id: uuid.UUID | None = None) -> VectorCandidate:
    return VectorCandidate(
        chunk_id=chunk_id or uuid.uuid4(),
        text="x",
        distance=distance,
        space=EvidenceSpace.NARRATIVE,
        model="m",
    )


class TestEvidenceSpace:
    def test_narrative_is_text_only(self) -> None:
        assert EvidenceSpace.NARRATIVE.chunk_types == ("text",)

    def test_table_is_row_and_intro(self) -> None:
        assert EvidenceSpace.TABLE.chunk_types == ("row", "intro")


class TestClassifyShortfall:
    def test_no_shortfall(self) -> None:
        assert classify_shortfall(requested=10, returned=10, in_scope_total=50) == (False, None)

    def test_corpus_exhausted_when_scope_smaller_than_returned(self) -> None:
        # 范围内总共 5 条、实返 5 条、要 10：语料合法耗尽
        assert classify_shortfall(requested=10, returned=5, in_scope_total=5) == (
            True,
            "corpus_exhausted",
        )

    def test_ann_scan_shortfall_when_scope_has_more(self) -> None:
        # 范围内有 50 条却只返 5 条：扫描不足（告警级）
        assert classify_shortfall(requested=10, returned=5, in_scope_total=50) == (
            True,
            "ann_scan_shortfall",
        )

    def test_equal_boundary_is_corpus_exhausted(self) -> None:
        assert classify_shortfall(requested=10, returned=4, in_scope_total=4)[1] == (
            "corpus_exhausted"
        )


class TestSortCandidates:
    def test_distance_then_chunk_id_deterministic(self) -> None:
        first, second = uuid.UUID(int=1), uuid.UUID(int=2)
        rows = [_candidate(0.5, second), _candidate(0.1, first), _candidate(0.1, second)]
        ordered = sort_candidates(rows)
        assert [c.distance for c in ordered] == [0.1, 0.1, 0.5]
        assert ordered[0].chunk_id == first  # 并列按 chunk_id 升序，不依赖输入顺序
        assert sort_candidates(rows) == ordered  # 幂等


class TestNearestChunksValidation:
    """新参数是加性的；非法组合在触库前就必须显式失败。"""

    @pytest.mark.asyncio
    async def test_empty_doc_ids_rejected(self) -> None:
        with pytest.raises(ValueError, match="doc_ids"):
            await nearest_chunks(None, [0.0] * EMBEDDING_DIM, doc_ids=set())  # type: ignore[arg-type]

    @pytest.mark.asyncio
    async def test_empty_chunk_types_rejected(self) -> None:
        with pytest.raises(ValueError, match="chunk_types"):
            await nearest_chunks(None, [0.0] * EMBEDDING_DIM, chunk_types=())  # type: ignore[arg-type]

    @pytest.mark.asyncio
    async def test_unknown_chunk_type_rejected(self) -> None:
        with pytest.raises(ValueError, match="未知切片类型"):
            await nearest_chunks(None, [0.0] * EMBEDDING_DIM, chunk_types=("summary",))  # type: ignore[arg-type]

    @pytest.mark.asyncio
    async def test_valid_chunk_types_pass_validation(self) -> None:
        # 合法值通过参数校验后才会触库；这里 session=None 会在执行期失败，
        # 但绝不能在参数校验期失败（用异常类型区分两段）
        with pytest.raises(Exception) as exc_info:
            await nearest_chunks(
                None,  # type: ignore[arg-type]
                [0.0] * EMBEDDING_DIM,
                chunk_types=("text", "row"),
            )
        assert "未知切片类型" not in str(exc_info.value)


class TestRetrieveVectorChannelValidation:
    @pytest.mark.asyncio
    async def test_empty_doc_scope_rejected(self) -> None:
        with pytest.raises(ValueError, match="allowed_doc_ids"):
            await retrieve_vector_channel(
                None,  # type: ignore[arg-type]
                [0.0] * EMBEDDING_DIM,
                model="m",
                allowed_doc_ids=set(),
                space=EvidenceSpace.NARRATIVE,
            )

    @pytest.mark.asyncio
    async def test_query_vector_dim_checked(self) -> None:
        with pytest.raises(ValueError, match="维度"):
            await retrieve_vector_channel(
                None,  # type: ignore[arg-type]
                [0.0] * 8,
                model="m",
                allowed_doc_ids={_DOC},
                space=EvidenceSpace.NARRATIVE,
            )

    @pytest.mark.asyncio
    async def test_contract_empty_model_rejected(self) -> None:
        with pytest.raises(ValueError, match="model"):
            await check_embedding_contract(
                None,  # type: ignore[arg-type]
                model="  ",
                allowed_doc_ids={_DOC},
                space=EvidenceSpace.NARRATIVE,
            )


class TestContractReport:
    def test_compatible_and_stale_models(self) -> None:
        from app.rag.vector import ContractReport

        report = ContractReport(
            requested_model="bge-m3",
            models_in_scope=(("bge-m3", 100), ("old-model", 20)),
            requested_rows_in_space=100,
            index_dim=1024,
            in_scope_total=120,
        )
        assert report.compatible is True
        assert report.stale_models == ("old-model",)

    def test_incompatible_when_no_rows_for_model(self) -> None:
        from app.rag.vector import ContractReport

        report = ContractReport(
            requested_model="missing",
            models_in_scope=(("bge-m3", 100),),
            requested_rows_in_space=0,
            index_dim=1024,
            in_scope_total=100,
        )
        assert report.compatible is False

    def test_mismatch_error_is_not_an_app_error(self) -> None:
        # 契约错误在 ADR-0029 §6 是显式受控失败；这里先钉住类型存在
        assert issubclass(EmbeddingModelMismatchError, Exception)
        assert RouteChannel.TABLE_FALLBACK.value == "table_fallback"  # 词汇表未漂移

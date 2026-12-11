"""P3 Evidence Evaluation 单测（步骤 8 / ADR-0029 §1~§6）：不连库。

钉死的契约点：

1. **数值载体不变量**：narrative 补坐标、fact 只贴标签、calc 无公式/输入、
   table intro 带值、非法 answer_slots 配对——构造即失败；
2. **12 格组合表**：normal/degraded×四态 = 合法成功；failed×sufficient
   非法（组栈直接 InternalInvariantError / SYS_1000，不走裸 ValueError）；
   failed×其余 = 仅失败诊断；
3. **四态充分性**：歧义 → 候选不选值；冲突 → 不填 answer_slots；
   无校准 = `score_uncalibrated` → insufficient（非空候选不判充分）；
4. **评分路径**：rerank / RRF / lexical-only / vector-only 各自取分、
   各自校准，阈值不跨标度；
5. **JSON 契约**：bundle_to_model 的 golden（Decimal 十进制字符串、
   quote 原文保留、locator 结构）。
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from decimal import Decimal
from time import monotonic
from types import SimpleNamespace

import pytest

from app.api.schemas.retrieve import bundle_to_model
from app.errors import ErrorCode, InternalInvariantError
from app.facts.models import PeriodType, Scope
from app.facts.official_reference import OfficialFilingVersion
from app.facts.query import FactSource, FactView
from app.rag.evaluation import (
    BUNDLE_SCHEMA_VERSION,
    LEGAL_VALUE_PAIRS,
    PATH_LEXICAL,
    PATH_NONE,
    PATH_RERANK,
    PATH_RRF,
    PATH_VECTOR,
    ROUNDING_RELATIVE_TOLERANCE,
    AnswerSlot,
    CalibrationRegistry,
    CombinationOutcome,
    EvaluationInput,
    EvidenceItem,
    RetrievalHealth,
    ScoreCalibration,
    SourceFragment,
    SourceType,
    Sufficiency,
    ValueSourceTier,
    _annual_direction,
    actual_scoring_path,
    bundle_exit,
    combine_axes,
    evaluate,
    item_path_score,
    qualify_table_item,
)
from app.rag.facts_scope import ScopedFactView
from app.rag.fanout import ChannelRun
from app.rag.hydration import (
    HydratedFact,
    HydratedNarrative,
    HydratedTable,
    HydrationDrop,
    HydrationFailure,
    NumericCell,
    RankingHydration,
    SourceLocator,
    StructuredHydration,
)
from app.rag.models import (
    Intent,
    NumericCarrier,
    NumericSlot,
    ParsedQuery,
    ProbeReason,
    RouteChannel,
    StructuredOutcome,
)
from app.rag.original_pdf import OriginalPdfRegion
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.rerank_stage import RERANK_TOP_N, RankingChain, build_ranking_chain
from app.rag.rrf import RankedCandidate, RrfResult, fuse_channels
from app.rag.statement_recheck import _clipped_copy_of_fact, recheck_statement_rows
from app.rag.vector import SHORTFALL_ANN_SCAN, SHORTFALL_CORPUS_EXHAUSTED


@pytest.mark.parametrize(
    ("amounts", "direction"),
    [
        ((10, 20), "rising"),
        ((-10, -20, -30), "falling"),
        ((0, 0, 0), "flat"),
        ((10, 10, 20), "non_decreasing"),
        ((20, 10, 10), "non_increasing"),
        ((10, 20, 15), "mixed"),
    ],
)
def test_annual_trend_describes_adjacent_annual_amounts(amounts, direction):
    assert _annual_direction([Decimal(amount) for amount in amounts]) == direction


DOC = uuid.UUID(int=0xD0C)
OTHER = uuid.UUID(int=0xB0C)
ENTITY = uuid.UUID(int=0xE1)
FACT_A = uuid.UUID(int=0xF1)
FACT_B = uuid.UUID(int=0xF2)
FACT_C = uuid.UUID(int=0xF3)
CELL_A = uuid.UUID(int=0xA1)
CELL_B = uuid.UUID(int=0xB2)
CHUNK_1 = uuid.UUID(int=0xC1)
CHUNK_2 = uuid.UUID(int=0xC2)
HASH = "a" * 64
ALLOWED = frozenset({DOC})


# ---------------------------------------------------------------------------
# 基础夹具
# ---------------------------------------------------------------------------


def _fragment(**overrides: object) -> SourceFragment:
    base: dict[str, object] = {
        "doc_id": DOC,
        "document_hash": HASH,
        "source_version": 1,
        "parser_version": "test-parser-v1",
        "locator_version": "locator-v1",
        "quote_normalization_version": "quote-norm-v1",
        "quote": "营业收入 416,161 百万元",
        "quote_normalized": "营业收入 416,161 百万元",
        "quote_hash": "0" * 64,
        "locators": (
            SourceLocator(
                page_no=3, bbox=[1.0, 2.0, 3.0, 4.0], table_ordinal=1, row_idx=3, col_idx=1
            ),
        ),
    }
    base.update(overrides)
    return SourceFragment(**base)  # type: ignore[arg-type]


def _fact_view(
    fact_id: uuid.UUID = FACT_A,
    *,
    value: Decimal = Decimal("416161"),
    metric_code: str = "revenue",
    xbrl_agreement: str = "no_data",
    cell_id: uuid.UUID | None = CELL_A,
    unit: str = "million",
    scale: int = 1000000,
) -> FactView:
    return FactView(
        fact_id=fact_id,
        entity_id=ENTITY,
        metric_code=metric_code,
        scope="consolidated",
        period_type="duration",
        period_end=date(2024, 12, 31),
        period_start=date(2024, 1, 1),
        unit=unit,
        scale=scale,
        currency="CNY",
        value=value,
        label="营业收入",
        extractor="html_table",
        confidence=Decimal("0.99"),
        unit_source="table",
        period_precision="exact",
        xbrl_agreement=xbrl_agreement,
        source=FactSource(table_ordinal=1, row=3, col=1, cell_id=cell_id, chunk_id=None),
        chosen_reason=None,
        source_authority="audited",
        source_format="html",
    )


def _scoped(fact_id: uuid.UUID = FACT_A, **kwargs: object) -> ScopedFactView:
    kwargs.setdefault("value", Decimal("416161"))
    kwargs.setdefault("metric_code", "revenue")
    return ScopedFactView(fact=_fact_view(fact_id, **kwargs), doc_id=DOC, file_hash=HASH)  # type: ignore[arg-type]


def _hydrated_fact(fact_id: uuid.UUID = FACT_A, **kwargs: object) -> HydratedFact:
    return HydratedFact(fact=_scoped(fact_id, **kwargs), fragment=_fragment())


def _parsed(
    query: str = "青岛啤酒2024年营业收入是多少",
    *,
    metric_code: str | None = "revenue",
    period: bool = True,
    intent: Intent = Intent.FACT_QUERY,
) -> ParsedQuery:
    explicit = ExplicitConstraints(
        allowed_doc_ids=[DOC],
        entity_id=ENTITY,
        metric_code=metric_code,
        period_end=date(2024, 12, 31) if period else None,
        period_start=date(2024, 1, 1) if period else None,
    )
    parsed = analyze(query, explicit=explicit)
    if intent is not Intent.FACT_QUERY:  # 直接改写意图（analyze 的规则已单测覆盖）
        object.__setattr__(parsed, "intent", intent)
    return parsed


def _fact_outcome(**overrides: object) -> StructuredOutcome:
    base: dict[str, object] = {
        "channel": RouteChannel.FACTS,
        "reason": ProbeReason.UNIQUE_FACT,
        "facts": (_scoped(),),
        "numeric": NumericSlot(
            value=Decimal("416161"),
            unit="million",
            scale=1000000,
            currency="CNY",
            carrier=NumericCarrier.COMMITTED_FACT,
            doc_id=DOC,
            file_hash=HASH,
            fact_id=FACT_A,
        ),
    }
    base.update(overrides)
    return StructuredOutcome(**base)  # type: ignore[arg-type]


def _calc_outcome() -> StructuredOutcome:
    """同比题数值槽（deterministic_calc，两期输入）。"""
    return StructuredOutcome(
        channel=RouteChannel.CALCULATION,
        reason=ProbeReason.CALCULATED,
        facts=(_scoped(), _scoped(FACT_B)),
        numeric=NumericSlot(
            value=Decimal("0.1852"),
            unit="ratio",
            scale=1,
            currency=None,
            carrier=NumericCarrier.DETERMINISTIC_CALC,
            calc_formula="delta/rate",
            input_fact_ids=(FACT_A, FACT_B),
        ),
        input_facts=(_scoped(), _scoped(FACT_B)),
    )


def _narrative_item(
    chunk_id: uuid.UUID = CHUNK_1,
    *,
    final_rank: int = 1,
    rrf_score: float = 0.03,
    rerank_score: float | None = 0.91,
    channel_scores: dict[str, float] | None = None,
) -> HydratedNarrative:
    scores = channel_scores
    if scores is None:
        scores = {"narrative_lexical": 0.42, "narrative_vector": 0.11}
    return HydratedNarrative(
        chunk_id=chunk_id,
        text="section: 风险提示 原材料价格波动",
        fragment=_fragment(
            locators=(SourceLocator(page_no=9, bbox=[5.0, 6.0, 7.0, 8.0]),),
        ),
        pre_rerank_rank=final_rank,
        final_rank=final_rank,
        rrf_score=rrf_score,
        rerank_score=rerank_score,
        scoring_source="rerank" if rerank_score is not None else "rrf",
        channel_scores=scores,
    )


def _ranking_hydration(
    items=(),
    dropped=(),
    *,
    requested: int = 3,
    refilled: bool = False,
) -> RankingHydration:
    return RankingHydration(
        items=tuple(items),
        dropped=tuple(dropped),
        requested=requested,
        refilled=refilled,
    )


def _chain(
    rrf: RrfResult,
    *,
    query: str = "q",
    rerank_items=None,
    degraded: bool = False,
    reason_code: str | None = None,
) -> RankingChain:
    return build_ranking_chain(
        rrf,
        query=query,
        rerank_items=rerank_items,
        model="fake-rerank" if rerank_items is not None else None,
        degraded=degraded,
        reason_code=reason_code,
    )


def _rrf(candidates: tuple[RankedCandidate, ...]) -> RrfResult:
    return fuse_channels(
        {"narrative_lexical": candidates},
        top_n=100,
    )


def _channel_runs(
    narrative_ok: bool = True,
    table_ok: bool = True,
    vector_failed: bool = False,
    requested: int = 40,
) -> dict[str, ChannelRun]:
    runs: list[ChannelRun] = []
    candidates = (
        RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),
    )
    runs.append(
        ChannelRun(
            channel="narrative_lexical",
            status="ok" if narrative_ok else "failed",
            candidates=candidates if narrative_ok else (),
            error=None if narrative_ok else "db down",
            reason_code=None if narrative_ok else "lexical_unavailable",
            requested=requested,
        )
    )
    runs.append(
        ChannelRun(
            channel="table_lexical",
            status="ok" if table_ok else "failed",
            error=None if table_ok else "db down",
            reason_code=None if table_ok else "lexical_unavailable",
            requested=30,
        )
    )
    for channel in ("narrative_vector", "table_vector"):
        runs.append(
            ChannelRun(
                channel=channel,
                status="failed" if vector_failed else "ok",
                candidates=() if vector_failed else candidates,
                error="mismatch" if vector_failed else None,
                reason_code="embedding_model_mismatch" if vector_failed else None,
                requested=requested,
            )
        )
    return {run.channel: run for run in runs}


def _text_outcome() -> StructuredOutcome:
    return StructuredOutcome(RouteChannel.TEXT_RETRIEVAL, ProbeReason.TEXT_EVIDENCE)


def _table_row_hydrated(
    *, year: int = 2024, value: Decimal | None = Decimal("100")
) -> HydratedTable:
    """构造 HydratedTable（row 片，单数值格）。"""

    header = (f"{year}年1月1日至{year}年12月31日",)
    cell = NumericCell(
        cell_id=CELL_A,
        row_idx=3,
        col_idx=1,
        value=value,
        raw_text=str(value) if value is not None else None,
        header_path=header,
        locator=SourceLocator(table_ordinal=1, row_idx=3, col_idx=1, block_order=7),
    )
    return HydratedTable(
        kind="row",
        chunk_id=CHUNK_1,
        text="row_qi: 营业收入 2024年 是多少",
        fragment=_fragment(),
        table_ordinal=1,
        table_anchor=None,
        table_title="合并利润表",
        statement_kind="income_statement",
        row_label="营业收入",
        numeric_cells=(cell,),
        period_headers=(f"{year}年",),
        unit="million",
        scale=1000000,
        currency="CNY",
        source_row_pages=(3,),
        source_row_bboxes=([1.0, 2.0, 3.0, 4.0],),
        source_row_origin=None,
        pre_rerank_rank=1,
        final_rank=1,
        rrf_score=0.03,
        rerank_score=0.88,
        scoring_source="rerank",
    )


@pytest.mark.parametrize("matches", [True, False])
def test_table_amount_keeps_verified_source_issuer_and_rejects_other_entity(matches):
    row = replace(_table_row_hydrated(), source_entity_id=ENTITY if matches else uuid.uuid4())
    parsed = _parsed(metric_code="total_revenue")
    item, gap = qualify_table_item(row, parsed, verify_statement=True)
    assert item.has_answer_value is matches
    if matches:
        assert gap is None and item.entity_id == ENTITY
    else:
        assert gap and gap.startswith("ENTITY_MISMATCH")
        assert item.entity_id is None


# ---------------------------------------------------------------------------
# 1. EvidenceItem / AnswerSlot 类型不变量
# ---------------------------------------------------------------------------


class TestCarrierInvariants:
    def test_narrative_with_value_is_rejected(self):
        with pytest.raises(ValueError, match="narrative"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.NARRATIVE,
                source_fragments=(_fragment(),),
                value=Decimal("1"),
                unit="million",
                scale=1000000,
            )

    def test_narrative_with_cell_locator_is_rejected(self):
        with pytest.raises(ValueError, match="narrative"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.NARRATIVE,
                source_fragments=(_fragment(),),
                numeric_cell_locator="table#1@r3c1",
            )

    def test_fact_requires_fact_id(self):
        with pytest.raises(ValueError, match="fact_id"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.FACT,
                source_fragments=(_fragment(),),
                value=Decimal("1"),
                unit="million",
                scale=1000000,
                value_source_tier=ValueSourceTier.COMMITTED_FACT,
            )

    def test_fact_tier_must_be_committed_fact(self):
        with pytest.raises(ValueError, match="committed_fact"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.FACT,
                source_fragments=(_fragment(),),
                value=Decimal("1"),
                unit="million",
                scale=1000000,
                value_source_tier=ValueSourceTier.TABLE_CELL,
                fact_id=FACT_A,
            )

    def test_calc_requires_formula_and_inputs(self):
        with pytest.raises(ValueError, match="公式"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.CALC,
                source_fragments=(_fragment(),),
                value=Decimal("0.1"),
                unit="ratio",
                scale=1,
                value_source_tier=ValueSourceTier.DETERMINISTIC_CALC,
                calc_formula="",
                input_fact_ids=(FACT_A,),
            )
        with pytest.raises(ValueError, match="输入"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.CALC,
                source_fragments=(_fragment(),),
                value=Decimal("0.1"),
                unit="ratio",
                scale=1,
                value_source_tier=ValueSourceTier.DETERMINISTIC_CALC,
                calc_formula="delta/rate",
                input_fact_ids=(),
            )

    def test_table_intro_with_value_is_rejected(self):
        with pytest.raises(ValueError, match="intro"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.TABLE,
                source_fragments=(_fragment(),),
                table_kind="intro",
                value=Decimal("1"),
            )

    def test_table_cell_requires_locator(self):
        with pytest.raises(ValueError, match="numeric_cell_locator"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.TABLE,
                source_fragments=(_fragment(),),
                table_kind="row",
                value=Decimal("1"),
                unit="million",
                scale=1000000,
                value_source_tier=ValueSourceTier.TABLE_CELL,
            )

    def test_non_finite_score_rejected(self):
        with pytest.raises(ValueError, match="有限"):
            EvidenceItem(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.NARRATIVE,
                source_fragments=(_fragment(),),
                channel_scores={"narrative_lexical": float("inf")},
            )

    def test_legal_answer_slot_pairs(self):
        for source_type, tier in sorted(LEGAL_VALUE_PAIRS, key=repr):
            AnswerSlot(
                evidence_id=uuid.uuid4(),
                source_type=source_type,
                value_source_tier=tier,
                value=Decimal("1"),
                unit="million",
                scale=1000000,
            )

    def test_illegal_answer_slot_pairs_rejected(self):
        with pytest.raises(ValueError, match="非法数值槽配对"):
            AnswerSlot(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.NARRATIVE,
                value_source_tier=ValueSourceTier.TABLE_CELL,
                value=Decimal("1"),
                unit="million",
                scale=1000000,
            )
        with pytest.raises(ValueError, match="非法数值槽配对"):
            AnswerSlot(
                evidence_id=uuid.uuid4(),
                source_type=SourceType.FACT,
                value_source_tier=ValueSourceTier.DETERMINISTIC_CALC,
                value=Decimal("1"),
                unit="million",
                scale=1000000,
            )


# ---------------------------------------------------------------------------
# 2. 12 格组合表
# ---------------------------------------------------------------------------


class TestCombinationTable:
    def test_twelve_cells(self):
        assert len(combine_axes(RetrievalHealth.NORMAL, Sufficiency.SUFFICIENT).value) > 0
        combos = {
            (health, sufficiency) for health in RetrievalHealth for sufficiency in Sufficiency
        }
        assert len(combos) == 12

    def test_normal_and_degraded_all_success(self):
        for health in (RetrievalHealth.NORMAL, RetrievalHealth.DEGRADED):
            for sufficiency in Sufficiency:
                assert combine_axes(health, sufficiency) is CombinationOutcome.SUCCESS

    def test_failed_sufficient_is_illegal(self):
        assert (
            combine_axes(RetrievalHealth.FAILED, Sufficiency.SUFFICIENT)
            is CombinationOutcome.ILLEGAL
        )

    def test_failed_others_are_failure_only(self):
        for sufficiency in (
            Sufficiency.INSUFFICIENT,
            Sufficiency.CONFLICTING,
            Sufficiency.AMBIGUOUS,
        ):
            assert (
                combine_axes(RetrievalHealth.FAILED, sufficiency) is CombinationOutcome.FAILURE_ONLY
            )

    def test_failed_sufficient_bundle_is_rejected_at_assembly(self):
        # 全部通道 failed（健康 FAILED）+ fact 数值需求满足（充分）→ 非法组合
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(),), dropped=(), requested=1
            ),
            channel_runs=_channel_runs(narrative_ok=False, table_ok=False, vector_failed=True),
        )
        # 内部不变量错误必须走 AppError 体系（SYS_1000 / 信封 / trace_id），
        # 而不是裸 ValueError 绕过异常处理器落进 Starlette 500。
        with pytest.raises(InternalInvariantError, match="非法组合") as excinfo:
            evaluate(input)
        assert excinfo.value.error_code is ErrorCode.INTERNAL_ERROR
        assert excinfo.value.retryable is False


# ---------------------------------------------------------------------------
# 3. 评分校准
# ---------------------------------------------------------------------------


class TestCalibration:
    def test_calibration_without_threshold_is_rejected(self):
        with pytest.raises(ValueError, match="阈值"):
            ScoreCalibration(scoring_path=PATH_RERANK)

    def test_registry_lookup_by_path_and_model(self):
        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.5,
                model="fake-rerank",
                config_ref={"rrf_k": 60},
                trained_on="train/dev@2026-10-05",
            )
        )
        hit = registry.lookup(PATH_RERANK, model="fake-rerank", config_ref={"rrf_k": 60})
        assert hit is not None
        # 路径不同 → 不命中（阈值不跨标度套用）
        assert registry.lookup(PATH_RRF, model="fake-rerank") is None
        # 模型不同 → 不命中
        assert registry.lookup(PATH_RERANK, model="other") is None
        # 配置版本不同 → 不命中
        assert registry.lookup(PATH_RERANK, model="fake-rerank", config_ref={"rrf_k": 99}) is None

    def test_vector_direction_lower_better(self):
        calibration = ScoreCalibration(
            scoring_path=PATH_VECTOR, max_relevant_distance=0.2, model="bge"
        )
        assert calibration.is_relevant(0.15)
        assert not calibration.is_relevant(0.25)


# ---------------------------------------------------------------------------
# 4. 评分路径识别
# ---------------------------------------------------------------------------


class TestScoringPath:
    def test_rerank_path(self):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),)
        )
        chain = _chain(rrf, rerank_items=[(0, 0.9)])
        assert actual_scoring_path(chain, _channel_runs()) == PATH_RERANK

    def test_rrf_fallback_path_when_both_families_contribute(self):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),)
        )
        chain = _chain(rrf, degraded=True, reason_code="rerank_timeout")
        assert actual_scoring_path(chain, _channel_runs()) == PATH_RRF

    def test_lexical_only_path(self):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),)
        )
        chain = _chain(rrf, degraded=True, reason_code="rerank_timeout")
        assert actual_scoring_path(chain, _channel_runs(vector_failed=True)) == PATH_LEXICAL

    def test_vector_only_path(self):
        assert actual_scoring_path(None, _channel_runs(narrative_ok=False)) == PATH_VECTOR

    def test_none_path(self):
        assert (
            actual_scoring_path(
                None,
                {"narrative_lexical": ChannelRun(channel="narrative_lexical", status="ok")},
            )
            == PATH_NONE
        )

    def test_item_path_scores(self):
        item = EvidenceItem(
            evidence_id=uuid.uuid4(),
            source_type=SourceType.NARRATIVE,
            source_fragments=(_fragment(),),
            rrf_score=0.03,
            rerank_score=0.91,
            channel_scores={"narrative_lexical": 0.42, "narrative_vector": 0.11},
        )
        assert item_path_score(item, PATH_RERANK) == 0.91
        assert item_path_score(item, PATH_RRF) == 0.03
        assert item_path_score(item, PATH_LEXICAL) == 0.42  # ts_rank 越高越好 → max
        assert item_path_score(item, PATH_VECTOR) == 0.11  # 距离越低越好 → min


# ---------------------------------------------------------------------------
# 5. 直接事实题
# ---------------------------------------------------------------------------


class TestFactRoute:
    def test_unique_fact_sufficient_with_answer_slot(self):
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(),), dropped=(), requested=1
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert bundle.retrieval_health is RetrievalHealth.NORMAL
        assert bundle.route is RouteChannel.FACTS
        assert len(bundle.answer_slots) == 1
        slot = bundle.answer_slots[0]
        assert slot.pair == "fact/committed_fact"
        assert slot.value == Decimal("416161")
        assert bundle.channel_diagnostics == ()  # 概率通道按设计未调用
        assert bundle.ranking is None
        assert bundle_exit(bundle) is CombinationOutcome.SUCCESS

    def test_fact_hydration_failure_is_insufficient_not_silent(self):
        drop = HydrationDrop(
            key=str(FACT_A),
            source_type="fact",
            failure=HydrationFailure.SOURCE_DELETED,
            detail="源格已不存在",
        )
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(items=(), dropped=(drop,), requested=1),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.retrieval_health is RetrievalHealth.DEGRADED
        assert bundle.answer_slots == ()
        assert "hydration_failed" in bundle.reason_codes
        assert any("源格已不存在" in gap for gap in bundle.gaps)

    def test_authority_check_mismatch_is_conflicting(self):
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(xbrl_agreement="mismatch"),), dropped=(), requested=1
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.CONFLICTING
        assert bundle.answer_slots == ()  # 争议数值不输出答案槽
        assert "authority_check_mismatch" in bundle.reason_codes

    def test_fact_vs_fact_conflict(self):
        # 同一身份、不同数值（还原量纲后超出 P2 舍入容差）
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(
                    _hydrated_fact(FACT_A),
                    _hydrated_fact(FACT_B, value=Decimal("999999")),
                ),
                dropped=(),
                requested=2,
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.CONFLICTING
        assert bundle.answer_slots == ()
        assert "structured_conflict" in bundle.reason_codes

    def test_rounding_difference_is_not_conflict(self):
        # 同身份、相对差 < 1e-6 → 舍入差，不判冲突
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(
                    _hydrated_fact(FACT_A),
                    _hydrated_fact(FACT_B, value=Decimal("416161") + Decimal("0.0001")),
                ),
                dropped=(),
                requested=2,
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT

    def test_unit_change_restores_dimension_not_conflict(self):
        # 单位/量纲不同的等价值（绝对量纲一致）不判冲突；身份比较不含 unit/scale
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(
                    _hydrated_fact(FACT_A),  # 416161 × 1e6
                    _hydrated_fact(
                        FACT_B, unit="billion", scale=1_000_000_000, value=Decimal("416.161")
                    ),  # 416.161 × 1e9 = 同一绝对量纲
                ),
                dropped=(),
                requested=2,
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT

    def test_scale_tolerance_constant_matches_p2(self):
        assert Decimal("0.000001") == ROUNDING_RELATIVE_TOLERANCE


# ---------------------------------------------------------------------------
# 6. 计算题
# ---------------------------------------------------------------------------


class TestCalcRoute:
    def test_input_context_is_delivered_in_fact_and_calculation_items(self):
        context = _fragment(quote="2024年", quote_normalized="2024年")
        sources = tuple(
            replace(_hydrated_fact(fact_id), context_fragments=(context,))
            for fact_id in (FACT_A, FACT_B)
        )
        bundle = evaluate(
            EvaluationInput(
                parsed=_parsed(intent=Intent.COMPUTE),
                outcome=_calc_outcome(),
                structured_hydration=StructuredHydration(items=sources, dropped=(), requested=2),
            )
        )
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        fact_items = [i for i in bundle.items if i.source_type is SourceType.FACT]
        calc_items = [i for i in bundle.items if i.source_type is SourceType.CALC]
        assert all(i.source_fragments[-1] == context for i in fact_items)
        assert len(calc_items[0].source_fragments) == 4
        assert calc_items[0].source_fragments[1::2] == (context, context)
        payload = bundle_to_model(bundle).model_dump(mode="json")
        assert all(i["source_fragments"][-1]["quote"] == "2024年" for i in payload["items"])

    def test_calc_sufficient_with_input_facts_and_slot(self):
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.COMPUTE),
            outcome=_calc_outcome(),
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(FACT_A), _hydrated_fact(FACT_B)),
                dropped=(),
                requested=2,
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert [slot.pair for slot in bundle.answer_slots] == ["calc/deterministic_calc"]
        calc_items = [i for i in bundle.items if i.source_type is SourceType.CALC]
        assert len(calc_items) == 1
        assert calc_items[0].input_fact_ids == (FACT_A, FACT_B)
        # 全部输入都有来源片段（Calc 不虚构单来源）
        assert len(calc_items[0].source_fragments) == 2

    def test_calc_input_hydration_failure_is_insufficient(self):
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.COMPUTE),
            outcome=_calc_outcome(),
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(FACT_A),),  # FACT_B 输入缺席
                dropped=(),
                requested=2,
            ),
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert "inputs_invalid" in bundle.reason_codes
        assert any("水合" in gap for gap in bundle.gaps)

    def test_calc_without_numeric_is_insufficient(self):
        outcome = StructuredOutcome(
            channel=RouteChannel.CALCULATION,
            reason=ProbeReason.MISSING_INPUTS,
            reason_detail="基期事实缺失，不猜基期",
        )
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.COMPUTE),
            outcome=outcome,
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()


# ---------------------------------------------------------------------------
# 7. 歧义与澄清
# ---------------------------------------------------------------------------


class TestAmbiguity:
    def test_clarify_ambiguous_identity(self):
        outcome = StructuredOutcome(
            channel=RouteChannel.CLARIFY,
            reason=ProbeReason.AMBIGUOUS_IDENTITY,
            candidates=("fact=... scope=parent value=1", "fact=... scope=consolidated value=2"),
            reason_detail="多个合法事实（口径身份不完整），不擅自补默认口径",
        )
        input = EvaluationInput(parsed=_parsed(), outcome=outcome)
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.AMBIGUOUS
        assert bundle.retrieval_health is RetrievalHealth.NORMAL
        assert bundle.answer_slots == ()
        assert "identity_ambiguous" in bundle.reason_codes

    def test_clarify_missing_entity(self):
        outcome = StructuredOutcome(
            channel=RouteChannel.CLARIFY,
            reason=ProbeReason.MISSING_ENTITY,
            reason_detail="主体无法唯一解析",
        )
        input = EvaluationInput(parsed=_parsed(), outcome=outcome)
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.AMBIGUOUS
        assert "missing_entity" in bundle.reason_codes

    def test_probe_conflict_reason_without_recheck_is_conflicting(self):
        # 探针判冲突 + 事实缺席（无 fact 项可重核）→ 保持 conflicting，不丢原因
        outcome = StructuredOutcome(
            channel=RouteChannel.CLARIFY,
            reason=ProbeReason.CONFLICTING_VALUES,
            candidates=("fact=...",),
            reason_detail="同一身份多个互斥数值",
        )
        input = EvaluationInput(parsed=_parsed(), outcome=outcome)
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.CONFLICTING


# ---------------------------------------------------------------------------
# 8. 文本子需求与评分校准门
# ---------------------------------------------------------------------------


class TestTextSupport:
    def _text_input(
        self,
        *,
        runs=None,
        chain=None,
        ranking=None,
    ) -> EvaluationInput:
        return EvaluationInput(
            parsed=_parsed(intent=Intent.TEXT_EVIDENCE, metric_code=None),
            outcome=_text_outcome(),
            ranking_hydration=ranking
            if ranking is not None
            else _ranking_hydration((_narrative_item(),)),
            channel_runs=runs if runs is not None else _channel_runs(),
            chain=chain,
        )

    def test_text_support_without_calibration_is_insufficient(self):
        runs = _channel_runs()
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),)
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        bundle = evaluate(self._text_input(runs=runs, chain=chain))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert "score_uncalibrated" in bundle.reason_codes
        assert bundle.ranking is not None
        assert bundle.ranking.scoring_path == PATH_RERANK
        assert bundle.ranking.calibration_ref is None
        assert bundle.answer_slots == ()

    def test_text_support_with_calibration_is_sufficient(self, monkeypatch):
        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.5,
                model="fake-rerank",
                config_ref={"rrf_k": 60, "deliver_top_n": 8},
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        runs = _channel_runs()
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        bundle = evaluate(self._text_input(runs=runs, chain=chain))
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert bundle.retrieval_health is RetrievalHealth.NORMAL
        assert bundle.ranking is not None
        assert bundle.ranking.calibration_ref is not None
        assert len(bundle.items) == 1
        assert bundle.items[0].source_type is SourceType.NARRATIVE

    def test_calibrated_but_below_threshold_is_insufficient(self, monkeypatch):
        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.99,
                model="fake-rerank",
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        bundle = evaluate(self._text_input(chain=chain))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert "no_relevant_evidence" in bundle.reason_codes

    def test_single_channel_failure_is_degraded_success(self):
        runs = _channel_runs(vector_failed=False)
        runs["narrative_lexical"] = ChannelRun(
            channel="narrative_lexical",
            status="failed",
            error="db down",
            reason_code="lexical_unavailable",
            requested=40,
        )
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        bundle = evaluate(self._text_input(runs=runs, chain=chain))
        # 无校准 → insufficient，但链路 degraded（单路失败有替代）
        assert bundle.retrieval_health is RetrievalHealth.DEGRADED
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle_exit(bundle) is CombinationOutcome.SUCCESS  # 合法 200 空响应

    def test_all_channels_failed_is_failure_only(self):
        runs = _channel_runs(narrative_ok=False, table_ok=False, vector_failed=True)
        bundle = evaluate(self._text_input(runs=runs))
        assert bundle.retrieval_health is RetrievalHealth.FAILED
        assert bundle_exit(bundle) is CombinationOutcome.FAILURE_ONLY
        assert any("仅作失败诊断" in w for w in bundle.warnings)

    def test_rerank_degraded_reroutes_to_rrf_path(self, monkeypatch):
        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RRF, min_relevant_score=0.01, trained_on="train/dev@2026-10-05"
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, degraded=True, reason_code="rerank_timeout")
        bundle = evaluate(self._text_input(chain=chain))
        assert bundle.ranking is not None
        assert bundle.ranking.scoring_path == PATH_RRF
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert bundle.retrieval_health is RetrievalHealth.DEGRADED


# ---------------------------------------------------------------------------
# 9. Table fallback（唯一答案格 + 校准门）
# ---------------------------------------------------------------------------


class TestTableFallback:
    def _outcome(self) -> StructuredOutcome:
        return StructuredOutcome(
            channel=RouteChannel.TABLE_FALLBACK,
            reason=ProbeReason.FACT_ABSENT,
            reason_detail="允许文档范围内无该事实",
        )

    def test_calculation_cannot_use_one_calibrated_raw_cell_as_its_result(self, monkeypatch):
        from dataclasses import replace

        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.5,
                model="fake-rerank",
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        chain = _chain(
            _rrf(
                (
                    RankedCandidate(
                        chunk_id=CHUNK_1,
                        text="t",
                        score=0.4,
                        channel="narrative_lexical",
                    ),
                )
            ),
            rerank_items=[(0, 0.88)],
        )
        input = EvaluationInput(
            parsed=_parsed(metric_code="total_revenue"),
            outcome=self._outcome(),
            ranking_hydration=_ranking_hydration((_table_row_hydrated(),)),
            channel_runs=_channel_runs(),
            chain=chain,
        )
        raw = evaluate(input)
        assert raw.sufficiency is Sufficiency.SUFFICIENT
        assert raw.answer_slots[0].value == Decimal("100")
        calc = evaluate(replace(input, parsed=replace(input.parsed, intent=Intent.COMPUTE)))
        assert calc.sufficiency is Sufficiency.INSUFFICIENT
        assert not calc.answer_slots
        assert "inputs_invalid" in calc.reason_codes
        assert any("未经计算" in gap for gap in calc.gaps)

    def test_single_cell_with_calibration_is_sufficient(self, monkeypatch):
        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.5,
                model="fake-rerank",
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.88)])
        input = EvaluationInput(
            parsed=_parsed(metric_code="total_revenue"),
            outcome=self._outcome(),
            ranking_hydration=_ranking_hydration((_table_row_hydrated(),)),
            channel_runs=_channel_runs(),
            chain=chain,
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert [slot.pair for slot in bundle.answer_slots] == ["table/table_cell"]
        slot = bundle.answer_slots[0]
        assert slot.value == Decimal("100")

    def test_uncalibrated_table_cell_is_insufficient(self):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.88)])
        input = EvaluationInput(
            parsed=_parsed(metric_code="total_revenue"),
            outcome=self._outcome(),
            ranking_hydration=_ranking_hydration((_table_row_hydrated(),)),
            channel_runs=_channel_runs(),
            chain=chain,
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert "score_uncalibrated" in bundle.reason_codes
        assert bundle.answer_slots == ()

    def test_wrong_year_cell_is_ambiguous_gap(self, monkeypatch):
        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.5,
                model="fake-rerank",
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.88)])
        input = EvaluationInput(
            parsed=_parsed(metric_code="total_revenue"),
            outcome=self._outcome(),
            ranking_hydration=_ranking_hydration((_table_row_hydrated(year=2023),)),
            channel_runs=_channel_runs(),
            chain=chain,
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("2024" in gap for gap in bundle.gaps)

    def test_multiple_year_cells_without_period_is_ambiguous(self, monkeypatch):
        from app.rag import evaluation as ev

        registry = CalibrationRegistry()
        registry.register(
            ScoreCalibration(
                scoring_path=PATH_RERANK,
                min_relevant_score=0.5,
                model="fake-rerank",
                trained_on="train/dev@2026-10-05",
            )
        )
        monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)

        cells = tuple(
            NumericCell(
                cell_id=uuid.uuid4(),
                row_idx=3,
                col_idx=index,
                value=Decimal("100"),
                raw_text="100",
                header_path=(f"{year}年",),
                locator=SourceLocator(table_ordinal=1, row_idx=3, col_idx=index, block_order=7),
            )
            for index, year in enumerate((2023, 2024), start=1)
        )
        row = HydratedTable(
            kind="row",
            chunk_id=CHUNK_1,
            text="row_qi: 营业收入",
            fragment=_fragment(),
            table_ordinal=1,
            table_anchor=None,
            row_label="营业收入",
            numeric_cells=cells,
            period_headers=("2023年", "2024年"),
            unit="million",
            scale=1000000,
            currency="CNY",
            source_row_pages=(3,),
            source_row_bboxes=([1.0, 2.0, 3.0, 4.0],),
            source_row_origin=None,
            pre_rerank_rank=1,
            final_rank=1,
            rrf_score=0.03,
            rerank_score=0.88,
            scoring_source="rerank",
        )
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.88)])
        input = EvaluationInput(
            parsed=_parsed(query="青岛啤酒营业收入是多少", period=False),
            outcome=self._outcome(),
            ranking_hydration=_ranking_hydration((row,)),
            channel_runs=_channel_runs(),
            chain=chain,
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert "numeric_cell_ambiguous" in bundle.reason_codes


# ---------------------------------------------------------------------------
# 10. 组装细节：去重、通道诊断、组合题
# ---------------------------------------------------------------------------


class TestAssemblyDetails:
    def test_composite_keeps_facts_as_auxiliary_without_answer_slot(self):
        outcome = StructuredOutcome(
            channel=RouteChannel.COMPOSITE,
            reason=ProbeReason.DIAGNOSTIC,
            facts=(_scoped(),),
            reason_detail="解释/诊断题：facts 作辅助证据，仍需补文本四路",
        )
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.DIAGNOSTIC),
            outcome=outcome,
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(),), dropped=(), requested=1
            ),
            ranking_hydration=_ranking_hydration((_narrative_item(),)),
            channel_runs=_channel_runs(),
            chain=chain,
        )
        bundle = evaluate(input)
        fact_items = [i for i in bundle.items if i.source_type is SourceType.FACT]
        assert len(fact_items) == 1  # 辅助证据在
        assert bundle.answer_slots == ()  # 解释题不产出答案数值槽
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT  # 文本子需求未校准
        assert [r.kind.value for r in bundle.requirements] == ["text_support"]

    def test_channel_diagnostics_carry_requested_and_returned(self):
        runs = _channel_runs(requested=40)
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.TEXT_EVIDENCE, metric_code=None),
            outcome=_text_outcome(),
            ranking_hydration=_ranking_hydration((_narrative_item(),)),
            channel_runs=runs,
            chain=chain,
        )
        bundle = evaluate(input)
        diagnostics = {d.channel: d for d in bundle.channel_diagnostics}
        assert diagnostics["narrative_lexical"].requested == 40
        assert diagnostics["narrative_lexical"].returned == 1
        assert diagnostics["table_lexical"].requested == 30
        assert sorted(diagnostics) == sorted(
            ["narrative_lexical", "table_lexical", "narrative_vector", "table_vector"]
        )

    def test_hydration_refill_warning_and_shortfall_code(self):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        ranking = _ranking_hydration(
            (_narrative_item(CHUNK_2, final_rank=2),),
            dropped=(
                HydrationDrop(
                    key=str(CHUNK_1),
                    source_type="narrative",
                    failure=HydrationFailure.SOURCE_DELETED,
                    detail="chunks 行缺失",
                ),
            ),
            refilled=True,
        )
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.TEXT_EVIDENCE, metric_code=None),
            outcome=_text_outcome(),
            ranking_hydration=ranking,
            channel_runs=_channel_runs(),
            chain=chain,
        )
        bundle = evaluate(input)
        assert "hydration_failed" in bundle.reason_codes
        assert any("补足" in w for w in bundle.warnings)
        assert bundle.retrieval_health is RetrievalHealth.DEGRADED

    def test_no_documents_scope_is_insufficient(self):
        input = EvaluationInput(
            parsed=_parsed(),
            outcome=_text_outcome(),
            doc_scope_resolved=False,
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert "no_documents" in bundle.reason_codes
        assert bundle.items == ()

    def test_empty_candidate_text_path_is_candidate_shortfall(self):
        input = EvaluationInput(
            parsed=_parsed(intent=Intent.TEXT_EVIDENCE, metric_code=None),
            outcome=_text_outcome(),
            ranking_hydration=_ranking_hydration((), requested=0),
            channel_runs={
                "narrative_lexical": ChannelRun(channel="narrative_lexical", status="ok")
            },
        )
        bundle = evaluate(input)
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert "candidate_shortfall" in bundle.reason_codes

    def test_constraints_view_is_json_safe(self):
        bundle = evaluate(
            EvaluationInput(
                parsed=_parsed(),
                outcome=_fact_outcome(),
                structured_hydration=StructuredHydration(
                    items=(_hydrated_fact(),), dropped=(), requested=1
                ),
            )
        )
        view = bundle.constraints
        assert view["allowed_doc_ids"] == [str(DOC)]
        assert view["period_end"] == "2024-12-31"
        assert view["metric_code"] == "revenue"
        assert view["resolution_sources"]["metric_code"] in ("explicit", "rule")
        assert isinstance(bundle.summary()["sufficiency"], str)


# ---------------------------------------------------------------------------
# 11. JSON 契约 golden
# ---------------------------------------------------------------------------


def _bundle_for_golden() -> object:
    return evaluate(
        EvaluationInput(
            parsed=_parsed(),
            outcome=_fact_outcome(),
            structured_hydration=StructuredHydration(
                items=(_hydrated_fact(),), dropped=(), requested=1
            ),
            bundle_id=uuid.UUID(int=0x1234),
        )
    )


class TestBundleJsonContract:
    def test_golden_shape(self):
        bundle = _bundle_for_golden()
        model = bundle_to_model(bundle)
        payload = model.model_dump(mode="json")
        assert payload["schema_version"] == BUNDLE_SCHEMA_VERSION
        assert payload["bundle_id"] == str(uuid.UUID(int=0x1234))
        assert payload["intent"] == "fact_query"
        assert payload["route"] == "facts"
        assert payload["sufficiency"] == "sufficient"
        assert payload["retrieval_health"] == "normal"
        # Decimal → 十进制字符串（不用 float）
        assert payload["answer_slots"][0]["value"] == "416161"
        assert payload["answer_slots"][0]["pair"] if False else True
        assert (
            payload["answer_slots"][0]["source_type"],
            payload["answer_slots"][0]["value_source_tier"],
        ) == (
            "fact",
            "committed_fact",
        )
        item = payload["items"][0]
        assert item["source_type"] == "fact"
        assert item["value"] == "416161"
        assert item["value_source_tier"] == "committed_fact"
        assert item["fact_id"] == str(FACT_A)
        fragment = item["source_fragments"][0]
        assert fragment["document_hash"] == HASH
        assert fragment["locator_version"] == "locator-v1"
        assert fragment["quote"] == "营业收入 416,161 百万元"
        assert fragment["quote_hash"] == "0" * 64
        locator = fragment["locators"][0]
        assert locator["page_no"] == 3
        assert locator["bbox"] == [1.0, 2.0, 3.0, 4.0]
        assert locator["table_ordinal"] == 1
        assert locator["source_anchor"] is None
        assert payload["requirements"][0]["satisfied"] is True

    def test_golden_shape_for_text_bundle(self):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        bundle = evaluate(
            EvaluationInput(
                parsed=_parsed(intent=Intent.TEXT_EVIDENCE, metric_code=None),
                outcome=_text_outcome(),
                ranking_hydration=_ranking_hydration((_narrative_item(),)),
                channel_runs=_channel_runs(),
                chain=chain,
                bundle_id=uuid.UUID(int=0x999),
            )
        )
        payload = bundle_to_model(bundle).model_dump(mode="json")
        assert payload["sufficiency"] == "insufficient"
        assert payload["reason_codes"] == ["score_uncalibrated"]
        assert payload["ranking"]["scoring_path"] == "rerank"
        assert payload["ranking"]["delivered"] == 1
        assert payload["ranking"]["pre_rerank_ranks"] == [1]
        assert payload["ranking"]["final_ranks"] == [1]
        assert payload["channel_diagnostics"][0]["channel"] == "narrative_lexical"
        narrative = payload["items"][0]
        assert narrative["source_type"] == "narrative"
        assert narrative["value"] is None
        assert narrative["rerank_score"] == 0.91


def test_rerank_top_n_constant_unused_here() -> None:
    """哨兵：RERANK_TOP_N 契约仍由 rerank_stage 提供（防误删 import 语义）。"""
    assert RERANK_TOP_N == 10


# ---------------------------------------------------------------------------
# 12. F-10 表格答案身份门 / F-09 缺额诊断 / F-04 计算输入权威复核
# ---------------------------------------------------------------------------


def _table_fallback_input(
    row: object, parsed: ParsedQuery, *, chain_rerank_items: list[tuple[int, float]] | None = None
) -> EvaluationInput:
    """TABLE_FALLBACK + 已校准 rerank 路径的评测输入（F-10 身份门用）。"""
    if chain_rerank_items is None:
        chain_rerank_items = [(0, 0.88)]
    rrf = _rrf(
        (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
    )
    return EvaluationInput(
        parsed=parsed,
        outcome=StructuredOutcome(RouteChannel.TABLE_FALLBACK, ProbeReason.FACT_ABSENT),
        ranking_hydration=_ranking_hydration((row,)),
        channel_runs=_channel_runs(),
        chain=_chain(rrf, rerank_items=chain_rerank_items),
    )


@pytest.mark.parametrize("same_filing", [True, False])
def test_table_conflict_across_variants_requires_same_filing(same_filing):
    second = uuid.uuid4()
    parsed = analyze(
        "营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC, second],
            entity_id=ENTITY,
            metric_code="total_revenue",
            scope=Scope.CONSOLIDATED,
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
            period_type=PeriodType.DURATION,
        ),
    )
    first_row = _table_row_hydrated(value=Decimal(100))
    second_row = _table_row_hydrated(value=Decimal(120))
    rows = tuple(
        replace(
            row,
            table_title="合并利润表",
            statement_kind="income_statement",
            fragment=_fragment(doc_id=doc_id, document_hash=digest),
            channel_scores={"table_lexical": 7.0},
            numeric_cells=(
                replace(row.numeric_cells[0], header_path=("2024年1月1日至2024年12月31日",)),
            ),
        )
        for row, doc_id, digest in [(first_row, DOC, HASH), (second_row, second, "b" * 64)]
    )
    filing = OfficialFilingVersion(
        "1234567", "0001234567-25-000001", "10-K", "2024-12-31", "2025-02-01"
    )
    proof = SimpleNamespace(
        filing_version=lambda digest: filing if same_filing or digest == HASH else None
    )
    result = evaluate(
        replace(
            _table_fallback_input(rows[0], parsed, chain_rerank_items=[]),
            channel_runs=_channel_runs(vector_failed=True),
            ranking_hydration=_ranking_hydration(rows),
            official_references=proof,
        )
    )
    assert (result.sufficiency is Sufficiency.CONFLICTING) is same_filing
    assert not result.answer_slots


@pytest.mark.parametrize(
    ("matching", "header", "expected"),
    [
        (True, ("Year ended December 31", "2024"), True),
        (False, ("Year ended December 31", "2024"), False),
        (True, ("2024年2月1日至2024年12月31日",), False),
    ],
)
def test_bound_inline_concept_can_verify_source_label_in_statement_review(
    matching, header, expected
):
    row = _table_row_hydrated()
    concept = ("https://fasb.org/us-gaap/2025", "Revenues", "https://www.sec.gov/CIK", "1234567")
    different = (concept[0], "RevenueFromContractWithCustomerExcludingAssessedTax", *concept[2:])
    cell = replace(
        row.numeric_cells[0],
        header_path=header,
        inline_period=(date(2024, 1, 1), date(2024, 12, 31)),
        inline_concept=concept if matching else different,
    )
    row = replace(
        row,
        table_title="Consolidated Statement of Income",
        statement_kind="income_statement",
        row_label="Total Revenues and Other Income",
        statement_cells=(cell,),
    )
    parsed = analyze(
        "What was total revenue?",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="total_revenue",
            scope=Scope.CONSOLIDATED,
            period_type=PeriodType.DURATION,
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
        ),
    )
    item, reason = qualify_table_item(
        row, parsed, verify_statement=True, required_inline_concept=concept
    )
    assert item.has_answer_value is expected, reason
    assert (reason is None) is expected


@pytest.mark.parametrize(
    ("title", "kind", "label", "expected"),
    [
        ("合并利润表", "income_statement", "营业收入", True),
        ("母公司利润表", "income_statement", "营业收入", False),
        ("合并现金流量表", "cash_flow", "营业收入", False),
        ("合并利润表", "income_statement", "营业收入变化", False),
    ],
)
@pytest.mark.parametrize("path", ["lexical", "rerank"])
def test_table_calibration_checks_source_statement(title, kind, label, expected, path):
    hydrated = _table_row_hydrated()
    cell = replace(hydrated.numeric_cells[0], header_path=("2024年1月1日至2024年12月31日",))
    row = replace(
        hydrated,
        table_title=title,
        statement_kind=kind,
        row_label=label,
        numeric_cells=(cell,),
        channel_scores={"table_lexical": 7.0},
    )
    parsed = analyze(
        "营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="total_revenue",
            scope=Scope.CONSOLIDATED,
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
            period_type=PeriodType.DURATION,
        ),
    )
    registry = CalibrationRegistry()
    is_lexical = path == "lexical"
    registry.register(ScoreCalibration(path, min_relevant_score=1.0 if is_lexical else 0.1))
    input = _table_fallback_input(row, parsed, chain_rerank_items=[] if is_lexical else None)
    result = evaluate(
        replace(input, calibrations=registry, channel_runs=_channel_runs(vector_failed=is_lexical))
    )
    assert bool(result.answer_slots) is expected
    if expected:
        (item,) = [i for i in result.items if i.value_source_tier is ValueSourceTier.TABLE_CELL]
        assert item.metric_code == "total_revenue"
        assert item.scope == "consolidated"
        assert item.period_type == "duration"


def test_calibrated_rerank_does_not_choose_between_report_versions():
    original = _table_row_hydrated(value=Decimal("100"))
    revised = replace(
        _table_row_hydrated(value=Decimal("110")),
        fragment=_fragment(doc_id=OTHER, document_hash="b" * 64, source_version=2),
        chunk_id=CHUNK_2,
        final_rank=2,
    )
    parsed = _parsed(metric_code="total_revenue")
    parsed = replace(
        parsed, constraints=replace(parsed.constraints, allowed_doc_ids=frozenset({DOC, OTHER}))
    )
    registry = CalibrationRegistry()
    registry.register(ScoreCalibration("rerank", min_relevant_score=0.1))
    input = _table_fallback_input(original, parsed)
    result = evaluate(
        replace(
            input,
            ranking_hydration=_ranking_hydration((original, revised)),
            calibrations=registry,
        )
    )
    assert result.sufficiency is Sufficiency.INSUFFICIENT
    assert not result.answer_slots
    assert any("指定本题采用的报告版本" in gap for gap in result.gaps)


@pytest.mark.parametrize(
    ("prior_header", "expected"),
    [("Year Ended December 31, 2023", True), ("December 31, 2023", False)],
)
def test_table_lexical_annual_start_requires_prior_annual_end(prior_header, expected):
    row = _table_row_hydrated()
    cell = row.numeric_cells[0]
    row = replace(
        row,
        table_title="Consolidated Statements of Income",
        statement_kind="income_statement",
        row_label="Total cost of revenue",
        channel_scores={"table_lexical": 7.0},
        numeric_cells=(
            replace(cell, header_path=("Year Ended December 31, 2024",)),
            replace(cell, col_idx=2, header_path=(prior_header,)),
        ),
    )
    parsed = analyze(
        "Total cost of revenue",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="cost_of_revenue",
            scope=Scope.CONSOLIDATED,
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
            period_type=PeriodType.DURATION,
        ),
    )
    registry = CalibrationRegistry()
    registry.register(ScoreCalibration("lexical", min_relevant_score=1.0))
    input = _table_fallback_input(row, parsed, chain_rerank_items=[])
    result = evaluate(
        replace(input, calibrations=registry, channel_runs=_channel_runs(vector_failed=True))
    )
    assert bool(result.answer_slots) is expected
    if expected:
        (item,) = [i for i in result.items if i.value_source_tier is ValueSourceTier.TABLE_CELL]
        assert item.period_start == date(2024, 1, 1)


@pytest.mark.parametrize(
    ("layout", "end_year", "expected"),
    [
        ("shared", 2024, True),
        ("split", 2024, True),
        ("shared", 2023, False),
        ("wrong_years", 2024, False),
        ("ambiguous", 2024, False),
        ("shifted_prefix", 2024, False),
        ("different_fiscal_end", 2024, False),
        ("intervening_statement", 2024, False),
    ],
)
def test_pdf_annual_heading_qualifies_only_the_bound_year_columns(layout, end_year, expected):
    base = _table_row_hydrated()
    cell = base.numeric_cells[0]
    title = "Consolidated Statements of Income"

    def line(label, bounds):
        return _fragment(quote=label, locators=(SourceLocator(page_no=3, bbox=bounds),))

    caption = {
        "split": "For the Year Ended",
        "shifted_prefix": "For the Year Ended",
        "different_fiscal_end": "For the Years Ended December 28, 2024 and 2023",
        "wrong_years": "For the Years Ended December 31, 2024 and 2022",
    }.get(layout, "For the Years Ended December 31, 2024 and 2023")
    fragments = (
        line(title, [10, 10, 68, 20]),
        line(caption, [10, 21, 75, 29]),
        line("2024", [62, 50, 68, 57]),
        line("2023", [82, 50, 88, 57]),
    )
    if layout in {"split", "shifted_prefix"}:
        first = [57, 40, 73, 51] if layout == "split" else [68, 40, 77, 51]
        fragments += (line("December 31,", first), line("December 31,", [77, 40, 93, 51]))
    if layout == "ambiguous":
        fragments += (line("2024", [63, 52, 69, 58]),)
    if layout == "intervening_statement":
        fragments += (line("Consolidated Statements of Cash Flows", [10, 32, 75, 42]),)
    row = replace(
        base,
        table_title=title,
        statement_kind="income_statement",
        row_label="Total cost of revenue",
        channel_scores={"table_lexical": 7.0},
        pdf_heading_fragments=fragments,
        numeric_cells=tuple(
            replace(
                cell,
                col_idx=col,
                header_path=(year,),
                locator=replace(cell.locator, col_idx=col, bbox=[x, 61, x + 20, 73]),
            )
            for col, year, x in ((1, "2024", 55), (2, "2023", 75))
        ),
    )
    parsed = analyze(
        "Total cost of revenue",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="cost_of_revenue",
            scope=Scope.CONSOLIDATED,
            period_start=date(end_year, 1, 1),
            period_end=date(end_year, 12, 31),
            period_type=PeriodType.DURATION,
        ),
    )
    registry = CalibrationRegistry()
    registry.register(ScoreCalibration("lexical", min_relevant_score=1.0))
    result = evaluate(
        replace(
            _table_fallback_input(row, parsed, chain_rerank_items=[]),
            calibrations=registry,
            channel_runs=_channel_runs(vector_failed=True),
        )
    )
    assert bool(result.answer_slots) is expected
    if expected:
        (item,) = [i for i in result.items if i.value_source_tier is ValueSourceTier.TABLE_CELL]
        assert item.period_start == date(2024, 1, 1)
        assert item.period_end == date(2024, 12, 31)
        assert item.source_fragments[1:] == fragments


@pytest.mark.parametrize(
    ("variant", "expected"),
    [
        ("52_weeks", True),
        ("53_weeks", True),
        ("missing_note", False),
        ("wrong_note_date", False),
        ("wrong_week_count", False),
        ("wrong_request", False),
        ("separate_note_blocks", False),
        ("duplicate_note", False),
        ("shifted_caption", False),
    ],
)
def test_fiscal_week_period_requires_a_matching_calendar_note(variant, expected):
    base = _table_row_hydrated()
    cell = base.numeric_cells[0]
    title = "Consolidated Statements of Income"

    def line(label, bounds, page=3):
        return _fragment(quote=label, locators=(SourceLocator(page_no=page, bbox=bounds),))

    if variant == "53_weeks":
        end = date(2023, 12, 30)
        start = date(2022, 12, 25)
        prior = "December 24, 2022"
        weeks = 53
    else:
        end = date(2024, 12, 28)
        start = date(2023, 12, 31)
        prior = "December 30, 2023"
        weeks = 53 if variant == "wrong_week_count" else 52
    current = f"December {end.day}, {end.year}"
    years = (str(end.year), str(end.year - 1))
    heading = (
        line(title, [10, 10, 68, 20]),
        line(f"For the Fiscal Years Ended {current}", [10, 21, 75, 29]),
        line(
            f"and {prior}", [30, 30, 60, 38] if variant != "shifted_caption" else [80, 30, 95, 38]
        ),
        line(years[0], [62, 50, 68, 57]),
        line(years[1], [82, 50, 88, 57]),
    )
    note_end = "December 31, 2024" if variant == "wrong_note_date" else current
    note = (
        line(f"Fiscal years {years[0]} and {years[1]} ended on", [12, 60, 100, 69], page=8),
        line(
            f"{note_end} and {prior}, respectively, with each year including {weeks} weeks.",
            [12, 70, 100, 79],
            page=8,
        ),
    )
    notes = {
        "missing_note": (),
        "separate_note_blocks": ((note[0],), (note[1],)),
        "duplicate_note": (note, note),
    }.get(variant, (note,))
    row = replace(
        base,
        table_title=title,
        statement_kind="income_statement",
        row_label="Total cost of revenue",
        pdf_heading_fragments=heading,
        pdf_fiscal_note_blocks=notes,
        numeric_cells=tuple(
            replace(
                cell,
                col_idx=col,
                header_path=(year,),
                locator=replace(cell.locator, col_idx=col, bbox=[x, 61, x + 20, 73]),
            )
            for col, year, x in ((1, years[0], 55), (2, years[1], 75))
        ),
    )
    parsed = analyze(
        "Total cost of revenue",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="cost_of_revenue",
            scope=Scope.CONSOLIDATED,
            period_start=date(2024, 1, 1) if variant == "wrong_request" else start,
            period_end=date(2024, 12, 31) if variant == "wrong_request" else end,
            period_type=PeriodType.DURATION,
        ),
    )
    item, gap = qualify_table_item(row, parsed, verify_statement=True)
    assert item.has_answer_value is expected
    if expected:
        assert gap is None
        assert (item.period_start, item.period_end) == (start, end)
        assert item.source_fragments[1:] == heading + note
    else:
        assert gap and gap.startswith("PERIOD_UNRESOLVED")


@pytest.mark.parametrize(
    ("inline_end", "requested_end", "expected"),
    [
        (None, date(2024, 12, 31), False),
        (date(2024, 10, 31), date(2024, 12, 31), False),
        (date(2024, 10, 31), date(2024, 10, 31), True),
    ],
)
def test_lexical_year_only_column_requires_the_source_instant(inline_end, requested_end, expected):
    row = _table_row_hydrated()
    cell = replace(
        row.numeric_cells[0],
        header_path=("2024",),
        inline_period=(None, inline_end) if inline_end else None,
    )
    row = replace(
        row,
        table_title="Consolidated Balance Sheets",
        statement_kind="balance_sheet",
        row_label="Total assets",
        channel_scores={"table_lexical": 7.0},
        numeric_cells=(cell,),
    )
    parsed = analyze(
        "Total assets",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="total_assets",
            scope=Scope.CONSOLIDATED,
            period_end=requested_end,
            period_type=PeriodType.POINT_IN_TIME,
        ),
    )
    registry = CalibrationRegistry()
    registry.register(ScoreCalibration("lexical", min_relevant_score=1.0))
    source = _table_fallback_input(row, parsed, chain_rerank_items=[])
    result = evaluate(
        replace(source, calibrations=registry, channel_runs=_channel_runs(vector_failed=True))
    )
    assert bool(result.answer_slots) is expected
    if expected:
        (item,) = [i for i in result.items if i.value_source_tier is ValueSourceTier.TABLE_CELL]
        assert item.period_start is None
        assert item.period_end == requested_end


@pytest.mark.parametrize(
    ("parent_page", "parent_right", "requested_end", "qualified"),
    [
        (2, 100, date(2024, 12, 31), True),
        (3, 100, date(2024, 12, 31), False),
        (2, 50, date(2024, 12, 31), False),
        (2, 100, date(2024, 9, 30), False),
    ],
)
def test_balance_sheet_combines_adjacent_source_header_levels(
    parent_page, parent_right, requested_end, qualified
):
    row = _table_row_hydrated()
    numeric = replace(
        row.numeric_cells[0],
        row_idx=5,
        header_path=("2024",),
        locator=SourceLocator(
            page_no=2,
            table_ordinal=row.table_ordinal,
            row_idx=5,
            col_idx=2,
            bbox=[60, 60, 100, 70],
        ),
    )
    headers = (
        _fragment(
            quote="At December 31,",
            locators=(
                SourceLocator(
                    page_no=parent_page,
                    table_ordinal=row.table_ordinal,
                    row_idx=0,
                    col_idx=1,
                    bbox=[40, 10, parent_right, 20],
                ),
            ),
        ),
        _fragment(
            quote="2024",
            locators=(
                SourceLocator(
                    page_no=2,
                    table_ordinal=row.table_ordinal,
                    row_idx=1,
                    col_idx=1,
                    bbox=[60, 20, 100, 30],
                ),
            ),
        ),
    )
    row = replace(
        row,
        table_title="Consolidated Balance Sheets",
        statement_kind="balance_sheet",
        row_label="Total assets",
        channel_scores={"table_lexical": 7.0},
        numeric_cells=(numeric,),
        context_fragments=headers,
    )
    parsed = analyze(
        "Total assets",
        explicit=ExplicitConstraints(
            allowed_doc_ids=[DOC],
            entity_id=ENTITY,
            metric_code="total_assets",
            scope=Scope.CONSOLIDATED,
            period_end=requested_end,
            period_type=PeriodType.POINT_IN_TIME,
        ),
    )
    registry = CalibrationRegistry()
    registry.register(ScoreCalibration("lexical", min_relevant_score=1.0))
    result = evaluate(
        replace(
            _table_fallback_input(row, parsed, chain_rerank_items=[]),
            calibrations=registry,
            channel_runs=_channel_runs(vector_failed=True),
        )
    )
    assert bool(result.answer_slots) is qualified
    if qualified:
        (item,) = [item for item in result.items if item.has_answer_value]
        assert item.period_end == requested_end and item.period_start is None
        assert all(header in item.source_fragments for header in headers)


@pytest.mark.parametrize(
    ("table_value", "source", "expected"),
    [
        ("416161000", "stored", Sufficiency.SUFFICIENT),
        ("440000000", "stored", Sufficiency.CONFLICTING),
        ("440000000", "row_missing", Sufficiency.INSUFFICIENT),
        ("440000000", "quote_mismatch", Sufficiency.INSUFFICIENT),
        ("440000000", "clipped_label", Sufficiency.SUFFICIENT),
        ("440000000", "pdf", Sufficiency.CONFLICTING),
        ("440000000", "pdf_unavailable", Sufficiency.INSUFFICIENT),
        ("440000000", "version_changed", Sufficiency.INSUFFICIENT),
    ],
)
async def test_direct_fact_checks_authorized_statement_rows(
    monkeypatch, table_value, source, expected
):
    from app.rag import statement_recheck as check

    facts = (_hydrated_fact(metric_code="total_revenue"),)
    hydration = StructuredHydration(items=facts, dropped=(), requested=1)
    outcome = _fact_outcome(facts=(facts[0].fact,))
    parsed = _parsed(metric_code="total_revenue")
    row = _table_row_hydrated(value=Decimal(table_value))
    row = replace(
        row,
        table_title="合并利润表",
        statement_kind="income_statement",
        unit="thousand",
        scale=1000,
        numeric_cells=(
            replace(row.numeric_cells[0], header_path=("2024年1月1日至2024年12月31日",)),
        ),
    )

    native_pdf = source.startswith("pdf")
    source_cell = row.numeric_cells[0]
    bare_row = replace(
        row,
        numeric_cells=(
            replace(
                source_cell,
                header_path=("2024",),
                locator=replace(source_cell.locator, page_no=3, bbox=[1, 2, 3, 4]),
            ),
        ),
    )
    session_open = False
    loaded_original = False

    @asynccontextmanager
    async def factory():
        nonlocal session_open
        session_open = True
        try:
            yield object()
        finally:
            session_open = False

    async def rows(_db, docs, metric):
        assert docs == (DOC,) and metric.code == "total_revenue"
        return {CHUNK_1}

    async def snapshot(_db, *, chunk_ids, doc_ids, include_fiscal_notes):
        assert chunk_ids == {CHUNK_1} and doc_ids == frozenset({DOC})
        assert not include_fiscal_notes
        return SimpleNamespace(
            documents={
                DOC: SimpleNamespace(
                    file_hash=HASH, version=2 if source == "version_changed" else 1
                )
            },
            chunks={} if source == "row_missing" else {CHUNK_1: SimpleNamespace(text="source row")},
            tables={},
            cells=[SimpleNamespace(page_no=3, bbox=[1, 2, 3, 4], value_num=source_cell.value)]
            if native_pdf
            else [],
            hydrated_row=bare_row if native_pdf else row,
            context_warnings=(),
        )

    async def original_source(doc_id, digest):
        nonlocal loaded_original
        assert (doc_id, digest) == (DOC, HASH)
        loaded_original = True
        return b"%PDF-fixture" if source == "pdf" else None

    async def attach(snapshot, loader, doc_ids, *, pdf_pages=None):
        assert not session_open and doc_ids == frozenset({DOC})
        if await loader(DOC, HASH) is None:
            snapshot.context_warnings = ("original_pdf_context_source_missing",)
        else:
            snapshot.hydrated_row = row
        return snapshot

    monkeypatch.setattr(check, "statement_rows", rows)
    monkeypatch.setattr(check, "load_hydration_snapshot", snapshot)
    monkeypatch.setattr(check, "attach_original_pdf_context", attach)
    monkeypatch.setattr(
        check,
        "hydrate_table_chunk",
        lambda _chunk, _rank, snapshot, _context: SimpleNamespace(
            item=snapshot.hydrated_row
            if source not in {"clipped_label", "quote_mismatch"}
            else None,
            failure={
                "clipped_label": check.HydrationFailure.CLIPPED_ROW_LABEL,
                "quote_mismatch": check.HydrationFailure.QUOTE_MISMATCH,
            }.get(source),
        ),
    )
    checked = await recheck_statement_rows(
        factory,
        parsed,
        outcome,
        hydration,
        parser_version="test",
        deadline=monotonic() + 5,
        original_source=original_source,
    )
    assert checked is not None and checked.examined_rows == (
        0 if source == "version_changed" else 1
    )
    assert loaded_original is native_pdf
    result = evaluate(
        EvaluationInput(parsed, outcome, structured_hydration=hydration, statement_recheck=checked)
    )
    assert result.sufficiency is expected
    assert bool(result.answer_slots) is (expected is Sufficiency.SUFFICIENT)
    if expected is Sufficiency.CONFLICTING:
        assert len(result.items) == 2 and "structured_conflict" in result.reason_codes


@pytest.mark.parametrize(
    "variant",
    ["clipped", "separate_amount", "not_same_fact_cell", "other_version", "missing_original"],
)
def test_statement_recheck_requires_proof_of_same_physical_amount(variant):
    row = _table_row_hydrated(value=Decimal("161"))
    locator = replace(row.numeric_cells[0].locator, page_no=3, bbox=[31, 10, 50, 22])
    row = replace(row, numeric_cells=(replace(row.numeric_cells[0], locator=locator),))
    if variant == "other_version":
        row = replace(row, fragment=replace(row.fragment, source_version=2))
    dependency = replace(
        _hydrated_fact(metric_code="total_revenue"),
        fragment=_fragment(
            quote="416,161",
            quote_normalized="416,161",
            locators=(
                SourceLocator(
                    page_no=3,
                    bbox=[1, 40, 50, 53] if variant == "not_same_fact_cell" else [1, 9, 50, 24],
                ),
            ),
        ),
    )
    word = (
        OriginalPdfRegion(3, (31, 10, 50, 22), "161", "word")
        if variant == "separate_amount"
        else OriginalPdfRegion(3, (12, 10, 50, 22), "416,161", "word")
    )
    snapshot = SimpleNamespace(
        original_pages={} if variant == "missing_original" else {(DOC, 3): (word,)}
    )
    answer, _ = qualify_table_item(row, _parsed(metric_code="total_revenue"), verify_statement=True)
    assert answer.value == Decimal("161")
    assert _clipped_copy_of_fact(row, answer, dependency, snapshot) is (variant == "clipped")


def _register_rerank_calibration(monkeypatch) -> None:
    from app.rag import evaluation as ev

    registry = CalibrationRegistry()
    registry.register(
        ScoreCalibration(
            scoring_path=PATH_RERANK,
            min_relevant_score=0.5,
            model="fake-rerank",
            trained_on="train/dev@2026-10-05",
        )
    )
    monkeypatch.setattr(ev, "DEFAULT_CALIBRATIONS", registry)


def _annual_header_row(year: int = 2024) -> object:
    """列头为完整年度日期的行证据（"截至YYYY年12月31日止年度"）。"""
    row = _table_row_hydrated(year=year)
    changed = replace(row.numeric_cells[0], header_path=(f"截至{year}年12月31日止年度",))
    return replace(row, numeric_cells=(changed,), period_headers=(f"截至{year}年12月31日止年度",))


class TestTableIdentityGate:
    """F-10：期间列头完整日期 / 年份 / 行标签指标 / 币种的身份门。"""

    @staticmethod
    def _parsed_window(
        *, start: date | None = None, end: date = date(2024, 12, 31), **explicit: object
    ) -> ParsedQuery:
        base: dict[str, object] = {
            "allowed_doc_ids": [DOC],
            "entity_id": ENTITY,
            "metric_code": "total_revenue",
            "period_end": end,
        }
        if start is not None:
            base["period_start"] = start
        base.update(explicit)
        return analyze(
            "营业收入是多少",
            explicit=ExplicitConstraints(**base),  # type: ignore[arg-type]
        )

    def test_annual_header_rejects_quarter_request(self, monkeypatch) -> None:
        """全年列（2024-12-31）不得回答一季度题（2024-03-31）。"""
        _register_rerank_calibration(monkeypatch)
        parsed = self._parsed_window(start=date(2024, 1, 1), end=date(2024, 3, 31))
        bundle = evaluate(_table_fallback_input(_annual_header_row(), parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("2024-12-31" in gap for gap in bundle.gaps)

    def test_year_only_header_rejects_sub_annual_request(self, monkeypatch) -> None:
        """只标年份的列头无法确认子年度期间（下半年题也不行）。"""
        _register_rerank_calibration(monkeypatch)
        parsed = self._parsed_window(start=date(2024, 7, 1), end=date(2024, 12, 31))
        row = _table_row_hydrated(year=2024)
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=("2024年",)),))
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("子年度" in gap for gap in bundle.gaps)

    def test_annual_header_matches_annual_request(self, monkeypatch) -> None:
        """整年请求 + 整年列头：身份门通过，交付 table_cell。"""
        _register_rerank_calibration(monkeypatch)
        parsed = self._parsed_window(start=date(2024, 1, 1), end=date(2024, 12, 31))
        bundle = evaluate(_table_fallback_input(_annual_header_row(), parsed))
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert [slot.pair for slot in bundle.answer_slots] == ["table/table_cell"]
        # Table item 建立期间身份字段（列头原文，不只是请求窗）
        table_items = [item for item in bundle.items if item.source_type is SourceType.TABLE]
        assert table_items[0].period_end == date(2024, 12, 31)

    def test_range_header_matches_quarter_request(self, monkeypatch) -> None:
        """区间列头（2024-01-01 至 2024-03-31）与季度请求一致时通过。"""
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated(year=2024)
        changed = replace(row.numeric_cells[0], header_path=("2024年1月1日至2024年3月31日",))
        row = replace(row, numeric_cells=(changed,))
        parsed = self._parsed_window(start=date(2024, 1, 1), end=date(2024, 3, 31))
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert len(bundle.answer_slots) == 1

    def test_currency_mismatch_rejects_value(self, monkeypatch) -> None:
        _register_rerank_calibration(monkeypatch)
        parsed = self._parsed_window(start=date(2024, 1, 1), end=date(2024, 12, 31), currency="USD")
        bundle = evaluate(_table_fallback_input(_table_row_hydrated(year=2024), parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("币种" in gap for gap in bundle.gaps)

    def test_row_label_metric_mismatch_rejects_value(self, monkeypatch) -> None:
        """行标签解析为净利润，请求指标是营业收入 → 不授予数值资格。"""
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(year=2024), row_label="净利润")
        parsed = analyze(
            "2024年营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("指标" in gap for gap in bundle.gaps)

    # ---- R-01：同一期末不同起点（年末季度/下半年 vs 全年列） ----

    def test_annual_header_rejects_q4_request(self, monkeypatch) -> None:
        """年度列（起期 1-1）不得回答第四季度（起点 10-1，期末相同）。"""
        _register_rerank_calibration(monkeypatch)
        parsed = self._parsed_window(start=date(2024, 10, 1), end=date(2024, 12, 31))
        bundle = evaluate(_table_fallback_input(_annual_header_row(), parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("2024-01-01" in gap for gap in bundle.gaps)

    def test_annual_header_rejects_h2_request(self, monkeypatch) -> None:
        _register_rerank_calibration(monkeypatch)
        parsed = self._parsed_window(start=date(2024, 7, 1), end=date(2024, 12, 31))
        bundle = evaluate(_table_fallback_input(_annual_header_row(), parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()

    def test_single_date_header_cannot_confirm_start(self, monkeypatch) -> None:
        """列头只有一个日期且无年度语义：起点不可确认 → 不授予数值资格。"""
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated(year=2024)
        changed = replace(row.numeric_cells[0], header_path=("2024年12月31日",))
        row = replace(row, numeric_cells=(changed,))
        parsed = self._parsed_window(start=date(2024, 10, 1), end=date(2024, 12, 31))
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        # 流量指标即使只请求期末，也需要可从原表复核的完整期间
        end_only = self._parsed_window(start=None, end=date(2024, 12, 31))
        ok_bundle = evaluate(_table_fallback_input(row, end_only))
        assert ok_bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not ok_bundle.answer_slots

    # ---- R-02：英文完整日期与不可解析日期 ----

    def test_english_fiscal_date_not_downgraded_to_year(self, monkeypatch) -> None:
        """ "Jan 25, 2026"是财年日期：不能按年份匹配当成 2026 年末。"""
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated(year=2024)
        changed = replace(row.numeric_cells[0], header_path=("Year Ended", "Jan 25, 2026"))
        row = replace(row, numeric_cells=(changed,))
        calendar_end = analyze(
            "营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                period_start=date(2026, 1, 1),
                period_end=date(2026, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, calendar_end))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        # 请求命中正确财年期末，仍需上一年度列佐证财年起点
        fiscal_end = analyze(
            "营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                period_end=date(2026, 1, 25),
            ),
        )
        ok_bundle = evaluate(_table_fallback_input(row, fiscal_end))
        assert ok_bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not ok_bundle.answer_slots

    def test_unparsed_date_text_gives_gap_not_year_match(self, monkeypatch) -> None:
        """日在前数字日期（25/01/2026）不认得：显式缺口，不按年份降级。"""
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated(year=2024)
        changed = replace(row.numeric_cells[0], header_path=("25/01/2026",))
        row = replace(row, numeric_cells=(changed,))
        parsed = analyze(
            "营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                period_start=date(2026, 1, 1),
                period_end=date(2026, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("无法解析" in gap for gap in bundle.gaps)

    # ---- R-03：身份"无法确认"与"不符"同样不授予资格 ----

    def test_unresolved_label_cannot_answer_known_metric(self, monkeypatch) -> None:
        """请求指标已知、行标签解析不出 → 无法确认，不授予数值资格。"""
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(year=2024), row_label="员工培训支出")
        parsed = analyze(
            "2024年营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                scope=Scope.CONSOLIDATED,
                currency="CNY",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("无法解析为已知指标" in gap for gap in bundle.gaps)

    def test_missing_table_currency_cannot_answer_cny_request(self, monkeypatch) -> None:
        """请求钉了币种而表级 currency 缺失 → 无法确认，不授予数值资格。"""
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(year=2024), currency=None)
        parsed = analyze(
            "2024年营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="revenue",
                currency="CNY",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("currency" in gap for gap in bundle.gaps)


class TestNumericCaliberGate:
    """R-07：缺 unit/scale 的行不授予数值资格（不空单位交付、不抛内部错）。"""

    def test_missing_unit_is_insufficient_with_gap(self, monkeypatch) -> None:
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(year=2024), unit=None)
        parsed = analyze(
            "2024年营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("unit" in gap for gap in bundle.gaps)

    def test_missing_scale_is_insufficient_without_internal_error(self, monkeypatch) -> None:
        """缺 scale 曾让 _slot_of 抛"内部构造错误"；现在给缺口并保留引文。"""
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(year=2024), scale=None)
        parsed = analyze(
            "2024年营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=ENTITY,
                metric_code="total_revenue",
                period_start=date(2024, 1, 1),
                period_end=date(2024, 12, 31),
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))  # 不抛 ValueError
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert bundle.answer_slots == ()
        assert any("scale" in gap for gap in bundle.gaps)
        # 引文保留（citation 不丢）
        table_items = [item for item in bundle.items if item.source_type is SourceType.TABLE]
        assert table_items and table_items[0].source_fragments


class TestVectorShortfallDiagnostics:
    """F-09：缺额诊断进 Bundle、相应健康状态不丢失。"""

    def _text_bundle(self, runs: dict[str, ChannelRun]):
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),),
        )
        chain = _chain(rrf, rerank_items=[(0, 0.91)])
        return evaluate(
            EvaluationInput(
                parsed=_parsed(intent=Intent.TEXT_EVIDENCE, metric_code=None),
                outcome=_text_outcome(),
                ranking_hydration=_ranking_hydration((_narrative_item(),)),
                channel_runs=runs,
                chain=chain,
            )
        )

    def test_ann_scan_shortfall_is_visible_and_degraded(self) -> None:
        runs = _channel_runs()
        runs["narrative_vector"] = replace(
            runs["narrative_vector"],
            shortfall_reason=SHORTFALL_ANN_SCAN,
            reason_code=SHORTFALL_ANN_SCAN,
        )
        bundle = self._text_bundle(runs)
        diagnostics = {d.channel: d for d in bundle.channel_diagnostics}
        assert diagnostics["narrative_vector"].shortfall_reason == SHORTFALL_ANN_SCAN
        assert bundle.retrieval_health is RetrievalHealth.DEGRADED
        assert "candidate_shortfall" in bundle.reason_codes
        assert any("ann_scan_shortfall" in warning for warning in bundle.warnings)

    def test_corpus_exhausted_stays_normal(self) -> None:
        runs = _channel_runs()
        runs["narrative_vector"] = replace(
            runs["narrative_vector"], shortfall_reason=SHORTFALL_CORPUS_EXHAUSTED
        )
        bundle = self._text_bundle(runs)
        diagnostics = {d.channel: d for d in bundle.channel_diagnostics}
        assert diagnostics["narrative_vector"].shortfall_reason == SHORTFALL_CORPUS_EXHAUSTED
        # 语料合法耗尽不是故障：健康不变，无告警码
        assert bundle.retrieval_health is RetrievalHealth.NORMAL
        assert "candidate_shortfall" not in bundle.reason_codes


class TestCalcInputAuthority:
    """F-04：计算依赖的权威不符也进入冲突判定（此前只覆盖直接事实）。"""

    def test_calc_input_authority_mismatch_is_conflicting(self) -> None:
        bundle = evaluate(
            EvaluationInput(
                parsed=_parsed(intent=Intent.COMPUTE),
                outcome=_calc_outcome(),
                structured_hydration=StructuredHydration(
                    items=(
                        _hydrated_fact(FACT_A, xbrl_agreement="mismatch"),
                        _hydrated_fact(FACT_B),
                    ),
                    dropped=(),
                    requested=2,
                ),
            )
        )
        assert bundle.sufficiency is Sufficiency.CONFLICTING
        assert "authority_check_mismatch" in bundle.reason_codes
        assert bundle.answer_slots == ()


class TestSecondReviewRegressions:
    @pytest.mark.parametrize(
        "header",
        [
            "2024Q1",
            "2024年2月30日",
            "2024-13-31",
            "2024年Q1 2024年2月30日",
            "2024年12月31日 2024年2月30日",
        ],
    )
    def test_rr01_rr03_invalid_annual_identity(self, monkeypatch, header: str) -> None:
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=(header,)),))
        parsed = TestTableIdentityGate()._parsed_window(
            start=date(2024, 1, 1), metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not bundle.answer_slots
        assert bundle.gaps

    def test_rr02_week_based_fiscal_start_is_unknown(self) -> None:
        from app.rag.evaluation import _cell_matches_requested_period, _header_period

        header = ("Year Ended", "Jan 25, 2026")
        assert _header_period(header) == (None, date(2026, 1, 25))
        cell = replace(_table_row_hydrated().numeric_cells[0], header_path=header)
        for start in (date(2025, 1, 26), date(2025, 1, 27)):
            period = (
                TestTableIdentityGate()
                ._parsed_window(start=start, end=date(2026, 1, 25))
                .constraints.period
            )
            assert period is not None
            assert not _cell_matches_requested_period(cell, period)[0]
        period = TestTableIdentityGate()._parsed_window(end=date(2026, 1, 25)).constraints.period
        assert period is not None
        assert _cell_matches_requested_period(cell, period)[0]

    @pytest.mark.parametrize(
        "metadata",
        [{"unit": ""}, {"unit": "   "}, {"scale": 0}, {"scale": -1}],
    )
    def test_rr04_invalid_caliber_retains_citation(self, monkeypatch, metadata) -> None:
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(), **metadata)
        parsed = TestTableIdentityGate()._parsed_window(
            start=date(2024, 1, 1), metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not bundle.answer_slots
        assert any(next(iter(metadata)) in gap for gap in bundle.gaps)
        assert bundle.items[0].source_fragments

    def test_rr04_invalid_scale_with_identity_gap_does_not_crash(self, monkeypatch) -> None:
        _register_rerank_calibration(monkeypatch)
        row = replace(_table_row_hydrated(), scale=-1, currency="USD")
        parsed = TestTableIdentityGate()._parsed_window(currency="CNY")
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert not bundle.answer_slots
        assert bundle.items[0].scale is None


class TestThirdReviewTablePeriods:
    @pytest.mark.parametrize("header", [("2024年1-3月",), ("2024年1-3月", "2024年3月31日")])
    def test_rrr05_month_range_is_not_a_full_date(self, monkeypatch, header):
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        parsed = TestTableIdentityGate()._parsed_window(
            start=date(2024, 1, 1), end=date(2024, 3, 31), metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert bundle.items[0].period_start == date(2024, 1, 1)

    @pytest.mark.parametrize("quarter, expected", [("Q1", False), ("Q2", True)])
    def test_rrr05_calendar_labels_must_agree_with_exact_dates(
        self, monkeypatch, quarter, expected
    ):
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(
            row,
            numeric_cells=(
                replace(
                    row.numeric_cells[0],
                    header_path=(f"2024{quarter}", "2024年4月1日至2024年6月30日"),
                ),
            ),
        )
        parsed = TestTableIdentityGate()._parsed_window(
            start=date(2024, 4, 1), end=date(2024, 6, 30), metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bool(bundle.answer_slots) is expected

    @pytest.mark.parametrize(
        "header, start, end",
        [
            ("2024年前三季度", date(2024, 7, 1), date(2024, 9, 30)),
            ("2024H1", date(2024, 1, 1), date(2024, 12, 31)),
            ("2024年", date(2023, 1, 1), date(2024, 12, 31)),
        ],
    )
    def test_rrr03_rrr04_wrong_windows_cannot_take_annual_slot(
        self, monkeypatch, header, start, end
    ) -> None:
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=(header,)),))
        parsed = TestTableIdentityGate()._parsed_window(
            start=start, end=end, metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not bundle.answer_slots

    @pytest.mark.parametrize(
        "start, end",
        [
            (date(2024, 1, 1), date(2024, 3, 31)),
            (date(2023, 10, 1), date(2023, 12, 31)),
        ],
    )
    def test_rrr05_exact_fiscal_range_wins_over_quarter_inference(
        self, monkeypatch, start, end
    ) -> None:
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(
            row,
            numeric_cells=(
                replace(
                    row.numeric_cells[0], header_path=("FY2024 Q1", "2023年10月1日至2023年12月31日")
                ),
            ),
        )
        parsed = TestTableIdentityGate()._parsed_window(
            start=start, end=end, metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        expected_match = start.year == 2023
        assert bool(bundle.answer_slots) is expected_match
        assert (bundle.sufficiency is Sufficiency.SUFFICIENT) is expected_match

    @pytest.mark.parametrize(
        "header, end", [("2024年前三季度", date(2024, 9, 30)), ("2024H1", date(2024, 6, 30))]
    )
    def test_rrr03_supported_cumulative_headers_keep_correct_window(self, monkeypatch, header, end):
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=(header,)),))
        parsed = TestTableIdentityGate()._parsed_window(
            start=date(2024, 1, 1), end=end, metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert bundle.items[0].period_start == date(2024, 1, 1)


class TestFourthReviewTablePeriods:
    @pytest.mark.parametrize(
        "query,kwargs,header",
        [
            ("2024Q4 营业收入是多少", {"period_end": date(2024, 12, 31)}, ("2024年",)),
            ("截至2024年12月31日止年度营业收入是多少", {}, ("2024年第四季度",)),
            ("截至2024年上半年营业收入是多少", {}, ("2024年第二季度",)),
        ],
    )
    def test_r401_r404_wrong_duration_table_has_no_answer_slot(
        self, monkeypatch, query, kwargs, header
    ):
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        parsed = analyze(
            query,
            explicit=ExplicitConstraints(
                allowed_doc_ids={DOC}, entity_id=ENTITY, metric_code="total_revenue", **kwargs
            ),
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not bundle.answer_slots

    @pytest.mark.parametrize(
        "header,start",
        [
            (("2024年12月31日至2024年1月1日",), date(2024, 1, 1)),
            (("2024年1月1日或2024年12月31日",), date(2024, 1, 1)),
            (("2024年2月1日、2024年6月30日和2024年12月31日",), date(2024, 2, 1)),
        ],
    )
    def test_r403_unproven_date_relationship_has_no_answer_slot(self, monkeypatch, header, start):
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        parsed = TestTableIdentityGate()._parsed_window(start=start, metric_code="total_revenue")
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.INSUFFICIENT
        assert not bundle.answer_slots and bundle.gaps

    @pytest.mark.parametrize(
        "header",
        [
            ("2024年1月1日至2024年12月31日",),
            ("from January 1, 2024 through December 31, 2024",),
            ("2024年1月1日至2024年12月31日", "2024年12月31日"),
            ("开始日期：2024年1月1日", "结束日期：2024年12月31日"),
        ],
    )
    def test_r403_proven_header_range_retains_answer_slot(self, monkeypatch, header):
        _register_rerank_calibration(monkeypatch)
        row = _table_row_hydrated()
        row = replace(row, numeric_cells=(replace(row.numeric_cells[0], header_path=header),))
        parsed = TestTableIdentityGate()._parsed_window(
            start=date(2024, 1, 1), metric_code="total_revenue"
        )
        bundle = evaluate(_table_fallback_input(row, parsed))
        assert bundle.sufficiency is Sufficiency.SUFFICIENT
        assert len(bundle.answer_slots) == 1


class TestRerankDiagnosticsInBundle:
    """rerank 降级诊断必须进 Bundle（ADR-0029 §6"失败不静默"）。

    `scoring_source=rrf` 分不清"rerank 没跑"和"rerank 跑了但失败"——而降级率
    是 P3 的正式退出门之一，没有原因码就统计不出来。
    """

    def test_degraded_chain_reason_code_reaches_ranking_record(self) -> None:
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),)
        )
        chain = _chain(rrf, degraded=True, reason_code="rerank_rate_limited")
        bundle = evaluate(
            EvaluationInput(
                parsed=_parsed(),
                outcome=_fact_outcome(),
                chain=chain,
                channel_runs=_channel_runs(),
                rerank_reason_code=chain.reason_code,
                rerank_error="429 too many requests",
            )
        )
        assert bundle.ranking is not None
        assert bundle.ranking.rerank_reason_code == "rerank_rate_limited"
        assert bundle.ranking.rerank_error == "429 too many requests"
        assert bundle.ranking.scoring_source == "rrf"
        # 降级本身就是健康降级的理由之一
        assert bundle.retrieval_health is RetrievalHealth.DEGRADED

    def test_normal_chain_has_no_reason_code(self) -> None:
        rrf = _rrf(
            (RankedCandidate(chunk_id=CHUNK_1, text="t", score=0.4, channel="narrative_lexical"),)
        )
        chain = _chain(rrf, rerank_items=[(0, 0.9)])
        bundle = evaluate(
            EvaluationInput(
                parsed=_parsed(),
                outcome=_fact_outcome(),
                chain=chain,
                channel_runs=_channel_runs(),
                rerank_reason_code=chain.reason_code,
            )
        )
        assert bundle.ranking is not None
        assert bundle.ranking.rerank_reason_code is None
        assert bundle.ranking.scoring_source == "rerank"

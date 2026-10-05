"""P3 结构化探针路由单测：§五 行为矩阵 + F-02 计算契约（v1.3 方案）。

不连库：`decide_route` 是纯函数直接喂 ScopedFactView；`run_structured`
用猴子补丁替换 entity 解析与范围查询，验证装载纪律（scope/基期/不查全库）。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest

import app.rag.structured as structured_module
from app.facts.metric_dict import all_metrics
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.facts.query import FactSource, FactView
from app.rag.facts_scope import ScopedFactView
from app.rag.models import (
    Comparison,
    ComparisonKind,
    Intent,
    NumericCarrier,
    NumericSlot,
    ParsedQuery,
    PeriodWindow,
    ProbeReason,
    QueryConstraints,
    RouteChannel,
)
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.structured import (
    _AVERAGE_BASES,
    _growth_slot,
    compute_growth,
    decide_route,
    run_structured,
)

_ENTITY = uuid.uuid4()
_ENTITY2 = uuid.uuid4()
_DOC = uuid.uuid4()
_DOC2 = uuid.uuid4()


def _view(
    *,
    metric_code: str = "total_revenue",
    scope: str = "consolidated",
    period_type: PeriodType = PeriodType.DURATION,
    period_end: date = date(2024, 12, 31),
    period_start: date | None = date(2024, 1, 1),
    value: Decimal = Decimal("100"),
    unit: str = "元",
    scale: int = 1,
    currency: str | None = "CNY",
    entity_id: uuid.UUID = _ENTITY,
    period_precision: str = "exact",
) -> ScopedFactView:
    view = FactView(
        fact_id=uuid.uuid4(),
        entity_id=entity_id,
        metric_code=metric_code,
        scope=scope,
        period_type=period_type,
        period_end=period_end,
        period_start=period_start,
        unit=unit,
        scale=scale,
        currency=currency,
        value=value,
        label="",
        extractor="rule",
        confidence=Decimal("1"),
        unit_source="table",
        period_precision=period_precision,
        xbrl_agreement="no_data",
        source=FactSource(1, 2, 3, uuid.uuid4(), None),
        chosen_reason=None,
    )
    return ScopedFactView(fact=view, doc_id=_DOC, file_hash="a" * 64)


def _parsed(
    intent: Intent,
    *,
    metric_code: str | None = "total_revenue",
    scope: Scope | None = None,
    period: PeriodWindow | None = None,
    comparison: Comparison | None = None,
    entity_id: uuid.UUID | None = _ENTITY,
) -> ParsedQuery:
    return ParsedQuery(
        query="x",
        intent=intent,
        constraints=QueryConstraints(
            allowed_doc_ids=frozenset({_DOC}),
            entity_id=entity_id,
            metric_code=metric_code,
            scope=scope,
            period=period
            or PeriodWindow(
                PeriodType.DURATION,
                date(2024, 1, 1),
                date(2024, 12, 31),
                PeriodPrecision.EXACT,
            ),
        ),
        comparison=comparison,
    )


class TestFactRoute:
    def test_unique_fact(self) -> None:
        outcome = decide_route(_parsed(Intent.FACT_QUERY), [_view()])
        assert outcome.channel is RouteChannel.FACTS
        assert outcome.reason is ProbeReason.UNIQUE_FACT
        assert outcome.numeric is not None
        assert outcome.numeric.carrier is NumericCarrier.COMMITTED_FACT
        assert outcome.numeric.value == Decimal("100")
        assert outcome.numeric.doc_id == _DOC

    def test_multi_scope_is_ambiguous_not_defaulted(self) -> None:
        facts = [
            _view(),
            _view(scope="parent"),
        ]
        outcome = decide_route(_parsed(Intent.FACT_QUERY), facts)
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.AMBIGUOUS_IDENTITY
        assert len(outcome.candidates) == 2
        assert outcome.numeric is None

    def test_same_identity_conflicting_values(self) -> None:
        facts = [_view(value=Decimal("100")), _view(value=Decimal("101"))]
        outcome = decide_route(_parsed(Intent.FACT_QUERY), facts)
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.CONFLICTING_VALUES

    def test_fact_absent_goes_table_fallback(self) -> None:
        outcome = decide_route(_parsed(Intent.FACT_QUERY), [])
        assert outcome.channel is RouteChannel.TABLE_FALLBACK
        assert outcome.reason is ProbeReason.FACT_ABSENT

    def test_metric_unknown_goes_table_fallback(self) -> None:
        outcome = decide_route(_parsed(Intent.FACT_QUERY, metric_code=None), [])
        assert outcome.channel is RouteChannel.TABLE_FALLBACK
        assert outcome.reason is ProbeReason.METRIC_UNKNOWN

    def test_missing_entity_clarifies(self) -> None:
        outcome = decide_route(_parsed(Intent.FACT_QUERY, entity_id=None), [_view()])
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.MISSING_ENTITY


class TestGrowth:
    def _pair(
        self, *, prior_end: date = date(2023, 12, 31), current: str = "120", prior: str = "100"
    ):
        return (
            _view(value=Decimal(current)),
            _view(period_end=prior_end, period_start=date(2023, 1, 1), value=Decimal(prior)),
        )

    def test_growth_success_rate_default(self) -> None:
        current, prior = self._pair()
        comparison = Comparison(ComparisonKind.YOY, None)
        growth = compute_growth(current, prior, ComparisonKind.YOY)
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=comparison),
            [current],
            prior_facts=[prior],
            growth=growth,
        )
        assert outcome.channel is RouteChannel.CALCULATION
        assert outcome.reason is ProbeReason.CALCULATED
        assert outcome.numeric is not None
        assert outcome.numeric.carrier is NumericCarrier.DETERMINISTIC_CALC
        assert outcome.numeric.value == Decimal("0.2")
        assert outcome.numeric.unit == "ratio"
        assert len(outcome.numeric.input_fact_ids) == 2

    def test_growth_delta_output_carries_unit(self) -> None:
        current, prior = self._pair()
        growth = compute_growth(current, prior, ComparisonKind.YOY, output="delta")
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.YOY, None)),
            [current],
            prior_facts=[prior],
            growth=growth,
            comparison_output="delta",
        )
        assert outcome.numeric is not None
        assert outcome.numeric.value == Decimal("20")
        assert outcome.numeric.unit == "元"
        assert outcome.numeric.scale == 1

    def test_zero_denominator_no_number(self) -> None:
        current, prior = self._pair(prior="0")
        growth = compute_growth(current, prior, ComparisonKind.YOY)
        assert growth.delta is None and growth.rate is None
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.YOY, None)),
            [current],
            prior_facts=[prior],
            growth=growth,
        )
        assert outcome.reason is ProbeReason.ZERO_DENOMINATOR
        assert "zero_denominator" in outcome.reason_detail
        assert outcome.numeric is None

    def test_period_incomparable(self) -> None:
        current, prior = self._pair(prior_end=date(2023, 6, 30))
        growth = compute_growth(current, prior, ComparisonKind.YOY)
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.YOY, None)),
            [current],
            prior_facts=[prior],
            growth=growth,
        )
        assert outcome.reason is ProbeReason.PERIOD_INCOMPARABLE
        assert outcome.numeric is None

    def test_currency_mismatch(self) -> None:
        current, _prior = self._pair()
        other = ScopedFactView(
            fact=FactView(
                fact_id=uuid.uuid4(),
                entity_id=_ENTITY,
                metric_code="total_revenue",
                scope="consolidated",
                period_type=PeriodType.DURATION,
                period_end=date(2023, 12, 31),
                period_start=date(2023, 1, 1),
                unit="美元",
                scale=1,
                currency="USD",
                value=Decimal("100"),
                label="",
                extractor="rule",
                confidence=Decimal("1"),
                unit_source="table",
                period_precision="exact",
                xbrl_agreement="no_data",
                source=FactSource(1, 2, 3, uuid.uuid4(), None),
                chosen_reason=None,
            ),
            doc_id=_DOC,
            file_hash="a" * 64,
        )
        growth = compute_growth(current, other, ComparisonKind.YOY)
        assert growth.reason == ProbeReason.IDENTITY_MISMATCH.value

    def test_missing_prior(self) -> None:
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.YOY, None)),
            [_view()],
            prior_facts=[],
        )
        assert outcome.reason is ProbeReason.MISSING_PRIOR
        assert outcome.numeric is None

    def test_absolute_delta_without_base(self) -> None:
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.ABSOLUTE_DELTA, None)),
            [],
        )
        assert outcome.reason is ProbeReason.MISSING_PRIOR

    def test_share_operator_clarifies(self) -> None:
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.SHARE, None)),
            [],
        )
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.UNSUPPORTED_OPERATOR


class TestFormulaCalc:
    def test_gross_margin_calculated(self) -> None:
        gross = _view(metric_code="gross_profit", value=Decimal("35"))
        revenue = _view(metric_code="total_revenue", value=Decimal("100"))
        outcome = decide_route(
            _parsed(Intent.COMPUTE, metric_code="gross_margin", comparison=None),
            [gross, revenue],
            calc=_calculate("gross_margin", [gross, revenue]),
            calc_direct=[gross, revenue],
        )
        assert outcome.channel is RouteChannel.CALCULATION
        assert outcome.reason is ProbeReason.CALCULATED
        assert outcome.numeric is not None
        assert outcome.numeric.carrier is NumericCarrier.DETERMINISTIC_CALC
        assert outcome.numeric.value == Decimal("0.35")
        assert len(outcome.numeric.input_fact_ids) == 2

    def test_missing_input(self) -> None:
        revenue = _view(metric_code="total_revenue", value=Decimal("100"))
        from app.facts.calculations import CalculationResult

        outcome = decide_route(
            _parsed(Intent.COMPUTE, metric_code="gross_margin", comparison=None),
            [revenue],
            calc=CalculationResult(
                "gross_margin",
                None,
                "gross_profit / total_revenue",
                (),
                "输入 gross_profit 缺失或存在歧义",
            ),
            calc_direct=[revenue],
        )
        assert outcome.channel is RouteChannel.CALCULATION
        assert outcome.reason is ProbeReason.MISSING_INPUTS
        assert outcome.numeric is None

    def test_non_computed_metric_clarifies(self) -> None:
        outcome = decide_route(
            _parsed(Intent.COMPUTE, metric_code="net_income", comparison=None),
            [],
        )
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.UNSUPPORTED_OPERATOR


class TestTextAndComposite:
    def test_text_evidence_routes_to_text(self) -> None:
        outcome = decide_route(_parsed(Intent.TEXT_EVIDENCE), [])
        assert outcome.channel is RouteChannel.TEXT_RETRIEVAL

    def test_diagnostic_keeps_facts_as_auxiliary(self) -> None:
        facts = [_view()]
        outcome = decide_route(_parsed(Intent.DIAGNOSTIC), facts)
        assert outcome.channel is RouteChannel.COMPOSITE
        assert outcome.reason is ProbeReason.DIAGNOSTIC
        assert outcome.facts == tuple(facts)  # 解释题不丢数值子需求


class TestNumericSlotInvariant:
    """§五 数值载体不变量：载体与来源互证。"""

    def test_fact_carrier_requires_fact_id(self) -> None:
        with pytest.raises(ValueError, match="fact_id"):
            NumericSlot(
                value=Decimal("1"),
                unit="元",
                scale=1,
                currency="CNY",
                carrier=NumericCarrier.COMMITTED_FACT,
            )

    def test_table_carrier_requires_locator(self) -> None:
        with pytest.raises(ValueError, match="单元格稳定定位符"):
            NumericSlot(
                value=Decimal("1"),
                unit="元",
                scale=1,
                currency="CNY",
                carrier=NumericCarrier.TABLE_CELL,
                doc_id=_DOC,
            )

    def test_calc_carrier_requires_formula_and_inputs(self) -> None:
        with pytest.raises(ValueError, match="公式与全部输入"):
            NumericSlot(
                value=Decimal("1"),
                unit="ratio",
                scale=1,
                currency=None,
                carrier=NumericCarrier.DETERMINISTIC_CALC,
                calc_formula="",
                input_fact_ids=(),
            )

    def test_non_finite_rejected(self) -> None:
        with pytest.raises(ValueError, match="有限"):
            NumericSlot(
                value=Decimal("NaN"),
                unit="元",
                scale=1,
                currency="CNY",
                carrier=NumericCarrier.COMMITTED_FACT,
                fact_id=uuid.uuid4(),
                doc_id=_DOC,
            )


class TestGoldenConsistency:
    def test_average_bases_match_calculations(self) -> None:
        """公式里的每个名字必须是 metric code 或在 _AVERAGE_BASES 里。

        calculations.py 的 `average_codes` 是函数内局部字典，改那边不会
        在这里报错——所以用 golden 测试把两处钉在一起（ADR-0014 教训：
        词表静默失效）。
        """
        import ast

        for metric in all_metrics():
            if not metric.is_computed or not metric.calc_formula:
                continue
            names = {
                node.id
                for node in ast.walk(ast.parse(metric.calc_formula, mode="eval"))
                if isinstance(node, ast.Name)
            }
            from app.facts.metric_dict import by_code

            for name in names:
                assert by_code(name) is not None or name in _AVERAGE_BASES, (
                    f"{metric.code} 的公式引用 {name}：既不是 metric code，"
                    "也不在 rag/structured._AVERAGE_BASES（两处必须同步）"
                )


class TestRunStructured:
    """执行层装载纪律（猴子补丁，不连库）。"""

    @pytest.mark.asyncio
    async def test_unresolvable_entity_clarifies(self, monkeypatch) -> None:
        async def fake_resolve(session, name):
            return None

        monkeypatch.setattr(structured_module, "resolve_entity_id", fake_resolve)
        parsed = analyze(
            "贵州茅台2024年营业收入是多少",
            explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_name="贵州茅台"),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.MISSING_ENTITY

    @pytest.mark.asyncio
    async def test_fact_query_passes_doc_scope(self, monkeypatch) -> None:
        captured: dict = {}

        async def fake_resolve(session, name):
            return _ENTITY2

        async def fake_query(session, **kwargs):
            captured.update(kwargs)
            return []

        monkeypatch.setattr(structured_module, "resolve_entity_id", fake_resolve)
        monkeypatch.setattr(structured_module, "query_facts_scoped", fake_query)
        parsed = analyze(
            "贵州茅台2024年营业收入是多少",
            explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_name="贵州茅台"),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.channel is RouteChannel.TABLE_FALLBACK  # 范围内无事实
        assert captured["allowed_doc_ids"] == frozenset({_DOC})
        assert captured["entity_id"] == _ENTITY2  # 名字解析后的 id，不带全库查
        assert captured["metric_code"] == "total_revenue"

    @pytest.mark.asyncio
    async def test_growth_loads_both_windows(self, monkeypatch) -> None:
        calls: list[dict] = []

        async def fake_resolve(session, name):
            return _ENTITY

        async def fake_query(session, **kwargs):
            calls.append(kwargs)
            period_end = kwargs.get("period_end")
            if period_end == date(2024, 12, 31):
                return [_view(value=Decimal("120"))]
            if period_end == date(2023, 12, 31):
                return [
                    _view(
                        value=Decimal("100"),
                        period_end=date(2023, 12, 31),
                        period_start=date(2023, 1, 1),
                    )
                ]
            return []

        monkeypatch.setattr(structured_module, "resolve_entity_id", fake_resolve)
        monkeypatch.setattr(structured_module, "query_facts_scoped", fake_query)
        parsed = analyze(
            "2024年营业收入同比增长了多少",
            explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.channel is RouteChannel.CALCULATION
        assert outcome.reason is ProbeReason.CALCULATED
        assert outcome.numeric is not None
        assert outcome.numeric.value == Decimal("0.2")
        period_ends = [call.get("period_end") for call in calls]
        assert date(2024, 12, 31) in period_ends and date(2023, 12, 31) in period_ends


def _calculate(metric_code: str, facts: list[ScopedFactView]):
    from app.facts.calculations import calculate_metric

    return calculate_metric(metric_code, [f.fact for f in facts])


class TestPeriodPushdown:
    """F-03：完整期间窗下推 + 公式题目标期绑定。"""

    @pytest.mark.asyncio
    async def test_fact_query_pushes_full_window(self, monkeypatch) -> None:
        captured: dict = {}

        async def fake_query(session, **kwargs):
            captured.update(kwargs)
            return []

        monkeypatch.setattr(structured_module, "query_facts_scoped", fake_query)
        parsed = analyze(
            "贵州茅台2024年下半年营业收入是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids={_DOC},
                entity_id=_ENTITY,
                period_start=date(2024, 7, 1),
                period_end=date(2024, 12, 31),
            ),
        )
        await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert captured["period_end"] == date(2024, 12, 31)
        assert captured["period_start"] == date(2024, 7, 1)
        assert captured["period_type"] == "duration"

    @pytest.mark.asyncio
    async def test_formula_binds_requested_period(self, monkeypatch) -> None:
        """请求 2023 年的公式题不得使用 2024 年的输入（旧年度/新年度混用）。"""
        facts = [
            _view(
                metric_code="gross_profit",
                value=Decimal(40),
                period_end=date(2024, 12, 31),
                period_start=date(2024, 1, 1),
            ),
            _view(
                metric_code="total_revenue",
                value=Decimal(100),
                period_end=date(2024, 12, 31),
                period_start=date(2024, 1, 1),
            ),
            _view(
                metric_code="gross_profit",
                value=Decimal(20),
                period_end=date(2023, 12, 31),
                period_start=date(2023, 1, 1),
            ),
            _view(
                metric_code="total_revenue",
                value=Decimal(80),
                period_end=date(2023, 12, 31),
                period_start=date(2023, 1, 1),
            ),
        ]

        async def fake_query(session, **kwargs):
            return list(facts)

        monkeypatch.setattr(structured_module, "query_facts_scoped", fake_query)
        parsed = analyze(
            "计算2023年毛利率",
            explicit=ExplicitConstraints(
                allowed_doc_ids={_DOC},
                entity_id=_ENTITY,
                metric_code="gross_margin",
                period_start=date(2023, 1, 1),
                period_end=date(2023, 12, 31),
            ),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.numeric is not None
        assert outcome.numeric.value == Decimal("0.25")  # 20/80，不是 2024 年的 0.4
        assert all(f.period_end == date(2023, 12, 31) for f in outcome.input_facts)


class TestGrowthInputUniqueness:
    """F-04：两期输入的身份与唯一值判定（不把排序当唯一性裁决）。"""

    def _yoy(self, **parsed_kwargs):
        base = {"intent": Intent.COMPUTE, "comparison": Comparison(ComparisonKind.YOY, None)}
        base.update(parsed_kwargs)
        return _parsed(**base)

    def _prior(self, value: Decimal = Decimal("80")) -> ScopedFactView:
        return _view(period_end=date(2023, 12, 31), period_start=date(2023, 1, 1), value=value)

    def test_conflicting_current_period_clarifies(self) -> None:
        current = _view(value=Decimal("100"))
        conflicting = _view(value=Decimal("200"))  # 同身份、互斥值
        outcome = decide_route(self._yoy(), [current, conflicting], prior_facts=[self._prior()])
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.CONFLICTING_VALUES
        assert outcome.numeric is None
        assert len(outcome.candidates) == 2  # 冲突候选完整保留（不取 [0]）
        assert [str(f.value) for f in outcome.facts] == ["100", "200"]

    def test_conflicting_prior_period_clarifies(self) -> None:
        outcome = decide_route(
            self._yoy(),
            [_view(value=Decimal("100"))],
            prior_facts=[self._prior(Decimal("80")), self._prior(Decimal("90"))],
        )
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.CONFLICTING_VALUES
        assert outcome.numeric is None

    def test_imprecise_period_rejected(self) -> None:
        current = _view(period_precision="year")
        growth = compute_growth(current, self._prior(), ComparisonKind.YOY)
        assert growth.rate is None and growth.delta is None
        assert growth.reason == ProbeReason.PERIOD_INCOMPARABLE.value

    def test_authority_mismatch_rejected(self) -> None:
        from dataclasses import replace

        current = replace(_view(), fact=replace(_view().fact, xbrl_agreement="mismatch"))
        growth = compute_growth(current, self._prior(), ComparisonKind.YOY)
        assert growth.rate is None
        assert growth.reason == ProbeReason.AUTHORITY_MISMATCH.value


class TestSequentialComparability:
    """F-05：环比比的"基期是否紧邻"，不是两期月日相同。"""

    def test_adjacent_quarters_are_comparable(self) -> None:
        current = _view(period_end=date(2024, 6, 30), period_start=date(2024, 4, 1))
        prior = _view(period_end=date(2024, 3, 31), period_start=date(2024, 1, 1))
        growth = compute_growth(current, prior, ComparisonKind.SEQUENTIAL)
        assert growth.rate is not None and growth.reason is None

    def test_non_adjacent_window_is_incomparable(self) -> None:
        current = _view(period_end=date(2024, 6, 30), period_start=date(2024, 4, 1))
        other = _view(period_end=date(2024, 9, 30), period_start=date(2024, 7, 1))
        growth = compute_growth(current, other, ComparisonKind.SEQUENTIAL)
        assert growth.rate is None
        assert growth.reason == ProbeReason.PERIOD_INCOMPARABLE.value


class TestGrowthAmountOutput:
    """F-06：增长额的输出目标语义与原单位口径。"""

    def _prior(self, value: Decimal = Decimal("80")) -> ScopedFactView:
        return _view(period_end=date(2023, 12, 31), period_start=date(2023, 1, 1), value=value)

    def test_amount_output_delivers_delta_in_unit(self) -> None:
        growth = compute_growth(_view(value=Decimal("100")), self._prior(), ComparisonKind.YOY)
        outcome = decide_route(
            _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.YOY, None)),
            [_view(value=Decimal("100"))],
            prior_facts=[self._prior()],
            growth=growth,
            comparison_output="delta",
        )
        assert outcome.numeric is not None
        assert outcome.numeric.value == Decimal("20")
        assert outcome.numeric.unit == "元"
        assert outcome.numeric.scale == 1

    def test_delta_slot_scale_matches_absolute_delta(self) -> None:
        """百万元口径：槽值 × scale 必须等于绝对差额（不二次应用 scale）。"""
        current = _view(value=Decimal("100"), unit="million", scale=1000000)
        prior = _view(
            period_end=date(2023, 12, 31),
            period_start=date(2023, 1, 1),
            value=Decimal("80"),
            unit="million",
            scale=1000000,
        )
        growth = compute_growth(current, prior, ComparisonKind.YOY, output="delta")
        assert growth.delta == Decimal("20000000")
        slot = _growth_slot(growth, current, output="delta")
        assert slot.value * slot.scale == growth.delta  # 20 × 1e6，不是 2e13

    @pytest.mark.asyncio
    async def test_run_structured_amount_query_returns_amount(self, monkeypatch) -> None:
        async def fake_query(session, **kwargs):
            if kwargs.get("period_end") == date(2024, 12, 31):
                return [_view(value=Decimal("100"))]
            return [self._prior()]

        monkeypatch.setattr(structured_module, "query_facts_scoped", fake_query)
        parsed = analyze(
            "2024年营业收入同比增长额是多少",
            explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.numeric is not None
        assert outcome.numeric.value == Decimal("20")  # 金额，不是 0.25 比率
        assert outcome.numeric.unit == "元"

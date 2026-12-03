"""P3 结构化探针路由单测：§五 行为矩阵 + F-02 计算契约（v1.3 方案）。

不连库：`decide_route` 是纯函数直接喂 ScopedFactView；`run_structured`
用猴子补丁替换 entity 解析与范围查询，验证装载纪律（scope/基期/不查全库）。
"""

from __future__ import annotations

import time
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

import app.rag.structured as structured_module
from app.errors import ErrorCode, RetrievalBudgetExhaustedError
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


@pytest.mark.parametrize(
    ("prior_start", "expected_rate"),
    [(date(2023, 10, 1), Decimal("0.25")), (date(2023, 9, 24), None)],
)
def test_week_based_yoy_binds_and_compares_the_same_fiscal_period(
    prior_start: date, expected_rate: Decimal | None
) -> None:
    query = analyze(
        "2024-09-29 至 2025-09-27合并营业收入同比增长率是多少",
        explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, metric_code="total_revenue"),
    )
    assert query.comparison is not None
    base = query.comparison.base_period
    assert base is not None
    assert (base.period_start, base.period_end) == (date(2023, 10, 1), date(2024, 9, 28))
    current = _view(period_start=date(2024, 9, 29), period_end=date(2025, 9, 27))
    prior = _view(period_start=prior_start, period_end=date(2024, 9, 28), value=Decimal("80"))
    assert compute_growth(current, prior, ComparisonKind.YOY).rate == expected_rate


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

    @pytest.mark.parametrize("value", ["100", "110"])
    def test_same_period_reports_need_version_selection(self, value: str) -> None:
        original = replace(_view(), source_version=1)
        revised = replace(
            _view(value=Decimal(value)),
            doc_id=_DOC2,
            file_hash="b" * 64,
            source_version=2,
            supersedes_id=_DOC,
        )
        parsed = _parsed(Intent.FACT_QUERY)
        parsed = replace(
            parsed,
            constraints=replace(parsed.constraints, allowed_doc_ids=frozenset({_DOC, _DOC2})),
        )
        outcome = decide_route(parsed, [revised, original])
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.reason is ProbeReason.AMBIGUOUS_IDENTITY
        assert outcome.numeric is None and len(outcome.candidates) == 2
        assert "报告版本" in outcome.reason_detail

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

    @pytest.mark.parametrize(
        ("defect", "expected"),
        [
            (None, None),
            ("old_report", ProbeReason.IDENTITY_MISMATCH),
            ("other_row", ProbeReason.IDENTITY_MISMATCH),
            ("ordinary_fact", ProbeReason.IDENTITY_MISMATCH),
            ("zero", ProbeReason.NON_POSITIVE_BASE),
            ("negative", ProbeReason.NON_POSITIVE_BASE),
        ],
    )
    def test_a_share_annual_yoy_uses_the_same_report_row(self, defect, expected):
        current, prior = self._pair()
        current = replace(
            current, fact=replace(current.fact, metric_code="annual_current_total_revenue")
        )
        source = replace(prior.fact.source, col=4, row=3 if defect == "other_row" else 2)
        prior = replace(
            prior,
            doc_id=_DOC2 if defect == "old_report" else _DOC,
            fact=replace(
                prior.fact,
                source=source,
                metric_code="total_revenue"
                if defect == "ordinary_fact"
                else "annual_comparative_total_revenue",
                value=Decimal(0 if defect == "zero" else -100 if defect == "negative" else 100),
            ),
        )
        growth = compute_growth(current, prior, ComparisonKind.YOY, annual_metric="total_revenue")
        assert growth.reason == (expected.value if expected is not None else None)
        assert growth.rate == (Decimal("0.2") if expected is None else None)

    @pytest.mark.parametrize("relation", [None, _DOC])
    def test_growth_respects_explicit_revision_relation(self, relation) -> None:
        current, prior = self._pair()
        current = replace(current, doc_id=_DOC2, source_version=2, supersedes_id=relation)
        prior = replace(prior, source_version=1)
        parsed = _parsed(Intent.COMPUTE, comparison=Comparison(ComparisonKind.YOY, None))
        parsed = replace(
            parsed,
            constraints=replace(parsed.constraints, allowed_doc_ids=frozenset({_DOC, _DOC2})),
        )
        outcome = decide_route(parsed, [current], prior_facts=[prior])
        if relation is None:
            assert outcome.numeric is not None and outcome.numeric.value == Decimal("0.2")
        else:
            assert outcome.channel is RouteChannel.CLARIFY
            assert outcome.reason is ProbeReason.AMBIGUOUS_IDENTITY
            assert outcome.numeric is None and "修订版本" in outcome.reason_detail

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

    def test_formula_rejects_mixing_revisions(self) -> None:
        gross = replace(_view(metric_code="gross_profit", value=Decimal("35")), source_version=1)
        revenue = replace(
            _view(metric_code="total_revenue"),
            doc_id=_DOC2,
            source_version=2,
            supersedes_id=_DOC,
        )
        facts = [gross, revenue]
        parsed = _parsed(Intent.COMPUTE, metric_code="gross_margin")
        parsed = replace(
            parsed,
            constraints=replace(parsed.constraints, allowed_doc_ids=frozenset({_DOC, _DOC2})),
        )
        outcome = decide_route(
            parsed, facts, calc=_calculate("gross_margin", facts), calc_direct=facts
        )
        assert outcome.channel is RouteChannel.CLARIFY
        assert outcome.numeric is None
        assert "不同修订版本" in outcome.reason_detail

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


class TestSubAnnualNaturalLanguage:
    """R-04：问句到事实筛选、计算的完整入口（不靠人工补齐的日期窗）。"""

    FIXTURES = (
        # (period_start, period_end, value)：全年 + 两个季度 + 两个半年
        (date(2024, 1, 1), date(2024, 12, 31), Decimal("120")),
        (date(2023, 1, 1), date(2023, 12, 31), Decimal("100")),
        (date(2024, 4, 1), date(2024, 6, 30), Decimal("60")),
        (date(2024, 1, 1), date(2024, 3, 31), Decimal("40")),
        (date(2024, 1, 1), date(2024, 6, 30), Decimal("50")),
        (date(2023, 1, 1), date(2023, 6, 30), Decimal("40")),
    )

    def _fixture_views(self) -> list[ScopedFactView]:
        return [
            _view(period_start=start, period_end=end, value=value)
            for start, end, value in self.FIXTURES
        ]

    def _dimension_filtering_query(self, views: list[ScopedFactView]):
        """范围查询替身：按文档/主体/指标/起止/类型/口径/币种逐维过滤。"""

        async def scoped_query(_session, *, allowed_doc_ids, historical_revisions=(), **kwargs):
            assert not historical_revisions
            selected = []
            for fact in views:
                if fact.doc_id not in allowed_doc_ids:
                    continue
                if all(
                    wanted is None or getattr(fact, key) == wanted for key, wanted in kwargs.items()
                ):
                    selected.append(fact)
            return selected

        return scoped_query

    @pytest.mark.asyncio
    async def test_natural_q2_sequential_uses_q1_base(self, monkeypatch) -> None:
        monkeypatch.setattr(
            structured_module,
            "query_facts_scoped",
            self._dimension_filtering_query(self._fixture_views()),
        )
        parsed = analyze(
            "2024年二季度营业收入环比增长率是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids={_DOC},
                entity_id=_ENTITY,
                scope=Scope.CONSOLIDATED,
                currency="CNY",
            ),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.reason is ProbeReason.CALCULATED
        assert outcome.numeric is not None
        # Q2 60 → Q1 40：正确环比 0.5；问句曾被全年默认吞掉算成 0.2
        assert outcome.numeric.value == Decimal("0.5")

    @pytest.mark.asyncio
    async def test_adjacent_thirteen_week_quarters_use_the_exact_prior_window(self, monkeypatch):
        views = [
            _view(period_start=date(2024, 6, 2), period_end=date(2024, 8, 31), value=Decimal("60")),
            _view(period_start=date(2024, 3, 3), period_end=date(2024, 6, 1), value=Decimal("40")),
            _view(period_start=date(2024, 3, 2), period_end=date(2024, 6, 1), value=Decimal("10")),
        ]
        monkeypatch.setattr(
            structured_module, "query_facts_scoped", self._dimension_filtering_query(views)
        )
        parsed = analyze(
            "2024-06-02 至 2024-08-31营业收入环比增长率是多少",
            explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.reason is ProbeReason.CALCULATED
        assert outcome.numeric is not None and outcome.numeric.value == Decimal("0.5")

    @pytest.mark.asyncio
    async def test_natural_h1_yoy_uses_prior_h1(self, monkeypatch) -> None:
        monkeypatch.setattr(
            structured_module,
            "query_facts_scoped",
            self._dimension_filtering_query(self._fixture_views()),
        )
        parsed = analyze(
            "2024年上半年营业收入同比增长率是多少",
            explicit=ExplicitConstraints(
                allowed_doc_ids={_DOC},
                entity_id=_ENTITY,
                scope=Scope.CONSOLIDATED,
                currency="CNY",
            ),
        )
        outcome = await run_structured(session=None, parsed=parsed)  # type: ignore[arg-type]
        assert outcome.reason is ProbeReason.CALCULATED
        assert outcome.numeric is not None
        # H1-2024 50 → H1-2023 40：正确同比 0.25；全年默认会算成 0.2
        assert outcome.numeric.value == Decimal("0.25")


class TestLeapYearYoyComparability:
    """R-06：闰日对齐的同比基期必须被自己的比较逻辑接受。"""

    @pytest.mark.parametrize("point", [False, True])
    def test_leap_february_yoy_is_comparable(self, point: bool) -> None:
        metric_code = "total_assets" if point else "total_revenue"
        period_type = PeriodType.POINT_IN_TIME if point else PeriodType.DURATION
        current = _view(
            metric_code=metric_code,
            period_type=period_type,
            period_start=None if point else date(2024, 2, 1),
            period_end=date(2024, 2, 29),
            value=Decimal("100"),
        )
        prior = _view(
            metric_code=metric_code,
            period_type=period_type,
            period_start=None if point else date(2023, 2, 1),
            period_end=date(2023, 2, 28),
            value=Decimal("80"),
        )
        growth = compute_growth(current, prior, ComparisonKind.YOY)
        assert growth.reason is None
        assert growth.rate == Decimal("0.25")

    def test_non_aligned_yoy_base_still_rejected(self) -> None:
        current = _view(period_start=date(2024, 2, 1), period_end=date(2024, 2, 29))
        other = _view(
            period_start=date(2023, 6, 1), period_end=date(2023, 6, 30), value=Decimal("80")
        )
        growth = compute_growth(current, other, ComparisonKind.YOY)
        assert growth.reason == ProbeReason.PERIOD_INCOMPARABLE.value


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query",
    [
        "2024年Q2营业收入环比增长率是多少",
        "2024Q2 营业收入环比增长率是多少",
        "FY2024 Q2 营业收入环比增长率是多少",
    ],
)
async def test_rr01_quarter_loader_returns_quarter_rate(monkeypatch, query: str) -> None:
    fixture = TestSubAnnualNaturalLanguage()
    monkeypatch.setattr(
        structured_module,
        "query_facts_scoped",
        fixture._dimension_filtering_query(fixture._fixture_views()),
    )
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(
            allowed_doc_ids={_DOC}, entity_id=_ENTITY, scope=Scope.CONSOLIDATED, currency="CNY"
        ),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.numeric is not None
    assert outcome.numeric.value == Decimal("0.5")


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["2024年营业收入季度是多少", "2024年营业收入半年趋势是否异常"])
async def test_rr01_ambiguous_period_never_queries_facts(monkeypatch, query: str) -> None:
    async def forbidden(*args, **kwargs):
        pytest.fail("模糊期间不得查询事实")

    monkeypatch.setattr(structured_module, "query_facts_scoped", forbidden)
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY))
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.channel is RouteChannel.CLARIFY
    assert outcome.reason is ProbeReason.AMBIGUOUS_IDENTITY


@pytest.mark.asyncio
async def test_rr05_inverse_leap_month_loading(monkeypatch) -> None:
    current = _view(
        period_start=date(2025, 2, 1), period_end=date(2025, 2, 28), value=Decimal("100")
    )
    prior = _view(period_start=date(2024, 2, 1), period_end=date(2024, 2, 29), value=Decimal("80"))
    assert compute_growth(current, prior, ComparisonKind.YOY).rate == Decimal("0.25")
    monkeypatch.setattr(
        structured_module,
        "query_facts_scoped",
        TestSubAnnualNaturalLanguage()._dimension_filtering_query([current, prior]),
    )
    parsed = analyze(
        "同比增长率是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={_DOC},
            entity_id=_ENTITY,
            metric_code=current.metric_code,
            period_type=PeriodType.DURATION,
            period_start=current.period_start,
            period_end=current.period_end,
        ),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.numeric is not None
    assert outcome.numeric.value == Decimal("0.25")


@pytest.mark.parametrize("start, point", [(None, True), (date(2025, 2, 2), False)])
def test_rr05_anniversary_semantics_preserved(start, point: bool) -> None:
    from app.rag.query_analysis import yoy_base_dates

    assert yoy_base_dates(
        period_type=PeriodType.POINT_IN_TIME if point else PeriodType.DURATION,
        period_start=start,
        period_end=date(2025, 2, 28),
    ) == (None if start is None else date(2024, 2, 2), date(2024, 2, 28))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query, kwargs, expected_window, wrong_window",
    [
        (
            "2024年营业收入是多少",
            {"period_start": date(2024, 4, 1)},
            (date(2024, 4, 1), date(2024, 12, 31)),
            (date(2024, 1, 1), date(2024, 12, 31)),
        ),
        (
            "2024年4月1日至2024年6月30日营业收入是多少",
            {},
            (date(2024, 4, 1), date(2024, 6, 30)),
            (date(2024, 1, 1), date(2024, 4, 1)),
        ),
        (
            "2024年前三季度营业收入是多少",
            {},
            (date(2024, 1, 1), date(2024, 9, 30)),
            (date(2024, 7, 1), date(2024, 9, 30)),
        ),
        (
            "2024H1 营业收入是多少",
            {},
            (date(2024, 1, 1), date(2024, 6, 30)),
            (date(2024, 1, 1), date(2024, 12, 31)),
        ),
    ],
)
async def test_rrr01_rrr03_loading_preserves_period(
    monkeypatch, query, kwargs, expected_window, wrong_window
) -> None:
    expected = _view(
        period_start=expected_window[0], period_end=expected_window[1], value=Decimal("180")
    )
    wrong = _view(period_start=wrong_window[0], period_end=wrong_window[1], value=Decimal("70"))
    monkeypatch.setattr(
        structured_module,
        "query_facts_scoped",
        TestSubAnnualNaturalLanguage()._dimension_filtering_query([expected, wrong]),
    )
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(
            allowed_doc_ids={_DOC}, entity_id=_ENTITY, metric_code="total_revenue", **kwargs
        ),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.numeric is not None and outcome.numeric.value == Decimal("180")


@pytest.mark.asyncio
async def test_rrr02_invalid_query_never_loads_clamped_date(monkeypatch) -> None:
    async def forbidden(*args, **kwargs):
        pytest.fail("非法日期不得查询改写后的事实")

    monkeypatch.setattr(structured_module, "query_facts_scoped", forbidden)
    parsed = analyze(
        "2024年2月30日营业收入是多少",
        explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.channel is RouteChannel.CLARIFY
    assert outcome.numeric is None


@pytest.mark.asyncio
async def test_rrr06_diagnostic_only_loads_requested_window_and_type(monkeypatch) -> None:
    annual = _view(value=Decimal("120"))
    half = _view(period_start=date(2024, 7, 1), value=Decimal("50"))
    wrong_type = _view(period_type=PeriodType.POINT_IN_TIME, period_start=None)
    calls = []
    query = TestSubAnnualNaturalLanguage()._dimension_filtering_query([annual, half, wrong_type])

    async def recording(session, **kwargs):
        calls.append(kwargs)
        return await query(session, **kwargs)

    monkeypatch.setattr(structured_module, "query_facts_scoped", recording)
    parsed = analyze(
        "2024年下半年营业收入趋势是否异常",
        explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.facts == (half,)
    assert calls[0]["period_start"] == date(2024, 7, 1)
    assert calls[0]["period_type"] == "duration"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query,kwargs,start,end,wrong_start,wrong_end",
    [
        (
            "2024Q4 营业收入是多少",
            {"period_end": date(2024, 12, 31)},
            date(2024, 10, 1),
            date(2024, 12, 31),
            date(2024, 1, 1),
            date(2024, 12, 31),
        ),
        (
            "2024年1-3月营业收入是多少",
            {},
            date(2024, 1, 1),
            date(2024, 3, 31),
            date(2024, 1, 1),
            date(2024, 1, 3),
        ),
        (
            "2024年1至3月营业收入是多少",
            {},
            date(2024, 1, 1),
            date(2024, 3, 31),
            date(2024, 1, 1),
            date(2024, 12, 31),
        ),
        (
            "截至2024年上半年营业收入是多少",
            {},
            date(2024, 1, 1),
            date(2024, 6, 30),
            date(2024, 1, 1),
            date(2024, 12, 31),
        ),
    ],
)
async def test_r401_r402_r404_loading_keeps_requested_duration(
    monkeypatch, query, kwargs, start, end, wrong_start, wrong_end
) -> None:
    expected = _view(period_start=start, period_end=end, value=Decimal("180"))
    wrong = _view(period_start=wrong_start, period_end=wrong_end, value=Decimal("70"))
    monkeypatch.setattr(
        structured_module,
        "query_facts_scoped",
        TestSubAnnualNaturalLanguage()._dimension_filtering_query([expected, wrong]),
    )
    parsed = analyze(
        query,
        explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY, **kwargs),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.numeric is not None and outcome.numeric.value == Decimal("180")
    assert outcome.facts == (expected,)


@pytest.mark.asyncio
async def test_r401_partial_end_does_not_answer_missing_quarter_with_annual(monkeypatch) -> None:
    monkeypatch.setattr(
        structured_module,
        "query_facts_scoped",
        TestSubAnnualNaturalLanguage()._dimension_filtering_query([_view(value=Decimal("120"))]),
    )
    parsed = analyze(
        "2024Q4 营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={_DOC}, entity_id=_ENTITY, period_end=date(2024, 12, 31)
        ),
    )
    outcome = await run_structured(None, parsed)  # type: ignore[arg-type]
    assert outcome.reason is ProbeReason.FACT_ABSENT and outcome.numeric is None


@pytest.mark.asyncio
async def test_probe_budget_exhausted_raises_instead_of_empty_outcome(monkeypatch) -> None:
    """ADR-0013：预算尽了必须显式超时，不能悄悄给出"证据不足"。

    空 `StructuredOutcome` 是**合法业务结论**（库里没这个事实 → insufficient），
    而"没时间查"是运维事件。两者的处置完全不同，所以不许互相伪装。
    """

    async def forbidden(*args, **kwargs):
        pytest.fail("预算已尽时不得发起事实查询")

    monkeypatch.setattr(structured_module, "query_facts_scoped", forbidden)
    parsed = analyze(
        "2024年营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={_DOC}, entity_id=_ENTITY, scope=Scope.CONSOLIDATED, currency="CNY"
        ),
    )
    with pytest.raises(RetrievalBudgetExhaustedError) as excinfo:
        await run_structured(None, parsed, deadline_monotonic=time.monotonic() - 1.0)  # type: ignore[arg-type]
    assert excinfo.value.error_code is ErrorCode.REQUEST_TIMEOUT
    assert excinfo.value.details["stage"] == "structured_probe"


@pytest.mark.asyncio
async def test_probe_deadline_none_keeps_loading(monkeypatch) -> None:
    """不传 deadline 的老调用方行为不变（探针仍会查询）。"""

    async def loader(*args, **kwargs):
        return []

    monkeypatch.setattr(structured_module, "query_facts_scoped", loader)
    parsed = analyze(
        "2024年营业收入是多少",
        explicit=ExplicitConstraints(
            allowed_doc_ids={_DOC}, entity_id=_ENTITY, scope=Scope.CONSOLIDATED, currency="CNY"
        ),
    )
    outcome = await run_structured(None, parsed, deadline_monotonic=None)  # type: ignore[arg-type]
    assert outcome.channel is RouteChannel.TABLE_FALLBACK


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query",
    ["把营业收入换算成百万美元", "2024年营业收入季度是多少"],
    ids=["numeric_gap", "ambiguous_period"],
)
async def test_zero_query_paths_ignore_probe_deadline(monkeypatch, query: str) -> None:
    """不发查询的提前返回不该被子预算守卫挡住。

    守卫的职责是"不要再发起查询"，而这两条路径一条 SQL 都不发。把守卫放在
    它们前面会让一次**合法的 200 变成 504**：请求确实还有预算走完词法通道，
    却因为在探针入口就被判超时而整体失败。

    （TEXT_EVIDENCE 走同一条 early-return，但要用真正会被解析成纯文本意图的
    问句才能复现；上面两条已经覆盖同一个分支。）
    """

    async def forbidden(*args, **kwargs):
        pytest.fail("零查询路径不得触库")

    monkeypatch.setattr(structured_module, "query_facts_scoped", forbidden)
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={_DOC}, entity_id=_ENTITY))
    # 已耗尽的 deadline：守卫若在这些分支之前，这里会抛 SYS_1010
    outcome = await run_structured(None, parsed, deadline_monotonic=time.monotonic() - 1.0)  # type: ignore[arg-type]
    assert outcome.numeric is None


@pytest.mark.asyncio
async def test_text_evidence_path_ignores_probe_deadline(monkeypatch) -> None:
    """纯文本意图同样不发查询，也不该被子预算挡成 504。"""

    async def forbidden(*args, **kwargs):
        pytest.fail("零查询路径不得触库")

    monkeypatch.setattr(structured_module, "query_facts_scoped", forbidden)
    parsed = _parsed(Intent.TEXT_EVIDENCE)
    outcome = await run_structured(None, parsed, deadline_monotonic=time.monotonic() - 1.0)  # type: ignore[arg-type]
    assert outcome.channel is RouteChannel.TEXT_RETRIEVAL

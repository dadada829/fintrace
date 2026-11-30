"""P3 Query Analysis 单测：确定性解析（v1.3 方案 §四）。

不连库、不调外部模型。重点四组纪律：
- 规则层解析的维度（metric/period/scope/比较算子）；
- LLM 提示**不改变路由**（R-07：LLM 通道关闭时结果不变）；
- 数值问句在 metric 未解析时仍进 FACT_QUERY（F-02，交给 §五 矩阵判
  TABLE_FALLBACK，不悄悄降级成文本检索）；
- 空 allowed_doc_ids 直接拒绝（F-01：空集合不是全库）。
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest

from app.facts.models import PeriodType, Scope
from app.rag.models import ComparisonKind, Intent, ProbeReason, RouteChannel
from app.rag.query_analysis import ExplicitConstraints, analyze, formula_input_codes

_DOC = uuid.uuid4()
_DOC2 = uuid.uuid4()


@pytest.mark.parametrize(
    "query",
    [
        "Was consolidated gross profit measured in fiscal 2024 or fiscal 2025?",
        "合并毛利润是多少？手上有 2024 年和 2025 年两列。",
    ],
)
def test_multiple_years_without_comparison_require_clarification(query):
    from app.rag.structured import decide_route

    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={_DOC}))
    assert parsed.constraints.period is None
    assert decide_route(parsed, ()).channel is RouteChannel.CLARIFY


@pytest.mark.parametrize(
    "query",
    [
        "Snap-on 对产品和服务销售收入的确认条件及计量依据是什么？",
        "Snap-on 境外子公司的资产负债与收支分别按什么汇率折算，折算差额列在哪里？",
        "Dover 如何区分保证类保修和服务类保修，是否各自构成独立履约义务？",
        "公司的资产负债按什么汇率折算？",
        "公司是否将运输费用计入履约义务的成本，采用什么会计处理？",
    ],
)
def test_accounting_disclosure_conditions_are_text_questions(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={_DOC}))
    assert parsed.intent is Intent.TEXT_EVIDENCE
    assert not parsed.looks_numeric


@pytest.mark.parametrize(
    "query",
    [
        "产品销售收入金额是多少？",
        "保修费用是多少？",
        "2024年折算损益金额是多少？",
        "预计保修期限是多少年？",
    ],
)
def test_accounting_policy_words_do_not_override_requested_values(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={_DOC}))
    assert parsed.intent is Intent.FACT_QUERY
    assert parsed.looks_numeric


@pytest.mark.parametrize(
    "query",
    [
        "公司保修政策是否过于激进？",
        "外币折算方法是否存在重大风险？",
        "收入确认政策是否合理？",
    ],
)
def test_accounting_policy_evaluations_still_need_diagnostic_inputs(query):
    parsed = analyze(query, explicit=ExplicitConstraints(allowed_doc_ids={_DOC}))
    assert parsed.intent is Intent.DIAGNOSTIC


def _explicit(**kwargs: object) -> ExplicitConstraints:
    base: dict[str, object] = {"allowed_doc_ids": {_DOC}}
    base.update(kwargs)
    # 测试装潢：mypy 无法从 dict[str, object] 推断具名参数，运行时由调用方保证类型
    return ExplicitConstraints(**base)  # type: ignore[arg-type]


class TestFactQueryParsing:
    def test_direct_numeric_question(self) -> None:
        parsed = analyze("2024年营业收入是多少？", explicit=_explicit())
        assert parsed.intent is Intent.FACT_QUERY
        assert parsed.constraints.metric_code == "total_revenue"
        assert parsed.constraints.period is not None
        assert parsed.constraints.period.period_end == date(2024, 12, 31)
        assert parsed.constraints.period.period_type is PeriodType.DURATION
        assert parsed.constraints.period.precision.value == "year"
        assert parsed.looks_numeric is True
        assert parsed.sources["metric_code"].value == "rule"

    def test_point_in_time_with_explicit_date(self) -> None:
        parsed = analyze("2024年12月31日合并资产总计是多少", explicit=_explicit())
        assert parsed.intent is Intent.FACT_QUERY
        assert parsed.constraints.metric_code == "total_assets"
        assert parsed.constraints.scope is Scope.CONSOLIDATED
        period = parsed.constraints.period
        assert period is not None
        assert period.period_type is PeriodType.POINT_IN_TIME
        assert period.period_start is None
        assert period.period_end == date(2024, 12, 31)
        assert period.precision.value == "exact"

    def test_parent_scope_word(self) -> None:
        parsed = analyze("母公司2023年的净利润是多少", explicit=_explicit())
        assert parsed.constraints.scope is Scope.PARENT
        assert parsed.constraints.metric_code == "net_income"
        assert parsed.constraints.period is not None
        assert parsed.constraints.period.period_end == date(2023, 12, 31)

    def test_fiscal_year_notation(self) -> None:
        parsed = analyze("FY2024 total revenue 是多少", explicit=_explicit())
        assert parsed.constraints.metric_code == "total_revenue"
        assert parsed.constraints.period is not None
        assert parsed.constraints.period.period_end == date(2024, 12, 31)

    def test_metric_not_in_dict_stays_numeric_question(self) -> None:
        """未收录科目 + 数值问句 → FACT_QUERY（由路由矩阵判 TABLE_FALLBACK）。"""
        parsed = analyze("2024年研发投入是多少", explicit=_explicit())
        assert parsed.intent is Intent.FACT_QUERY
        assert parsed.constraints.metric_code is None
        assert parsed.sources["metric_code"].value == "missing"


class TestIntentRouting:
    def test_compute_by_comparison(self) -> None:
        parsed = analyze("2024年营业收入同比增长了多少", explicit=_explicit())
        assert parsed.intent is Intent.COMPUTE
        assert parsed.comparison is not None
        assert parsed.comparison.kind is ComparisonKind.YOY
        # 两期分别记录（F-01/F-02）：本期 2024，基期 2023
        assert parsed.constraints.period is not None
        assert parsed.constraints.period.period_end == date(2024, 12, 31)
        assert parsed.comparison.base_period is not None
        assert parsed.comparison.base_period.period_end == date(2023, 12, 31)
        assert parsed.comparison.base_period.period_start == date(2023, 1, 1)

    def test_comparison_without_period_leaves_base_open(self) -> None:
        """问句没写期间：基期推不出 → None，由探针判 MISSING_PRIOR（不猜）。"""
        parsed = analyze("净利润同比增长额是多少", explicit=_explicit())
        assert parsed.intent is Intent.COMPUTE
        assert parsed.comparison is not None
        assert parsed.comparison.kind is ComparisonKind.YOY
        assert parsed.comparison.base_period is None
        assert parsed.constraints.period is None

    def test_delta_words_switch_output(self) -> None:
        parsed = analyze("2024年净利润同比增长额是多少", explicit=_explicit())
        assert parsed.intent is Intent.COMPUTE
        assert parsed.comparison is not None
        assert parsed.comparison.kind is ComparisonKind.YOY

    def test_absolute_delta_without_base(self) -> None:
        parsed = analyze("收入增长了多少钱", explicit=_explicit())
        assert parsed.comparison is not None
        assert parsed.comparison.kind is ComparisonKind.ABSOLUTE_DELTA
        assert parsed.comparison.base_period is None

    def test_computed_metric_is_compute(self) -> None:
        parsed = analyze("2024年毛利率是多少", explicit=_explicit())
        assert parsed.intent is Intent.COMPUTE
        assert parsed.constraints.metric_code == "gross_margin"

    def test_why_question_is_text(self) -> None:
        parsed = analyze("2024年毛利率为什么下降", explicit=_explicit())
        assert parsed.intent is Intent.TEXT_EVIDENCE

    def test_diagnostic_question(self) -> None:
        parsed = analyze("应收账款增长是否异常", explicit=_explicit())
        assert parsed.intent is Intent.DIAGNOSTIC
        assert parsed.constraints.metric_code == "accounts_receivable_net"

    def test_open_language_falls_to_text(self) -> None:
        parsed = analyze("公司这几年赚钱质量怎么样", explicit=_explicit())
        assert parsed.intent is Intent.DIAGNOSTIC


class TestLlmInvariance:
    """R-07：带不带 LLM 提示，路由字段必须逐字段相同。"""

    def _routing(self, parsed) -> dict:
        return {
            "intent": parsed.intent,
            "metric": parsed.constraints.metric_code,
            "scope": parsed.constraints.scope,
            "period": parsed.constraints.period,
            "comparison": parsed.comparison,
        }

    def test_llm_hint_cannot_change_routing(self) -> None:
        from app.rag.models import LLMEnrichment

        plain = analyze("2024年营业收入是多少", explicit=_explicit())
        hinted = analyze(
            "2024年营业收入是多少",
            explicit=_explicit(),
            llm_enrichment=LLMEnrichment(
                keywords=("无关词",), candidate_metrics=("net_income",), model="fake"
            ),
        )
        assert self._routing(plain) == self._routing(hinted)
        assert hinted.llm_enrichment is not None  # 提示只作记录

    def test_llm_hint_cannot_upgrade_unknown_metric(self) -> None:
        from app.rag.models import LLMEnrichment

        parsed = analyze(
            "2024年公司赚了多少钱",
            explicit=_explicit(),
            llm_enrichment=LLMEnrichment(candidate_metrics=("net_income",), model="fake"),
        )
        assert parsed.constraints.metric_code is None  # 未解析就是未解析


class TestExplicitOverrides:
    def test_explicit_scope_wins_over_rule(self) -> None:
        parsed = analyze(
            "合并口径的2024年净利润是多少",
            explicit=_explicit(scope=Scope.PARENT),
        )
        assert parsed.constraints.scope is Scope.PARENT
        assert parsed.sources["scope"].value == "explicit"

    def test_explicit_metric_and_period(self) -> None:
        parsed = analyze(
            "请问是多少",
            explicit=_explicit(metric_code="total_revenue", period_end=date(2025, 6, 30)),
        )
        assert parsed.constraints.metric_code == "total_revenue"
        assert parsed.constraints.period is not None
        assert parsed.constraints.period.period_end == date(2025, 6, 30)
        assert parsed.constraints.period.precision.value == "exact"

    def test_empty_doc_scope_rejected(self) -> None:
        with pytest.raises(ValueError, match="allowed_doc_ids"):
            analyze("2024年营业收入是多少", explicit=_explicit(allowed_doc_ids=set()))

    def test_multi_doc_scope_kept(self) -> None:
        parsed = analyze(
            "2024年营业收入是多少", explicit=ExplicitConstraints(allowed_doc_ids={_DOC, _DOC2})
        )
        assert parsed.constraints.allowed_doc_ids == frozenset({_DOC, _DOC2})


class TestFormulaHelpers:
    def test_formula_input_codes(self) -> None:
        assert formula_input_codes("gross_margin") == ("gross_profit", "total_revenue")
        assert set(formula_input_codes("roe")) == {"average_equity", "net_income"}
        assert formula_input_codes("total_revenue") == ()

    def test_reason_vocabulary_exists(self) -> None:
        # ProbeReason 词汇表与 §五 矩阵对齐（防止误改名）
        assert ProbeReason.AMBIGUOUS_IDENTITY.value == "ambiguous_identity"
        assert RouteChannel.TABLE_FALLBACK.value == "table_fallback"


class TestSequentialBasePeriod:
    """F-05：环比基期 = 紧邻的前一个等粒度窗口（不是上一年同期间）。"""

    def test_q2_base_is_q1_same_year(self) -> None:
        parsed = analyze(
            "2024年二季度营业收入环比增长是多少",
            explicit=_explicit(period_start=date(2024, 4, 1), period_end=date(2024, 6, 30)),
        )
        comparison = parsed.comparison
        assert comparison is not None
        assert comparison.kind is ComparisonKind.SEQUENTIAL
        base = comparison.base_period
        assert base is not None
        assert (base.period_start, base.period_end) == (date(2024, 1, 1), date(2024, 3, 31))

    def test_q1_base_is_q4_previous_year(self) -> None:
        parsed = analyze(
            "2024年一季度营业收入环比是多少",
            explicit=_explicit(period_start=date(2024, 1, 1), period_end=date(2024, 3, 31)),
        )
        base = parsed.comparison.base_period if parsed.comparison else None
        assert base is not None
        assert (base.period_start, base.period_end) == (date(2023, 10, 1), date(2023, 12, 31))

    def test_annual_sequential_base_is_previous_year(self) -> None:
        """年度窗口的紧邻前一期就是上一财年（闰年也按年月平移，不按天数）。"""
        parsed = analyze("2024年营业收入环比是多少", explicit=_explicit())
        base = parsed.comparison.base_period if parsed.comparison else None
        assert base is not None
        assert (base.period_start, base.period_end) == (date(2023, 1, 1), date(2023, 12, 31))

    def test_point_in_time_sequential_shifts_one_quarter(self) -> None:
        """时点指标环比 = 上一个相邻季度末。"""
        parsed = analyze(
            "2024年6月30日合并资产总计环比是多少",
            explicit=_explicit(period_end=date(2024, 6, 30)),
        )
        base = parsed.comparison.base_period if parsed.comparison else None
        assert base is not None
        assert base.period_end == date(2024, 3, 31)

    def test_yoy_base_still_full_year_shift(self) -> None:
        """同比规则不变：整年平移的同月日窗口。"""
        parsed = analyze(
            "2024年二季度营业收入同比增长是多少",
            explicit=_explicit(period_start=date(2024, 4, 1), period_end=date(2024, 6, 30)),
        )
        base = parsed.comparison.base_period if parsed.comparison else None
        assert base is not None
        assert (base.period_start, base.period_end) == (date(2023, 4, 1), date(2023, 6, 30))


class TestComparisonOutputTarget:
    """F-06：输出目标（比率/金额）随比较算子一起从问句解析。"""

    def test_amount_words_mark_delta_output(self) -> None:
        for text in (
            "2024年营业收入同比增长额是多少",
            "2024年营业收入同比增长量是多少",
            "2024年营业收入环比增长额是多少",
        ):
            parsed = analyze(text, explicit=_explicit())
            assert parsed.comparison is not None
            assert parsed.comparison.output == "delta", text

    def test_rate_words_stay_rate_output(self) -> None:
        for text in (
            "2024年营业收入同比增长率是多少",
            "2024年营业收入同比增长了多少",  # 既有契约：增长多少 = 比率
            "2024年营业收入环比增幅是多少",
        ):
            parsed = analyze(text, explicit=_explicit())
            assert parsed.comparison is not None
            assert parsed.comparison.output == "rate", text


class TestSubAnnualPeriodParsing:
    """R-04：自然语言季度/半年必须解析成子年度窗，不能被全年默认吞掉。"""

    def test_natural_quarter_two_window(self) -> None:
        parsed = analyze("2024年二季度营业收入环比增长率是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (date(2024, 4, 1), date(2024, 6, 30))
        assert period.precision.value == "exact"
        base = parsed.comparison.base_period if parsed.comparison else None
        assert base is not None
        # 环比基期 = 同年紧邻前一期（Q1），不是上一年 Q2
        assert (base.period_start, base.period_end) == (date(2024, 1, 1), date(2024, 3, 31))

    def test_natural_first_half_window_and_yoy_base(self) -> None:
        parsed = analyze("2024年上半年营业收入同比增长率是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (date(2024, 1, 1), date(2024, 6, 30))
        base = parsed.comparison.base_period if parsed.comparison else None
        assert base is not None
        assert (base.period_start, base.period_end) == (date(2023, 1, 1), date(2023, 6, 30))

    def test_quarter_ordinals_and_q_notation(self) -> None:
        for text, expected in (
            ("2024年第一季度是多少", (date(2024, 1, 1), date(2024, 3, 31))),
            ("2024年4季度是多少", (date(2024, 10, 1), date(2024, 12, 31))),
            ("Q3 2024 是多少", (date(2024, 7, 1), date(2024, 9, 30))),
            ("2024年下半年是多少", (date(2024, 7, 1), date(2024, 12, 31))),
        ):
            parsed = analyze(text, explicit=_explicit())
            period = parsed.constraints.period
            assert period is not None, text
            assert (period.period_start, period.period_end) == expected, text

    def test_bare_quarter_word_requires_clarification(self) -> None:
        parsed = analyze("2024年营业收入季度是多少", explicit=_explicit())
        assert parsed.constraints.period is None
        assert parsed.sources["period"].value == "ambiguous"

    def test_plain_year_still_annual(self) -> None:
        parsed = analyze("2024年营业收入是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (date(2024, 1, 1), date(2024, 12, 31))
        assert period.precision.value == "year"


@pytest.mark.parametrize(
    "query",
    [
        "2024年Q2营业收入环比增长率是多少",
        "2024Q2 营业收入环比增长率是多少",
        "FY2024 Q2 营业收入环比增长率是多少",
    ],
)
def test_rr01_adjacent_quarter_notation(query: str) -> None:
    parsed = analyze(query, explicit=_explicit())
    assert parsed.constraints.period is not None
    assert (parsed.constraints.period.period_start, parsed.constraints.period.period_end) == (
        date(2024, 4, 1),
        date(2024, 6, 30),
    )


class TestThirdReviewPeriods:
    def test_rrr01_explicit_start_merges_rule_end_before_comparison(self) -> None:
        parsed = analyze(
            "2024年营业收入同比是多少", explicit=_explicit(period_start=date(2024, 4, 1))
        )
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (date(2024, 4, 1), date(2024, 12, 31))
        assert parsed.sources["period"].value == "explicit"
        assert period.precision.value == "year"  # 期末仍由年份规则补全，保留推导精度
        assert parsed.comparison is not None and parsed.comparison.base_period is not None
        assert parsed.comparison.base_period.period_start == date(2023, 4, 1)

    def test_rrr01_start_without_resolvable_end_requires_clarification(self) -> None:
        parsed = analyze("营业收入是多少", explicit=_explicit(period_start=date(2024, 4, 1)))
        assert parsed.constraints.period is None
        assert parsed.sources["period"].value == "ambiguous"

    def test_rrr02_full_range_preserves_both_dates(self) -> None:
        parsed = analyze("2024年4月1日至2024年6月30日营业收入是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (date(2024, 4, 1), date(2024, 6, 30))

    @pytest.mark.parametrize(
        "query",
        [
            "2024年2月30日营业收入是多少",
            "2024-13-31 营业收入是多少",
            "2024年6月30日至2024年4月1日营业收入是多少",
        ],
    )
    def test_rrr02_invalid_dates_are_ambiguous(self, query: str) -> None:
        parsed = analyze(query, explicit=_explicit())
        assert parsed.constraints.period is None
        assert parsed.sources["period"].value == "ambiguous"

    @pytest.mark.parametrize(
        "text, start, end",
        [
            ("2024年前三季度", date(2024, 1, 1), date(2024, 9, 30)),
            ("2024年前3个季度", date(2024, 1, 1), date(2024, 9, 30)),
            ("2024H1", date(2024, 1, 1), date(2024, 6, 30)),
            ("2024年H2", date(2024, 7, 1), date(2024, 12, 31)),
        ],
    )
    def test_rrr03_cumulative_and_half_year_windows(self, text, start, end) -> None:
        parsed = analyze(text + "营业收入是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (start, end)

    def test_rrr04_api_rejects_reversed_explicit_window(self) -> None:
        from app.api.routers.retrieve import _parse
        from app.api.schemas.retrieve import RetrieveRequest
        from app.errors import ValidationError

        with pytest.raises(ValidationError):
            _parse(
                RetrieveRequest(
                    query="营业收入是多少",
                    allowed_doc_ids=[_DOC],
                    period_start=date(2025, 1, 1),
                    period_end=date(2024, 12, 31),
                )
            )


class TestFourthReviewPeriods:
    def test_r401_explicit_end_preserves_rule_start_and_comparison(self) -> None:
        parsed = analyze(
            "2024Q4 营业收入同比增长率是多少",
            explicit=_explicit(period_end=date(2024, 12, 31)),
        )
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (date(2024, 10, 1), date(2024, 12, 31))
        assert period.period_type is PeriodType.DURATION
        assert parsed.comparison is not None and parsed.comparison.base_period is not None
        assert parsed.comparison.base_period.period_start == date(2023, 10, 1)

    def test_r401_conflicting_partial_end_requires_clarification(self) -> None:
        parsed = analyze("2024Q4 营业收入是多少", explicit=_explicit(period_end=date(2024, 9, 30)))
        assert parsed.constraints.period is None
        assert parsed.sources["period"].value == "ambiguous"

    def test_r401_fiscal_end_does_not_guess_year_start(self) -> None:
        parsed = analyze("FY2026 营业收入是多少", explicit=_explicit(period_end=date(2026, 1, 25)))
        period = parsed.constraints.period
        assert period is not None and period.period_start is None
        assert period.period_end == date(2026, 1, 25)

    def test_r401_explicit_endpoint_overrides_point_query_date(self) -> None:
        parsed = analyze(
            "2024年12月31日总资产是多少", explicit=_explicit(period_end=date(2025, 6, 30))
        )
        period = parsed.constraints.period
        assert period is not None and period.period_type is PeriodType.POINT_IN_TIME
        assert period.period_start is None and period.period_end == date(2025, 6, 30)

    @pytest.mark.parametrize(
        "label,start,end",
        [
            ("2024年1-3月", date(2024, 1, 1), date(2024, 3, 31)),
            ("2024年4-6月", date(2024, 4, 1), date(2024, 6, 30)),
            ("2024年1至3月", date(2024, 1, 1), date(2024, 3, 31)),
            ("2024年1月至3月", date(2024, 1, 1), date(2024, 3, 31)),
        ],
    )
    def test_r402_month_range_preserves_whole_window(self, label, start, end) -> None:
        parsed = analyze(label + "营业收入是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None
        assert (period.period_start, period.period_end) == (start, end)
        assert period.precision.value == "exact"

    @pytest.mark.parametrize(
        "label",
        [
            "2024年13-15月",
            "2024年123-125月",
            "2024年6至4月",
            "2024年1-3月和4-6月",
            "2024年1-3月第二季度",
        ],
    )
    def test_r402_invalid_or_conflicting_month_ranges_are_ambiguous(self, label) -> None:
        parsed = analyze(label + "营业收入是多少", explicit=_explicit())
        assert parsed.constraints.period is None
        assert parsed.sources["period"].value == "ambiguous"

    @pytest.mark.parametrize(
        "query", ["2024-12-311 营业收入是多少", "2024年1月123日营业收入是多少"]
    )
    def test_r402_date_token_cannot_be_partially_consumed(self, query) -> None:
        parsed = analyze(query, explicit=_explicit())
        assert parsed.constraints.period is None
        assert parsed.sources["period"].value == "ambiguous"

    @pytest.mark.parametrize(
        "label,start,end",
        [
            ("截至2024年上半年", date(2024, 1, 1), date(2024, 6, 30)),
            ("截至2024年12月31日止年度", date(2024, 1, 1), date(2024, 12, 31)),
            ("截至2024年1至3月", date(2024, 1, 1), date(2024, 3, 31)),
        ],
    )
    def test_r404_until_does_not_change_duration_metric(self, label, start, end) -> None:
        parsed = analyze(label + "营业收入是多少", explicit=_explicit())
        period = parsed.constraints.period
        assert period is not None and period.period_type is PeriodType.DURATION
        assert (period.period_start, period.period_end) == (start, end)

    def test_r404_explicit_point_type_keeps_only_endpoint(self) -> None:
        parsed = analyze(
            "2024年上半年指标是多少", explicit=_explicit(period_type=PeriodType.POINT_IN_TIME)
        )
        period = parsed.constraints.period
        assert period is not None and period.period_type is PeriodType.POINT_IN_TIME
        assert period.period_start is None and period.period_end == date(2024, 6, 30)

    def test_malformed_formula_is_a_config_error_not_a_syntax_error(self, monkeypatch) -> None:
        """指标字典里一条坏公式不能让 SyntaxError 逃成无信封的 500。

        公式由 `seed_metric_dict` 播种、可随字典更新，所以"公式是坏的"是真实
        可能的数据问题。报成 ConfigError（SYS_1007）才带得到 trace_id 与
        details（点名指标与公式原文）——排障时最需要的就是这两样。
        """
        import dataclasses

        from app.errors import ConfigError
        from app.facts.metric_dict import by_code

        metric = by_code("gross_margin")
        assert metric is not None
        # MetricDef 是 frozen dataclass，用 replace 造一个同身份坏公式的替身
        broken = dataclasses.replace(metric, calc_formula="total_revenue / (")
        monkeypatch.setattr("app.rag.query_analysis.by_code", lambda _code: broken, raising=True)
        with pytest.raises(ConfigError) as excinfo:
            formula_input_codes("gross_margin")
        assert excinfo.value.details["metric_code"] == "gross_margin"
        assert excinfo.value.details["calc_formula"] == "total_revenue / ("

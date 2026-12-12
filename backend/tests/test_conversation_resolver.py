"""ADR-0077 V1 frozen expression and memory transition cases."""

from dataclasses import replace
from datetime import date
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.conversations.committer import VerifiedAnswerIdentity, commit_memory
from app.conversations.materials import _stock_short_name
from app.conversations.resolver import (
    AmbiguousQuestion,
    AnnualPeriod,
    ResolvedQuestion,
    SelectedDocument,
    UnsupportedQuestion,
    resolve_question,
)
from app.conversations.schemas import (
    ClarificationReply,
    ConversationContext,
    SourceIdentity,
    SubmitTurn,
)
from app.errors import RunStateConflictError
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.rag.models import ComparisonKind, Intent, PeriodWindow

ALPHA, BETA = UUID(int=1), UUID(int=2)
TURN_ONE, TURN_TWO, TURN_THREE = UUID(int=101), UUID(int=102), UUID(int=103)


def source(number):
    return SourceIdentity(
        doc_id=UUID(int=number),
        document_hash=f"{number:064x}",
        source_version=1,
        parser_version="test-parser",
        locator_version="test-locator",
    )


DOC_A = SelectedDocument(source(11), ALPHA, ("京东方A", "000725", "同名"), True)
DOC_B = SelectedDocument(source(12), BETA, ("另一公司", "123456", "同名"), False)


def resolve(text, *, context=None, turn_id=TURN_TWO, docs=(DOC_A,), revision=0, reply=None):
    return resolve_question(
        text,
        turn_id=turn_id,
        context=context or ConversationContext(),
        documents=docs,
        scope_revision=revision,
        reply=reply,
    )


def test_named_issuer_year_end_total_assets():
    result = resolve("京东方A2025年年末合并总资产是多少？")
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.entity_id == ALPHA
    assert result.parsed.constraints.metric_code == "total_assets"
    assert result.parsed.constraints.period == PeriodWindow(
        PeriodType.POINT_IN_TIME, None, date(2025, 12, 31), PeriodPrecision.EXACT
    )


@pytest.mark.parametrize(
    "date_text,expected",
    [
        ("2025年末", date(2025, 1, 1)),
        ("2025年9月30日", None),
    ],
)
def test_switching_from_balance_to_flow_binds_only_a_proven_annual_period(date_text, expected):
    seed = resolve(f"京东方A {date_text}合并总资产是多少", turn_id=TURN_ONE)
    assert isinstance(seed, ResolvedQuestion)
    current = resolve("经营活动产生的现金流量净额呢？", context=store(seed))
    if expected is None:
        assert isinstance(current, AmbiguousQuestion) and current.gap.field == "period"
    else:
        assert isinstance(current, ResolvedQuestion)
        assert current.parsed.constraints.period.period_start == expected
        assert DOC_A.source in current.focus.period.dependencies


@pytest.mark.parametrize(
    "question",
    [
        "截至2025年12月31日，京东方A（000725）的合并总资产是多少？",
        "京东方A(000725)，截止至2025年12月31日的合并总资产是多少？",
    ],
)
def test_named_issuer_code_and_absolute_date_must_bind_together(question):
    result = resolve(question, docs=(DOC_A, DOC_B))
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.entity_id == ALPHA
    assert result.parsed.constraints.period.period_end == date(2025, 12, 31)


def test_switch_company_with_punctuation_preserves_explicit_slots():
    result = resolve("换家公司，2024年末合并总资产是多少？", docs=(DOC_A, DOC_B))
    assert isinstance(result, AmbiguousQuestion)
    assert result.gap.field == "entity"
    assert set(result.gap.entity_options) == {ALPHA, BETA}


def test_balance_total_accepts_printed_shareholders_equity_label():
    result = resolve("京东方A 2024年合并负债和股东权益总计是多少？")
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.metric_code == "total_liabilities_and_equity"
    assert result.parsed.constraints.scope is Scope.CONSOLIDATED


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ("股票简称 示例科技A 股票代码 000725", "示例科技A"),
        ("证券简称：*ST 示例 证券代码：000725", "*ST示例"),
        ("股票简称 示例科技 股票代码 123456", None),
        ("股票简称 示例科技", None),
        ("客户持有 股票简称 示例科技 股票代码 000725", None),
        ("股票简称 示例科技 股票代码 0007251", None),
    ],
)
def test_stock_short_name_requires_the_bound_security_code(row, expected):
    assert _stock_short_name(row, "000725") == expected


def test_cover_short_name_requires_cover_and_bound_security_code():
    row = "公司代码：603868 公司简称：飞科电器"
    assert _stock_short_name(row, "603868", cover=True) == "飞科电器"
    assert _stock_short_name(row, "603868") is None
    assert _stock_short_name(row, "603869", cover=True) is None


def store(
    result,
    *,
    context=None,
    turn_id=TURN_ONE,
    docs=(DOC_A,),
    sufficiency="sufficient",
    identity=None,
    execution_status="completed",
    revision=0,
):
    return commit_memory(
        context or ConversationContext(),
        turn_id=turn_id,
        scope_revision=revision,
        current_sources=frozenset(doc.source for doc in docs),
        resolution=result,
        execution_status=execution_status,
        sufficiency=sufficiency if isinstance(result, ResolvedQuestion) else None,
        verified_identity=identity,
    )


@pytest.fixture
def revenue():
    result = resolve("京东方A 2024 年合并营业收入是多少？", turn_id=TURN_ONE)
    assert isinstance(result, ResolvedQuestion)
    return store(result)


@pytest.mark.parametrize(
    ("question", "year", "metric", "scope", "kind", "output"),
    [
        ("那同比呢？", 2024, "total_revenue", Scope.CONSOLIDATED, ComparisonKind.YOY, "rate"),
        (
            "那同比下降了多少？",
            2024,
            "total_revenue",
            Scope.CONSOLIDATED,
            ComparisonKind.YOY,
            "rate",
        ),
        ("同比增长额呢？", 2024, "total_revenue", Scope.CONSOLIDATED, ComparisonKind.YOY, "delta"),
        ("同比增减额呢？", 2024, "total_revenue", Scope.CONSOLIDATED, ComparisonKind.YOY, "delta"),
        (
            "同比增减额是多少？",
            2024,
            "total_revenue",
            Scope.CONSOLIDATED,
            ComparisonKind.YOY,
            "delta",
        ),
        ("2023 年呢？", 2023, "total_revenue", Scope.CONSOLIDATED, None, None),
        ("经营现金流呢？", 2024, "cfo_operating", Scope.CONSOLIDATED, None, None),
        ("换成母公司口径", 2024, "total_revenue", Scope.PARENT, None, None),
        ("2023年同比呢？", 2023, "total_revenue", Scope.CONSOLIDATED, ComparisonKind.YOY, "rate"),
        (
            "环比变化额呢？",
            2024,
            "total_revenue",
            Scope.CONSOLIDATED,
            ComparisonKind.SEQUENTIAL,
            "delta",
        ),
    ],
)
def test_follow_up_keeps_only_applicable_focus(
    revenue, question, year, metric, scope, kind, output
):
    result = resolve(question, context=revenue)
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.query == question
    constraints = result.parsed.constraints
    assert (constraints.entity_id, constraints.metric_code, constraints.scope) == (
        ALPHA,
        metric,
        scope,
    )
    assert constraints.period.period_end == date(year, 12, 31)
    assert constraints.period.precision == PeriodPrecision.YEAR
    assert result.focus.entity == revenue.focus.entity
    if metric == "total_revenue":
        assert result.focus.metric.source_turn_id == TURN_ONE
    if kind:
        comparison = result.parsed.comparison
        assert comparison.kind == kind and comparison.output == output
        assert comparison.base_period.period_end == date(year - 1, 12, 31)
        assert result.parsed.intent == Intent.COMPUTE
    else:
        assert result.parsed.comparison is None


@pytest.mark.parametrize(
    ("question", "status", "reason"),
    [
        ("某个未知科目是多少？", "unsupported", "unsupported_expression"),
        ("经营现金流剔除关联方呢？", "unsupported", "unsupported_expression"),
        ("不是合并口径的营业收入呢？", "unsupported", "unsupported_expression"),
        ("营业收入和净利润呢", "unsupported", "unsupported_expression"),
        ("2024年2023年呢", "ambiguous", "conflicting_period"),
        ("截至2024年12月31日，2023年末合并总资产", "ambiguous", "conflicting_period"),
        ("合并母公司营业收入呢", "ambiguous", "conflicting_scope"),
        ("2024年合并、母公司营业收入呢", "ambiguous", "conflicting_scope"),
        ("京东方A（123456）2024年末合并总资产", "ambiguous", "conflicting_entity"),
        ("2024年2月30日营业收入是多少", "ambiguous", "choose_period"),
        ("那人民币计价美元计价呢", "ambiguous", "conflicting_currency"),
    ],
)
def test_no_guess_for_unsupported_constraints(revenue, question, status, reason):
    result = resolve(question, context=revenue)
    assert result.status == status
    actual_reason = result.gap.reason if isinstance(result, AmbiguousQuestion) else result.reason
    assert actual_reason == reason


def test_full_new_question_does_not_inherit_scope_or_period(revenue):
    result = resolve("营业收入是多少？", context=revenue)
    assert isinstance(result, AmbiguousQuestion) and result.gap.field == "period"
    complete = resolve("2023年营业收入是多少？", context=revenue)
    assert isinstance(complete, ResolvedQuestion)
    assert complete.parsed.constraints.scope is None


def test_quarter_and_metric_period_type(revenue):
    quarter = resolve("京东方A2024年第二季度合并营业收入是多少？")
    assert isinstance(quarter, ResolvedQuestion)
    context = store(quarter)
    balance = resolve("资产总计呢", context=context)
    assert isinstance(balance, ResolvedQuestion)
    assert balance.parsed.constraints.period == PeriodWindow(
        PeriodType.POINT_IN_TIME, None, date(2024, 6, 30), PeriodPrecision.EXACT
    )
    assert balance.focus.period.origin == "derived"
    duration = resolve("经营现金流呢", context=store(balance))
    assert isinstance(duration, AmbiguousQuestion) and duration.gap.field == "period"
    assert resolve(
        "2024年第三季度呢", context=revenue
    ).parsed.constraints.period.period_start == date(2024, 7, 1)


def test_noncalendar_fiscal_year_needs_an_authorized_period_binding():
    dates = PeriodWindow(
        PeriodType.DURATION, date(2023, 7, 1), date(2024, 6, 30), PeriodPrecision.EXACT
    )
    second_year = replace(DOC_B, annual_periods=(AnnualPeriod(2024, dates),))
    text = "另一公司FY2024营业收入是多少？"
    assert isinstance(resolve(text, docs=(DOC_B,)), AmbiguousQuestion)
    result = resolve(text, docs=(second_year,))
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.period == dates
    context = store(result, docs=(second_year,))
    comparison = resolve("那同比呢？", context=context, docs=(second_year,))
    assert comparison.parsed.comparison.base_period.period_end == date(2023, 6, 30)
    conflicting_dates = replace(dates, period_end=date(2024, 7, 1))
    conflicting_doc = replace(
        second_year, source=source(13), annual_periods=(AnnualPeriod(2024, conflicting_dates),)
    )
    assert isinstance(resolve(text, docs=(second_year, conflicting_doc)), AmbiguousQuestion)


def test_follow_up_growth_requires_a_fresh_premise_even_when_previous_answer_was_insufficient(
    revenue,
):
    assert isinstance(resolve("为什么增长", context=revenue), AmbiguousQuestion)
    yoy = resolve("那同比呢", context=revenue)
    context = store(yoy, context=revenue, turn_id=TURN_TWO, sufficiency="insufficient")
    growth = resolve("为什么增长？", context=context, turn_id=TURN_THREE)
    assert isinstance(growth, ResolvedQuestion)
    assert growth.parsed.intent == Intent.DIAGNOSTIC
    assert growth.growth_requirement.disclosure_topic == "营业收入"
    premise = growth.growth_requirement.numeric_query
    assert premise.intent == Intent.COMPUTE and premise.comparison.output == "delta"
    assert premise.constraints == yoy.parsed.constraints
    assert growth.growth_requirement.direction == "increase"
    ambiguous = resolve("2023年呢", context=context)
    assert isinstance(ambiguous, AmbiguousQuestion)
    assert ambiguous.gap.reason == "choose_value_or_comparison"


def test_clarification_replies_bind_to_exact_turn_scope_and_visible_option(revenue):
    docs = (DOC_A, replace(DOC_B, calendar_year_end=True))
    result = resolve("同名2024年合并营业收入是多少？", docs=docs, turn_id=TURN_ONE)
    assert isinstance(result, AmbiguousQuestion)
    assert result.gap.entity_options == (ALPHA, BETA)
    pending = store(result, docs=docs, revision=3)
    reply = ClarificationReply(clarification_of_turn_id=TURN_ONE, answer="另一公司")
    resolved = resolve(reply.answer, context=pending, docs=docs, reply=reply, revision=3)
    assert isinstance(resolved, ResolvedQuestion)
    assert resolved.parsed.constraints.entity_id == BETA
    assert resolved.focus.entity.source_turn_id == TURN_TWO
    option = reply.model_copy(update={"answer": str(BETA)})
    by_id = resolve(option.answer, context=pending, docs=docs, reply=option, revision=3)
    assert by_id.parsed.constraints == resolved.parsed.constraints
    changed_alias = replace(docs[1], aliases=("另一公司",))
    narrowed = resolve(
        reply.answer, context=pending, docs=(DOC_A, changed_alias), reply=reply, revision=3
    )
    assert isinstance(narrowed, AmbiguousQuestion)
    with pytest.raises(RunStateConflictError):
        resolve(reply.answer, context=pending, docs=docs, reply=reply, revision=4)
    with pytest.raises(RunStateConflictError):
        resolve(
            reply.answer,
            context=pending,
            docs=docs,
            revision=3,
            reply=reply.model_copy(update={"clarification_of_turn_id": TURN_THREE}),
        )
    revoked = resolve(reply.answer, context=pending, docs=(DOC_A,), reply=reply, revision=3)
    assert isinstance(revoked, AmbiguousQuestion)
    assert BETA not in revoked.gap.entity_options
    switched = resolve("换家公司呢", context=revenue, docs=docs)
    assert isinstance(switched, AmbiguousQuestion)
    assert switched.gap.entity_options == (BETA,)
    unsafe = resolve("另一公司经营现金流呢", context=revenue, docs=docs)
    assert isinstance(unsafe, AmbiguousQuestion) and unsafe.gap.field == "period"


def test_period_clarification_finishes_the_original_request():
    result = resolve("京东方A营业收入是多少", turn_id=TURN_ONE)
    pending = store(result)
    assert pending.pending.gap.field == "period"
    reply = ClarificationReply(clarification_of_turn_id=TURN_ONE, answer="2024年")
    answer = resolve("2024年", context=pending, reply=reply)
    assert isinstance(answer, ResolvedQuestion)
    assert answer.parsed.query == "京东方A营业收入是多少"
    assert answer.parsed.constraints.metric_code == "total_revenue"


def test_period_after_comparison_clarifies_and_preserves_chosen_output(revenue):
    yoy = resolve("同比增长额呢", context=revenue)
    compared = store(yoy, context=revenue, turn_id=TURN_TWO)
    ambiguous = resolve("2023 年呢", context=compared, turn_id=TURN_THREE)
    assert isinstance(ambiguous, AmbiguousQuestion)
    assert ambiguous.gap.answer_options == ("单期", "同比增长额")
    pending = store(ambiguous, context=compared, turn_id=TURN_THREE)
    chosen = ClarificationReply(clarification_of_turn_id=TURN_THREE, answer="同比增长额")
    after = resolve(chosen.answer, context=pending, reply=chosen, turn_id=UUID(int=104))
    assert isinstance(after, ResolvedQuestion)
    assert after.parsed.comparison.output == "delta"
    assert after.parsed.comparison.base_period.period_end == date(2022, 12, 31)
    single = chosen.model_copy(update={"answer": "单期"})
    after = resolve(single.answer, context=pending, reply=single, turn_id=UUID(int=104))
    assert isinstance(after, ResolvedQuestion)
    assert after.parsed.comparison is None


@pytest.mark.parametrize("status", ["failed", "unknown", "revoked"])
def test_interrupted_turn_cannot_commit_or_fall_back_to_older_focus(revenue, status):
    new = resolve("2023年呢", context=revenue)
    blocked = store(new, context=revenue, turn_id=TURN_TWO, execution_status=status)
    assert blocked.focus == revenue.focus and blocked.blocked_reason == status
    stopped = resolve("那同比呢", context=blocked)
    assert isinstance(stopped, AmbiguousQuestion)
    assert stopped.gap.reason == "confirm_focus_after_interruption"
    assert isinstance(resolve("京东方A2023年营业收入是多少", context=blocked), ResolvedQuestion)


def test_evidence_confirms_only_matching_identity_and_preserves_original_provenance():
    result = resolve("2024年营业收入是多少", turn_id=TURN_ONE)
    assert isinstance(result, ResolvedQuestion)
    assert result.focus.entity.confirmation == "unresolved"
    proof = VerifiedAnswerIdentity(
        ALPHA,
        "total_revenue",
        result.parsed.constraints.period,
        Scope.CONSOLIDATED,
        "CNY",
        (DOC_A.source,),
    )
    for sufficiency in ("insufficient", "conflicting"):
        unresolved = store(result, sufficiency=sufficiency, identity=proof)
        assert unresolved.focus.entity is None and unresolved.focus.scope is None
        assert unresolved.focus.metric.value == "total_revenue"
        assert unresolved.blocked_reason == "unconfirmed_entity"
    committed = store(result, identity=proof)
    assert committed.focus.entity.origin == "evidence_confirmed"
    assert committed.focus.scope.dependencies == (DOC_A.source,)
    assert committed.focus.metric.origin == "user_explicit"
    inherited = resolve("那同比呢", context=committed)
    assert inherited.focus.scope == committed.focus.scope
    assert inherited.parsed.constraints.currency == "CNY"
    mismatch = store(result, identity=replace(proof, entity=BETA))
    assert mismatch.blocked_reason == "evidence_identity_mismatch" and mismatch.focus.entity is None
    assert ConversationContext.model_validate_json(committed.model_dump_json()) == committed
    with pytest.raises(ValidationError):
        ConversationContext.model_validate({"focus": {"last_answer": 157.9}})


def test_changed_source_version_cannot_be_used_to_inherit_or_commit(revenue):
    revision = DOC_A.source.model_copy(update={"source_version": 2})
    updated_doc = replace(DOC_A, source=revision)
    result = resolve("那同比呢", context=revenue)
    assert isinstance(result, ResolvedQuestion)
    stale = resolve("那同比呢", context=revenue, docs=(updated_doc,))
    assert isinstance(stale, AmbiguousQuestion) and stale.gap.reason == "focus_entity_unavailable"
    blocked = store(result, context=revenue, docs=(updated_doc,))
    assert blocked.focus == revenue.focus and blocked.blocked_reason == "revoked"


def test_unresolved_pending_question_blocks_unrelated_ellipses(revenue):
    unsupported = resolve("替换成某未知指标呢", context=revenue)
    assert isinstance(unsupported, UnsupportedQuestion)
    blocked = store(unsupported, context=revenue)
    assert isinstance(resolve("2023年呢", context=blocked), AmbiguousQuestion)


def test_turn_input_accepts_only_raw_question_and_reply():
    body = {
        "client_request_id": str(TURN_ONE),
        "expected_context_version": 0,
        "question": " 京东方A2024年营业收入是多少？ ",
    }
    assert SubmitTurn.model_validate(body).question == body["question"]
    with pytest.raises(ValidationError):
        SubmitTurn.model_validate({**body, "parsed": {"entity_id": str(BETA)}})
    with pytest.raises(ValidationError):
        SubmitTurn.model_validate({**body, "question": "  "})
    assert ConversationContext.from_storage({}, 1) == ConversationContext()
    with pytest.raises(RunStateConflictError):
        ConversationContext.from_storage({}, 2)

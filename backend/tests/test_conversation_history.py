"""Offline working-memory checks for the ADR-0079 development cases."""

from dataclasses import replace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from app.conversations.history import (
    HistorySnapshot,
    TurnMemory,
    UnansweredTopic,
    history_reference,
    record_focus,
)
from app.conversations.resolver import (
    AmbiguousQuestion,
    ResolvedQuestion,
    UnsupportedQuestion,
    resolve_with_history,
)
from app.conversations.schemas import (
    Clarification,
    ClarificationReply,
    ContextValue,
    ConversationContext,
    Focus,
    PendingClarification,
)
from app.facts.models import Scope
from tests.test_conversation_resolver import ALPHA, BETA, DOC_A, DOC_B, TURN_ONE, resolve, store

EPOCH = 1
CALENDAR_DOC_B = replace(DOC_B, calendar_year_end=True)
DOC_C = replace(
    CALENDAR_DOC_B,
    source=DOC_B.source.model_copy(update={"doc_id": UUID(int=13)}),
    entity_id=UUID(int=3),
    aliases=("第三公司",),
)


def published(question, seq, doc, *, previous=None, epoch=EPOCH):
    turn_id = UUID(int=100 + seq)
    result = resolve(question, turn_id=turn_id, docs=(doc,))
    assert isinstance(result, ResolvedQuestion)
    context = store(result, turn_id=turn_id, docs=(doc,))
    record = record_focus(
        context,
        epoch=epoch,
        seq=seq,
        dependencies=frozenset({doc.source}),
        previous=previous,
    )
    assert record is not None
    return record


def snapshot(*records, epoch=EPOCH, order_known=True, documents=(DOC_A, DOC_B), unanswered=()):
    return HistorySnapshot(
        epoch=epoch,
        order_known=order_known,
        focuses=records,
        documents=documents,
        unanswered=unanswered,
    )


@pytest.fixture
def history():
    return (
        published("京东方A 2024 年合并营业收入", 1, DOC_A),
        published("另一公司 2024 年合并营业收入", 2, CALENDAR_DOC_B),
        published("京东方A 2024 年合并经营现金流", 3, DOC_A),
    )


def test_first_company_is_distinct_from_its_recent_topic(history):
    revenue, other, cash_flow = history
    view = snapshot(cash_flow, other, revenue)
    first = view.company_at(1)
    assert first is not None and first.needs_topic
    assert first.focus == Focus(entity=cash_flow.focus.entity)
    previous = view.previous_company(ALPHA)
    assert previous is not None and previous.focus == other.focus and not previous.needs_topic
    assert view.company_at(2) == previous
    assert view.company_at(3) is None


def test_only_unique_authorized_theme_is_selected(history):
    revenue, other, cash_flow = history
    view = snapshot(revenue, other, replace(cash_flow, valid=False))
    first = view.company_at(1)
    assert first is not None and first.focus == revenue.focus and not first.needs_topic


def test_only_committed_entity_can_create_position(history):
    revenue, other, _ = history
    failed = store(
        None, context=ConversationContext(focus=revenue.focus), execution_status="failed"
    )
    assert (
        record_focus(
            failed,
            epoch=EPOCH,
            seq=1,
            dependencies=revenue.dependencies,
        )
        is None
    )
    view = snapshot(other, replace(revenue, first_seq=3, last_seq=3))
    assert view.company_at(1).focus.entity.value == BETA
    assert view.company_at(2).focus.entity.value == ALPHA


def test_theme_key_preserves_first_position_and_separates_unknown_scope(history):
    revenue, _, _ = history
    question = "京东方A 2024 年合并营业收入"
    later = published(question, 4, DOC_A, previous=revenue)
    assert later.key == revenue.key and (later.first_seq, later.last_seq) == (1, 4)
    assert published(question, 4, DOC_A, previous=later) == later
    context = ConversationContext(focus=revenue.focus.model_copy(update={"scope": None}))
    unknown = record_focus(context, epoch=EPOCH, seq=5, dependencies=revenue.dependencies)
    assert unknown is not None and unknown.key.scope is None and unknown.key != later.key
    assert unknown.first_seq == 5
    with pytest.raises(ValueError, match="epoch and theme"):
        record_focus(context, epoch=EPOCH, seq=5, dependencies=revenue.dependencies, previous=later)


@pytest.mark.parametrize("version_field", ["source_version", "parser_version", "locator_version"])
def test_loss_of_source_version_never_moves_other_companies_forward(history, version_field):
    revenue, other, cash_flow = history
    new_source = DOC_A.source.model_copy(
        update={
            version_field: 2 if version_field == "source_version" else "v2",
        }
    )
    view = snapshot(revenue, other, cash_flow, documents=(replace(DOC_A, source=new_source), DOC_B))
    assert view.company_at(1) is None
    assert view.previous_company(BETA) is None
    assert view.company_at(2).focus.entity.value == BETA


def test_previous_company_is_most_recent_other_subject(history):
    revenue, other, cash_flow = history
    third = published("第三公司 2024 年合并营业收入", 4, DOC_C)
    view = snapshot(revenue, other, cash_flow, third, documents=(DOC_A, DOC_B, DOC_C))
    assert view.previous_company(ALPHA).focus == third.focus
    assert view.previous_company(DOC_C.entity_id).focus.entity.value == ALPHA
    assert view.previous_company(None) is None


def test_turn_reference_requires_exact_resolved_row_and_current_epoch(history):
    revenue, other, cash_flow = history
    view = snapshot(*history)
    third = TurnMemory(3, EPOCH, cash_flow.focus, cash_flow.dependencies)
    fourth = TurnMemory(4, EPOCH, other.focus, other.dependencies)
    assert view.focus_at_turn(3, third) == cash_flow.focus
    assert view.focus_at_turn(3, fourth) is None
    assert view.focus_at_turn(3, replace(third, focus=None)) is None
    assert view.focus_at_turn(3, replace(third, epoch=None)) is None
    assert view.focus_at_turn(3, replace(third, dependencies=frozenset())) is None
    assert snapshot(revenue, documents=(DOC_B,)).focus_at_turn(3, third) is None


def test_upgrade_and_reset_do_not_restore_prior_positions(history):
    revenue, other, _ = history
    assert snapshot(revenue, other, order_known=False).company_at(1) is None
    new_epoch = EPOCH + 1
    new = published("另一公司 2024 年合并营业收入", 7, CALENDAR_DOC_B, epoch=new_epoch)
    view = snapshot(revenue, other, new, epoch=new_epoch)
    assert view.company_at(1).focus == new.focus
    assert view.company_at(2) is None
    assert view.focus_at_turn(1, TurnMemory(1, EPOCH, revenue.focus, revenue.dependencies)) is None


def test_explicit_subject_requires_binding_in_current_documents(history):
    revenue, _, _ = history
    explicit = ContextValue[UUID](
        value=ALPHA,
        origin="user_explicit",
        source_turn_id=TURN_ONE,
        confirmation="explicit",
    )
    row = replace(revenue, focus=Focus(entity=explicit), dependencies=frozenset({DOC_B.source}))
    assert snapshot(row, documents=(DOC_B,)).company_at(1) is None


def test_slot_dependency_is_rechecked_even_when_row_dependency_still_matches(history):
    revenue, _, _ = history
    metric = ContextValue[str](
        value="total_revenue",
        origin="evidence_confirmed",
        source_turn_id=TURN_ONE,
        confirmation="verified",
        dependencies=(DOC_B.source,),
    )
    focus = revenue.focus.model_copy(update={"metric": metric})
    row = replace(revenue, focus=focus)
    assert snapshot(row).company_at(1).focus.metric == metric
    view = snapshot(row, documents=(DOC_A,))
    assert view.company_at(1) is None
    assert view.focus_at_turn(1, TurnMemory(1, EPOCH, focus, row.dependencies)) is None


async def interpret(question, history, *, context=None, row=None, documents=None, reply=None):
    oracle = AsyncMock(return_value=history)
    turns = AsyncMock(return_value=row)
    result = await resolve_with_history(
        question,
        turn_id=UUID(int=200),
        context=context or ConversationContext(),
        documents=documents if documents is not None else (DOC_A, CALENDAR_DOC_B),
        scope_revision=0,
        load_history=oracle,
        load_turn=turns,
        reply=reply,
    )
    return result, oracle, turns


async def test_unanswered_company_keeps_ordinal_without_inheriting_another_subject(history):
    attempt = resolve("京东方A2024年合并营业收入")
    unanswered = UnansweredTopic(1, ALPHA, attempt.parsed, frozenset({DOC_A.source}))
    docs = (DOC_A, CALENDAR_DOC_B)
    view = snapshot(history[1], documents=docs, unanswered=(unanswered,))
    ignored, _, _ = await interpret("回到第一家公司，2025年合并营业收入", view)
    assert isinstance(ignored, AmbiguousQuestion)
    assert ignored.gap.reason == "history_reference_unavailable"
    resolved, _, _ = await interpret("回到第二家公司，2025年合并营业收入", view)
    assert isinstance(resolved, ResolvedQuestion)
    assert resolved.parsed.constraints.entity_id == BETA


@pytest.mark.parametrize(
    "attempt_metric,expected",
    [("营业收入", None), ("经营现金流", "choose_history_topic")],
)
async def test_unanswered_topic_blocks_only_an_unqualified_reference(
    history,
    attempt_metric,
    expected,
):
    attempt = resolve(f"京东方A2024年合并{attempt_metric}")
    unanswered = UnansweredTopic(3, ALPHA, attempt.parsed, frozenset({DOC_A.source}))
    docs = (DOC_A, CALENDAR_DOC_B)
    view = snapshot(*history[:2], documents=docs, unanswered=(unanswered,))
    result, _, _ = await interpret("回到第一家公司", view)
    if expected is None:
        assert isinstance(result, ResolvedQuestion)
    else:
        assert isinstance(result, AmbiguousQuestion) and result.gap.reason == expected
        assert not result.gap.answer_options
    explicit, _, _ = await interpret("回到第一家公司，2025年合并营业收入", view)
    assert isinstance(explicit, ResolvedQuestion)
    assert explicit.parsed.constraints.entity_id == ALPHA


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "question,year",
    [("第一家公司 2023 年营收", 2023), ("请回到第一家公司2022年营业收入", 2022)],
)
async def test_history_company_first_respects_current_explicit_constraints(history, question, year):
    result, oracle, turns = await interpret(
        question,
        snapshot(*history),
        context=ConversationContext(focus=history[1].focus),
    )
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.query == question
    assert result.parsed.constraints.entity_id == ALPHA
    assert result.parsed.constraints.metric_code == "total_revenue"
    assert result.parsed.constraints.period.period_end.year == year
    assert result.parsed.constraints.scope is None
    assert result.focus.entity.source_turn_id == history[2].focus.entity.source_turn_id
    assert result.focus.period.origin == result.focus.metric.origin == "user_explicit"
    oracle.assert_awaited_once()
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_company_only_with_multiple_topics_requires_restatement(history):
    result, _, turns = await interpret("回到第一家公司", snapshot(*history))
    assert result == AmbiguousQuestion(
        "回到第一家公司", Clarification(reason="choose_history_topic")
    )
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_history_previous_company_preserves_explicit_scope(history):
    result, _, turns = await interpret(
        "上一家公司的母公司口径",
        snapshot(*history),
        context=ConversationContext(focus=history[2].focus),
    )
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.entity_id == BETA
    assert result.parsed.constraints.scope == Scope.PARENT
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_turn_resumption_keeps_original_comparison_and_provenance(history):
    recorded = published("京东方A 2024 年合并营业收入同比增长额", 3, DOC_A)
    result, _, turns = await interpret(
        "继续第三个问题",
        snapshot(*history),
        row=TurnMemory(3, EPOCH, recorded.focus, recorded.dependencies),
    )
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.query == "继续第三个问题"
    assert result.focus == recorded.focus
    assert result.parsed.comparison.output == "delta"
    assert result.parsed.comparison.base_period.period_end.year == 2023
    turns.assert_awaited_once_with(3)


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["failed", "no_row", "substitute", "stale_epoch", "revoked"])
async def test_history_turn_failure_does_not_substitute_another_turn(history, change):
    first, _, topic = history
    row = TurnMemory(3, EPOCH, topic.focus, topic.dependencies)
    if change == "failed":
        row = replace(row, focus=None)
    elif change == "no_row":
        row = None
    elif change == "substitute":
        row = replace(row, seq=4)
    elif change == "stale_epoch":
        row = replace(row, epoch=0)
    else:
        row = replace(
            row, dependencies=frozenset({DOC_B.source.model_copy(update={"source_version": 9})})
        )
    result, _, turns = await interpret(
        "继续第三个问题",
        snapshot(*history),
        context=ConversationContext(focus=first.focus),
        row=row,
    )
    assert result == AmbiguousQuestion(
        "继续第三个问题",
        Clarification(reason="history_reference_unavailable"),
    )
    turns.assert_awaited_once_with(3)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "question,reason",
    [
        ("第一家公司 2022 年 2023 年营收", "conflicting_period"),
        ("第一家公司合并口径母公司口径营收", "conflicting_scope"),
        ("继续第零个问题", "history_reference_unavailable"),
    ],
)
async def test_invalid_history_requests_exit_before_loading(history, question, reason):
    result, oracle, turns = await interpret(question, snapshot(*history))
    assert result == AmbiguousQuestion(question, Clarification(reason=reason))
    oracle.assert_not_awaited()
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_history_does_not_override_pending_or_reply_does_not_trigger_history(history):
    context = ConversationContext(
        focus=history[0].focus,
        pending=PendingClarification(
            turn_id=TURN_ONE,
            scope_revision=0,
            question="京东方A 营业收入",
            gap=Clarification(reason="choose_period", field="period"),
        ),
    )
    result, oracle, turns = await interpret("回到第一家公司", snapshot(*history), context=context)
    assert result.gap.reason == "confirm_focus_after_interruption"
    oracle.assert_not_awaited()
    turns.assert_not_awaited()
    result, oracle, turns = await interpret(
        "继续第三个问题",
        snapshot(*history),
        context=context,
        reply=ClarificationReply(clarification_of_turn_id=TURN_ONE, answer="2024年"),
    )
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.period.period_end.year == 2024
    oracle.assert_not_awaited()
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_normal_v1_and_more_complex_history_expressions_do_not_load_history(history):
    context = ConversationContext(focus=history[0].focus)
    result, oracle, turns = await interpret("那同比呢", snapshot(*history), context=context)
    assert isinstance(result, ResolvedQuestion) and result.parsed.comparison is not None
    oracle.assert_not_awaited()
    turns.assert_not_awaited()
    result, oracle, turns = await interpret("继续第三个问题并且换成母公司", snapshot(*history))
    assert result == UnsupportedQuestion("unsupported_history_expression")
    oracle.assert_not_awaited()
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_history_declines_stale_snapshot_and_entity_conflicts(history):
    new_source = DOC_A.source.model_copy(update={"source_version": 2})
    result, _, turns = await interpret(
        "继续第三个问题",
        snapshot(*history),
        documents=(replace(DOC_A, source=new_source), CALENDAR_DOC_B),
    )
    assert result.gap.reason == "history_reference_unavailable"
    turns.assert_not_awaited()
    result, _, turns = await interpret("第一家公司 另一公司 2023 年营收", snapshot(*history))
    assert result.gap.reason == "conflicting_entity"
    turns.assert_not_awaited()


@pytest.mark.asyncio
async def test_turn_without_reconstructable_intent_is_not_converted_to_fact_query(history):
    _, _, topic = history
    focus = topic.focus.model_copy(update={"metric": None})
    result, _, turns = await interpret(
        "继续第三个问题",
        snapshot(*history),
        row=TurnMemory(3, EPOCH, focus, topic.dependencies),
    )
    assert result == UnsupportedQuestion("unsupported_history_intent")
    turns.assert_awaited_once_with(3)


@pytest.mark.asyncio
async def test_v1_metric_clarification_uses_the_legacy_aliases(history):
    context = ConversationContext(
        pending=PendingClarification(
            turn_id=TURN_ONE,
            scope_revision=0,
            question="京东方A 2024 年合并",
            gap=Clarification(reason="choose_metric", field="metric"),
        ),
    )
    result, oracle, turns = await interpret(
        "第一家公司",
        snapshot(*history),
        context=context,
        reply=ClarificationReply(clarification_of_turn_id=TURN_ONE, answer="营业收入"),
    )
    assert isinstance(result, ResolvedQuestion)
    assert result.parsed.constraints.metric_code == "total_revenue"
    oracle.assert_not_awaited()
    turns.assert_not_awaited()


@pytest.mark.parametrize(
    "text,kind,ordinal",
    [
        ("请问回到第十二家公司呢？", "company", 12),
        ("请 继续第１０２轮", "turn", 102),
        ("请换回上一家", "previous_company", None),
        ("请不要回到第一家公司", None, None),
        ("请问第三方审计", None, None),
        ("继续第１０２轮", "turn", 102),
        ("上一家", "previous_company", None),
        ("第三方审计", None, None),
        ("第一轮融资", None, None),
        ("第一家上市公司", None, None),
    ],
)
def test_history_recognition_stays_within_supported_forms(text, kind, ordinal):
    reference = history_reference(text)
    if kind is None:
        assert reference is None
    else:
        assert reference is not None and reference.kind == kind and reference.ordinal == ordinal

"""Resolve supported follow-ups into P3 constraints, without reading data or calling a model."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal, TypeVar
from uuid import UUID

from app.conversations.history import HistorySnapshot, TurnMemory, history_reference
from app.conversations.schemas import (
    Clarification,
    ClarificationReply,
    ContextValue,
    ConversationContext,
    Focus,
    FocusField,
    HistoryEntityBinding,
    SourceIdentity,
)
from app.errors import RunStateConflictError
from app.facts.metric_dict import by_code, normalize_label
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.rag.models import (
    Comparison,
    ComparisonKind,
    Intent,
    ParsedQuery,
    PeriodWindow,
    QueryConstraints,
    ResolutionSource,
)
from app.rag.query_analysis import (
    ExplicitConstraints,
    analyze,
    match_query_metrics,
    match_r06_question,
    sequential_base_dates,
    yoy_base_dates,
)

RESOLVER_VERSION = "conversation-resolver-v1"
_YEAR = r"(?:19|20)\d{2}(?!\d)"
_DATE = rf"{_YEAR}(?:-\d{{1,2}}-\d{{1,2}}|年\d{{1,2}}月\d{{1,2}}日)"
_PERIOD = re.compile(
    rf"(?:{_DATE}\s*(?:至|到|—|~)\s*{_DATE}|{_DATE}|"
    rf"{_YEAR}\s*年(?:第?[一二三四1-4]季度|[上下]半年|度|全年|年末|末|年底|底)?|FY\s*{_YEAR}|{_YEAR})",
    re.IGNORECASE,
)
_ANNUAL = re.compile(rf"(?:FY\s*)?({_YEAR})(?:年度|年全年|年)?", re.IGNORECASE)
_YEAR_END = re.compile(rf"({_YEAR})年(?:年)?(?:末|底)")
_AS_OF_DATE = re.compile(rf"(?:截至|截止至)\s*({_DATE})")
_SECURITY_CODE = re.compile(r"^[（(]\s*([0-9]{6})\s*[）)]")
_CHANGE_ENTITY = re.compile(r"^换(?:一?家|个)公司(?=$|[，,：:])")
_SCOPE = re.compile(r"(合并|母公司|单体)(?:口径|报表)?")
_CURRENCY = re.compile(r"(人民币|美元|港元|欧元)(?:计价|口径)")
_CURRENCIES = {"人民币": "CNY", "美元": "USD", "港元": "HKD", "欧元": "EUR"}
_COMPARISON = re.compile(
    r"(同比|环比)(?:增长了|下降了|增长|下降|增幅|降幅|变化)?(增减额|增长额|增量|差额|额|率|幅度)?$"
)
_VALUE_SUFFIX = re.compile(r"(是多少|有多少|多少|是什么)$")
_GROWTH = {"为什么增长": "increase", "为何增长": "increase", "为什么下降": "decrease"}
_METRIC_ALIASES = {"经营现金流": "cfo_operating", "总资产": "total_assets"}
_HISTORY_METRIC_ALIASES = {**_METRIC_ALIASES, "营收": "total_revenue"}
T = TypeVar("T")


@dataclass(frozen=True)
class AnnualPeriod:
    """Verified fiscal label and exact duration from an authorized report."""

    fiscal_year: int
    window: PeriodWindow


@dataclass(frozen=True)
class SelectedDocument:
    source: SourceIdentity
    entity_id: UUID | None = None
    aliases: tuple[str, ...] = ()
    calendar_year_end: bool | None = None
    annual_periods: tuple[AnnualPeriod, ...] = ()
    reviewed_fiscal_year: int | None = None


@dataclass(frozen=True)
class GrowthRequirement:
    direction: Literal["increase", "decrease"]
    numeric_query: ParsedQuery
    disclosure_topic: str


@dataclass(frozen=True)
class ResolvedQuestion:
    parsed: ParsedQuery
    focus: Focus
    growth_requirement: GrowthRequirement | None = None
    status: Literal["resolved"] = "resolved"
    r06: bool = False
    disclosure_query: str | None = None
    transient_preference: bool = False


@dataclass(frozen=True)
class AmbiguousQuestion:
    question: str
    gap: Clarification
    status: Literal["ambiguous"] = "ambiguous"
    history_entity_bindings: tuple[HistoryEntityBinding, ...] = ()


@dataclass(frozen=True)
class UnsupportedQuestion:
    reason: str
    status: Literal["unsupported"] = "unsupported"


Resolution = ResolvedQuestion | AmbiguousQuestion | UnsupportedQuestion


@dataclass(frozen=True)
class _QuestionParts:
    follow_up: bool = False
    entity: UUID | None = None
    period: str | None = None
    scope: Scope | None = None
    currency: str | None = None
    metric: str | None = None
    comparison: ComparisonKind | None = None
    output: Literal["rate", "delta"] = "rate"
    growth: Literal["increase", "decrease"] | None = None
    explicit_value: bool = False
    change_entity: bool = False
    r06: bool = False


def _explicit(
    value: T, turn_id: UUID, dependencies: tuple[SourceIdentity, ...] = ()
) -> ContextValue[T]:
    return ContextValue(
        value=value,
        origin="user_explicit",
        source_turn_id=turn_id,
        confirmation="explicit",
        dependencies=dependencies,
    )


def _metric(text: str, aliases: Mapping[str, str] = _METRIC_ALIASES) -> str | None:
    normalized = normalize_label(text)
    if normalized in aliases:
        return aliases[normalized]
    codes = match_query_metrics(normalized)
    metric = by_code(codes[0]) if codes else None
    if metric and normalized in (*metric.aliases, normalize_label(metric.name_cn)):
        return metric.code
    return None


def _entity_prefix(
    text: str, documents: tuple[SelectedDocument, ...]
) -> tuple[int, tuple[UUID, ...]]:
    hits: list[tuple[int, UUID]] = []
    for doc in documents:
        if doc.entity_id is None:
            continue
        for alias in doc.aliases:
            if not alias or not text.casefold().startswith(alias.casefold()):
                continue
            tail = text[len(alias) :]
            # A short Latin ticker may not consume the start of a longer name or code.
            if (
                re.search(r"[a-zA-Z0-9]$", alias)
                and re.match(r"[a-zA-Z0-9]", tail)
                and not re.match(rf"{_YEAR}\s*年", tail)
            ):
                continue
            hits.append((len(alias), doc.entity_id))
    length = max((size for size, _ in hits), default=0)
    return length, tuple(sorted({entity for size, entity in hits if size == length}))


def _reply_entity(answer: str, documents: tuple[SelectedDocument, ...]) -> UUID | None:
    for doc in documents:
        if doc.entity_id is not None and str(doc.entity_id) == answer:
            return doc.entity_id
    length, entities = _entity_prefix(answer, documents)
    return entities[0] if length == len(answer) and len(entities) == 1 else None


def _after_slot(text: str) -> str:
    return text.lstrip().removeprefix("的").lstrip().lstrip("，,、：:").lstrip()


def _parse(
    question: str,
    documents: tuple[SelectedDocument, ...],
    clarification: ClarificationReply | None,
    *,
    metric_aliases: Mapping[str, str] = _METRIC_ALIASES,
) -> _QuestionParts | AmbiguousQuestion | UnsupportedQuestion:
    text = question.strip().rstrip("？?。").strip()
    text = text.removeprefix("请问").strip()
    follow_up = text.endswith("呢") or text.startswith(("那", "换成"))
    text = re.sub(r"^(?:那|换成)\s*", "", text).removesuffix("呢").strip()
    change = _CHANGE_ENTITY.match(text)
    if change is not None:
        text, follow_up = _after_slot(text[change.end() :]), True
    if text in _GROWTH:
        direction: Literal["increase", "decrease"] = (
            "decrease" if _GROWTH[text] == "decrease" else "increase"
        )
        return _QuestionParts(follow_up=True, growth=direction)

    parts = _QuestionParts(follow_up=follow_up, change_entity=change is not None)
    while text:
        as_of = _AS_OF_DATE.match(text)
        if (match := as_of or _PERIOD.match(text)) is not None:
            if parts.period is not None:
                return AmbiguousQuestion(question, Clarification(reason="conflicting_period"))
            parts = replace(parts, period=as_of[1] if as_of is not None else match[0])
        elif (match := _SCOPE.match(text)) is not None:
            scope = Scope.CONSOLIDATED if match[1] == "合并" else Scope.PARENT
            if parts.scope is not None and parts.scope != scope:
                return AmbiguousQuestion(question, Clarification(reason="conflicting_scope"))
            parts = replace(parts, scope=scope)
        elif (match := _CURRENCY.match(text)) is not None:
            currency = _CURRENCIES[match[1]]
            if parts.currency is not None and parts.currency != currency:
                return AmbiguousQuestion(question, Clarification(reason="conflicting_currency"))
            parts = replace(parts, currency=currency)
        else:
            length, entities = _entity_prefix(text, documents)
            if not entities:
                break
            remainder = text[length:].lstrip()
            if code := _SECURITY_CODE.match(remainder):
                coded = _reply_entity(code[1], documents)
                if coded is None or coded not in entities:
                    return AmbiguousQuestion(question, Clarification(reason="conflicting_entity"))
                entities = (coded,)
                remainder = remainder[code.end() :]
            selected = _reply_entity(clarification.answer, documents) if clarification else None
            if len(entities) > 1 and selected not in entities:
                return AmbiguousQuestion(
                    question,
                    Clarification(
                        reason="ambiguous_entity", field="entity", entity_options=entities
                    ),
                )
            entity = entities[0] if len(entities) == 1 or selected is None else selected
            if parts.entity is not None and parts.entity != entity:
                return AmbiguousQuestion(question, Clarification(reason="conflicting_entity"))
            parts = replace(parts, entity=entity)
            text = _after_slot(remainder)
            continue
        text = _after_slot(text[match.end() :])

    if match_r06_question(text, whole=True):
        return replace(parts, metric="total_revenue", r06=True)

    stripped = _VALUE_SUFFIX.sub("", text).strip()
    parts = replace(parts, explicit_value=stripped != text)
    text = stripped
    if operation := _COMPARISON.search(text):
        kind = ComparisonKind.YOY if operation[1] == "同比" else ComparisonKind.SEQUENTIAL
        output: Literal["rate", "delta"] = (
            "delta" if operation[2] in {"增减额", "增长额", "增量", "差额", "额"} else "rate"
        )
        parts = replace(parts, comparison=kind, output=output)
        text = text[: operation.start()].strip()
    if text:
        metric = _metric(text, metric_aliases)
        if metric is None:
            # Never discard an unrecognized metric, negation, unit or qualifier.
            return UnsupportedQuestion("unsupported_expression")
        parts = replace(parts, metric=metric)
    elif parts.comparison is not None and parts.entity is None:
        # A bare operator still refers to the previous measure, even with a value suffix.
        parts = replace(parts, follow_up=True)
    if parts == _QuestionParts(follow_up=follow_up):
        return UnsupportedQuestion("unsupported_expression")
    return parts


def is_subjectless_metric_question(text: str) -> bool:
    """Recognize a complete metric expression with no issuer tokens."""
    parts = _parse(text, (), None, metric_aliases=_HISTORY_METRIC_ALIASES)
    return (
        isinstance(parts, _QuestionParts)
        and parts.metric is not None
        and not (parts.change_entity or parts.r06 or parts.growth)
    )


def _current(
    value: ContextValue[T] | None, sources: frozenset[SourceIdentity]
) -> ContextValue[T] | None:
    return value if value is not None and value.usable(sources) else None


def _scope_sources(documents: tuple[SelectedDocument, ...]) -> tuple[SourceIdentity, ...]:
    return tuple(sorted({doc.source for doc in documents}, key=lambda source: source.doc_id))


def _period_for(
    text: str,
    metric_code: str,
    period_type: PeriodType,
    documents: tuple[SelectedDocument, ...],
) -> tuple[PeriodWindow | None, tuple[SourceIdentity, ...]]:
    text = re.sub(r"(?<=\d)\s+(?=年)", "", text)
    annual = _ANNUAL.fullmatch(text)
    calendars = {doc.calendar_year_end for doc in documents if doc.calendar_year_end is not None}
    if year_end := _YEAR_END.fullmatch(text):
        if period_type != PeriodType.POINT_IN_TIME or calendars != {True}:
            return None, ()
        return (
            PeriodWindow(
                PeriodType.POINT_IN_TIME,
                None,
                date(int(year_end[1]), 12, 31),
                PeriodPrecision.EXACT,
            ),
            _scope_sources(tuple(doc for doc in documents if doc.calendar_year_end is True)),
        )
    if annual:
        year = int(annual[1])
        bindings = [
            (record.window, doc)
            for doc in documents
            for record in doc.annual_periods
            if record.fiscal_year == year
        ]
        windows = {window for window, _ in bindings}
        if len(windows) > 1:
            return None, ()
        if windows:
            window = next(iter(windows))
            if (
                window.precision != PeriodPrecision.EXACT
                or window.period_type != PeriodType.DURATION
                or window.period_start is None
            ):
                return None, ()
            return _for_metric_period(window, period_type), _scope_sources(
                tuple(doc for _, doc in bindings)
            )
    depends_on_calendar = re.match(_DATE, text) is None
    if depends_on_calendar and calendars != {True}:
        return None, ()
    if period_type != PeriodType.POINT_IN_TIME and re.fullmatch(_DATE, text):
        return None, ()
    parsed = analyze(
        text,
        explicit=ExplicitConstraints(
            allowed_doc_ids=tuple(doc.source.doc_id for doc in documents),
            metric_code=metric_code,
            period_type=period_type,
        ),
    )
    return parsed.constraints.period, (
        _scope_sources(tuple(doc for doc in documents if doc.calendar_year_end is True))
        if depends_on_calendar
        else ()
    )


def _for_metric_period(window: PeriodWindow, period_type: PeriodType) -> PeriodWindow | None:
    if window.period_type == period_type:
        return window
    if period_type == PeriodType.POINT_IN_TIME:
        return replace(window, period_type=period_type, period_start=None)
    if window.period_start is not None:
        return replace(window, period_type=period_type)
    return None


def _comparison_for(kind: ComparisonKind, output: str, period: PeriodWindow) -> Comparison | None:
    dates = (yoy_base_dates if kind == ComparisonKind.YOY else sequential_base_dates)(
        period_type=period.period_type,
        period_start=period.period_start,
        period_end=period.period_end,
    )
    if dates is None:
        return None
    start, end = dates
    return Comparison(kind, replace(period, period_start=start, period_end=end), output)


def _clarify(
    question: str,
    reason: str,
    field: FocusField | None = None,
    *,
    options: tuple[UUID, ...] = (),
    answers: tuple[str, ...] = (),
) -> AmbiguousQuestion:
    return AmbiguousQuestion(
        question,
        Clarification(reason=reason, field=field, entity_options=options, answer_options=answers),
    )


def _apply_reply(
    parts: _QuestionParts,
    gap: Clarification,
    reply: ClarificationReply,
    documents: tuple[SelectedDocument, ...],
) -> _QuestionParts | None:
    if gap.field == "entity":
        selected = _reply_entity(reply.answer, documents)
        if (
            selected is None
            or selected not in gap.entity_options
            or (parts.entity is not None and parts.entity != selected)
        ):
            return None
        return replace(parts, entity=selected, change_entity=False)
    if gap.field == "period" and _PERIOD.fullmatch(reply.answer):
        return replace(parts, period=reply.answer)
    if gap.field == "metric" and (metric := _metric(reply.answer)) is not None:
        return replace(parts, metric=metric)
    if gap.field == "scope" and (scope := _SCOPE.fullmatch(reply.answer)) is not None:
        return replace(parts, scope=Scope.CONSOLIDATED if scope[1] == "合并" else Scope.PARENT)
    if gap.field == "currency" and reply.answer in _CURRENCIES:
        return replace(parts, currency=_CURRENCIES[reply.answer])
    if gap.field == "comparison" and reply.answer in gap.answer_options:
        if reply.answer == "单期":
            return replace(parts, explicit_value=True)
        comparison = _parse(reply.answer, documents, None)
        if isinstance(comparison, _QuestionParts) and comparison.comparison is not None:
            return replace(parts, comparison=comparison.comparison, output=comparison.output)
    return None


def resolve_question(
    question: str,
    *,
    turn_id: UUID,
    context: ConversationContext,
    documents: tuple[SelectedDocument, ...],
    scope_revision: int,
    reply: ClarificationReply | None = None,
) -> Resolution:
    """Resolve one question within the caller's freshly checked, selected document set."""
    if not documents:
        return UnsupportedQuestion("empty_document_scope")
    document_ids = frozenset(doc.source.doc_id for doc in documents)
    if len(document_ids) != len(documents):
        return UnsupportedQuestion("conflicting_document_scope")

    pending = context.pending
    gap = None
    if reply is not None:
        if (
            pending is None
            or pending.turn_id != reply.clarification_of_turn_id
            or pending.scope_revision != scope_revision
        ):
            raise RunStateConflictError("澄清项已过期")
        question, gap = pending.question, pending.gap
        if gap.field is None:
            return UnsupportedQuestion("restate_complete_question")

    parsed = _parse(question, documents, reply if gap and gap.field == "entity" else None)
    if not isinstance(parsed, _QuestionParts):
        return parsed
    if reply is not None and gap is not None:
        updated = _apply_reply(parsed, gap, reply, documents)
        if updated is None:
            # A changed document scope or stale option must not restore the old identity.
            current_entities = {doc.entity_id for doc in documents}
            return _clarify(
                question,
                "invalid_clarification_answer",
                gap.field,
                options=tuple(
                    entity for entity in gap.entity_options if entity in current_entities
                ),
                answers=gap.answer_options,
            )
        parsed = updated

    if (context.blocked_reason is not None or pending is not None) and parsed.follow_up:
        # A referenced reply can finish the exact question that opened the clarification.
        # A complete new question may instead start a new focus.
        if reply is None and not (parsed.metric and parsed.period):
            return _clarify(question, "confirm_focus_after_interruption")
        if reply is None:
            parsed = replace(parsed, follow_up=False)

    resolved = _resolve_parts(question, parsed, turn_id, context.focus, documents)
    if (
        isinstance(resolved, AmbiguousQuestion)
        and gap is not None
        and resolved.gap.field != gap.field
    ):
        # A single-field clarification never silently drops a previously supplied reply.
        return _clarify(question, "restate_complete_question")
    return resolved


async def resolve_with_history(
    question: str,
    *,
    turn_id: UUID,
    context: ConversationContext,
    documents: tuple[SelectedDocument, ...],
    scope_revision: int,
    load_history: Callable[[], Awaitable[HistorySnapshot]],
    load_turn: Callable[[int], Awaitable[TurnMemory | None]],
    reply: ClarificationReply | None = None,
    offer_topics: Callable[[tuple[tuple[int, ResolvedQuestion], ...]], AmbiguousQuestion]
    | None = None,
) -> Resolution:
    """Resolve an already admitted turn using owner-scoped history loaders."""
    reference = history_reference(question) if reply is None else None
    if reference is None:
        return resolve_question(
            question,
            turn_id=turn_id,
            context=context,
            documents=documents,
            scope_revision=scope_revision,
            reply=reply,
        )
    if context.pending is not None or context.blocked_reason is not None:
        return _clarify(question, "confirm_focus_after_interruption")
    document_ids = frozenset(doc.source.doc_id for doc in documents)
    if not document_ids:
        return UnsupportedQuestion("empty_document_scope")
    if len(document_ids) != len(documents):
        return UnsupportedQuestion("conflicting_document_scope")
    ordinal = reference.ordinal
    if reference.kind != "previous_company" and ordinal is None:
        return _clarify(question, "history_reference_unavailable")

    parts = _QuestionParts(follow_up=True)
    if reference.tail:
        if reference.kind == "turn":
            return UnsupportedQuestion("unsupported_history_expression")
        parsed = _parse(reference.tail, documents, None, metric_aliases=_HISTORY_METRIC_ALIASES)
        if isinstance(parsed, AmbiguousQuestion):
            return _clarify(question, parsed.gap.reason)
        if isinstance(parsed, UnsupportedQuestion):
            return parsed
        if parsed.change_entity or parsed.growth or parsed.r06:
            return UnsupportedQuestion("unsupported_history_expression")
        parts = replace(parsed, follow_up=True)

    history = await load_history()
    if not history.matches_documents(documents):
        return _clarify(question, "history_reference_unavailable")

    if reference.kind == "turn" and ordinal is not None:
        focus = history.focus_at_turn(ordinal, await load_turn(ordinal))
    else:
        if ordinal is not None:
            subject = history.company_at(ordinal)
        else:
            current = _current(context.focus.entity, frozenset(doc.source for doc in documents))
            subject = history.previous_company(current.value if current else None)
        if subject is not None and subject.unanswered_topic and not reference.tail:
            return _clarify(question, "choose_history_topic")
        if subject is not None and subject.needs_topic and not reference.tail:
            if offer_topics is not None:
                choices = []
                for topic in subject.topics:
                    if topic.focus.disclosure_topic is not None or topic.focus.metric is None:
                        continue
                    candidate = _resolve_parts(
                        question,
                        parts,
                        turn_id,
                        topic.focus,
                        documents,
                        reuse_comparison=True,
                    )
                    if isinstance(candidate, ResolvedQuestion):
                        choices.append((topic.last_seq, candidate))
                return offer_topics(tuple(choices))
            return _clarify(question, "choose_history_topic")
        focus = subject.focus if subject is not None else None

    if focus is None or focus.entity is None:
        return _clarify(question, "history_reference_unavailable")
    if parts.entity is not None and parts.entity != focus.entity.value:
        return _clarify(question, "conflicting_entity")
    if focus.disclosure_topic is not None or (reference.kind == "turn" and focus.metric is None):
        return UnsupportedQuestion("unsupported_history_intent")
    result = _resolve_parts(
        question,
        parts,
        turn_id,
        focus,
        documents,
        reuse_comparison=not reference.tail,
    )
    if isinstance(result, AmbiguousQuestion):
        # This offline adapter can ask for a complete restatement. The existing V1
        # clarification protocol cannot bind a reply to a historical reference.
        return _clarify(question, result.gap.reason)
    return result


def _resolve_parts(
    question: str,
    parts: _QuestionParts,
    turn_id: UUID,
    previous: Focus,
    documents: tuple[SelectedDocument, ...],
    *,
    reuse_comparison: bool = False,
) -> Resolution:
    sources = frozenset(doc.source for doc in documents)
    entities = tuple(sorted({doc.entity_id for doc in documents if doc.entity_id is not None}))
    old_entity = _current(previous.entity, sources) if parts.follow_up else None
    if parts.change_entity:
        alternatives = tuple(
            entity for entity in entities if not old_entity or entity != old_entity.value
        )
        return _clarify(question, "choose_new_entity", "entity", options=alternatives)
    if parts.entity is not None:
        entity_docs = tuple(doc for doc in documents if doc.entity_id == parts.entity)
        entity = _explicit(parts.entity, turn_id, _scope_sources(entity_docs))
    elif old_entity is not None and old_entity.value in entities:
        entity = old_entity
        entity_docs = tuple(doc for doc in documents if doc.entity_id == entity.value)
    elif parts.follow_up and previous.entity is not None:
        return _clarify(question, "focus_entity_unavailable", "entity", options=entities)
    elif len(entities) == 1:
        entity_docs = tuple(doc for doc in documents if doc.entity_id == entities[0])
        entity = ContextValue(
            value=entities[0],
            origin="derived",
            source_turn_id=turn_id,
            confirmation="unresolved",
            dependencies=_scope_sources(entity_docs),
        )
    else:
        return _clarify(question, "choose_entity", "entity", options=entities)

    same_entity = parts.entity is None or (
        old_entity is not None and entity.value == old_entity.value
    )
    inherit = parts.follow_up and same_entity
    old_metric = _current(previous.metric, sources) if parts.follow_up else None
    metric = _explicit(parts.metric, turn_id) if parts.metric is not None else old_metric
    if metric is None:
        return _clarify(question, "choose_metric", "metric")
    definition = by_code(metric.value)
    if definition is None:
        return UnsupportedQuestion("unknown_metric")

    if parts.period is not None:
        window, dependencies = _period_for(
            parts.period, metric.value, definition.period_type, entity_docs
        )
        period = _explicit(window, turn_id, dependencies) if window is not None else None
    else:
        period = _current(previous.period, sources) if inherit else None
        if period is not None and period.value.period_type != definition.period_type:
            window = _for_metric_period(period.value, definition.period_type)
            dependencies = period.dependencies
            end = period.value.period_end
            if (
                window is None
                and definition.period_type == PeriodType.DURATION
                and period.value.period_type == PeriodType.POINT_IN_TIME
                and (end.month, end.day) == (12, 31)
            ):
                annual, annual_sources = _period_for(
                    f"{end.year}年",
                    metric.value,
                    definition.period_type,
                    entity_docs,
                )
                if annual is not None and annual.period_end == end:
                    window = annual
                    dependencies = tuple(dict.fromkeys((*dependencies, *annual_sources)))
            period = (
                ContextValue(
                    value=window,
                    origin="derived",
                    source_turn_id=turn_id,
                    confirmation="verified",
                    dependencies=dependencies,
                )
                if window is not None
                else None
            )
    if period is None:
        years = sorted(
            {
                doc.reviewed_fiscal_year
                for doc in entity_docs
                if doc.reviewed_fiscal_year is not None
            }
        )
        suffix = "年末" if definition.period_type is PeriodType.POINT_IN_TIME else "年"
        return _clarify(
            question, "choose_period", "period", answers=tuple(f"{year}{suffix}" for year in years)
        )

    scope = (
        _explicit(parts.scope, turn_id)
        if parts.scope is not None
        else (_current(previous.scope, sources) if inherit else None)
    )
    if inherit and previous.scope is not None and scope is None:
        return _clarify(question, "focus_scope_unavailable", "scope")
    inherits_currency = inherit and old_metric is not None and metric.value == old_metric.value
    currency = (
        _explicit(parts.currency, turn_id)
        if parts.currency is not None
        else (_current(previous.currency, sources) if inherits_currency else None)
    )
    if inherits_currency and previous.currency is not None and currency is None:
        return _clarify(question, "focus_currency_unavailable", "currency")
    previous_comparison = _current(previous.comparison, sources) if inherit else None
    if (
        parts.follow_up
        and parts.period
        and not parts.metric
        and not parts.comparison
        and not parts.explicit_value
        and previous_comparison is not None
    ):
        operation = "同比" if previous_comparison.value.kind == ComparisonKind.YOY else "环比"
        if previous_comparison.value.output == "delta":
            operation += "增长额"
        return _clarify(
            question, "choose_value_or_comparison", "comparison", answers=("单期", operation)
        )
    if reuse_comparison:
        comparison, growth = previous_comparison, None
    else:
        comparison, growth = _resolve_comparison(parts, period, previous_comparison, turn_id)
    if (parts.comparison or parts.growth) and comparison is None:
        return _clarify(question, "choose_comparable_period")

    constraints = QueryConstraints(
        allowed_doc_ids=frozenset(doc.source.doc_id for doc in entity_docs),
        entity_id=entity.value,
        metric_code=metric.value,
        period=period.value,
        scope=scope.value if scope is not None else None,
        currency=currency.value if currency is not None else None,
    )
    query = ParsedQuery(
        query=question,
        constraints=constraints,
        intent=Intent.COMPUTE
        if comparison is not None or definition.is_computed
        else Intent.FACT_QUERY,
        comparison=comparison.value if comparison is not None else None,
        looks_numeric=True,
        sources={
            "entity_id": (
                ResolutionSource.EXPLICIT
                if entity.origin == "user_explicit"
                else ResolutionSource.DOC_METADATA
            ),
            "period": ResolutionSource.RULE,
            "metric_code": ResolutionSource.RULE,
        },
    )
    need = None
    topic: ContextValue[str] | None = None
    if growth is not None and comparison is not None:
        # Direction is checked against the fresh difference, even if the earlier ask was a rate.
        premise = replace(query, comparison=replace(comparison.value, output="delta"))
        need = GrowthRequirement(growth, premise, definition.name_cn)
        query = replace(query, intent=Intent.DIAGNOSTIC)
        topic = ContextValue(
            value=definition.name_cn,
            origin="derived",
            confirmation="verified",
            source_turn_id=turn_id,
            dependencies=metric.dependencies,
        )
    return ResolvedQuestion(
        query,
        Focus(
            entity=entity,
            metric=None if parts.r06 else metric,
            period=period,
            scope=scope,
            currency=currency,
            comparison=comparison,
            disclosure_topic=topic,
        ),
        need,
        r06=parts.r06,
    )


def _resolve_comparison(
    parts: _QuestionParts,
    period: ContextValue[PeriodWindow],
    previous: ContextValue[Comparison] | None,
    turn_id: UUID,
) -> tuple[ContextValue[Comparison] | None, Literal["increase", "decrease"] | None]:
    if parts.growth:
        return previous, parts.growth
    if parts.comparison is None:
        return None, None
    value = _comparison_for(parts.comparison, parts.output, period.value)
    if value is None:
        return None, None
    return ContextValue(
        value=value,
        origin="derived",
        source_turn_id=turn_id,
        confirmation="verified",
        dependencies=period.dependencies,
    ), None

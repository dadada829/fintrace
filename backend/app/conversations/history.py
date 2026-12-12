"""Deterministic working-memory rules, independent of persistence and execution."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Literal, TypeVar
from uuid import UUID

from app.conversations.schemas import ContextValue, ConversationContext, Focus, SourceIdentity
from app.facts.models import PeriodType, Scope
from app.rag.models import Comparison, ComparisonKind, ParsedQuery, PeriodWindow

if TYPE_CHECKING:
    from app.conversations.resolver import SelectedDocument

PeriodKey = tuple[PeriodType | None, date | None, date]
T = TypeVar("T")
_DIGITS: Mapping[str, int] = {digit: value for value, digit in enumerate("零一二三四五六七八九")}
_NUMBER = r"[0-9０-９一二三四五六七八九十百千万零〇两]+"
_COMPANY_REFERENCE = re.compile(
    rf"^(?:那|回到|换回)?\s*(?:第\s*(?P<number>{_NUMBER})\s*家|(?P<previous>上一家))"
    r"(?:公司|(?=$|[的\s呢]))(?P<tail>.*)$"
)
_TURN_REFERENCE = re.compile(
    rf"^(?:继续|回到|接着)?\s*第\s*(?P<number>{_NUMBER})\s*(?:个问题|轮(?=$|[\s呢]))"
    r"(?P<tail>.*)$"
)
_TURN_REVIEW = re.compile(r"(?:再)?(?:给我|帮我)?(?:看一看|看看|看一下|看下|看)")


@dataclass(frozen=True)
class HistoryReference:
    kind: Literal["company", "previous_company", "turn"]
    ordinal: int | None
    tail: str


def _ordinal(number: str) -> int | None:
    if re.fullmatch(r"[0-9０-９]{1,5}", number):
        value = int(number)
        return value if 1 <= value <= 10_000 else None
    if len(number) == 1 and number in _DIGITS:
        return _DIGITS[number] or None
    if match := re.fullmatch(r"([一二三四五六七八九]?)十([一二三四五六七八九]?)", number):
        return 10 * _DIGITS.get(match[1], 1) + _DIGITS.get(match[2], 0)
    return None


def history_reference(question: str) -> HistoryReference | None:
    """Recognize the supported anchored forms, keeping any explicit remainder for V1."""
    text = question.strip().rstrip("？?。！!").strip()
    text = re.sub(r"^请(?:问)?\s*", "", text)
    if match := _TURN_REFERENCE.fullmatch(text):
        tail = match["tail"].strip().lstrip("，,：:").strip()
        if tail == "呢" or _TURN_REVIEW.fullmatch(tail):
            tail = ""
        return HistoryReference("turn", _ordinal(match["number"]), tail)
    if match := _COMPANY_REFERENCE.fullmatch(text):
        tail = match["tail"].strip().removeprefix("的").strip().lstrip("，,：:").strip()
        if match["previous"]:
            return HistoryReference("previous_company", None, "" if tail == "呢" else tail)
        return HistoryReference("company", _ordinal(match["number"]), "" if tail == "呢" else tail)
    return None


def _value(slot: ContextValue[T] | None) -> T | None:
    return slot.value if slot is not None and slot.confirmation != "unresolved" else None


def _period_key(period: PeriodWindow | None) -> PeriodKey | None:
    if period is None:
        return None
    return period.period_type, period.period_start, period.period_end


def _comparison_key(
    comparison: Comparison | None,
) -> tuple[ComparisonKind, str, PeriodKey | None] | None:
    if comparison is None:
        return None
    return comparison.kind, comparison.output, _period_key(comparison.base_period)


@dataclass(frozen=True)
class FocusKey:
    entity: UUID
    metric: str | None
    disclosure_topic: str | None
    period: PeriodKey | None
    scope: Scope | None
    currency: str | None
    comparison: tuple[ComparisonKind, PeriodKey | None] | None


@dataclass(frozen=True)
class FocusRecord:
    epoch: int
    key: FocusKey
    focus: Focus
    dependencies: frozenset[SourceIdentity]
    first_seq: int
    last_seq: int
    valid: bool = True


def record_focus(
    committed: ConversationContext,
    *,
    epoch: int,
    seq: int,
    dependencies: frozenset[SourceIdentity],
    previous: FocusRecord | None = None,
) -> FocusRecord | None:
    """Project a V1 commit decision into the matching theme row, if eligible."""
    focus = committed.focus
    entity = _value(focus.entity)
    if committed.pending is not None or committed.blocked_reason is not None or entity is None:
        return None
    if not dependencies:
        return None

    comparison = _value(focus.comparison)
    key = FocusKey(
        entity=entity,
        metric=_value(focus.metric),
        disclosure_topic=_value(focus.disclosure_topic),
        period=_period_key(_value(focus.period)),
        scope=_value(focus.scope),
        currency=_value(focus.currency),
        comparison=(comparison.kind, _period_key(comparison.base_period)) if comparison else None,
    )
    if previous is not None:
        if previous.epoch != epoch or previous.key != key:
            raise ValueError("previous focus must match the epoch and theme")
        if seq <= previous.last_seq:
            return previous
    return FocusRecord(
        epoch, key, focus, dependencies, previous.first_seq if previous else seq, seq
    )


@dataclass(frozen=True)
class TurnMemory:
    seq: int
    epoch: int | None
    focus: Focus | None
    dependencies: frozenset[SourceIdentity]


@dataclass(frozen=True)
class UnansweredTopic:
    seq: int
    entity: UUID
    query: ParsedQuery
    dependencies: frozenset[SourceIdentity]

    def matches(self, topic: FocusRecord) -> bool:
        constraints = self.query.constraints
        return (
            constraints.metric_code == topic.key.metric
            and _period_key(constraints.period) == topic.key.period
            and constraints.scope == topic.key.scope
            and constraints.currency in (None, topic.key.currency)
            and _comparison_key(self.query.comparison)
            == _comparison_key(_value(topic.focus.comparison))
        )


@dataclass(frozen=True)
class SubjectMemory:
    focus: Focus
    topics: tuple[FocusRecord, ...] = ()
    unanswered_topic: bool = False

    @property
    def needs_topic(self) -> bool:
        return bool(self.topics)


class HistorySnapshot:
    """One owner-authorized session and epoch, built from fresh storage reads.

    The caller supplies owner-scoped rows, including invalidated positions. Keeping
    those positions prevents a missing source from shifting the remaining ordinals.
    """

    def __init__(
        self,
        *,
        epoch: int,
        order_known: bool,
        focuses: tuple[FocusRecord, ...],
        documents: tuple[SelectedDocument, ...],
        unanswered: tuple[UnansweredTopic, ...] = (),
    ) -> None:
        self._epoch = epoch
        self._order_known = order_known
        self._focuses = tuple(row for row in focuses if row.epoch == epoch)
        self._unanswered = unanswered
        self._bindings = frozenset((document.source, document.entity_id) for document in documents)
        self._sources = frozenset(document.source for document in documents)
        self._entities = frozenset(document.entity_id for document in documents)

    def matches_documents(self, documents: tuple[SelectedDocument, ...]) -> bool:
        return self._bindings == frozenset(
            (document.source, document.entity_id) for document in documents
        )

    def _authorized(self, focus: Focus, dependencies: frozenset[SourceIdentity]) -> bool:
        entity = _value(focus.entity)
        if entity is None or entity not in self._entities or not dependencies <= self._sources:
            return False
        return bool(dependencies) and all(
            slot is None or slot.usable(self._sources)
            for slot in (
                focus.entity,
                focus.metric,
                focus.disclosure_topic,
                focus.period,
                focus.scope,
                focus.currency,
                focus.comparison,
            )
        )

    def _subject(self, entity: UUID) -> SubjectMemory | None:
        legal = [
            row
            for row in self._focuses
            if row.key.entity == entity
            and row.valid
            and _value(row.focus.entity) == entity
            and self._authorized(row.focus, row.dependencies)
        ]
        if not legal:
            return None
        recent = max(legal, key=lambda row: row.last_seq)
        if any(
            row.entity == entity
            and bool(row.dependencies)
            and row.dependencies <= self._sources
            and not any(row.matches(topic) for topic in legal)
            for row in self._unanswered
        ):
            return SubjectMemory(Focus(entity=recent.focus.entity), unanswered_topic=True)
        if len(legal) == 1:
            return SubjectMemory(legal[0].focus)
        return SubjectMemory(Focus(entity=recent.focus.entity), topics=tuple(legal))

    def company_at(self, ordinal: int) -> SubjectMemory | None:
        if not self._order_known or ordinal < 1:
            return None
        positions = [(row.first_seq, row.key.entity) for row in self._focuses]
        positions.extend((row.seq, row.entity) for row in self._unanswered)
        entities = list(dict.fromkeys(entity for _, entity in sorted(positions)))
        if ordinal > len(entities):
            return None
        return self._subject(entities[ordinal - 1])

    def previous_company(self, current_entity: UUID | None) -> SubjectMemory | None:
        if current_entity is None:
            return None
        positions = [(row.last_seq, row.key.entity) for row in self._focuses]
        positions.extend((row.seq, row.entity) for row in self._unanswered)
        last_other = max((row for row in positions if row[1] != current_entity), default=None)
        return self._subject(last_other[1]) if last_other is not None else None

    def focus_at_turn(self, seq: int, turn: TurnMemory | None) -> Focus | None:
        """Validate the exact timeline row returned by the owner-scoped seq lookup."""
        if turn is None or turn.seq != seq or turn.epoch != self._epoch or turn.focus is None:
            return None
        return turn.focus if self._authorized(turn.focus, turn.dependencies) else None

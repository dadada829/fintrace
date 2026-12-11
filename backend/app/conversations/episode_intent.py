"""Opt-in M3 resolution over authorized L2 episodes and the existing V1 executor."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.product_budget import DispatchGuard
from app.conversations.episode_store import EpisodeCandidate, EpisodeStore
from app.conversations.episodes import episode_query
from app.conversations.history import HistorySnapshot, TurnMemory, history_reference
from app.conversations.resolver import (
    AmbiguousQuestion,
    Resolution,
    ResolvedQuestion,
    UnsupportedQuestion,
    resolve_question,
    resolve_with_history,
)
from app.conversations.schemas import (
    Clarification,
    ConversationContext,
    Focus,
    HistoryEntityBinding,
    PendingClarification,
    SourceIdentity,
    SubmitTurn,
    TurnView,
)
from app.conversations.turns import Admission, ConversationTurns, Executor, PrepareResolution
from app.db.models.conversations import ConversationTurn
from app.errors import ForbiddenError, RunStateConflictError
from app.facts.models import PeriodType
from app.rag.models import Intent, ResolutionSource
from app.rag.query_analysis import ExplicitConstraints, analyze, match_query_metrics

_MAX_INPUT_TOKENS = 4096
_MAX_CANDIDATES = 5
_SEARCH_LIMIT = 20
_ANNUAL_OPTION = re.compile(r"(\d{4})年(?:末)?")
_ENTITY_BINDINGS = TypeAdapter(tuple[HistoryEntityBinding, ...])
_CURRENCIES = {"人民币": "CNY", "美元": "USD", "港元": "HKD", "欧元": "EUR"}
_UNBOUND_SUBJECT = re.compile(r"股份有限公司|有限责任公司|证券代码|股票代码|(?<!\d)\d{6}(?!\d)")
_SOURCE_TURN = text("""
    SELECT memory_epoch, memory_focus, source_dependencies
    FROM conversation_turns
    WHERE session_id=:session AND turn_id=:turn AND seq=:seq
""")

EpisodeParser = Callable[[str, UUID, float], Awaitable[str]]
TokenCounter = Callable[[str], int]
CandidatePolicy = Callable[[ResolvedQuestion], ResolvedQuestion | None]


class GuardedEpisodeParser(Protocol):
    def count_tokens(self, payload: str) -> int: ...

    async def __call__(self, payload: str, deadline: float, guard: DispatchGuard) -> str: ...


class EpisodeParserUnavailableError(RuntimeError):
    """An interpretation adapter failed without returning a choice."""


class _Slots(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    entity: str
    metric: str
    period: str


class _Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    candidate_id: str
    intent: Literal["fact_query", "compute"]
    slots: _Slots


class _Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    selection: _Selection | None


@dataclass(frozen=True)
class _BoundEpisode:
    episode: EpisodeCandidate
    resolution: ResolvedQuestion


def _deterministic_history_choice(
    candidates: list[_BoundEpisode], order: Literal["earlier", "later"] | None
) -> _BoundEpisode | None:
    """Resolve a date ordering or repeated equivalent fact topic over a complete set."""
    if not candidates:
        return None
    identity = set()
    periods = set()
    for bound in candidates:
        parsed = bound.resolution.parsed
        if parsed.intent != Intent.FACT_QUERY:
            return None
        constraints = parsed.constraints
        identity.add(
            (
                bound.episode.entity_id,
                bound.episode.metric_code,
                constraints.scope,
                constraints.currency,
            )
        )
        periods.add(bound.episode.period)
    if len(identity) != 1:
        return None
    if order is None:
        return (
            max(candidates, key=lambda bound: bound.episode.source_seq)
            if len(periods) == 1
            else None
        )
    by_end = {period.period_end for period in periods}
    if len(periods) < 2 or len(by_end) != len(periods):
        return None
    target = min(by_end) if order == "earlier" else max(by_end)
    return max(
        (bound for bound in candidates if bound.episode.period.period_end == target),
        key=lambda bound: bound.episode.source_seq,
    )


def _explicit_entities(question: str, admission: Admission) -> set[UUID] | None:
    # Prefer the longest matching alias so a short name cannot shadow its full name.
    names: dict[str, set[UUID]] = {}
    for doc in admission.documents:
        if doc.entity_id is not None:
            for alias in doc.aliases:
                if alias:
                    names.setdefault(alias.casefold(), set()).add(doc.entity_id)
    remaining = question.casefold()
    entities: set[UUID] = set()
    for alias in sorted(names, key=len, reverse=True):
        literal = re.escape(alias)
        pattern = rf"(?<![a-z0-9]){literal}(?![a-z0-9])" if alias.isascii() else literal
        remaining, matches = re.subn(pattern, " ", remaining)
        if matches:
            entities.update(names[alias])
    return None if _UNBOUND_SUBJECT.search(remaining) else entities


def _compatible(question: str, result: ResolvedQuestion) -> bool:
    parsed = result.parsed
    constraints = parsed.constraints
    requested = analyze(
        question,
        explicit=ExplicitConstraints(
            allowed_doc_ids=constraints.allowed_doc_ids, metric_code=constraints.metric_code
        ),
    )
    expected_period, period = requested.constraints.period, constraints.period
    currencies = {code for label, code in _CURRENCIES.items() if label in question}
    if (
        requested.unsupported_expression
        or requested.requested_output_unit is not None
        or requested.intent != parsed.intent
        or requested.sources.get("period") == ResolutionSource.AMBIGUOUS
        or requested.constraints.scope not in (None, constraints.scope)
        or len(currencies) > 1
        or bool(currencies and constraints.currency not in currencies)
        or ("合并" in question and ("母公司" in question or "单体" in question))
    ):
        return False
    if expected_period is not None and (
        period is None
        or expected_period.period_end != period.period_end
        or (
            expected_period.period_start is not None
            and expected_period.period_start != period.period_start
        )
    ):
        return False
    wanted, verified = requested.comparison, parsed.comparison
    if wanted is None or verified is None:
        return wanted is verified
    left, right = wanted.base_period, verified.base_period
    return (
        wanted.kind == verified.kind
        and wanted.output == verified.output
        and left is not None
        and right is not None
        and (left.period_type, left.period_start, left.period_end)
        == (right.period_type, right.period_start, right.period_end)
    )


def _annual_option(episode: EpisodeCandidate) -> str | None:
    period = episode.period
    end = period.period_end
    if (end.month, end.day) != (12, 31):
        return None
    if period.period_type == PeriodType.POINT_IN_TIME and period.period_start is None:
        return f"{end.year}年末"
    if period.period_type == PeriodType.DURATION and period.period_start == end.replace(
        month=1,
        day=1,
    ):
        return f"{end.year}年"
    return None


def _episode_pending(body: SubmitTurn, context: ConversationContext) -> PendingClarification | None:
    pending = context.pending
    if (
        body.clarification is not None
        and pending is not None
        and (pending.gap.reason, pending.gap.field)
        in {("choose_history_topic", "period"), ("choose_history_entity", "entity")}
    ):
        return pending
    return None


class EpisodeIntentTurn:
    """Optional M3 execution for one request, with the existing turn write adapter.

    The parser receives the question and visible options as JSON and returns a decision
    matching `_Decision`. The counter must cover the adapter's entire input, including
    any fixed instructions. The parser is disabled by default.
    """

    def __init__(
        self,
        flow: ConversationTurns,
        session_id: UUID,
        body: SubmitTurn,
        *,
        parser: EpisodeParser | None = None,
        count_tokens: TokenCounter | None = None,
        guarded_parser: GuardedEpisodeParser | None = None,
        fallback: PrepareResolution | None = None,
        candidate_policy: CandidatePolicy | None = None,
    ) -> None:
        if guarded_parser is not None and (parser is not None or count_tokens is not None):
            raise ValueError("Pass one episode interpretation adapter")
        if parser is not None and count_tokens is None:
            raise ValueError("Episode interpretation requires a token counter")
        self.flow = flow
        self.session_id = session_id
        self.body = body
        self.parser = parser
        self.guarded_parser = guarded_parser
        self.count_tokens = (
            guarded_parser.count_tokens if guarded_parser is not None else count_tokens
        )
        self.fallback = fallback
        self.candidate_policy = candidate_policy
        self._admission: Admission | None = None
        self._selected: EpisodeCandidate | None = None
        self._clarification_sources: tuple[EpisodeCandidate, ...] = ()

    @staticmethod
    def handles(body: SubmitTurn, context: ConversationContext) -> bool:
        if body.clarification is not None:
            return _episode_pending(body, context) is not None
        return history_reference(body.question) is None and episode_query(body.question) is not None

    def _clarify(self, reason: str) -> AmbiguousQuestion:
        return AmbiguousQuestion(self.body.question, Clarification(reason=reason))

    def _offer_entities(self, candidates: list[_BoundEpisode]) -> AmbiguousQuestion | None:
        # A company choice can resolve this request only when the remaining facts agree in kind.
        identities = set()
        latest: dict[UUID, EpisodeCandidate] = {}
        for bound in candidates:
            episode, parsed = bound.episode, bound.resolution.parsed
            if parsed.intent != Intent.FACT_QUERY:
                return None
            constraints = parsed.constraints
            identities.add(
                (episode.metric_code, episode.period, constraints.scope, constraints.currency)
            )
            previous = latest.get(episode.entity_id)
            if previous is None or previous.source_seq < episode.source_seq:
                latest[episode.entity_id] = episode
        if len(identities) != 1 or len(latest) < 2:
            return None
        entities = tuple(sorted(latest))
        self._clarification_sources = tuple(latest[entity] for entity in entities)
        return AmbiguousQuestion(
            self.body.question,
            Clarification(reason="choose_history_entity", field="entity", entity_options=entities),
            history_entity_bindings=tuple(
                HistoryEntityBinding(
                    entity_id=episode.entity_id,
                    episode_id=episode.episode_id,
                    revision=episode.revision,
                )
                for episode in self._clarification_sources
            ),
        )

    def _offer_annual_periods(
        self, candidates: list[_BoundEpisode], generic: AmbiguousQuestion
    ) -> AmbiguousQuestion:
        # Show an exact period choice only when that is the sole differing dimension.
        identities = set()
        options = {}
        for bound in candidates:
            episode, parsed = bound.episode, bound.resolution.parsed
            label = _annual_option(episode)
            if label is None or label in options or parsed.intent != Intent.FACT_QUERY:
                return generic
            constraints = parsed.constraints
            identities.add(
                (
                    episode.entity_id,
                    episode.metric_code,
                    constraints.scope,
                    constraints.currency,
                    episode.period.period_type,
                )
            )
            options[label] = episode
        if len(identities) != 1 or len(options) < 2:
            return generic
        self._clarification_sources = tuple(options.values())
        return AmbiguousQuestion(
            generic.question,
            Clarification(
                reason=generic.gap.reason, field="period", answer_options=tuple(sorted(options))
            ),
        )

    async def submit(self, *, execute: Executor, budget_seconds: float) -> TurnView:
        return await self.flow.submit(
            self.session_id,
            self.body,
            budget_seconds=budget_seconds,
            prepare=self.prepare,
            execute=self.wrap_executor(execute),
            publication_check=self.check_publication,
        )

    async def prepare(
        self, admitted: Admission, deadline: float, guard: DispatchGuard
    ) -> Resolution:
        if self._admission is not None:
            raise RunStateConflictError("历史解析已执行")
        self._admission = admitted
        pending = _episode_pending(self.body, admitted.context)
        question = pending.question if pending is not None else self.body.question
        ordinal = history_reference(question)
        reply_option: str | None = None
        if pending is not None:
            reply = self.body.clarification
            if reply is None or (
                pending.turn_id != reply.clarification_of_turn_id
                or pending.scope_revision != admitted.scope_revision
            ):
                raise RunStateConflictError("澄清项已过期")
            if pending.gap.field == "entity":
                return await self._resume_entity(pending, reply.answer, admitted, guard)
            year = _ANNUAL_OPTION.fullmatch(reply.answer)
            if year is None or reply.answer not in pending.gap.answer_options:
                return UnsupportedQuestion("invalid_history_period_choice")
            reply_option = reply.answer
            query = episode_query(question)
            if query is None:
                return self._clarify("history_reference_unavailable")
            query = replace(query, year=int(year[1]))
        else:
            query = (
                episode_query(question)
                if self.body.clarification is None and ordinal is None
                else None
            )
        if query is None:
            if self.fallback is not None:
                return await self.fallback(admitted, deadline, guard)
            if ordinal is not None and self.body.clarification is None:
                return self._clarify("history_reference_unavailable")
            return resolve_question(
                question,
                turn_id=admitted.turn_id,
                context=admitted.context,
                documents=admitted.documents,
                scope_revision=admitted.scope_revision,
                reply=self.body.clarification,
            )
        if (
            pending is None and admitted.context.pending is not None
        ) or admitted.context.blocked_reason is not None:
            return self._clarify("confirm_focus_after_interruption")
        if not query.terms:
            return UnsupportedQuestion("unsupported_history_expression")
        metrics = {
            term.removeprefix("metric:") for term in query.terms if term.startswith("metric:")
        }
        if not metrics:
            metrics.update(match_query_metrics(question))
        entities = _explicit_entities(question, admitted)
        if entities is None or len(entities) > 1 or len(metrics) > 1:
            return self._clarify("restate_complete_question")
        entity = next(iter(entities), None)
        if metrics:
            query = replace(query, required_metrics=tuple(metrics))

        async with self.flow.factory.begin() as db:
            await guard(db, "episode_search")
            store = EpisodeStore(db, self.flow.principal, self.session_id)
            rows = await store.search(query, admitted.documents, entity_id=entity)
            candidates = []
            for row in rows:
                if reply_option is not None and _annual_option(row) != reply_option:
                    continue
                bound = await self._bind(db, admitted, row, question)
                if bound is not None:
                    candidates.append(bound)
                if len(candidates) == _MAX_CANDIDATES:
                    break
        if not candidates:
            return self._clarify("history_reference_unavailable")
        if query.period_order is not None:
            if len(rows) >= _SEARCH_LIMIT or len(candidates) >= _MAX_CANDIDATES:
                return self._clarify("choose_history_topic")
            chosen = _deterministic_history_choice(candidates, query.period_order)
            if chosen is None:
                return self._clarify("choose_history_topic")
        elif len(candidates) == 1 and len(rows) < _SEARCH_LIMIT:
            chosen = candidates[0]
        elif reply_option is not None:
            # A period reply never widens the search or sends another model request.
            return self._clarify("history_reference_unavailable")
        else:
            complete = len(rows) < _SEARCH_LIMIT and len(candidates) < _MAX_CANDIDATES
            if (
                complete
                and (repeated := _deterministic_history_choice(candidates, None)) is not None
            ):
                return await self._consume(repeated, admitted, guard)
            if complete and (entity_choice := self._offer_entities(candidates)) is not None:
                return entity_choice
            decision = await self._interpret(candidates, admitted, deadline, guard)
            if isinstance(decision, AmbiguousQuestion):
                if decision.gap.reason == "choose_history_topic" and complete:
                    return self._offer_annual_periods(candidates, decision)
                return decision
            chosen = decision

        return await self._consume(chosen, admitted, guard)

    async def _resume_entity(
        self, pending: PendingClarification, answer: str, admitted: Admission, guard: DispatchGuard
    ) -> Resolution:
        entity_id = next(
            (option for option in pending.gap.entity_options if str(option) == answer), None
        )
        if entity_id is None:
            return UnsupportedQuestion("invalid_history_entity_choice")
        async with self.flow.factory.begin() as db:
            await guard(db, "episode_entity_choice")
            saved = await db.scalar(
                select(ConversationTurn.parsed_question).where(
                    ConversationTurn.session_id == self.session_id,
                    ConversationTurn.turn_id == pending.turn_id,
                )
            )
            bindings = _ENTITY_BINDINGS.validate_python(
                (saved or {}).get("history_entity_bindings", ())
            )
            binding = next((item for item in bindings if item.entity_id == entity_id), None)
            if binding is None:
                return self._clarify("history_reference_unavailable")
            store = EpisodeStore(db, self.flow.principal, self.session_id)
            episode = await store.load_revision(
                binding.episode_id, binding.revision, admitted.documents
            )
            if episode is None or episode.entity_id != entity_id:
                return self._clarify("history_reference_unavailable")
            chosen = await self._bind(db, admitted, episode, pending.question)
        if chosen is None:
            return self._clarify("history_reference_unavailable")
        return await self._consume(chosen, admitted, guard)

    async def _consume(
        self, chosen: _BoundEpisode, admitted: Admission, guard: DispatchGuard
    ) -> ResolvedQuestion:
        self._selected = chosen.episode
        async with self.flow.factory.begin() as db:
            await guard(db, "episode_consume")
            await self.recheck(db, admitted.turn_id)
        return chosen.resolution

    async def _bind(
        self, db: AsyncSession, admitted: Admission, episode: EpisodeCandidate, question: str
    ) -> _BoundEpisode | None:
        if episode.intent not in {Intent.FACT_QUERY, Intent.COMPUTE}:
            return None
        row = (
            await db.execute(
                _SOURCE_TURN,
                {
                    "session": self.session_id,
                    "turn": episode.source_turn_id,
                    "seq": episode.source_seq,
                },
            )
        ).one_or_none()
        if row is None or row.memory_epoch is None or row.memory_focus is None:
            return None
        focus = Focus.model_validate(row.memory_focus)
        sources = frozenset(
            SourceIdentity.model_validate(source) for source in row.source_dependencies
        )

        async def load_history() -> HistorySnapshot:
            return HistorySnapshot(
                epoch=row.memory_epoch, order_known=True, focuses=(), documents=admitted.documents
            )

        async def load_turn(seq: int) -> TurnMemory | None:
            if seq != episode.source_seq:
                return None
            return TurnMemory(seq, row.memory_epoch, focus, sources)

        # A pending turn can reach here only after its exact offered choice was
        # accepted. Do not let the internal ordinal lookup treat it as an interruption.
        context = admitted.context
        if context.pending is not None:
            context = context.model_copy(update={"pending": None})
        result = await resolve_with_history(
            f"第{episode.source_seq}个问题",
            turn_id=admitted.turn_id,
            context=context,
            documents=admitted.documents,
            scope_revision=admitted.scope_revision,
            load_history=load_history,
            load_turn=load_turn,
        )
        if not isinstance(result, ResolvedQuestion):
            return None
        parsed = result.parsed
        constraints = parsed.constraints
        if (
            parsed.intent != episode.intent
            or constraints.entity_id != episode.entity_id
            or constraints.metric_code != episode.metric_code
            or constraints.period != episode.period
            or not _compatible(question, result)
        ):
            return None
        result = replace(result, parsed=replace(parsed, query=question))
        eligible = self.candidate_policy(result) if self.candidate_policy is not None else result
        if eligible is None:
            return None
        return _BoundEpisode(episode, eligible)

    async def _interpret(
        self,
        candidates: list[_BoundEpisode],
        admitted: Admission,
        deadline: float,
        guard: DispatchGuard,
    ) -> _BoundEpisode | AmbiguousQuestion:
        if (self.parser is None and self.guarded_parser is None) or self.count_tokens is None:
            return self._clarify("choose_history_topic")
        # Leave the answer executor part of the original turn budget.
        loop = asyncio.get_running_loop()
        now = loop.time()
        cutoff = now + min(1.0, (deadline - now) / 4)
        ids = {f"c{index}": bound for index, bound in enumerate(candidates, 1)}
        subjects: dict[UUID, int] = {}
        options = []
        for alias, bound in ids.items():
            episode = bound.episode
            constraints = bound.resolution.parsed.constraints
            subject = subjects.setdefault(episode.entity_id, len(subjects) + 1)
            options.append(
                {
                    "id": alias,
                    "subject": subject,
                    "position": episode.source_seq,
                    "topic": episode.topic.value,
                    "metric": episode.metric_code,
                    "start": episode.period.period_start,
                    "end": episode.period.period_end,
                    "intent": episode.intent.value,
                    "scope": constraints.scope,
                    "currency": constraints.currency,
                }
            )
        while len(options) > 1:
            payload = json.dumps(
                {"question": self.body.question, "candidates": options},
                ensure_ascii=False,
                default=str,
                separators=(",", ":"),
            )
            if 0 < self.count_tokens(payload) <= _MAX_INPUT_TOKENS:
                break
            options.pop()
        else:
            return self._clarify("history_parse_budget_exceeded")
        offered = dict(list(ids.items())[: len(options)])
        if loop.time() >= cutoff:
            return self._clarify("history_parse_budget_exceeded")

        async def check_dispatch(db: AsyncSession, step: str) -> tuple[UUID, str] | None:
            identity = await guard(db, step)
            lock = self.guarded_parser is not None
            if lock:
                await self.flow._check_sources(db, admitted, publishing=True)
            for bound in offered.values():
                await self._require_current(db, admitted, bound.episode, lock=lock)
            return identity

        if self.guarded_parser is None:
            async with self.flow.factory.begin() as db:
                await check_dispatch(db, "episode_parser")
            if loop.time() >= cutoff:
                return self._clarify("history_parse_budget_exceeded")
        try:
            async with asyncio.timeout_at(cutoff):
                if self.guarded_parser is not None:
                    raw = await self.guarded_parser(payload, cutoff, check_dispatch)
                elif self.parser is not None:
                    raw = await self.parser(payload, admitted.question_id, cutoff)
                else:
                    return self._clarify("choose_history_topic")
            if not isinstance(raw, str) or len(raw) > 1024:
                return self._clarify("invalid_history_selection")
            selection = _Decision.model_validate_json(raw).selection
        except (TimeoutError, EpisodeParserUnavailableError):
            return self._clarify("history_parser_unavailable")
        except ValidationError:
            return self._clarify("invalid_history_selection")
        if selection is None:
            return self._clarify("choose_history_topic")
        selected = offered.get(selection.candidate_id)
        if (
            selected is None
            or selection.intent != selected.episode.intent.value
            or {selection.slots.entity, selection.slots.metric, selection.slots.period}
            != {selection.candidate_id}
        ):
            return self._clarify("invalid_history_selection")
        return selected

    async def _require_current(
        self,
        db: AsyncSession,
        admitted: Admission,
        episode: EpisodeCandidate,
        *,
        lock: bool = False,
    ) -> None:
        store = EpisodeStore(db, self.flow.principal, self.session_id)
        if await store.revalidate(episode, admitted.documents, lock=lock) != episode:
            raise ForbiddenError("历史情景已失效")

    async def recheck(self, db: AsyncSession, turn_id: UUID, *, lock: bool = False) -> None:
        if self._admission is not None and self._admission.turn_id == turn_id and self._selected:
            await self._require_current(db, self._admission, self._selected, lock=lock)

    async def check_publication(self, db: AsyncSession, turn_id: UUID) -> None:
        await self.recheck(db, turn_id, lock=True)
        admitted = self._admission
        if admitted is not None and admitted.turn_id == turn_id:
            for candidate in self._clarification_sources:
                await self._require_current(db, admitted, candidate, lock=True)

    def wrap_executor(self, execute: Executor) -> Executor:
        async def run(
            resolution: ResolvedQuestion, question_id: UUID, deadline: float, guard: DispatchGuard
        ) -> dict[str, Any]:
            if self._admission is None or self._selected is None:
                return await execute(resolution, question_id, deadline, guard)
            turn_id = self._admission.turn_id

            async def guarded(db: AsyncSession, step: str) -> tuple[UUID, str] | None:
                receipt = await guard(db, step)
                await self.recheck(db, turn_id)
                return receipt

            async with self.flow.factory.begin() as db:
                await guarded(db, "episode_execute")
            return await execute(resolution, question_id, deadline, guarded)

        return run

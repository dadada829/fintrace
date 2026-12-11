"""Admission, publication and readback of synchronous conversation turns."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal, DecimalException
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

from pydantic import TypeAdapter
from pydantic import ValidationError as InvalidPayload
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.composite import bind_composite_number
from app.answer.presentation import with_answer_view
from app.api.product_budget import DispatchGuard, register_product_question
from app.api.schemas.retrieve import EvidenceBundleModel, EvidenceItemModel
from app.config.models import ConfigFile
from app.conversations.committer import VerifiedAnswerIdentity, commit_memory
from app.conversations.materials import current_sources, load_selected
from app.conversations.repository import ConversationRepository
from app.conversations.resolver import (
    RESOLVER_VERSION,
    AmbiguousQuestion,
    Resolution,
    ResolvedQuestion,
    SelectedDocument,
    UnsupportedQuestion,
    resolve_question,
)
from app.conversations.schemas import (
    ConversationContext,
    SourceIdentity,
    SubmitTurn,
    TurnPage,
    TurnView,
)
from app.db.models.conversations import ConversationSession, ConversationTurn
from app.db.models.facts import Entity
from app.embed.jobs import Factory, digest
from app.errors import (
    AppError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    RunStateConflictError,
    ValidationError,
)
from app.facts.models import Scope
from app.rag.cell_locator import pdf_cell_key
from app.rag.models import ANNUAL_YOY_FORMULA, ParsedQuery, PeriodWindow, annual_comparison_value

Authorizer = Callable[[AsyncSession], Awaitable[set[UUID]]]
AdmissionGuard = Callable[[AsyncSession], Awaitable[None]]
PublicationAuthorizer = Callable[[AsyncSession, set[UUID]], Awaitable[set[UUID]]]
Executor = Callable[[ResolvedQuestion, UUID, float, DispatchGuard], Awaitable[dict[str, Any]]]
Sufficiency = Literal["sufficient", "insufficient", "conflicting", "ambiguous"]
_PARSED = TypeAdapter(ParsedQuery)
_SOURCES = TypeAdapter(list[SourceIdentity])


@dataclass(frozen=True)
class Admission:
    turn_id: UUID
    question_id: UUID
    deadline: datetime
    context: ConversationContext
    documents: tuple[SelectedDocument, ...]
    scope_revision: int

    @property
    def sources(self) -> frozenset[SourceIdentity]:
        return frozenset(doc.source for doc in self.documents)


PrepareResolution = Callable[[Admission, float, DispatchGuard], Awaitable[Resolution]]
PublicationCheck = Callable[[AsyncSession, UUID], Awaitable[None]]


class TurnMemoryWrites(Protocol):
    """Stage memory changes in the transaction owned by the turn service."""

    async def admit(
        self, db: AsyncSession, session: ConversationSession, turn: ConversationTurn
    ) -> None: ...

    async def publish(
        self,
        db: AsyncSession,
        session: ConversationSession,
        turn: ConversationTurn,
        context: ConversationContext,
    ) -> None: ...


def _snapshot_sources(turn: ConversationTurn) -> frozenset[SourceIdentity] | None:
    # Old/test-only rows without a dependency closure are never projected as answers.
    if not turn.source_dependencies:
        return None
    try:
        return frozenset(_SOURCES.validate_python(turn.source_dependencies))
    except InvalidPayload:
        return None


def _view(
    row: ConversationSession, turn: ConversationTurn, visible: frozenset[SourceIdentity]
) -> TurnView:
    dependencies = _snapshot_sources(turn)
    completed = turn.execution_status == "completed"
    hidden = completed and (dependencies is None or not dependencies <= visible)
    answer = None
    clarification = None
    if not hidden and completed:
        if turn.answer_snapshot is not None:
            answer = dict(turn.answer_snapshot)
            if turn.evidence_snapshot is not None:
                answer["evidence"] = turn.evidence_snapshot
        if turn.resolution_status == "ambiguous" and turn.parsed_question is not None:
            gap = turn.parsed_question.get("gap")
            if gap is not None:
                clarification = {
                    **gap,
                    "entity_choices": turn.parsed_question.get("entity_choices", []),
                }
    return TurnView.model_validate(
        {
            "turn_id": turn.turn_id,
            "seq": turn.seq,
            "question": turn.question,
            "execution_status": turn.execution_status,
            "resolution_status": None if hidden else turn.resolution_status,
            "sufficiency": None if hidden else turn.sufficiency,
            "answer": answer,
            "clarification": clarification,
            "clarification_turn_id": (
                turn.turn_id
                if clarification is not None
                and (row.context.get("pending") or {}).get("turn_id") == str(turn.turn_id)
                else None
            ),
            "reason": "source_unavailable" if hidden else turn.error_code,
            "context_version": row.context_version,
            "can_continue": row.active_turn_id is None
            and set(row.selected_doc_ids) <= {source.doc_id for source in visible},
            "content_hidden": hidden,
        }
    )


def _native_comparison_pair(
    bundle: EvidenceBundleModel,
    output: EvidenceItemModel,
    metric: str,
    formula: str,
) -> tuple[EvidenceItemModel, EvidenceItemModel] | None:
    by_id = {candidate.evidence_id: candidate for candidate in bundle.items}
    ids = output.input_evidence_ids
    if (
        output.source_type != "calc"
        or output.calc_formula != formula
        or output.input_fact_ids
        or len(ids) != 2
        or len(set(ids)) != 2
        or not set(ids) <= by_id.keys()
        or len(by_id) != len(bundle.items)
        or output.value is None
    ):
        return None
    current, prior = (by_id[key] for key in ids)
    for one in (current, prior):
        if (
            one.source_type != "table"
            or one.value_source_tier != "table_cell"
            or one.fact_id
            or one.value is None
            or one.metric_code != metric
            or one.currency != "CNY"
            or len(one.source_fragments) < 2
            or len(one.source_fragments[0].locators) != 1
        ):
            return None
        (location,) = one.source_fragments[0].locators
        if (
            location.page_no is None
            or location.bbox is None
            or len(location.bbox) != 4
            or pdf_cell_key(location.page_no, tuple(location.bbox)) != one.numeric_cell_locator
        ):
            return None
    if (
        current.source_fragments[1:] != prior.source_fragments[1:]
        or current.numeric_cell_locator == prior.numeric_cell_locator
        or (current.entity_id, current.scope, current.period_type, current.scale, current.unit)
        != (prior.entity_id, prior.scope, prior.period_type, prior.scale, prior.unit)
        or output.source_fragments != [*current.source_fragments, *prior.source_fragments]
    ):
        return None
    delta = formula == "current - base"
    if (output.unit, output.scale, output.currency) != (
        (current.unit, current.scale, current.currency) if delta else ("ratio", 1, None)
    ):
        return None
    try:
        value = annual_comparison_value(
            Decimal(current.value or ""),
            Decimal(prior.value or ""),
            delta=delta,
        )
        if value is None or value != Decimal(output.value):
            return None
    except DecimalException:
        return None
    return current, prior


def _evidence(
    answer: dict[str, Any],
    resolution: ResolvedQuestion,
    selected: frozenset[SourceIdentity],
) -> tuple[EvidenceBundleModel, VerifiedAnswerIdentity | None]:
    bundle = EvidenceBundleModel.model_validate(answer["evidence"])
    refs = frozenset(
        SourceIdentity(
            doc_id=UUID(fragment.doc_id),
            document_hash=fragment.document_hash,
            source_version=fragment.source_version,
            parser_version=fragment.parser_version,
            locator_version=fragment.locator_version,
        )
        for item in bundle.items
        for fragment in item.source_fragments
    )
    constraints = resolution.parsed.constraints
    query_sources = frozenset(
        source for source in selected if source.doc_id in constraints.allowed_doc_ids
    )
    if not refs <= query_sources:
        raise ForbiddenError("证据来源已变化")
    if answer["sufficiency"] != "sufficient":
        return bundle, None
    if resolution.r06:
        rule = answer.get("analysis", {}).get("rule", {})
        fact_ids = {item.fact_id for item in bundle.items if item.source_type == "fact"}
        if (
            bundle.sufficiency != "sufficient"
            or len(bundle.answer_slots) != 4
            or len(fact_ids) != 4
            or not refs
            or rule.get("code") != "R06"
            or rule.get("outcome") not in {"triggered", "clear"}
            or fact_ids != {entry["fact_id"] for entry in rule.get("inputs", ())}
        ):
            raise ValidationError("R06 结论缺少四项已确认的事实依赖")
        return bundle, None
    if bundle.sufficiency != "sufficient" or len(bundle.answer_slots) != 1 or not refs:
        raise ValidationError("答案缺少可确认的证据身份")
    if resolution.growth_requirement is not None:
        if bundle.route != "composite" or answer.get("analysis", {}).get("complete") is not True:
            raise ValidationError("披露归因尚未完成核验")
        return bundle, None
    item_id = bundle.answer_slots[0].evidence_id
    items = [item for item in bundle.items if item.evidence_id == item_id]
    if len(items) != 1:
        raise ValidationError("答案槽未绑定唯一证据")
    item = items[0]
    metric_code = item.metric_code
    comparison = resolution.parsed.comparison
    if comparison is not None:
        annual_yoy = resolution.parsed.a_share_annual_yoy
        annual_metric = constraints.metric_code if annual_yoy else None
        if comparison.output == "delta":
            formula = "current - base"
        else:
            formula = ANNUAL_YOY_FORMULA if annual_yoy else "current / base - 1"
        if item.input_evidence_ids and annual_metric:
            inputs = _native_comparison_pair(bundle, item, annual_metric, formula)
        else:
            pair = bind_composite_number(bundle, annual_metric=annual_metric)
            inputs = (
                (pair.current, pair.facts[1])
                if pair is not None and pair.formula == formula
                else None
            )
        if (
            inputs is None
            or (annual_yoy and len(refs) != 1)
            or comparison.base_period is None
            or not _matches_window(inputs[1], comparison.base_period)
        ):
            raise ValidationError("比较答案缺少可确认的基期证据")
        item = inputs[0]
        metric_code = annual_metric or item.metric_code
    elif item.source_type == "calc":
        # Formula outputs may have no direct entity/period carrier. Their numeric
        # provenance is already validated by P3, and they do not confirm new memory fields.
        return bundle, None
    period = constraints.period
    if (
        item.entity_id != str(constraints.entity_id)
        or metric_code != constraints.metric_code
        or not item.source_fragments
        or not (period and item.scope and metric_code and constraints.entity_id)
        or not _matches_window(item, period)
    ):
        raise ValidationError("证据身份与已解析约束不一致")
    return bundle, VerifiedAnswerIdentity(
        constraints.entity_id,
        metric_code,
        period,
        Scope(item.scope),
        item.currency,
        tuple(sorted(refs, key=lambda ref: ref.doc_id)),
    )


def _matches_window(item: EvidenceItemModel, period: PeriodWindow) -> bool:
    return (
        item.period_type == period.period_type
        and item.period_end == period.period_end.isoformat()
        and item.period_start == (period.period_start.isoformat() if period.period_start else None)
    )


class ConversationTurns:
    def __init__(
        self,
        factory: Factory,
        principal: str,
        config: ConfigFile,
        authorize: Authorizer,
        execution_enabled: Callable[[], bool] | None = None,
        *,
        admission_guard: AdmissionGuard | None = None,
        memory_writes: TurnMemoryWrites | None = None,
        publication_authorize: PublicationAuthorizer | None = None,
    ):
        self.factory = factory
        self.principal = principal
        self.config = config
        self.authorize = authorize
        self.execution_enabled = execution_enabled
        self._admission_guard = admission_guard
        self._memory_writes = memory_writes
        self._publication_authorize = publication_authorize

    def _require_execution_enabled(self) -> None:
        if self.execution_enabled is not None and not self.execution_enabled():
            raise RunStateConflictError("会话轮次执行已关闭")

    async def _visible(self, db: AsyncSession, doc_ids: set[UUID]) -> frozenset[SourceIdentity]:
        return await current_sources(db, doc_ids & await self.authorize(db))

    async def _admit(
        self,
        session_id: UUID,
        body: SubmitTurn,
        *,
        budget_seconds: float,
        allow_reduced_scope: bool = False,
    ) -> Admission | UUID | None:
        fingerprint = digest(body.model_dump(mode="json", exclude={"client_request_id"}))
        async with self.factory() as db, db.begin():
            repo = ConversationRepository(db, self.principal)
            row = await repo.get(session_id, lock=True)
            existing = await repo.by_request(session_id, body.client_request_id)
            if existing is not None:
                if existing.request_sha256 != fingerprint:
                    raise RunStateConflictError("请求键已用于不同提问")
                return existing.turn_id
            self._require_execution_enabled()
            # Recover first, and commit the recovery even if the new request carries an old version.
            if await repo.expire_active_turn(row, now=datetime.now(UTC)):
                return None
            if self._admission_guard is not None:
                await self._admission_guard(db)
            if row.context_version != body.expected_context_version or row.active_turn_id:
                raise RunStateConflictError("会话上下文已变化或有轮次正在执行")
            if row.last_admitted_turn_seq >= self.config.conversations.max_turns_per_session:
                raise RunStateConflictError("会话轮次已达到上限")
            submitted_bytes = len(body.question.encode())
            if body.clarification is not None:
                submitted_bytes += len(body.clarification.answer.encode())
            if submitted_bytes > self.config.ingest.product_max_query_bytes:
                raise ValidationError("问题超过输入容量上界")
            context = ConversationContext.from_storage(row.context, row.context_schema_version)
            if body.clarification is not None and (
                context.pending is None
                or context.pending.turn_id != body.clarification.clarification_of_turn_id
                or context.pending.scope_revision != row.scope_revision
            ):
                raise RunStateConflictError("澄清项已过期")
            if (
                body.clarification is not None
                and context.pending is not None
                and len(context.pending.question.encode()) + len(body.clarification.answer.encode())
                > self.config.ingest.product_max_query_bytes
            ):
                raise ValidationError("澄清后的问题超过输入容量上界")
            doc_ids = set(row.selected_doc_ids)
            sources = await self._visible(db, doc_ids)
            if {source.doc_id for source in sources} != doc_ids and (
                not allow_reduced_scope or not sources or body.clarification is not None
            ):
                raise ForbiddenError("所选文档不在当前授权范围")
            documents = await load_selected(db, sources)
            turn_id, question_id = uuid4(), uuid4()
            deadline = datetime.now(UTC) + timedelta(seconds=budget_seconds)
            await register_product_question(
                db,
                question_id=question_id,
                principal=self.principal,
                digest=fingerprint,
                limit=self.config.ingest.product_max_questions,
            )
            await db.flush()
            row.last_admitted_turn_seq += 1
            turn = ConversationTurn(
                turn_id=turn_id,
                session_id=session_id,
                seq=row.last_admitted_turn_seq,
                client_request_id=body.client_request_id,
                request_sha256=fingerprint,
                question=body.question,
                clarification=body.clarification.model_dump(mode="json")
                if body.clarification
                else None,
                context_version_used=row.context_version,
                scope_revision_used=row.scope_revision,
                frozen_scope={
                    "sources": _SOURCES.dump_python([doc.source for doc in documents], mode="json")
                },
                question_id=question_id,
                deadline=deadline,
            )
            db.add(turn)
            await db.flush()
            row.active_turn_id = turn_id
            if self._memory_writes is not None:
                await self._memory_writes.admit(db, row, turn)
            return Admission(turn_id, question_id, deadline, context, documents, row.scope_revision)

    @staticmethod
    async def _matching(
        repo: ConversationRepository, session_id: UUID, turn_id: UUID, *, status: str
    ) -> tuple[ConversationSession, ConversationTurn]:
        row = await repo.get(session_id, lock=True)
        turn = await repo.turn(session_id, turn_id)
        if (
            row.active_turn_id != turn_id
            or turn.execution_status != status
            or row.context_version != turn.context_version_used
            or row.scope_revision != turn.scope_revision_used
            or turn.deadline <= datetime.now(UTC)
        ):
            raise RunStateConflictError("轮次执行资格已失效")
        return row, turn

    async def _check_sources(
        self, db: AsyncSession, admitted: Admission, *, publishing: bool = False
    ) -> None:
        doc_ids = {source.doc_id for source in admitted.sources}
        if publishing and self._publication_authorize is not None:
            # Hold the identity and grant rows through the same commit as the answer and memory.
            identities = await current_sources(db, doc_ids, lock=True)
            if admitted.sources == identities and doc_ids <= await self._publication_authorize(
                db, doc_ids
            ):
                return
        elif admitted.sources == await self._visible(db, doc_ids):
            return
        raise ForbiddenError("所选文档权限或版本已变化")

    async def _claim(self, session_id: UUID, admitted: Admission) -> None:
        self._require_execution_enabled()
        async with self.factory() as db, db.begin():
            repo = ConversationRepository(db, self.principal)
            _, turn = await self._matching(repo, session_id, admitted.turn_id, status="pending")
            await self._check_sources(db, admitted)
            turn.execution_status = "running"
            turn.started_at = datetime.now(UTC)

    def _guard(self, session_id: UUID, admitted: Admission) -> DispatchGuard:
        async def guard(db: AsyncSession, step: str) -> tuple[UUID, str]:
            self._require_execution_enabled()
            repo = ConversationRepository(db, self.principal)
            await self._matching(repo, session_id, admitted.turn_id, status="running")
            await self._check_sources(db, admitted)
            if await repo.has_dispatch(admitted.turn_id, step):
                raise RunStateConflictError("轮次模型步骤已登记")
            return admitted.turn_id, step

        return guard

    async def _publish(
        self,
        session_id: UUID,
        admitted: Admission,
        resolution: ResolvedQuestion | AmbiguousQuestion | UnsupportedQuestion,
        answer: dict[str, Any] | None,
        publication_check: PublicationCheck | None = None,
    ) -> None:
        proof = None
        bundle = None
        sufficiency = None
        if answer is not None and isinstance(resolution, ResolvedQuestion):
            capacity = self.config.conversations.max_snapshot_bytes
            bundle, proof = _evidence(answer, resolution, admitted.sources)
            size = len(json.dumps(answer, ensure_ascii=False).encode())
            if (
                size > capacity
                and answer["sufficiency"] != "sufficient"
                and not bundle.answer_slots
                and not answer.get("citations")
                and not answer.get("sources")
                and not answer.get("analysis")
                and not any(segment.get("source_refs") for segment in answer.get("segments", ()))
            ):
                # Preserve the decision and diagnostics without the unused candidate text.
                bundle = bundle.model_copy(update={"items": [], "ranking": None})
                answer = {
                    **answer,
                    "evidence": bundle.model_dump(mode="json"),
                    "warnings": [
                        *answer.get("warnings", ()),
                        "候选原文超过会话快照容量，已保留诊断。",
                    ],
                }
                size = len(json.dumps(answer, ensure_ascii=False).encode())
            if size > capacity:
                raise PayloadTooLargeError(
                    "答案超过会话快照容量", details={"reason": "snapshot_too_large"}
                )
            if self.config.answer_presentation.v2_enabled:
                projected = with_answer_view(answer)
                if (
                    projected is not answer
                    and len(json.dumps(projected, ensure_ascii=False).encode()) <= capacity
                ):
                    answer = projected
            result_status = answer["sufficiency"]
            if result_status not in {"sufficient", "insufficient", "conflicting", "ambiguous"}:
                raise ValueError("unexpected answer sufficiency")
            sufficiency = cast(Sufficiency, result_status)
        context = commit_memory(
            admitted.context,
            turn_id=admitted.turn_id,
            scope_revision=admitted.scope_revision,
            current_sources=admitted.sources,
            execution_status="completed",
            resolution=resolution,
            sufficiency=sufficiency,
            verified_identity=proof,
        )
        if context.blocked_reason == "evidence_identity_mismatch":
            raise ValidationError("答案身份与已解析约束不一致")
        preference_used = (
            isinstance(resolution, ResolvedQuestion) and resolution.transient_preference
        )
        if preference_used and isinstance(resolution, ResolvedQuestion):
            if publication_check is None:
                raise RunStateConflictError("长期偏好缺少发布复核")
            if sufficiency == "sufficient" and (
                proof is None or proof.scope != resolution.parsed.constraints.scope
            ):
                raise ValidationError("答案证据与本轮偏好口径不一致")
            context = ConversationContext(blocked_reason="temporary_preference_used")
        async with self.factory() as db, db.begin():
            repo = ConversationRepository(db, self.principal)
            row, turn = await self._matching(repo, session_id, admitted.turn_id, status="running")
            await self._check_sources(db, admitted, publishing=True)
            if publication_check is not None:
                await publication_check(db, turn.turn_id)
            now = datetime.now(UTC)
            turn.execution_status = "completed"
            turn.resolution_status = resolution.status
            turn.resolver_version = RESOLVER_VERSION
            turn.sufficiency = sufficiency
            # The entire queried scope is the conservative dependency closure, including gaps,
            # derived constraints and clarification candidates, not only visible citations.
            turn.source_dependencies = turn.frozen_scope["sources"]
            if isinstance(resolution, ResolvedQuestion):
                parsed = resolution.parsed
                if self._memory_writes is not None and proof is not None:
                    focus = context.focus
                    dependencies = {
                        source
                        for slot in (
                            focus.entity,
                            focus.metric,
                            focus.period,
                            focus.scope,
                            focus.currency,
                            focus.comparison,
                            focus.disclosure_topic,
                        )
                        if slot is not None
                        for source in slot.dependencies
                    }
                    dependencies.update(
                        doc.source
                        for doc in admitted.documents
                        if doc.entity_id == parsed.constraints.entity_id
                        or doc.source.doc_id in parsed.constraints.allowed_doc_ids
                    )
                    turn.source_dependencies = _SOURCES.dump_python(
                        sorted(dependencies, key=lambda source: source.doc_id),
                        mode="json",
                    )
                if preference_used:
                    parsed = replace(parsed, constraints=replace(parsed.constraints, scope=None))
                turn.parsed_question = {"query": _PARSED.dump_python(parsed, mode="json")}
                if preference_used:
                    turn.parsed_question["temporary_preference_used"] = True
                if resolution.r06:
                    turn.parsed_question["rule"] = "R06"
                if resolution.disclosure_query is not None:
                    turn.parsed_question["disclosure_query"] = resolution.disclosure_query
                if resolution.growth_requirement is not None:
                    requirement = resolution.growth_requirement
                    turn.parsed_question["growth"] = {
                        "direction": requirement.direction,
                        "topic": requirement.disclosure_topic,
                        "query": _PARSED.dump_python(requirement.numeric_query, mode="json"),
                    }
            elif isinstance(resolution, AmbiguousQuestion):
                clarification: dict[str, Any] = {"gap": resolution.gap.model_dump(mode="json")}
                if resolution.history_entity_bindings:
                    clarification["history_entity_bindings"] = [
                        binding.model_dump(mode="json")
                        for binding in resolution.history_entity_bindings
                    ]
                entity_ids = set(resolution.gap.entity_options).intersection(
                    doc.entity_id for doc in admitted.documents
                )
                if entity_ids:
                    choices = await db.execute(
                        select(Entity.entity_id, Entity.name)
                        .where(Entity.entity_id.in_(entity_ids))
                        .order_by(Entity.name, Entity.entity_id)
                    )
                    clarification["entity_choices"] = [
                        {"entity_id": str(entity_id), "name": name}
                        for entity_id, name in choices.tuples()
                    ]
                turn.parsed_question = clarification
            else:
                turn.error_code = resolution.reason
            if answer is not None and bundle is not None:
                turn.answer_snapshot = {
                    key: value for key, value in answer.items() if key != "evidence"
                }
                turn.evidence_snapshot = bundle.model_dump(mode="json")
                turn.evidence_bundle_id = bundle.bundle_id
            turn.finished_at = now
            row.context = context.model_dump(mode="json")
            row.last_turn_seq = turn.seq
            row.context_version += 1
            row.active_turn_id = None
            row.updated_at = now
            if self._memory_writes is not None and not preference_used:
                await self._memory_writes.publish(db, row, turn, context)

    async def _interrupt(self, session_id: UUID, turn_id: UUID, reason: str) -> None:
        async with self.factory() as db, db.begin():
            repo = ConversationRepository(db, self.principal)
            try:
                row = await repo.get(session_id, lock=True)
            except NotFoundError:
                return
            if row.active_turn_id == turn_id:
                await repo.interrupt_active_turn(row, now=datetime.now(UTC), reason=reason)

    async def submit(
        self,
        session_id: UUID,
        body: SubmitTurn,
        *,
        budget_seconds: float,
        execute: Executor,
        prepare: PrepareResolution | None = None,
        publication_check: PublicationCheck | None = None,
        allow_reduced_scope: bool = False,
    ) -> TurnView:
        admitted = await self._admit(
            session_id,
            body,
            budget_seconds=budget_seconds,
            allow_reduced_scope=allow_reduced_scope,
        )
        if admitted is None:
            raise RunStateConflictError("上轮已收尾，请刷新会话版本")
        if isinstance(admitted, UUID):
            return await self.get(session_id, admitted)
        deadline = time.monotonic() + (admitted.deadline - datetime.now(UTC)).total_seconds()
        try:
            async with asyncio.timeout_at(deadline):
                await self._claim(session_id, admitted)
                guard = self._guard(session_id, admitted)
                if prepare is None:
                    result = resolve_question(
                        body.question,
                        turn_id=admitted.turn_id,
                        context=admitted.context,
                        documents=admitted.documents,
                        scope_revision=admitted.scope_revision,
                        reply=body.clarification,
                    )
                else:
                    result = await prepare(admitted, deadline, guard)
                answer = None
                if isinstance(result, ResolvedQuestion):
                    answer = await execute(result, admitted.question_id, deadline, guard)
                await self._publish(session_id, admitted, result, answer, publication_check)
        except asyncio.CancelledError:
            await self._interrupt(session_id, admitted.turn_id, "interrupted")
            raise
        except Exception as exc:
            reason = (
                "scope_revoked"
                if isinstance(exc, ForbiddenError)
                else "snapshot_too_large"
                if isinstance(exc, PayloadTooLargeError)
                else "interrupted"
                if isinstance(exc, TimeoutError)
                else "execution_failed"
            )
            await self._interrupt(session_id, admitted.turn_id, reason)
            details = {"turn_id": str(admitted.turn_id), "reason": reason}
            if isinstance(exc, AppError):
                exc.details.update(details)
                raise
            if isinstance(exc, TimeoutError):
                raise RunStateConflictError("轮次超时，请查看已保存状态", details=details) from exc
            raise AppError("会话轮次执行失败", details=details) from exc
        return await self.get(session_id, admitted.turn_id)

    async def get(self, session_id: UUID, turn_id: UUID) -> TurnView:
        async with self.factory() as db, db.begin():
            repo = ConversationRepository(db, self.principal)
            row = await repo.get(session_id, lock=True)
            await repo.expire_active_turn(row, now=datetime.now(UTC))
            turn = await repo.turn(session_id, turn_id)
            deps = _snapshot_sources(turn) or frozenset()
            visible = await self._visible(
                db, set(row.selected_doc_ids) | {ref.doc_id for ref in deps}
            )
            return _view(row, turn, visible)

    async def page(self, session_id: UUID, *, after: int, limit: int) -> TurnPage:
        async with self.factory() as db, db.begin():
            repo = ConversationRepository(db, self.principal)
            row = await repo.get(session_id, lock=True)
            await repo.expire_active_turn(row, now=datetime.now(UTC))
            turns = await repo.turns(session_id, after=after, limit=limit + 1)
            doc_ids = set(row.selected_doc_ids)
            for turn in turns[:limit]:
                doc_ids.update(ref.doc_id for ref in _snapshot_sources(turn) or ())
            visible = await self._visible(db, doc_ids)
            return TurnPage(
                items=[_view(row, turn, visible) for turn in turns[:limit]],
                next_cursor=turns[limit - 1].seq if len(turns) > limit else None,
                context_version=row.context_version,
                active_turn_id=row.active_turn_id,
                scope_valid=set(row.selected_doc_ids) <= {ref.doc_id for ref in visible},
            )

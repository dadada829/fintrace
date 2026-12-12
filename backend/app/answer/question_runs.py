"""Durable analysis over existing authorized annual reports."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, TypeAdapter
from pydantic import ValidationError as ModelValidationError
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.a_share import (
    admit_reports,
    annual_trend_expression,
    check_expression,
    constrain_query,
    resolve_annual_trend,
)
from app.answer.execution import render_answer
from app.api.routers.retrieve import (
    RetrievalDeps,
    bundle_to_model,
    collect_annual_trend_evidence,
    load_original_source,
    run_evidence_retrieval,
)
from app.api.schemas.retrieve import RetrieveRequest
from app.config.models import AShareProfile
from app.conversations.materials import current_sources, load_selected
from app.conversations.repository import ConversationRepository
from app.conversations.resolver import (
    Resolution,
    ResolvedQuestion,
    UnsupportedQuestion,
    resolve_question,
)
from app.conversations.schemas import ConversationContext, SourceIdentity
from app.conversations.task_lookup import (
    ConversationTaskLookup,
    LocateConversationTask,
    ResumeBlockReason,
    TaskLookupCandidate,
    task_detail,
    task_metric_filters,
)
from app.db.models.question_runs import AnnualQuestionRequest
from app.db.models.runs import QUESTION_RUN_KIND, Run, RunEvent, RunStatus, RunStep, StepStatus
from app.embed.jobs import Factory, digest
from app.errors import (
    AppError,
    ForbiddenError,
    NotFoundError,
    RunStateConflictError,
    ValidationError,
)
from app.observability.logging import get_logger
from app.rag.evaluation import EvaluationInput, EvidenceBundle, evaluate_annual_trend
from app.rag.hydration import StructuredHydration
from app.rag.models import Intent, ParsedQuery, ProbeReason, RouteChannel, StructuredOutcome
from app.runs import repository
from app.runs.recovery import reconcile_orphaned_steps

_OPERATION = "annual_report_question.fact@1"
_TREND_REPORT = "annual_report_question.trend_report@1"
_TREND_ANSWER = "annual_report_question.trend_answer@1"
_LEASE_TTL_S = 45
_logger = get_logger("fintrace.question_runs")
_LOOKUP_LIMIT = 5
ControlAction = Literal["pause", "resume", "cancel"]
_CONTROL_EVENTS: dict[ControlAction, str] = {
    "pause": "question_paused",
    "resume": "question_resumed",
    "cancel": "cancel_requested",
}
_PUBLIC_EVENTS = frozenset(
    {
        "run_created",
        "step_created",
        "lease_acquired",
        "step_started",
        "step_recovered_pending",
        "step_succeeded",
        "step_failed",
        "run_succeeded",
        "run_failed",
        "run_canceled",
        *_CONTROL_EVENTS.values(),
    }
)
_PARSED = TypeAdapter(ParsedQuery)
_SOURCES: TypeAdapter[SourceIdentity | tuple[SourceIdentity, ...]] = TypeAdapter(
    SourceIdentity | tuple[SourceIdentity, ...]
)
_HYDRATION = TypeAdapter(StructuredHydration)
GrantCheck = Callable[[AsyncSession, str, set[UUID], bool], Awaitable[set[UUID]]]


def _bound_sources(binding: AnnualQuestionRequest) -> tuple[SourceIdentity, ...]:
    value = _SOURCES.validate_python(binding.source)
    return (value,) if isinstance(value, SourceIdentity) else value


def _plan(
    parsed: ParsedQuery, request_id: UUID, signature: str, policy_version: str
) -> list[repository.PlanStep]:
    args = {"request_id": str(request_id), "sha256": signature}
    if not parsed.annual_trend_reports:
        return [
            repository.PlanStep(logical_step_id="answer", operation=_OPERATION, canonical_args=args)
        ]
    inputs = [
        repository.PlanStep(
            logical_step_id=f"report-{year}",
            operation=_TREND_REPORT,
            canonical_args={"year": year, "doc_id": str(doc_id), "policy_version": policy_version},
        )
        for year, doc_id in parsed.annual_trend_reports
    ]
    return [
        *inputs,
        repository.PlanStep(
            logical_step_id="answer",
            operation=_TREND_ANSWER,
            canonical_args={
                **args,
                "policy_version": policy_version,
                "inputs": [step.logical_step_id for step in inputs],
            },
        ),
    ]


def _require_fragment_source(fragment: object, source: SourceIdentity) -> None:
    verified = SourceIdentity.model_validate(fragment, from_attributes=True)
    if verified != source:
        raise ForbiddenError("答案证据与冻结原件不一致")


def _trend_bundle(
    parsed: ParsedQuery, steps: list[RunStep], sources: dict[UUID, SourceIdentity]
) -> EvidenceBundle:
    inputs = []
    for step in steps:
        if step.status is not StepStatus.SUCCEEDED or step.result is None:
            raise ValidationError("趋势报告依赖尚未完成")
        hydration = _HYDRATION.validate_python(step.result)
        source = sources[UUID(step.canonical_args["doc_id"])]
        for item in hydration.items:
            if item.fact.doc_id != source.doc_id:
                raise ForbiddenError("趋势输入不在冻结报告范围")
            for fragment in (item.fragment, *item.context_fragments):
                _require_fragment_source(fragment, source)
        inputs.append(hydration)
    items = tuple(item for one in inputs for item in one.items)
    return evaluate_annual_trend(
        EvaluationInput(
            parsed=parsed,
            outcome=StructuredOutcome(
                RouteChannel.FACTS,
                ProbeReason.UNIQUE_FACT,
                facts=tuple(item.fact for item in items),
            ),
            structured_hydration=StructuredHydration(
                items=items,
                dropped=tuple(drop for one in inputs for drop in one.dropped),
                requested=sum(one.requested for one in inputs),
                context_warnings=tuple(
                    warning for one in inputs for warning in one.context_warnings
                ),
            ),
            manifest_ref={"parser_version_binding": "frozen-run-sources"},
        )
    )


class SubmitAnnualQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    question: str = Field(min_length=1, max_length=600)


class QuestionRunView(BaseModel):
    run_id: UUID
    status: RunStatus
    event_watermark: int
    paused: bool = False
    cancel_requested: bool = False
    control_version: int = 0
    answer: dict[str, Any] | None = None
    reason: str | None = None


class QuestionRunCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    expected_version: int = Field(strict=True, ge=0)


class QuestionRunControl(BaseModel):
    run_id: UUID
    paused: bool
    control_version: int
    event_id: int


class LinkConversationTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: UUID
    expected_scope_revision: int = Field(strict=True, ge=0)


class ConfirmedConversationTask(QuestionRunCommand):
    expected_scope_revision: int = Field(strict=True, ge=0)
    confirmed: StrictBool


class ResumeConversationTask(ConfirmedConversationTask):
    pass


class ConversationTaskView(BaseModel):
    task: QuestionRunView
    scope_revision: int


@dataclass(frozen=True)
class QuestionRunEvents:
    events: tuple[tuple[int, str], ...]
    watermark: int
    caught_up: bool


class AnnualQuestionRuns:
    """Owner-authorized HTTP reads and a dedicated P4 claimant for deterministic analysis."""

    def __init__(self, factory: Factory, profile: AShareProfile, authorize: GrantCheck) -> None:
        self.factory = factory
        self.profile = profile
        self.authorize = authorize

    async def _source(
        self, db: AsyncSession, principal: str, source: SourceIdentity, *, lock: bool = False
    ) -> None:
        await self._sources(db, principal, (source,), lock=lock)

    async def _sources(
        self,
        db: AsyncSession,
        principal: str,
        sources: tuple[SourceIdentity, ...],
        *,
        lock: bool = False,
    ) -> None:
        ids = {source.doc_id for source in sources}
        active = await current_sources(db, ids, lock=lock)
        if active != set(sources) or not ids <= await self.authorize(db, principal, ids, lock):
            raise ForbiddenError("年报权限或原件版本已经变化")
        await admit_reports(db, self.profile, await load_selected(db, active))

    async def _require_sources(
        self,
        db: AsyncSession,
        principal: str,
        binding: AnnualQuestionRequest,
        *,
        lock: bool = False,
    ) -> None:
        sources = _bound_sources(binding)
        if len(sources) == 1:
            await self._source(db, principal, sources[0], lock=lock)
        else:
            await self._sources(db, principal, sources, lock=lock)

    async def submit(self, principal: str, body: SubmitAnnualQuestion) -> QuestionRunView:
        signature = digest({"question": body.question})

        async def existing(db: AsyncSession) -> Run | None:
            row = await db.get(AnnualQuestionRequest, (principal, body.request_id))
            if row is None:
                return None
            if row.request_sha256 != signature:
                raise RunStateConflictError("该请求键已用于其他问题")
            await self._require_sources(db, principal, row, lock=True)
            run = await db.get(Run, row.run_id)
            if run is None or run.kind != QUESTION_RUN_KIND:
                raise NotFoundError("问题任务不存在")
            return run

        async with self.factory() as db:
            prior = await existing(db)
            if prior is not None:
                run_id = prior.run_id
                await db.rollback()
                return await self.get(principal, run_id)
            ids = {entry.doc_id for entry in self.profile.reports}
            allowed = ids & await self.authorize(db, principal, ids, False)
            check_expression(body.question)
            trend = annual_trend_expression(body.question)
            if trend is not None:
                start, end = int(trend["start"]), int(trend["end"])
                allowed &= {
                    report.doc_id
                    for report in self.profile.reports
                    if start <= report.fiscal_year <= end
                }
            documents = await load_selected(db, await current_sources(db, allowed))
            parsing_documents = documents
            if trend is not None:
                # A reviewed natural-year report can have no extracted duration
                # facts. Use the calendar for parsing only. The selected family
                # still has to pass admit_reports and the locked source check.
                parsing_documents = tuple(
                    replace(doc, calendar_year_end=True)
                    if doc.calendar_year_end is None and not doc.annual_periods
                    else doc
                    for doc in documents
                )

            def resolve(question: str) -> Resolution:
                return resolve_question(
                    question,
                    turn_id=uuid4(),
                    context=ConversationContext(),
                    documents=parsing_documents,
                    scope_revision=0,
                )

            resolution = (
                resolve_annual_trend(body.question, trend, self.profile, resolve)
                if trend is not None
                else resolve(body.question)
            )
            if (
                not isinstance(resolution, ResolvedQuestion)
                or resolution.r06
                or resolution.growth_requirement is not None
                or resolution.parsed.intent != Intent.FACT_QUERY
            ):
                raise ValidationError(
                    "请明确发行人、年度和一个受支持的数值指标",
                    details={"reason": resolution.reason}
                    if isinstance(resolution, UnsupportedQuestion)
                    else None,
                )
            parsed = constrain_query(self.profile, resolution.parsed)
            constraints = parsed.constraints
            period = constraints.period
            if constraints.metric_code is None or constraints.entity_id is None:
                raise ValidationError("请明确发行人、年度和指标")
            if parsed.annual_trend_reports:
                matches = {doc for _, doc in parsed.annual_trend_reports}
            else:
                if period is None:
                    raise ValidationError("请明确发行人、年度和指标")
                matches = {
                    report.doc_id
                    for report in self.profile.reports
                    if report.entity_id == constraints.entity_id
                    and report.fiscal_year == period.period_end.year
                }
            selected = tuple(doc for doc in documents if doc.source.doc_id in matches)
            if not parsed.annual_trend_reports and len(selected) != 1:
                raise ValidationError("没有唯一可用的已授权年度报告")
            await admit_reports(db, self.profile, selected)
            sources = tuple(doc.source for doc in selected)
            parsed = replace(
                parsed,
                constraints=replace(
                    constraints, allowed_doc_ids=frozenset(s.doc_id for s in sources)
                ),
            )
        plan = _plan(parsed, body.request_id, signature, self.profile.policy_version)

        async def pin(db: AsyncSession) -> None:
            await self._sources(db, principal, sources, lock=True)

        async def save(db: AsyncSession, run: Run) -> None:
            db.add(
                AnnualQuestionRequest(
                    principal_id=principal,
                    request_id=body.request_id,
                    request_sha256=signature,
                    run_id=run.run_id,
                    source=_SOURCES.dump_python(
                        sources if parsed.annual_trend_reports else sources[0], mode="json"
                    ),
                    parsed=_PARSED.dump_python(parsed, mode="json"),
                    deadline=datetime.now(UTC) + timedelta(minutes=5),
                )
            )

        run = await repository.create_run(
            self.factory,
            kind=QUESTION_RUN_KIND,
            plan=plan,
            budget_limits={"tokens": "0", "tool_calls": "0", "replans": "0"},
            execution_config={"action_registry_version": plan[-1].operation},
            existing_request=existing,
            precondition=pin,
            on_create=save,
        )
        return await self.get(principal, run.run_id)

    async def _binding(
        self, db: AsyncSession, principal: str, run_id: UUID
    ) -> AnnualQuestionRequest:
        binding = await db.scalar(
            select(AnnualQuestionRequest).where(
                AnnualQuestionRequest.run_id == run_id,
                AnnualQuestionRequest.principal_id == principal,
            )
        )
        if binding is None:
            raise NotFoundError("问题任务不存在")
        return binding

    async def _owned(self, db: AsyncSession, principal: str, run_id: UUID) -> AnnualQuestionRequest:
        binding = await self._binding(db, principal, run_id)
        await self._require_sources(db, principal, binding, lock=True)
        return binding

    async def get(self, principal: str, run_id: UUID) -> QuestionRunView:
        async with self.factory.begin() as db:
            await self._owned(db, principal, run_id)
            return await self._view(db, run_id)

    async def _view(self, db: AsyncSession, run_id: UUID) -> QuestionRunView:
        # Read status and result in one statement so a concurrent publish cannot mix revisions.
        error = (
            select(RunStep.error)
            .where(RunStep.run_id == Run.run_id, RunStep.status == StepStatus.FAILED)
            .order_by(RunStep.step_seq)
            .limit(1)
            .correlate(Run)
            .scalar_subquery()
        )
        run, result, paused, version, reason = (
            await db.execute(
                select(
                    Run,
                    RunStep.result,
                    AnnualQuestionRequest.paused,
                    AnnualQuestionRequest.control_version,
                    error,
                )
                .join(RunStep, RunStep.run_id == Run.run_id)
                .join(AnnualQuestionRequest, AnnualQuestionRequest.run_id == Run.run_id)
                .where(
                    Run.run_id == run_id,
                    Run.kind == QUESTION_RUN_KIND,
                    RunStep.operation.in_((_OPERATION, _TREND_ANSWER)),
                )
            )
        ).one()
        return QuestionRunView(
            run_id=run_id,
            status=run.status,
            event_watermark=run.event_seq,
            paused=paused,
            cancel_requested=run.cancel_requested_at is not None,
            control_version=version,
            answer=result if run.status is RunStatus.SUCCEEDED else None,
            reason=reason if run.status is RunStatus.FAILED else None,
        )

    async def _lock_owned_run(self, db: AsyncSession, principal: str, run_id: UUID) -> Run:
        run = await db.scalar(
            select(Run)
            .join(AnnualQuestionRequest, AnnualQuestionRequest.run_id == Run.run_id)
            .where(
                Run.run_id == run_id,
                Run.kind == QUESTION_RUN_KIND,
                AnnualQuestionRequest.principal_id == principal,
            )
            .with_for_update(of=Run)
        )
        if run is None:
            raise NotFoundError("问题任务不存在")
        return run

    async def _conversation_source(
        self,
        db: AsyncSession,
        principal: str,
        session_id: UUID,
        binding: AnnualQuestionRequest,
        *,
        expected_scope_revision: int | None = None,
    ) -> int:
        session = await ConversationRepository(db, principal).get(session_id, lock=True)
        if (
            expected_scope_revision is not None
            and session.scope_revision != expected_scope_revision
        ):
            raise RunStateConflictError("会话材料范围已变化")
        if not {source.doc_id for source in _bound_sources(binding)} <= set(
            session.selected_doc_ids
        ):
            raise ForbiddenError("原任务年报不在当前会话材料范围")
        await self._require_sources(db, principal, binding, lock=True)
        return session.scope_revision

    async def link_conversation(
        self, principal: str, session_id: UUID, body: LinkConversationTask
    ) -> ConversationTaskView:
        async with self.factory.begin() as db:
            await self._lock_owned_run(db, principal, body.run_id)
            binding = await self._binding(db, principal, body.run_id)
            scope_revision = await self._conversation_source(
                db,
                principal,
                session_id,
                binding,
                expected_scope_revision=body.expected_scope_revision,
            )
            if binding.conversation_id not in (None, session_id):
                raise RunStateConflictError("问题任务已关联其他会话")
            binding.conversation_id = session_id
            return ConversationTaskView(
                task=await self._view(db, body.run_id), scope_revision=scope_revision
            )

    async def get_conversation_task(
        self, principal: str, session_id: UUID, run_id: UUID
    ) -> ConversationTaskView:
        async with self.factory.begin() as db:
            binding = await self._binding(db, principal, run_id)
            if binding.conversation_id != session_id:
                raise NotFoundError("会话任务不存在")
            scope_revision = await self._conversation_source(db, principal, session_id, binding)
            return ConversationTaskView(
                task=await self._view(db, run_id), scope_revision=scope_revision
            )

    async def locate_conversation_task(
        self, principal: str, session_id: UUID, body: LocateConversationTask
    ) -> ConversationTaskLookup:
        async with self.factory.begin() as db:
            # Lookup never locks a Run or changes its state. Mutations lock Run first.
            session = await ConversationRepository(db, principal).get(session_id, lock=True)
            revision = session.scope_revision
            detail = task_detail(body.question)
            if detail is None:
                return ConversationTaskLookup(outcome="unsupported", scope_revision=revision)

            reports = {
                report.doc_id: report
                for report in self.profile.reports
                if report.doc_id in session.selected_doc_ids
            }
            sources = await current_sources(db, set(reports), lock=True)
            allowed = await self.authorize(db, principal, {s.doc_id for s in sources}, True)
            documents = await load_selected(
                db, frozenset(source for source in sources if source.doc_id in allowed)
            )
            source_column = AnnualQuestionRequest.source
            metric_column = AnnualQuestionRequest.parsed["constraints"]["metric_code"].astext
            filters = []
            for doc in documents:
                report = reports[doc.source.doc_id]
                metrics = task_metric_filters(
                    detail,
                    (*doc.aliases, report.ticker),
                    report.fiscal_year,
                    self.profile.metric_codes,
                )
                if not metrics:
                    continue
                try:
                    await admit_reports(db, self.profile, (doc,))
                except ValidationError:
                    continue
                same_source = source_column == doc.source.model_dump(mode="json")
                filters.append(
                    same_source
                    if None in metrics
                    else same_source
                    & metric_column.in_(sorted(m for m in metrics if m is not None))
                )

            if not filters:
                return ConversationTaskLookup(outcome="unavailable", scope_revision=revision)

            unknown_step = (
                select(RunStep.step_id)
                .where(RunStep.run_id == Run.run_id, RunStep.status == StepStatus.UNKNOWN)
                .exists()
            )
            rows = (
                (
                    await db.execute(
                        select(
                            Run,
                            source_column["doc_id"].astext,
                            metric_column,
                            AnnualQuestionRequest.paused,
                            AnnualQuestionRequest.control_version,
                            AnnualQuestionRequest.deadline,
                            unknown_step,
                        )
                        .join(AnnualQuestionRequest, AnnualQuestionRequest.run_id == Run.run_id)
                        .where(
                            Run.kind == QUESTION_RUN_KIND,
                            AnnualQuestionRequest.principal_id == principal,
                            AnnualQuestionRequest.conversation_id == session_id,
                            metric_column.in_(self.profile.metric_codes),
                            or_(*filters),
                        )
                        .order_by(Run.created_at.desc(), Run.run_id)
                        .limit(_LOOKUP_LIMIT + 1)
                    )
                )
                .tuples()
                .all()
            )
            now = datetime.now(UTC)
            candidates = []
            for run, doc_id, metric, paused, version, deadline, unknown in rows[:_LOOKUP_LIMIT]:
                report = reports[UUID(doc_id)]
                blocked: ResumeBlockReason | None = None
                if run.status not in repository.CLAIMABLE_RUN:
                    blocked = "terminal"
                elif run.cancel_requested_at is not None:
                    blocked = "cancel_requested"
                elif unknown:
                    blocked = "unknown_step"
                elif now >= deadline:
                    blocked = "expired"
                elif not paused:
                    blocked = "not_paused"
                candidates.append(
                    TaskLookupCandidate(
                        run_id=run.run_id,
                        ticker=report.ticker,
                        fiscal_year=report.fiscal_year,
                        metric_code=metric,
                        created_at=run.created_at,
                        status=run.status,
                        paused=paused,
                        control_version=version,
                        event_watermark=run.event_seq,
                        can_resume=blocked is None,
                        resume_blocked_reason=blocked,
                    )
                )
            if not candidates:
                return ConversationTaskLookup(outcome="unavailable", scope_revision=revision)
            return ConversationTaskLookup(
                outcome="found" if len(candidates) == 1 else "choose_task",
                scope_revision=revision,
                candidates=candidates,
                has_more=len(rows) > _LOOKUP_LIMIT,
            )

    async def resume_conversation_task(
        self, principal: str, session_id: UUID, run_id: UUID, body: ResumeConversationTask
    ) -> QuestionRunControl:
        return await self.control_conversation_task(principal, session_id, run_id, "resume", body)

    async def control_conversation_task(
        self,
        principal: str,
        session_id: UUID,
        run_id: UUID,
        action: Literal["resume", "cancel"],
        body: ConfirmedConversationTask,
    ) -> QuestionRunControl:
        if not body.confirmed:
            raise ValidationError("会话任务操作需要显式确认")
        return await self._control(principal, run_id, action, body, session_id=session_id)

    async def control(
        self,
        principal: str,
        run_id: UUID,
        action: ControlAction,
        body: QuestionRunCommand,
    ) -> QuestionRunControl:
        return await self._control(principal, run_id, action, body)

    async def _control(
        self,
        principal: str,
        run_id: UUID,
        action: ControlAction,
        body: QuestionRunCommand,
        *,
        session_id: UUID | None = None,
    ) -> QuestionRunControl:
        async with self.factory.begin() as db:
            run = await self._lock_owned_run(db, principal, run_id)
            binding = await self._binding(db, principal, run_id)
            conversation_sha256: str | None = None
            if session_id is not None and isinstance(body, ConfirmedConversationTask):
                if binding.conversation_id != session_id:
                    raise NotFoundError("会话任务不存在")
                revision = await self._conversation_source(
                    db,
                    principal,
                    session_id,
                    binding,
                    expected_scope_revision=body.expected_scope_revision,
                )
                conversation_sha256 = digest(
                    {"conversation_id": str(session_id), "scope_revision": revision}
                )
            else:
                await self._require_sources(db, principal, binding, lock=True)
                if action != "pause" and binding.conversation_id is not None:
                    raise RunStateConflictError("已关联的任务需要在原会话确认操作")
            request_id = str(body.request_id)
            prior = await db.scalar(
                select(RunEvent).where(
                    RunEvent.run_id == run_id,
                    RunEvent.type.in_(_CONTROL_EVENTS.values()),
                    RunEvent.payload["request_id"].astext == request_id,
                )
            )
            if prior is not None:
                if (
                    prior.type != _CONTROL_EVENTS[action]
                    or prior.payload["expected_version"] != body.expected_version
                    or prior.payload.get("conversation_sha256") != conversation_sha256
                ):
                    raise RunStateConflictError("控制请求键与此前的操作不一致")
                return QuestionRunControl(
                    run_id=run_id,
                    paused=action == "pause",
                    control_version=prior.payload["control_version"],
                    event_id=prior.event_id,
                )
            if body.expected_version != binding.control_version:
                raise RunStateConflictError("任务控制版本已变化")
            if run.status not in repository.CLAIMABLE_RUN or run.cancel_requested_at is not None:
                raise RunStateConflictError("任务已终止或正在取消")
            paused = action == "pause"
            if action != "cancel" and paused == binding.paused:
                raise RunStateConflictError("任务已处于该状态")
            if action == "resume" and datetime.now(UTC) >= binding.deadline:
                raise RunStateConflictError("原任务执行期限已过")
            if action == "resume" and await db.scalar(
                select(
                    select(RunStep.step_id)
                    .where(RunStep.run_id == run_id, RunStep.status == StepStatus.UNKNOWN)
                    .exists()
                )
            ):
                raise RunStateConflictError("原任务有结果未知的步骤，需先对账")
            if action in ("pause", "cancel"):
                # Revoking the lease stops the old worker from publishing. Recovery
                # decides how to treat a running step when a new worker claims it.
                run.lease_owner = None
                run.lease_expires_at = None
            binding.paused = paused
            binding.control_version += 1
            payload = {
                "request_id": request_id,
                "expected_version": body.expected_version,
                "control_version": binding.control_version,
                "conversation_sha256": conversation_sha256,
            }
            if action == "cancel":
                await repository.request_cancel_locked(db, run, payload=payload)
            else:
                repository.append_event(db, run, _CONTROL_EVENTS[action], payload)
            return QuestionRunControl(
                run_id=run_id,
                paused=paused,
                control_version=binding.control_version,
                event_id=run.event_seq,
            )

    async def events(self, principal: str, run_id: UUID, after: int) -> QuestionRunEvents:
        async with self.factory.begin() as db:
            await self._owned(db, principal, run_id)
            watermark, status, paused = (
                await db.execute(
                    select(Run.event_seq, Run.status, AnnualQuestionRequest.paused)
                    .join(AnnualQuestionRequest, AnnualQuestionRequest.run_id == Run.run_id)
                    .where(Run.run_id == run_id)
                )
            ).one()
            if after < 0 or after > watermark:
                raise ValidationError("事件游标超出当前任务范围")
            rows = (
                await db.execute(
                    select(RunEvent.event_id, RunEvent.type)
                    .where(
                        RunEvent.run_id == run_id,
                        RunEvent.event_id > after,
                        RunEvent.event_id <= watermark,
                    )
                    .order_by(RunEvent.event_id)
                    .limit(100)
                )
            ).all()
            events = tuple(
                (seq, kind if kind in _PUBLIC_EVENTS else "progress") for seq, kind in rows
            )
            latest = events[-1][0] if events else after
            return QuestionRunEvents(
                events,
                watermark,
                (paused or status in repository.TERMINAL_RUN) and latest >= watermark,
            )

    async def scan_once(self, *, worker: str, limit: int = 16) -> int:
        ids = await repository.list_claimable_run_ids(
            self.factory, limit=limit, question_runs_only=True
        )
        processed = 0
        for run_id in ids:
            try:
                if await self.run_once(run_id, worker=worker):
                    processed += 1
            except repository.LeaseLostError:
                continue
        return processed

    async def serve(self, poll_s: float) -> None:
        worker = f"annual-question-{uuid4()}"
        while True:
            try:
                processed = await self.scan_once(worker=worker)
            except Exception:
                _logger.exception("annual_question_scan_failed")
                processed = 0
            if processed == 0:
                await asyncio.sleep(poll_s)

    async def run_once(self, run_id: UUID, *, worker: str) -> bool:
        lease = await repository.claim_run(
            self.factory,
            run_id,
            worker_instance=worker,
            lease_ttl_s=_LEASE_TTL_S,
            question_runs_only=True,
        )
        if lease is None:
            return False
        owner: repository.LeaseOwner = {"worker_instance": worker, "fencing_token": lease[0]}
        async with self.factory() as db:
            binding, cancel_requested = (
                await db.execute(
                    select(AnnualQuestionRequest, Run.cancel_requested_at)
                    .join(Run, Run.run_id == AnnualQuestionRequest.run_id)
                    .where(Run.run_id == run_id)
                )
            ).one()
        if cancel_requested is not None:
            await reconcile_orphaned_steps(self.factory, run_id, **owner)
            try:
                await repository.finish_canceled(self.factory, run_id, **owner)
            except repository.InvalidTransitionError:
                # P4 retains unknown steps and open reservations for reconciliation.
                return False
            return True
        sources = {source.doc_id: source for source in _bound_sources(binding)}
        parsed = _PARSED.validate_python(binding.parsed)
        principal = binding.principal_id

        async def require_execution_scope(db: AsyncSession, *, lock: bool = False) -> None:
            # The caller already holds the Run row lock, as do concurrent link/resume writes.
            current = await self._binding(db, principal, run_id)
            if current.conversation_id is None:
                await self._require_sources(db, principal, current, lock=lock)
                return
            try:
                await self._conversation_source(db, principal, current.conversation_id, current)
            except NotFoundError as exc:
                raise ForbiddenError("原任务关联的会话已失效") from exc

        async def recheck(db: AsyncSession) -> None:
            await repository.lock_run(db, run_id, **owner)
            await require_execution_scope(db)

        async def publish(db: AsyncSession, _run: Run, _step: RunStep) -> None:
            await require_execution_scope(db, lock=True)
            if datetime.now(UTC) >= binding.deadline:
                raise TimeoutError

        await reconcile_orphaned_steps(self.factory, run_id, **owner)
        steps = await repository.list_steps(self.factory, run_id)
        plan = _plan(
            parsed, binding.request_id, binding.request_sha256, self.profile.policy_version
        )
        plan_matches = parsed.constraints.allowed_doc_ids == set(sources) and [
            (saved.logical_step_id, saved.operation, saved.canonical_args) for saved in steps
        ] == [
            (expected.logical_step_id, expected.operation, expected.canonical_args)
            for expected in plan
        ]
        deps = RetrievalDeps(
            self.factory,
            None,
            None,
            original_source=partial(load_original_source, self.factory),
            authorize_read=recheck,
        )
        for _ in plan:
            pending = await repository.get_next_step(self.factory, run_id, **owner)
            if pending is None:
                return False
            try:
                if not plan_matches:
                    raise ValidationError("问题任务与冻结计划不一致")
                if not await repository.heartbeat(
                    self.factory, run_id, lease_ttl_s=_LEASE_TTL_S, **owner
                ):
                    return False
                remaining = (binding.deadline - datetime.now(UTC)).total_seconds()
                if remaining <= 0:
                    raise TimeoutError
                cutoff = asyncio.get_running_loop().time() + min(10, remaining)
                async with asyncio.timeout_at(cutoff):
                    async with self.factory() as db:
                        await recheck(db)
                    # Local steps have no provider dispatch or reservation.
                    await repository.start_step(self.factory, run_id, pending.step_id, **owner)
                    result = await self._execute_step(
                        deps, constrain_query(self.profile, parsed), pending, sources, cutoff
                    )
                await repository.mark_step_succeeded(
                    self.factory,
                    run_id,
                    pending.step_id,
                    result=result,
                    precondition=publish,
                    **owner,
                )
                if pending.operation != _TREND_REPORT:
                    return True
            except repository.LeaseLostError:
                raise
            except ForbiddenError:
                reason = "source_unavailable"
            except TimeoutError:
                reason = "question_deadline"
            except (AppError, ModelValidationError):
                reason = "fact_execution_failed"
            else:
                continue
            await repository.fail_step(self.factory, run_id, pending.step_id, error=reason, **owner)
            return True
        return True

    async def _execute_step(
        self,
        deps: RetrievalDeps,
        parsed: ParsedQuery,
        step: RunStep,
        sources: dict[UUID, SourceIdentity],
        cutoff: float,
    ) -> dict[str, Any]:
        if step.operation == _TREND_REPORT:
            source = sources[UUID(step.canonical_args["doc_id"])]
            _, hydration = await collect_annual_trend_evidence(
                deps,
                parsed,
                deadline=cutoff,
                parser_version=source.parser_version,
                report_id=source.doc_id,
            )
            return dict(
                _HYDRATION.dump_python(hydration or StructuredHydration((), (), 0), mode="json")
            )
        if step.operation == _TREND_ANSWER:
            steps = await repository.list_steps(self.factory, step.run_id)
            bundle = _trend_bundle(parsed, steps[: step.step_seq], sources)
        else:
            (doc_id,) = sources
            bundle = await run_evidence_retrieval(
                # Keep the original single-report operation and renderer semantics for old Runs.
                replace(deps, original_source=None),
                body=RetrieveRequest(query=parsed.query, allowed_doc_ids=[doc_id]),
                deadline=cutoff,
                structured_only=True,
                parsed=parsed,
            )
        model = bundle_to_model(bundle)
        for item in model.items:
            for fragment in item.source_fragments:
                pinned_source = sources.get(UUID(fragment.doc_id))
                if pinned_source is None:
                    raise ForbiddenError("答案证据与冻结原件不一致")
                _require_fragment_source(fragment, pinned_source)
        return render_answer(model, [item.evidence_id for item in model.items[:3]])

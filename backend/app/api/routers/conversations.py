"""Product conversation and turn endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.answer.a_share import (
    admit_reports,
    check_expression,
    constrain_query,
    resolve_profile_question,
)
from app.answer.composite import bind_composite_number
from app.answer.execution import (
    answer_dependencies,
    complete_disclosure,
    execute_answer,
    select_quotes,
)
from app.answer.generation import SynthesisRunner
from app.answer.planner import DisclosureRequirement, split_joint_question
from app.answer.presentation import ANSWER_VIEW_HEADER, compatible_pdf_refs
from app.answer.r06 import execute_r06
from app.api.envelope import make_router
from app.api.product_budget import DispatchGuard, RequestModelBudget
from app.api.product_quotes import QuoteDecision
from app.api.routers import retrieve
from app.api.schemas.retrieve import EvidenceBundleModel, RetrieveRequest
from app.conversations.repository import ConversationRepository
from app.conversations.resolver import (
    AmbiguousQuestion,
    Resolution,
    ResolvedQuestion,
    UnsupportedQuestion,
    resolve_question,
)
from app.conversations.schemas import (
    Clarification,
    ConversationPage,
    ConversationView,
    CreateConversation,
    SubmitTurn,
    TurnPage,
    TurnView,
    UpdateConversation,
)
from app.conversations.service import create_session, delete_session, project, update_session
from app.conversations.turns import Admission, ConversationTurns
from app.errors import NotFoundError, RunStateConflictError, ValidationError
from app.rag.models import Intent, ParsedQuery

router = make_router(prefix="/conversations", tags=["conversations"])


def _answer_view_enabled(request: Request) -> bool:
    return (
        request.headers.get(ANSWER_VIEW_HEADER) == "1"
        and request.app.state.config.file.answer_presentation.v2_enabled
    )


def _negotiated_turn(turn: TurnView, *, enabled: bool) -> TurnView:
    if turn.answer is None or "answer_view" not in turn.answer:
        return turn
    answer = dict(turn.answer)
    view = answer.pop("answer_view")
    if enabled:
        answer["answer_view"] = {
            **view,
            "pdf_source_refs": compatible_pdf_refs(answer["sources"], view["pdf_source_refs"]),
        }
    return turn.model_copy(update={"answer": answer})


async def owned_sessions(request: Request) -> AsyncIterator[ConversationRepository]:
    principal = getattr(request.state, "product_principal", None)
    if principal is None:
        raise NotFoundError("会话不存在")
    async with request.app.state.ingest.factory() as db:
        yield ConversationRepository(db, principal)


Sessions = Annotated[ConversationRepository, Depends(owned_sessions)]


@router.post("", status_code=201)
async def create_conversation(
    request: Request, body: CreateConversation, sessions: Sessions
) -> ConversationView:
    return await create_session(
        sessions,
        body,
        request.state.allowed_doc_ids,
        retention_days=request.app.state.config.file.conversations.retention_days,
        max_sessions=request.app.state.config.file.conversations.max_sessions,
    )


@router.get("")
async def list_conversations(
    request: Request,
    sessions: Sessions,
    after: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ConversationPage:
    rows = await sessions.page(after=after, limit=limit + 1)
    return ConversationPage(
        items=[project(row, request.state.allowed_doc_ids) for row in rows[:limit]],
        next_cursor=rows[limit - 1].session_id if len(rows) > limit else None,
    )


@router.get("/{session_id}")
async def get_conversation(
    request: Request, session_id: UUID, sessions: Sessions
) -> ConversationView:
    row = await sessions.get(session_id, lock=True)
    await sessions.expire_active_turn(row, now=datetime.now(UTC))
    output = project(row, request.state.allowed_doc_ids)
    await sessions.db.commit()
    return output


@router.patch("/{session_id}")
async def update_conversation(
    request: Request, session_id: UUID, body: UpdateConversation, sessions: Sessions
) -> ConversationView:
    return await update_session(sessions, session_id, body, request.state.allowed_doc_ids)


@router.delete("/{session_id}", status_code=204)
async def delete_conversation(session_id: UUID, sessions: Sessions) -> Response:
    await delete_session(sessions, session_id)
    return Response(status_code=204)


async def turn_service(request: Request) -> ConversationTurns:
    principal = getattr(request.state, "product_principal", None)
    authorize = getattr(request.state, "current_product_documents", None)
    if not principal or authorize is None:
        raise NotFoundError("会话不存在")
    return ConversationTurns(
        request.app.state.ingest.factory,
        principal,
        request.app.state.config.file,
        authorize,
        execution_enabled=lambda: request.app.state.conversations_enabled,
    )


Turns = Annotated[ConversationTurns, Depends(turn_service)]


async def _run_turn(
    request: Request,
    resolution: ResolvedQuestion,
    question_id: UUID,
    deadline: float,
    guard: DispatchGuard,
    request_budget: RequestModelBudget | None = None,
) -> dict[str, Any]:
    manager = request.app.state.config
    principal = request.state.product_principal
    profile = manager.file.answer_synthesis.a_share_profile
    growth = resolution.growth_requirement
    parsed = growth.numeric_query if growth else resolution.parsed
    selected = set(parsed.constraints.allowed_doc_ids)
    body = RetrieveRequest(query=parsed.query, allowed_doc_ids=sorted(selected))
    deps = retrieve._deps(request)
    if profile is not None:

        async def authorize_read(session: AsyncSession) -> None:
            await guard(session, "profile_read")

        deps = replace(
            deps,
            authorize_read=authorize_read,
            a_share_adaptive=profile.adaptive_retrieval_enabled,
            a_share_rewrite=profile.lexical_rewrite_enabled,
        )
    if resolution.r06:

        async def fetch_fact(fact_query: ParsedQuery) -> EvidenceBundleModel:
            return retrieve.bundle_to_model(
                await retrieve.run_evidence_retrieval(
                    deps, body=body, parsed=fact_query, deadline=deadline, structured_only=True
                )
            )

        return await execute_r06(
            parsed,
            manager.file.answer_synthesis.r06_policy,
            allowed=request.state.allowed_doc_ids,
            deadline=deadline,
            factory=deps.session_factory,
            fetch=fetch_fact,
            plan_receipt=manager.file.answer_synthesis.m3a_plan_receipt_enabled,
        )
    request_budget = request_budget or RequestModelBudget(
        deadline, manager.file.answer_synthesis.request_budget_cny
    )
    async with answer_dependencies(
        deps, manager, principal, guard=guard, request_budget=request_budget
    ) as deps:

        async def complete_joint(numeric: EvidenceBundleModel, topic: str) -> dict[str, Any]:
            async def fetch(
                text_deps: retrieve.RetrievalDeps, text_body: RetrieveRequest
            ) -> EvidenceBundleModel:
                disclosure = retrieve._parse(text_body)
                if growth is not None:
                    disclosure = replace(
                        disclosure,
                        constraints=replace(
                            disclosure.constraints,
                            period=parsed.constraints.period,
                            scope=parsed.constraints.scope,
                        ),
                    )
                if profile is not None:
                    disclosure = constrain_query(profile, disclosure)
                return retrieve.bundle_to_model(
                    await retrieve.run_evidence_retrieval(
                        text_deps, body=text_body, parsed=disclosure, deadline=deadline
                    )
                )

            async def choose(
                bundle: EvidenceBundleModel, requirement: DisclosureRequirement | None = None
            ) -> QuoteDecision:
                return await select_quotes(
                    manager,
                    deps.session_factory,
                    bundle,
                    principal,
                    deadline=deadline,
                    disclosure_only=True,
                    guard=guard,
                    request_budget=request_budget,
                    requirement=requirement,
                )

            return await complete_disclosure(
                numeric,
                topic,
                deps,
                manager,
                allowed=selected,
                principal=principal,
                deadline=deadline,
                manifest=None,
                parse=retrieve._parse,
                fetch=fetch,
                choose_quotes=choose,
                choose_covered_quotes=choose
                if profile and profile.requirement_coverage_enabled
                else None,
                gap_retrieval_enabled=bool(profile and profile.gap_retrieval_enabled),
                guard=guard,
                request_budget=request_budget,
            )

        if resolution.disclosure_query is not None:
            numeric = retrieve.bundle_to_model(
                await retrieve.run_evidence_retrieval(
                    deps, body=body, parsed=parsed, deadline=deadline, structured_only=True
                )
            )
            joined = await complete_joint(numeric, resolution.disclosure_query)
            if not joined["analysis"]["complete"] and joined["sufficiency"] == "sufficient":
                joined["sufficiency"] = "insufficient"
            return joined

        answer = await execute_answer(
            deps,
            manager,
            question_id=question_id,
            principal=principal,
            allowed=request.state.allowed_doc_ids,
            selected_docs=selected,
            deadline=deadline,
            guard=guard,
            request_budget=request_budget,
            fetch=lambda deps: retrieve.run_evidence_retrieval(
                deps,
                body=body,
                parsed=parsed,
                deadline=deadline,
                structured_only=growth is not None,
            ),
            choose_quotes=lambda bundle: select_quotes(
                manager,
                deps.session_factory,
                bundle,
                principal,
                deadline=deadline,
                guard=guard,
                request_budget=request_budget,
            ),
        )
        if growth is None:
            return answer
        numeric = EvidenceBundleModel.model_validate(answer["evidence"])
        number = bind_composite_number(numeric)
        established = False
        if number is not None and number.formula == "current - base":
            value = Decimal(numeric.answer_slots[0].value)
            established = value > 0 if growth.direction == "increase" else value < 0
        synthesis = manager.file.answer_synthesis
        enabled = (
            synthesis.enabled
            and synthesis.composite_enabled
            and manager.file.ingest.product_models_enabled
        )
        if established and enabled and number is not None:
            current = number.current
            direction = "增长" if growth.direction == "increase" else "下降"
            scope_label = "合并" if current.scope == "consolidated" else "母公司"
            period_label = (
                f"{current.period_start} 至 {current.period_end}"
                if current.period_start
                else f"截至 {current.period_end}"
            )
            topic = (
                f"公司为什么在{period_label}出现{scope_label}{growth.disclosure_topic}{direction}？"
            )

            joined = await complete_joint(numeric, topic)
            if joined["analysis"]["complete"]:
                return joined
        if not established:
            reason = "growth_premise_unconfirmed"
            message = "现有证据未能确认提问中的变化方向，暂时无法解释原因。"
        elif not enabled:
            reason = "growth_disclosure_not_enabled"
            message = "已核对数值变化。当前会话的披露归因功能已关闭。"
        else:
            reason = "growth_disclosure_unqualified"
            message = "已核对数值变化。本次披露证据未通过归因所需的核验。"
        return {
            "version": answer["version"],
            "answer": message,
            "sufficiency": "insufficient",
            "evidence": answer["evidence"],
            "citations": answer["citations"],
            "reason": reason,
        }


@router.post("/{session_id}/turns", responses={202: {"description": "轮次正在执行"}})
async def submit_turn(
    request: Request, response: Response, session_id: UUID, body: SubmitTurn, turns: Turns
) -> TurnView:
    manager = request.app.state.config
    synthesis = manager.file.answer_synthesis
    profile = synthesis.a_share_profile
    request_budget: RequestModelBudget | None = None

    async def prepare(admitted: Admission, deadline: float, guard: DispatchGuard) -> Resolution:
        nonlocal request_budget
        if profile is None:
            raise RuntimeError("A_SHARE_V1 profile is required")
        async with turns.factory() as session:
            await guard(session, "profile_admission")
            try:
                docs = await admit_reports(session, profile, admitted.documents)
            except ValidationError as exc:
                reason = exc.details.get("reason", "profile_source_unverified")
                if reason in {"profile_scope_ambiguous", "profile_version_ambiguous"}:
                    return AmbiguousQuestion(body.question, Clarification(reason=reason))
                return UnsupportedQuestion(reason)

        def resolve(question: str) -> Resolution:
            return resolve_question(
                question,
                turn_id=admitted.turn_id,
                context=admitted.context,
                documents=docs,
                scope_revision=admitted.scope_revision,
                reply=body.clarification,
            )

        request_budget = RequestModelBudget(
            deadline, synthesis.request_budget_cny, intent_parsing=profile.hybrid_intent_enabled
        )
        joint = split_joint_question(body.question) if body.clarification is None else None
        try:
            if joint is not None:
                check_expression(joint.disclosure.query)
                if not (
                    synthesis.enabled
                    and synthesis.composite_enabled
                    and manager.file.ingest.product_models_enabled
                ):
                    return UnsupportedQuestion("composite_generation_disabled")
            resolution = await resolve_profile_question(
                joint.numeric_query if joint is not None else body.question,
                profile,
                docs,
                resolve,
                SynthesisRunner(
                    manager,
                    turns.factory,
                    request.state.product_principal,
                    deadline,
                    dispatch_guard=guard,
                    request_budget=request_budget,
                ),
                request_budget,
                clarification_reply=body.clarification is not None,
            )
        except ValidationError as exc:
            return UnsupportedQuestion(exc.details.get("reason", "unsupported_profile"))
        if joint is not None:
            if isinstance(resolution, AmbiguousQuestion):
                return AmbiguousQuestion(
                    body.question,
                    Clarification(reason="restate_complete_question"),
                )
            if isinstance(resolution, ResolvedQuestion):
                if (
                    resolution.r06
                    or resolution.growth_requirement is not None
                    or resolution.parsed.intent is not Intent.FACT_QUERY
                ):
                    return UnsupportedQuestion("unsupported_joint_numeric_requirement")
                resolution = replace(resolution, disclosure_query=joint.disclosure.query)
        if (
            isinstance(resolution, ResolvedQuestion)
            and resolution.r06
            and (
                not {"total_revenue", "cfo_operating"} <= profile.metric_codes
                or synthesis.r06_policy is None
                or synthesis.r06_policy.revenue_metric != "total_revenue"
            )
        ):
            return UnsupportedQuestion("unsupported_profile")
        return resolution

    saved = await turns.submit(
        session_id,
        body,
        budget_seconds=retrieve._request_budget_s(request),
        execute=lambda resolution, question_id, deadline, guard: _run_turn(
            request, resolution, question_id, deadline, guard, request_budget
        ),
        **({"prepare": prepare} if profile is not None else {}),
    )
    if saved.execution_status in {"pending", "running"}:
        response.status_code = 202
    elif saved.execution_status in {"failed", "unknown"}:
        raise RunStateConflictError(
            "轮次已中断，请查看已保存状态",
            details={
                "turn_id": str(saved.turn_id),
                "reason": saved.reason,
            },
        )
    return _negotiated_turn(saved, enabled=_answer_view_enabled(request))


@router.get("/{session_id}/turns")
async def list_turns(
    request: Request,
    session_id: UUID,
    turns: Turns,
    after: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> TurnPage:
    page = await turns.page(session_id, after=after, limit=limit)
    enabled = _answer_view_enabled(request)
    return page.model_copy(
        update={"items": [_negotiated_turn(turn, enabled=enabled) for turn in page.items]}
    )


@router.get("/{session_id}/turns/{turn_id}")
async def get_turn(request: Request, session_id: UUID, turn_id: UUID, turns: Turns) -> TurnView:
    turn = await turns.get(session_id, turn_id)
    return _negotiated_turn(turn, enabled=_answer_view_enabled(request))

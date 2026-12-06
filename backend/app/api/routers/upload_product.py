"""上传文档的问答：复用证据检索，数字只走合格槽，文字只呈现可回查原文。"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi import Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import HTMLResponse

from app.answer.a_share import (
    admit_reports,
    annual_trend_expression,
    check_expression,
    constrain_query,
    reject_profile,
    resolve_profile_question,
)
from app.answer.execution import (
    answer_dependencies,
    complete_disclosure,
    execute_answer,
)
from app.answer.execution import (
    render_answer as render_answer,
)
from app.answer.execution import (
    select_quotes as select_answer_quotes,
)
from app.answer.generation import SynthesisRunner
from app.answer.planner import DisclosureQuestion, DisclosureRequirement, split_joint_question
from app.answer.presentation import ANSWER_VIEW_HEADER, with_answer_view
from app.answer.r06 import execute_r06
from app.answer.service import present_answer, synthesize_answer
from app.api.envelope import make_router
from app.api.product_budget import (
    BudgetSender,
    DispatchGuard,
    RequestModelBudget,
    register_product_question,
    spent,
)
from app.api.product_quotes import (
    QuoteDecision,
)
from app.api.routers import retrieve
from app.api.schemas.retrieve import EvidenceBundleModel, RetrieveRequest
from app.config.models import AShareProfile
from app.conversations.materials import current_sources, load_selected
from app.conversations.resolver import (
    AmbiguousQuestion,
    Resolution,
    ResolvedQuestion,
    resolve_question,
)
from app.conversations.schemas import ConversationContext
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document
from app.embed.jobs import digest
from app.errors import (
    ForbiddenError,
    RetrievalBudgetExhaustedError,
    RunStateConflictError,
    ValidationError,
)
from app.rag.evaluation import bundle_exit
from app.rag.models import Intent, ParsedQuery
from app.rag.query_analysis import match_r06_question

router = make_router(tags=["upload-product"])
page_router = make_router(tags=["upload-product"])


class ProductAnswerRequest(RetrieveRequest):
    disclosure_query: str | None = Field(
        default=None, pattern=r"\S", description="M3：同一报告范围的必需定性披露子问题"
    )


@router.get("/product-budget", summary="查询本实例共同费用上限")
async def budget_status(request: Request) -> dict[str, Any]:
    if not getattr(request.state, "product_principal", None):
        raise ValidationError("需要可信服务端身份")
    runtime = request.app.state.ingest
    async with runtime.factory() as session:
        used = await spent(session)
    maximum = runtime.config.indexing_total_budget
    return {
        "limit_cny": str(maximum),
        "reserved_or_known_cny": str(used),
        "remaining_cny": str(max(maximum - used, 0)),
        "meaning": "保守预留与已知用量的较大值；未知结果不退回，不等同供应商账单",
    }


@router.get("/product-documents", summary="仅列出当前服务端身份有权访问的文档")
async def list_documents(request: Request) -> dict[str, Any]:
    docs = getattr(request.state, "allowed_doc_ids", None)
    if docs is None:
        raise RunStateConflictError("此接口需要部署方登记的产品访问清单")
    async with request.app.state.ingest.factory() as session:
        rows = (
            await session.scalars(
                select(Document)
                .where(Document.doc_id.in_(docs))
                .order_by(Document.created_at.desc())
                .limit(200)
            )
        ).all()
        return {
            "documents": [
                {
                    "doc_id": str(d.doc_id),
                    "filename": d.filename,
                    "source_sha256": d.file_hash,
                    "source_version": d.version,
                }
                for d in rows
            ]
        }


async def select_quotes(
    request: Request,
    bundle: EvidenceBundleModel,
    principal: str,
    *,
    deadline: float | None = None,
    disclosure_only: bool = False,
    requirement: DisclosureRequirement | None = None,
    request_budget: RequestModelBudget | None = None,
    guard: DispatchGuard | None = None,
) -> QuoteDecision:
    return await select_answer_quotes(
        request.app.state.config,
        request.app.state.ingest.factory,
        bundle,
        principal,
        deadline=deadline,
        disclosure_only=disclosure_only,
        requirement=requirement,
        request_budget=request_budget,
        guard=guard,
        sender_class=BudgetSender,
    )


async def _answer_composite(
    request: Request,
    body: RetrieveRequest,
    disclosure: DisclosureQuestion,
    deps: retrieve.RetrievalDeps,
    principal: str,
    request_budget: RequestModelBudget,
    *,
    parsed: ParsedQuery | None = None,
    guard: DispatchGuard | None = None,
    profile: AShareProfile | None = None,
) -> dict[str, Any]:
    deadline = request_budget.deadline
    numeric = retrieve.bundle_to_model(
        await retrieve.run_evidence_retrieval(
            deps,
            body=body,
            deadline=deadline,
            structured_only=True,
            parsed=parsed,
        )
    )

    async def fetch(
        text_deps: retrieve.RetrievalDeps, request_body: RetrieveRequest
    ) -> EvidenceBundleModel:
        return retrieve.bundle_to_model(
            await retrieve.run_evidence_retrieval(
                text_deps,
                body=request_body.model_copy(update={"as_of": body.as_of}),
                deadline=deadline,
                parsed=constrain_query(
                    profile, retrieve._parse(request_body), disclosure_topic=True
                )
                if profile is not None
                else None,
            )
        )

    async def choose(
        bundle: EvidenceBundleModel, requirement: DisclosureRequirement | None = None
    ) -> QuoteDecision:
        return await select_quotes(
            request,
            bundle,
            principal,
            deadline=deadline,
            disclosure_only=True,
            request_budget=request_budget,
            guard=guard,
            **({"requirement": requirement} if requirement is not None else {}),
        )

    return await complete_disclosure(
        numeric,
        disclosure,
        deps,
        request.app.state.config,
        allowed=set(body.allowed_doc_ids),
        principal=principal,
        deadline=deadline,
        manifest=body.manifest,
        parse=retrieve._parse,
        fetch=fetch,
        choose_quotes=choose,
        choose_covered_quotes=choose if profile and profile.requirement_coverage_enabled else None,
        gap_retrieval_enabled=bool(profile and profile.gap_retrieval_enabled),
        guard=guard,
        request_budget=request_budget,
        present=present_answer,
        synthesize=synthesize_answer,
    )


async def _profile_query(
    request: Request,
    body: RetrieveRequest,
    profile: AShareProfile,
    budget: RequestModelBudget,
    principal: str,
) -> tuple[ParsedQuery, DispatchGuard]:
    selected = set(body.allowed_doc_ids)
    factory = request.app.state.ingest.factory
    authorize = getattr(request.state, "current_product_documents", None)
    if authorize is None:
        raise ForbiddenError("A_SHARE_V1 需要可复核的文档授权")
    if body.as_of is not None:
        reject_profile("unsupported_profile", "A_SHARE_V1 使用已审核的报告版本")
    async with factory() as session:
        if not selected <= await authorize(session):
            raise ForbiddenError("所选文档权限已变化")
        sources = await current_sources(session, selected)
        if {source.doc_id for source in sources} != selected:
            raise ForbiddenError("所选文档版本不可用")
        docs = await admit_reports(session, profile, await load_selected(session, sources))
    if body.manifest is not None and body.manifest.parser_version not in {
        None,
        docs[0].source.parser_version,
    }:
        reject_profile("profile_source_unverified", "请求解析版本与审核版本不一致")

    async def guard(session: AsyncSession, _step: str) -> None:
        if not selected <= await authorize(session) or sources != await current_sources(
            session, selected
        ):
            raise ForbiddenError("所选文档权限或版本已变化")

    entity = docs[0].entity_id
    aliases = {alias.casefold() for doc in docs for alias in doc.aliases}
    if (body.entity_id is not None and body.entity_id != entity) or (
        body.entity_name is not None and body.entity_name.casefold() not in aliases
    ):
        reject_profile("profile_identity_conflict", "显式主体与审核报告不一致")
    check_expression(body.query)
    original = (
        None
        if annual_trend_expression(body.query)
        else constrain_query(profile, retrieve._parse(body))
    )

    def resolve(question: str) -> Resolution:
        return resolve_question(
            question,
            turn_id=uuid.UUID(int=0),
            context=ConversationContext(),
            documents=docs,
            scope_revision=0,
        )

    result = await resolve_profile_question(
        body.query,
        profile,
        docs,
        resolve,
        SynthesisRunner(
            request.app.state.config,
            factory,
            principal,
            budget.deadline,
            dispatch_guard=guard,
            request_budget=budget,
        ),
        budget,
        clarification_reply=any(
            value is not None
            for value in (body.metric_code, body.period_start, body.period_end, body.period_type)
        )
        or (original is not None and original.unsupported_expression),
    )
    if not isinstance(result, ResolvedQuestion):
        if (
            original is not None
            and original.intent is Intent.TEXT_EVIDENCE
            and not original.looks_numeric
            and len(docs) == 1
            and body.query.startswith(("本报告", "本年报", "该报告", "该年报"))
        ):
            return replace(
                original, constraints=replace(original.constraints, entity_id=entity)
            ), guard
        reason = result.gap.reason if isinstance(result, AmbiguousQuestion) else result.reason
        reject_profile(reason, "请明确报告、年度及 A_SHARE_V1 已登记的指标")
    parsed = result.parsed
    constraints = parsed.constraints
    period = constraints.period
    if (
        (body.metric_code is not None and body.metric_code != constraints.metric_code)
        or (body.scope is not None and body.scope != constraints.scope)
        or (body.currency is not None and body.currency.upper() != constraints.currency)
        or (
            body.period_end is not None and (period is None or body.period_end != period.period_end)
        )
        or (
            body.period_start is not None
            and (period is None or body.period_start != period.period_start)
        )
        or (
            body.period_type is not None
            and (period is None or body.period_type != period.period_type)
        )
    ):
        reject_profile("profile_identity_conflict", "显式指标或期间与问句不一致")
    return parsed, guard


@router.post("/answers", name="answer", summary="在授权文档内提问并返回原文引用")
async def product_answer(request: Request, body: ProductAnswerRequest) -> dict[str, Any]:
    result = await answer(request, body)
    if (
        request.app.state.config.file.answer_presentation.v2_enabled
        and request.headers.get(ANSWER_VIEW_HEADER) == "1"
    ):
        return with_answer_view(result)
    return result


async def answer(request: Request, body: RetrieveRequest) -> dict[str, Any]:
    deadline = time.monotonic() + retrieve._request_budget_s(request)
    try:
        async with asyncio.timeout_at(deadline):
            result = await _answer(request, body, deadline)
            if time.monotonic() >= deadline:
                raise TimeoutError
            return result
    except TimeoutError as exc:
        raise RetrievalBudgetExhaustedError("问答未能在请求截止时间前完成") from exc


async def _answer(request: Request, body: RetrieveRequest, deadline: float) -> dict[str, Any]:
    principal = getattr(request.state, "product_principal", None)
    allowed: set[uuid.UUID] = getattr(request.state, "allowed_doc_ids", set())
    if not principal or not set(body.allowed_doc_ids) <= allowed:
        raise ValidationError("问答需要可信服务端文档授权")
    runtime = request.app.state.ingest
    config = request.app.state.config
    c = config.file.ingest
    synthesis = config.file.answer_synthesis
    profile = synthesis.a_share_profile
    disclosure_query = body.disclosure_query if isinstance(body, ProductAnswerRequest) else None
    original_question = body.query
    joint = split_joint_question(original_question) if profile is not None else None
    if joint is not None:
        if disclosure_query is not None:
            raise ValidationError("请使用整句联合问题或显式披露字段")
        disclosure_query = joint.disclosure.query
        body = body.model_copy(
            update={"query": joint.numeric_query, "disclosure_query": disclosure_query}
        )
    disclosure = (
        joint.disclosure
        if joint is not None
        else DisclosureQuestion.parse(disclosure_query)
        if disclosure_query is not None
        else None
    )
    r06 = match_r06_question(body.query) is not None
    if (
        len(original_question.encode())
        + (len((disclosure_query or "").encode()) if joint is None else 0)
        > c.product_max_query_bytes
    ):
        raise ValidationError("问题超过输入容量上界")
    if disclosure_query is not None and not (
        config.file.answer_synthesis.enabled
        and config.file.answer_synthesis.composite_enabled
        and c.product_models_enabled
    ):
        raise ValidationError("数值与披露联合分析尚未启用")
    if r06 and disclosure_query is not None:
        raise ValidationError("R06 背离检查和披露联合分析须分别提问")
    async with runtime.factory() as session:
        if body.as_of is None and body.entity_id is None and body.entity_name is None:
            entities = set(
                (
                    await session.scalars(
                        select(FactProductionJob.entity_id).where(
                            FactProductionJob.doc_id.in_(body.allowed_doc_ids),
                            FactProductionJob.entity_id.is_not(None),
                        )
                    )
                ).all()
            )
            if len(entities) == 1:
                body = body.model_copy(update={"entity_id": next(iter(entities))})
        question_id = uuid.uuid4()
        await register_product_question(
            session,
            question_id=question_id,
            principal=principal,
            digest=digest(
                body.model_dump(
                    mode="json",
                    exclude={
                        field
                        for field, value in (
                            ("disclosure_query", disclosure_query),
                            ("as_of", body.as_of),
                        )
                        if value is None
                    },
                )
            ),
            limit=c.product_max_questions,
        )
        await session.commit()
    request_budget = RequestModelBudget(
        deadline,
        synthesis.request_budget_cny,
        intent_parsing=profile is not None and profile.hybrid_intent_enabled,
    )
    parsed = None
    guard = None
    if profile is not None:
        if disclosure_query is not None:
            check_expression(disclosure_query)
        if r06 and (
            not {"total_revenue", "cfo_operating"} <= profile.metric_codes
            or synthesis.r06_policy is None
            or synthesis.r06_policy.revenue_metric != "total_revenue"
        ):
            reject_profile("unsupported_profile", "A_SHARE_V1 的 R06 政策尚未配置")
        parsed, guard = await _profile_query(request, body, profile, request_budget, principal)
        if parsed.annual_trend_reports and disclosure is not None:
            reject_profile(
                "unsupported_joint_numeric_requirement", "年度趋势与披露联合分析须分别提问"
            )

    async def publish(result: dict[str, Any]) -> dict[str, Any]:
        if guard is not None:
            async with runtime.factory() as session:
                await guard(session, "publication")
        return result

    deps = retrieve._deps(request)
    if guard is not None:

        async def authorize_read(session: AsyncSession) -> None:
            await guard(session, "profile_read")

        deps = replace(
            deps,
            authorize_read=authorize_read,
            a_share_adaptive=bool(profile and profile.adaptive_retrieval_enabled),
            a_share_rewrite=bool(profile and profile.lexical_rewrite_enabled),
        )
    if r06:

        async def fetch_fact(parsed: ParsedQuery) -> EvidenceBundleModel:
            return retrieve.bundle_to_model(
                await retrieve.run_evidence_retrieval(
                    deps, body=body, parsed=parsed, deadline=deadline, structured_only=True
                )
            )

        return await publish(
            await execute_r06(
                parsed or retrieve._parse(body),
                config.file.answer_synthesis.r06_policy,
                allowed=allowed,
                deadline=deadline,
                factory=deps.session_factory,
                fetch=fetch_fact,
                requested_metric=body.metric_code,
                profile=profile,
                plan_receipt=config.file.answer_synthesis.m3a_plan_receipt_enabled,
            )
        )
    async with answer_dependencies(
        deps, config, principal, request_budget=request_budget, guard=guard
    ) as deps:
        if disclosure is not None:
            return await publish(
                await _answer_composite(
                    request,
                    body,
                    disclosure,
                    deps,
                    principal,
                    request_budget,
                    parsed=parsed,
                    guard=guard,
                    profile=profile,
                )
            )
        return await publish(
            await execute_answer(
                deps,
                config,
                question_id=question_id,
                principal=principal,
                allowed=allowed,
                selected_docs=set(body.allowed_doc_ids),
                deadline=deadline,
                request_budget=request_budget,
                guard=guard,
                fetch=lambda deps: retrieve.run_evidence_retrieval(
                    deps,
                    body=body,
                    deadline=deadline,
                    parsed=parsed,
                ),
                choose_quotes=lambda bundle: select_quotes(
                    request,
                    bundle,
                    principal,
                    deadline=deadline,
                    request_budget=request_budget,
                    guard=guard,
                ),
                to_model=retrieve.bundle_to_model,
                classify=bundle_exit,
                synthesize=synthesize_answer,
            )
        )


@page_router.get("/upload", include_in_schema=False)
async def upload_page(request: Request) -> HTMLResponse:
    static = Path(__file__).parents[1] / "static"
    template, client = await asyncio.gather(
        asyncio.to_thread((static / "upload.html").read_text, encoding="utf-8"),
        asyncio.to_thread((static / "conversations.js").read_text, encoding="utf-8"),
    )
    return HTMLResponse(
        template.replace("__API_PREFIX__", json.dumps(request.app.state.config.file.app.api_prefix))
        .replace(
            "__CONVERSATIONS_ENABLED__",
            json.dumps(bool(getattr(request.app.state, "conversations_enabled", False))),
        )
        .replace("__CONVERSATION_SCRIPT__", client)
    )

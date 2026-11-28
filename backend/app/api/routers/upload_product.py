"""上传文档的问答：复用证据检索，数字只走合格槽，文字只呈现可回查原文。"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import Request
from pydantic import Field
from sqlalchemy import select
from starlette.responses import HTMLResponse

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
from app.answer.presentation import ANSWER_VIEW_HEADER, with_answer_view
from app.answer.r06 import execute_r06
from app.answer.service import present_answer, synthesize_answer
from app.api.envelope import make_router
from app.api.product_budget import (
    BudgetSender,
    RequestModelBudget,
    register_product_question,
    spent,
)
from app.api.product_quotes import (
    QuoteDecision,
)
from app.api.routers import retrieve
from app.api.schemas.retrieve import EvidenceBundleModel, RetrieveRequest
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.ingest import Document
from app.embed.jobs import digest
from app.errors import RetrievalBudgetExhaustedError, RunStateConflictError, ValidationError
from app.rag.evaluation import bundle_exit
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
                {"doc_id": str(d.doc_id), "filename": d.filename, "source_sha256": d.file_hash}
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
    request_budget: RequestModelBudget | None = None,
) -> QuoteDecision:
    return await select_answer_quotes(
        request.app.state.config,
        request.app.state.ingest.factory,
        bundle,
        principal,
        deadline=deadline,
        disclosure_only=disclosure_only,
        request_budget=request_budget,
        sender_class=BudgetSender,
    )


async def _answer_composite(
    request: Request,
    body: RetrieveRequest,
    disclosure_query: str,
    deps: retrieve.RetrievalDeps,
    principal: str,
    request_budget: RequestModelBudget,
) -> dict[str, Any]:
    deadline = request_budget.deadline
    numeric = retrieve.bundle_to_model(
        await retrieve.run_evidence_retrieval(
            deps, body=body, deadline=deadline, structured_only=True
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
            )
        )

    return await complete_disclosure(
        numeric,
        disclosure_query,
        deps,
        request.app.state.config,
        allowed=set(body.allowed_doc_ids),
        principal=principal,
        deadline=deadline,
        manifest=body.manifest,
        parse=retrieve._parse,
        fetch=fetch,
        choose_quotes=lambda bundle: select_quotes(
            request,
            bundle,
            principal,
            deadline=deadline,
            disclosure_only=True,
            request_budget=request_budget,
        ),
        request_budget=request_budget,
        present=present_answer,
        synthesize=synthesize_answer,
    )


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
    disclosure_query = body.disclosure_query if isinstance(body, ProductAnswerRequest) else None
    r06 = match_r06_question(body.query) is not None
    if (
        len(body.query.encode()) + len((disclosure_query or "").encode())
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
    if r06:
        deps = retrieve._deps(request)

        async def fetch_fact(parsed):
            return retrieve.bundle_to_model(
                await retrieve.run_evidence_retrieval(
                    deps, body=body, parsed=parsed, deadline=deadline, structured_only=True
                )
            )

        return await execute_r06(
            retrieve._parse(body),
            config.file.answer_synthesis.r06_policy,
            allowed=allowed,
            deadline=deadline,
            factory=deps.session_factory,
            fetch=fetch_fact,
            requested_metric=body.metric_code,
            plan_receipt=config.file.answer_synthesis.m3a_plan_receipt_enabled,
        )
    request_budget = RequestModelBudget(deadline, config.file.answer_synthesis.request_budget_cny)
    async with answer_dependencies(
        retrieve._deps(request), config, principal, request_budget=request_budget
    ) as deps:
        if disclosure_query is not None:
            return await _answer_composite(
                request, body, disclosure_query, deps, principal, request_budget
            )
        return await execute_answer(
            deps,
            config,
            question_id=question_id,
            principal=principal,
            allowed=allowed,
            selected_docs=set(body.allowed_doc_ids),
            deadline=deadline,
            request_budget=request_budget,
            fetch=lambda deps: retrieve.run_evidence_retrieval(deps, body=body, deadline=deadline),
            choose_quotes=lambda bundle: select_quotes(
                request, bundle, principal, deadline=deadline, request_budget=request_budget
            ),
            to_model=retrieve.bundle_to_model,
            classify=bundle_exit,
            synthesize=synthesize_answer,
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

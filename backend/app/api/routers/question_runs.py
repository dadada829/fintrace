"""Explicitly mounted product entry point for the ADR-0075 fact-only slice."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from anyio import CancelScope
from fastapi import Header, Query, Request
from starlette.responses import StreamingResponse

from app.answer.question_runs import (
    AnnualQuestionRuns,
    ConfirmedConversationTask,
    ControlAction,
    ConversationTaskView,
    LinkConversationTask,
    QuestionRunCommand,
    QuestionRunControl,
    QuestionRunView,
    ResumeConversationTask,
    SubmitAnnualQuestion,
)
from app.api.envelope import make_router
from app.conversations.task_lookup import ConversationTaskLookup, LocateConversationTask
from app.errors import ForbiddenError, NotFoundError, ValidationError
from app.observability.sse import SSE_MEDIA_TYPE, format_comment, format_sse

router = make_router(prefix="/question-runs", tags=["annual-report-question"])
conversation_task_router = make_router(prefix="/conversations", tags=["conversation-tasks"])


def _service(request: Request) -> tuple[AnnualQuestionRuns, str]:
    service = getattr(request.app.state, "annual_question_runs", None)
    principal = getattr(request.state, "product_principal", None)
    if not isinstance(service, AnnualQuestionRuns) or not principal:
        raise NotFoundError("问题任务不存在")
    return service, principal


def _conversation_service(request: Request) -> tuple[AnnualQuestionRuns, str]:
    if not getattr(request.app.state, "conversations_enabled", False):
        raise NotFoundError("会话任务不存在")
    return _service(request)


@conversation_task_router.post("/{session_id}/question-runs")
async def link_conversation_task(
    request: Request, session_id: UUID, body: LinkConversationTask
) -> ConversationTaskView:
    service, principal = _conversation_service(request)
    return await service.link_conversation(principal, session_id, body)


@conversation_task_router.post("/{session_id}/question-runs/locate")
async def locate_conversation_task(
    request: Request, session_id: UUID, body: LocateConversationTask
) -> ConversationTaskLookup:
    service, principal = _conversation_service(request)
    return await service.locate_conversation_task(principal, session_id, body)


@conversation_task_router.get("/{session_id}/question-runs/{run_id}")
async def read_conversation_task(
    request: Request, session_id: UUID, run_id: UUID
) -> ConversationTaskView:
    service, principal = _conversation_service(request)
    return await service.get_conversation_task(principal, session_id, run_id)


@conversation_task_router.post("/{session_id}/question-runs/{run_id}/resume", status_code=202)
async def resume_conversation_task(
    request: Request, session_id: UUID, run_id: UUID, body: ResumeConversationTask
) -> QuestionRunControl:
    service, principal = _conversation_service(request)
    return await service.resume_conversation_task(principal, session_id, run_id, body)


@conversation_task_router.post("/{session_id}/question-runs/{run_id}/cancel", status_code=202)
async def cancel_conversation_task(
    request: Request, session_id: UUID, run_id: UUID, body: ConfirmedConversationTask
) -> QuestionRunControl:
    service, principal = _conversation_service(request)
    return await service.control_conversation_task(principal, session_id, run_id, "cancel", body)


@router.post("", status_code=202)
async def submit_question_run(request: Request, body: SubmitAnnualQuestion) -> QuestionRunView:
    service, principal = _service(request)
    return await service.submit(principal, body)


@router.get("/{run_id}")
async def read_question_run(request: Request, run_id: UUID) -> QuestionRunView:
    service, principal = _service(request)
    return await service.get(principal, run_id)


@router.post("/{run_id}/{action}", status_code=202)
async def control_question_run(
    request: Request,
    run_id: UUID,
    action: ControlAction,
    body: QuestionRunCommand,
) -> QuestionRunControl:
    service, principal = _service(request)
    return await service.control(principal, run_id, action, body)


@router.get("/{run_id}/events")
async def stream_question_run(
    request: Request,
    run_id: UUID,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    service, principal = _service(request)
    if last_event_id is not None:
        try:
            after = int(last_event_id)
        except ValueError as exc:
            raise ValidationError("Last-Event-ID 必须是非负事件序号") from exc
    await service.events(principal, run_id, after)

    async def stream() -> AsyncIterator[str]:
        cursor = after
        heartbeat = asyncio.get_running_loop().time()
        while not await request.is_disconnected():
            try:
                with CancelScope(shield=True):
                    batch = await service.events(principal, run_id, cursor)
            except (ForbiddenError, NotFoundError, ValidationError):
                return
            for cursor, event_type in batch.events:
                yield format_sse(
                    event_type, {"run_id": str(run_id)}, event_id=str(cursor), include_context=False
                )
            if batch.caught_up:
                return
            now = asyncio.get_running_loop().time()
            if now - heartbeat >= 10:
                yield format_comment("heartbeat")
                heartbeat = now
            if not batch.events:
                await asyncio.sleep(0.25)

    return StreamingResponse(
        stream(),
        media_type=SSE_MEDIA_TYPE,
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )

"""Conversation session operations and the authorization projection."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select

from app.conversations.memory_writes import advance_memory_epoch
from app.conversations.repository import ConversationRepository
from app.conversations.schemas import (
    CONTEXT_SCHEMA_VERSION,
    ConversationView,
    CreateConversation,
    UpdateConversation,
)
from app.db.models.conversations import ConversationSession
from app.errors import ForbiddenError, RunStateConflictError


def require_documents(documents: set[UUID], allowed: set[UUID]) -> None:
    if not documents <= allowed:
        raise ForbiddenError("所选文档不在当前授权范围")


def project(row: ConversationSession, allowed: set[UUID]) -> ConversationView:
    visible = [doc_id for doc_id in row.selected_doc_ids if doc_id in allowed]
    return ConversationView(
        session_id=row.session_id,
        title=row.title,
        selected_doc_ids=visible,
        scope_valid=len(visible) == len(row.selected_doc_ids),
        context_version=row.context_version,
        scope_revision=row.scope_revision,
        active_turn_id=row.active_turn_id,
        last_turn_seq=row.last_turn_seq,
        created_at=row.created_at,
        updated_at=row.updated_at,
        expires_at=row.expires_at,
    )


async def create_session(
    sessions: ConversationRepository,
    body: CreateConversation,
    allowed: set[UUID],
    *,
    retention_days: int | None,
    max_sessions: int,
    history_enabled: bool = False,
) -> ConversationView:
    require_documents(body.selected_doc_ids, allowed)
    await sessions.db.execute(
        select(func.pg_advisory_xact_lock(730271003, func.hashtext(sessions.principal)))
    )
    if await sessions.count() >= max_sessions:
        raise RunStateConflictError("会话数量已达到上限")
    now = datetime.now(UTC)
    row = ConversationSession(
        principal_id=sessions.principal,
        title=body.title,
        selected_doc_ids=sorted(body.selected_doc_ids),
        created_at=now,
        updated_at=now,
        expires_at=now + timedelta(days=retention_days) if retention_days is not None else None,
    )
    sessions.db.add(row)
    await sessions.db.flush()
    if history_enabled:
        await advance_memory_epoch(sessions.db, row.session_id)
    view = project(row, allowed)
    await sessions.db.commit()
    return view


async def update_session(
    sessions: ConversationRepository,
    session_id: UUID,
    body: UpdateConversation,
    allowed: set[UUID],
    *,
    history_enabled: bool = False,
) -> ConversationView:
    row = await sessions.get(session_id, lock=True)
    if body.selected_doc_ids is not None or body.reset_context:
        if body.expected_context_version != row.context_version or row.active_turn_id is not None:
            raise RunStateConflictError("会话上下文已变化或有轮次正在执行")
        scope_changed = False
        if body.selected_doc_ids is not None:
            require_documents(body.selected_doc_ids, allowed)
            scope_changed = body.selected_doc_ids != set(row.selected_doc_ids)
            if scope_changed:
                row.selected_doc_ids = sorted(body.selected_doc_ids)
                row.scope_revision += 1
        if scope_changed or body.reset_context:
            row.context = {}
            row.context_schema_version = CONTEXT_SCHEMA_VERSION
            row.context_version += 1
            if history_enabled:
                await advance_memory_epoch(sessions.db, row.session_id)
    if body.title is not None:
        row.title = body.title
    row.updated_at = datetime.now(UTC)
    view = project(row, allowed)
    await sessions.db.commit()
    return view


async def delete_session(sessions: ConversationRepository, session_id: UUID) -> None:
    row = await sessions.get(session_id, lock=True)
    now = datetime.now(UTC)
    context_version = row.context_version
    await sessions.interrupt_active_turn(row, now=now)
    row.status = "deleted"
    row.deleted_at = row.updated_at = now
    row.context_version = context_version + 1
    row.context = {}
    await sessions.db.commit()

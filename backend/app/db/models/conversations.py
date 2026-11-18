"""Durable conversation state. Turn admission is serialized on its session row."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "active_turn_id"],
            ["conversation_turns.session_id", "conversation_turns.turn_id"],
            name="fk_conversation_sessions_active_turn",
            use_alter=True,
        ),
        CheckConstraint("status IN ('active', 'deleted')", name="conversation_status"),
        CheckConstraint("(status = 'deleted') = (deleted_at IS NOT NULL)", name="deleted_status"),
        CheckConstraint(
            "status <> 'deleted' OR active_turn_id IS NULL", name="deleted_without_active_turn"
        ),
        CheckConstraint(
            "scope_revision >= 0 AND context_version >= 0 "
            "AND last_turn_seq BETWEEN 0 AND last_admitted_turn_seq",
            name="nonnegative_revision",
        ),
        CheckConstraint("cardinality(selected_doc_ids) > 0", name="nonempty_scope"),
        Index("ix_conversation_sessions_owner_cursor", "principal_id", "session_id"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    principal_id: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(120), server_default="新会话")
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    selected_doc_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid))
    scope_revision: Mapped[int] = mapped_column(Integer, server_default="0")
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    context_schema_version: Mapped[int] = mapped_column(Integer, server_default="1")
    context_version: Mapped[int] = mapped_column(Integer, server_default="0")
    last_turn_seq: Mapped[int] = mapped_column(Integer, server_default="0")
    last_admitted_turn_seq: Mapped[int] = mapped_column(Integer, server_default="0")
    active_turn_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ConversationTurn(Base):
    __tablename__ = "conversation_turns"
    __table_args__ = (
        UniqueConstraint("session_id", "turn_id", name="uq_conversation_turns_session_turn"),
        UniqueConstraint("session_id", "seq"),
        UniqueConstraint("session_id", "client_request_id"),
        CheckConstraint("seq > 0", name="positive_seq"),
        CheckConstraint(
            "execution_status IN ('pending', 'running', 'completed', 'failed', 'unknown')",
            name="conversation_execution_status",
        ),
        Index(
            "uq_conversation_turns_inflight",
            "session_id",
            unique=True,
            postgresql_where=text("execution_status IN ('pending', 'running')"),
        ),
    )

    turn_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversation_sessions.session_id", ondelete="CASCADE")
    )
    seq: Mapped[int]
    client_request_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    request_sha256: Mapped[str] = mapped_column(String(64))
    question: Mapped[str] = mapped_column(Text)
    clarification: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    context_version_used: Mapped[int]
    scope_revision_used: Mapped[int]
    frozen_scope: Mapped[dict[str, Any]] = mapped_column(JSONB)
    parsed_question: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    resolver_version: Mapped[str | None] = mapped_column(String(64))
    resolution_status: Mapped[str | None] = mapped_column(String(16))
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("product_questions.question_id"), unique=True
    )
    execution_status: Mapped[str] = mapped_column(String(16), server_default="pending")
    sufficiency: Mapped[str | None] = mapped_column(String(16))
    answer_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    evidence_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    evidence_bundle_id: Mapped[str | None] = mapped_column(String(128))
    source_dependencies: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    error_code: Mapped[str | None] = mapped_column(String(64))
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

"""上传索引 v1：处理身份、独立事件及保守费用预留。"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class IndexJob(Base):
    __tablename__ = "index_jobs"
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    doc_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.doc_id", ondelete="CASCADE"))
    identity: Mapped[str] = mapped_column(String(64))
    manifest: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(24))
    reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    owner_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer)
    event_seq: Mapped[int] = mapped_column(Integer)
    processed: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("doc_id", "identity", name="uq_index_document_identity"),)


class IndexEvent(Base):
    __tablename__ = "index_events"
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("index_jobs.job_id", ondelete="CASCADE"), primary_key=True
    )
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IndexBatch(Base):
    __tablename__ = "index_batches"
    batch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("index_jobs.job_id", ondelete="RESTRICT"))
    chunk_ids: Mapped[list[str]] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(String(32))
    reserved: Mapped[Decimal] = mapped_column(Numeric())
    actual: Mapped[Decimal | None] = mapped_column(Numeric(), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 预留不退回：超时/中断/写库失败无法证明供应商未计费。
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductUpload(Base):
    __tablename__ = "product_uploads"
    principal: Mapped[str] = mapped_column(String(128), primary_key=True)
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ingest_jobs.job_id", ondelete="CASCADE"), primary_key=True
    )


class ProductModelCall(Base):
    __tablename__ = "product_model_calls"
    __table_args__ = (
        UniqueConstraint("conversation_turn_id", "conversation_step"),
        CheckConstraint(
            "(conversation_turn_id IS NULL) = (conversation_step IS NULL)",
            name="conversation_call_identity",
        ),
    )
    call_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    principal: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(128))
    request_sha256: Mapped[str] = mapped_column(String(64))
    reserved: Mapped[Decimal] = mapped_column(Numeric())
    actual: Mapped[Decimal | None] = mapped_column(Numeric(), nullable=True)
    usage: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    state: Mapped[str] = mapped_column(String(32))
    conversation_turn_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversation_turns.turn_id")
    )
    conversation_step: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProductQuestion(Base):
    __tablename__ = "product_questions"
    question_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    principal: Mapped[str] = mapped_column(String(128))
    request_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

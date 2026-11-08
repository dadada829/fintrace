"""上传事实生产的持久任务与稳定主体标识，不改变既有 facts 裁决。"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EntityIdentifier(Base):
    __tablename__ = "entity_identifiers"
    namespace: Mapped[str] = mapped_column(String(16), primary_key=True)
    value: Mapped[str] = mapped_column(String(32), primary_key=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.entity_id"), nullable=False
    )
    __table_args__ = (
        UniqueConstraint("namespace", "value", "entity_id", name="uq_entity_identifier_binding"),
        CheckConstraint(
            "namespace IN ('sec-cik','cn-sse','cn-szse','cn-bse','lei')",
            name="ck_entity_identifier_namespace",
        ),
        CheckConstraint(
            "(namespace = 'sec-cik' AND value ~ '^[1-9][0-9]{0,9}$') OR "
            "(namespace IN ('cn-sse','cn-szse','cn-bse') AND value ~ '^[0-9]{6}$' "
            "AND value <> '000000') OR "
            "(namespace = 'lei' AND value ~ '^[A-Z0-9]{18}[0-9]{2}$')",
            name="ck_entity_identifier_value",
        ),
    )


class FactProductionJob(Base):
    __tablename__ = "fact_production_jobs"
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.doc_id", ondelete="CASCADE"), nullable=False
    )
    producer_version: Mapped[str] = mapped_column(String(64), nullable=False)
    producer_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, deferred=True)
    source_snapshot_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    issuer_evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.entity_id"), nullable=True
    )
    entity_namespace: Mapped[str | None] = mapped_column(String(16), nullable=True)
    entity_value: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    event_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    owner_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    confirmation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["entity_namespace", "entity_value", "entity_id"],
            [
                "entity_identifiers.namespace",
                "entity_identifiers.value",
                "entity_identifiers.entity_id",
            ],
            name="fk_fact_job_identity_binding",
        ),
        UniqueConstraint("doc_id", "producer_version", name="uq_fact_job_document_version"),
        CheckConstraint(
            "status IN ('pending','awaiting_entity','running','succeeded','failed')",
            name="ck_fact_job_status",
        ),
        CheckConstraint("attempt >= 0", name="ck_fact_job_attempt"),
        CheckConstraint(
            "(entity_id IS NULL AND entity_namespace IS NULL AND entity_value IS NULL) OR "
            "(entity_id IS NOT NULL AND entity_namespace IS NOT NULL AND entity_value IS NOT NULL)",
            name="ck_fact_job_binding",
        ),
    )


class FactProductionEvent(Base):
    __tablename__ = "fact_production_events"
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("fact_production_jobs.job_id", ondelete="CASCADE"),
        primary_key=True,
    )
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    __table_args__ = (CheckConstraint("event_id > 0", name="ck_fact_production_event_positive"),)

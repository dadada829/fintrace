"""ADR-0072 acquisition intent, disclosure observations and document handoff.

Run remains the authority for execution status, lease, events and budget. A binding
records report identity; access belongs to the acquisition and its creator.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReportDisclosure(Base):
    __tablename__ = "report_disclosures"

    disclosure_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    source_id: Mapped[str] = mapped_column(sa.Text, nullable=False)
    candidate_id: Mapped[str] = mapped_column(sa.Text, nullable=False)
    attachment_id: Mapped[str] = mapped_column(sa.Text, nullable=False)
    source_record_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    candidate: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)

    __table_args__ = (
        sa.UniqueConstraint("source_id", "candidate_id", "attachment_id", "source_record_sha256"),
    )


class ReportDocumentBinding(Base):
    __tablename__ = "report_document_bindings"

    binding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    disclosure_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("report_disclosures.disclosure_id"), nullable=False
    )
    file_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    byte_count: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    download_receipt: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    doc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("documents.doc_id")
    )
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="bytes_verified")
    parser_identity: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )
    verification: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )

    __table_args__ = (
        sa.CheckConstraint("byte_count > 0", name="positive_byte_count"),
        sa.CheckConstraint(
            "status IN ('bytes_verified', 'content_verified', 'rejected')", name="binding_status"
        ),
        sa.CheckConstraint(
            "status != 'content_verified' OR (doc_id IS NOT NULL AND verification != '{}'::jsonb)",
            name="verified_document",
        ),
    )


class AcquisitionJob(Base):
    __tablename__ = "acquisition_jobs"

    acquisition_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    creator: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    request_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("runs.run_id"), nullable=False, unique=True
    )
    intent: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source_policy: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    issuer_record: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    stage: Mapped[str] = mapped_column(sa.Text, nullable=False, server_default="accepted")
    reason: Mapped[str | None] = mapped_column(sa.Text)
    version: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default="1")
    discovery: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    confirmation: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    binding_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("report_document_bindings.binding_id")
    )
    ingest_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("ingest_jobs.job_id")
    )
    handoff_history: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")
    )
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("documents.doc_id")
    )
    access_granted: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )

    __table_args__ = (
        sa.UniqueConstraint("creator", "request_id"),
        sa.CheckConstraint("version > 0", name="positive_version"),
        sa.CheckConstraint(
            "NOT access_granted OR (binding_id IS NOT NULL AND stage = 'completed')",
            name="published_binding",
        ),
    )

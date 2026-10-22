"""ADR-0061 报告授权、不可变签核与逐治理调用的授权绑定。"""

from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReportAuthority(Base):
    __tablename__ = "report_authorities"
    report_key: Mapped[str] = mapped_column(sa.Text, primary_key=True)
    source_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("diligence_publications.run_id"), unique=True
    )
    artifact_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    published_sha256: Mapped[str] = mapped_column(sa.Text)
    version: Mapped[int] = mapped_column(sa.Integer, default=0, server_default="0")
    decision_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["source_run_id", "artifact_id", "published_sha256"],
            [
                "diligence_artifacts.run_id",
                "diligence_artifacts.artifact_id",
                "diligence_artifacts.sha256",
            ],
            name="fk_report_authorities_artifact",
        ),
        sa.ForeignKeyConstraint(
            ["report_key", "decision_id"],
            ["report_signoffs.report_key", "report_signoffs.decision_id"],
            name="fk_report_authorities_decision",
            use_alter=True,
        ),
        sa.CheckConstraint("version >= 0", name="version_nonnegative"),
        sa.CheckConstraint("published_sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
    )


class ReportGrant(Base):
    __tablename__ = "report_grants"
    report_key: Mapped[str] = mapped_column(
        sa.Text, sa.ForeignKey("report_authorities.report_key"), primary_key=True
    )
    principal_id: Mapped[str] = mapped_column(
        sa.Text, sa.ForeignKey("governance_principals.principal_id"), primary_key=True
    )
    rights: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    version: Mapped[int] = mapped_column(sa.Integer, default=1, server_default="1")
    __table_args__ = (
        sa.CheckConstraint("version >= 1", name="version_positive"),
        sa.CheckConstraint(
            'jsonb_typeof(rights) = \'array\' AND rights <@ \'["read","signoff","export"]\'::jsonb',
            name="rights_allowed",
        ),
    )


class ReportSignoff(Base):
    __tablename__ = "report_signoffs"
    decision_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    report_key: Mapped[str] = mapped_column(sa.Text, sa.ForeignKey("report_authorities.report_key"))
    version: Mapped[int] = mapped_column(sa.Integer)
    actor_id: Mapped[str] = mapped_column(
        sa.Text, sa.ForeignKey("governance_principals.principal_id")
    )
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    request_sha256: Mapped[str] = mapped_column(sa.Text)
    decision: Mapped[str] = mapped_column(sa.Text)
    reason: Mapped[str] = mapped_column(sa.Text)
    actor_authorization_version: Mapped[int] = mapped_column(sa.Integer)
    grant_version: Mapped[int] = mapped_column(sa.Integer)
    policy_version: Mapped[str] = mapped_column(sa.Text)
    bytes_sha256: Mapped[str] = mapped_column(sa.Text)
    serialization_version: Mapped[str] = mapped_column(sa.Text)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now()
    )
    __table_args__ = (
        sa.UniqueConstraint("report_key", "version"),
        sa.UniqueConstraint("report_key", "decision_id"),
        sa.UniqueConstraint("actor_id", "request_id"),
        sa.CheckConstraint("version >= 1", name="version_positive"),
        sa.CheckConstraint("decision IN ('approve','reject','withdraw')", name="decision_allowed"),
    )


class ReportCallBinding(Base):
    __tablename__ = "report_call_bindings"
    call_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("tool_calls.call_id"), primary_key=True
    )
    report_key: Mapped[str] = mapped_column(sa.Text, sa.ForeignKey("report_authorities.report_key"))
    signoff_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    signoff_version: Mapped[int] = mapped_column(sa.Integer)
    requester_grant_version: Mapped[int] = mapped_column(sa.Integer)
    approver_id: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    approver_grant_version: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ["report_key", "signoff_id"],
            ["report_signoffs.report_key", "report_signoffs.decision_id"],
            name="fk_report_call_bindings_signoff",
        ),
    )

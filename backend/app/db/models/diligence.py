"""P5 业务存储：run 内复合外键、不可变内容、创建去重及最终发布指针。"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

MAX_CONTENT_BYTES = 1048576


def content_checks() -> tuple[CheckConstraint, ...]:
    return (
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint("byte_size > 0 AND byte_size <= 1048576", name="content_size"),
        CheckConstraint(
            "jsonb_typeof(payload)='object' AND octet_length(payload::text) <= 1048576",
            name="content_object",
        ),
    )


class Content:
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)


class RunContent(Content):
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True
    )


class DiligenceInput(Content, Base):
    __tablename__ = "diligence_inputs"
    sha256: Mapped[str] = mapped_column(Text, primary_key=True)
    prepared_by: Mapped[str] = mapped_column(Text, nullable=False)
    __table_args__ = content_checks()


class DiligenceInputGrant(Base):
    """当前主体对已登记输入的创建授权及服务端预算天花板。

    输入本身是不可变内容；这里只追加“谁可以据此创建 run、最多能申请多少预算”。
    没有授权行时 fail-closed，不能仅凭知道 `input_sha256` 创建。
    """

    __tablename__ = "diligence_input_grants"
    input_sha256: Mapped[str] = mapped_column(
        Text,
        ForeignKey("diligence_inputs.sha256", ondelete="CASCADE"),
        primary_key=True,
    )
    principal_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("governance_principals.principal_id", ondelete="CASCADE"),
        primary_key=True,
    )
    budget_limits: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    granted_by: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    __table_args__ = (
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint(
            "jsonb_typeof(budget_limits) = 'object' "
            "AND budget_limits ? 'tokens' AND budget_limits ? 'tool_calls' "
            "AND budget_limits ? 'replans'",
            name="budget_dimensions",
        ),
        CheckConstraint(
            "jsonb_typeof(budget_limits->'tokens') = 'string' "
            "AND jsonb_typeof(budget_limits->'tool_calls') = 'string' "
            "AND jsonb_typeof(budget_limits->'replans') = 'string' "
            "AND budget_limits->>'tokens' ~ '^[0-9]+$' "
            "AND budget_limits->>'tool_calls' ~ '^[0-9]+$' "
            "AND budget_limits->>'replans' ~ '^[0-9]+$'",
            name="budget_values",
        ),
    )


class DiligenceCreateRequest(Base):
    __tablename__ = "diligence_create_requests"
    namespace: Mapped[str] = mapped_column(Text, primary_key=True)
    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    request_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id"), unique=True, nullable=False
    )
    __table_args__ = (
        CheckConstraint("request_sha256 ~ '^[0-9a-f]{64}$'", name="request_sha256_format"),
    )


class DiligenceArtifact(RunContent, Base):
    __tablename__ = "diligence_artifacts"
    artifact_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    business_key: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    step_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    __table_args__ = (
        *content_checks(),
        UniqueConstraint("run_id", "business_key"),
        UniqueConstraint("run_id", "artifact_id", "sha256"),
        ForeignKeyConstraint(
            ["run_id", "step_id"],
            ["run_steps.run_id", "run_steps.step_id"],
            name="fk_diligence_artifacts_step",
        ),
    )


class DiligenceBinding(Base):
    __tablename__ = "diligence_bindings"
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    step_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    artifact_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "step_id"],
            ["run_steps.run_id", "run_steps.step_id"],
            name="fk_diligence_bindings_step",
        ),
        ForeignKeyConstraint(
            ["run_id", "artifact_id", "sha256"],
            [
                "diligence_artifacts.run_id",
                "diligence_artifacts.artifact_id",
                "diligence_artifacts.sha256",
            ],
            name="fk_diligence_bindings_artifact",
        ),
    )


class DiligenceHypothesis(RunContent, Base):
    __tablename__ = "hypotheses"
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_revision: Mapped[int | None] = mapped_column(Integer)
    __table_args__ = (
        *content_checks(),
        CheckConstraint("revision > 0", name="revision_positive"),
        CheckConstraint(
            "(revision=1 AND parent_revision IS NULL) OR "
            "(revision>1 AND parent_revision IS NOT NULL AND parent_revision=revision-1)",
            name="parent_revision_chain",
        ),
        ForeignKeyConstraint(
            ["run_id", "hypothesis_id", "parent_revision"],
            ["hypotheses.run_id", "hypotheses.hypothesis_id", "hypotheses.revision"],
            name="fk_hypotheses_parent",
        ),
    )


class DiligenceCitation(RunContent, Base):
    __tablename__ = "citations"
    citation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    __table_args__ = content_checks()


class DiligenceEvidence(RunContent, Base):
    __tablename__ = "evidence"
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    evidence_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    __table_args__ = (
        *content_checks(),
        ForeignKeyConstraint(
            ["run_id", "hypothesis_id", "revision"],
            ["hypotheses.run_id", "hypotheses.hypothesis_id", "hypotheses.revision"],
            name="fk_evidence_hypothesis",
        ),
    )


class DiligenceFinding(RunContent, Base):
    __tablename__ = "findings"
    finding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    hypothesis_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    __table_args__ = (
        *content_checks(),
        ForeignKeyConstraint(
            ["run_id", "hypothesis_id", "hypothesis_revision"],
            ["hypotheses.run_id", "hypotheses.hypothesis_id", "hypotheses.revision"],
            name="fk_findings_hypothesis",
        ),
    )


class DiligenceFindingCitation(Base):
    __tablename__ = "finding_citations"
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    finding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    citation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "finding_id"],
            ["findings.run_id", "findings.finding_id"],
            name="fk_finding_citations_finding",
        ),
        ForeignKeyConstraint(
            ["run_id", "citation_id"],
            ["citations.run_id", "citations.citation_id"],
            name="fk_finding_citations_citation",
        ),
    )


class DiligenceEvidenceCitation(Base):
    __tablename__ = "evidence_citations"
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    evidence_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    citation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "hypothesis_id", "revision", "evidence_id"],
            [
                "evidence.run_id",
                "evidence.hypothesis_id",
                "evidence.revision",
                "evidence.evidence_id",
            ],
            name="fk_evidence_citations_evidence",
        ),
        ForeignKeyConstraint(
            ["run_id", "citation_id"],
            ["citations.run_id", "citations.citation_id"],
            name="fk_evidence_citations_citation",
        ),
    )


class DiligencePublication(Base):
    __tablename__ = "diligence_publications"
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    artifact_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    event_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "artifact_id", "sha256"],
            [
                "diligence_artifacts.run_id",
                "diligence_artifacts.artifact_id",
                "diligence_artifacts.sha256",
            ],
            name="fk_diligence_publications_artifact",
        ),
        ForeignKeyConstraint(
            ["run_id", "event_id"],
            ["run_events.run_id", "run_events.event_id"],
            name="fk_diligence_publications_event",
        ),
    )

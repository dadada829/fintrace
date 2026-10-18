"""P4-B 的业务进度、不可变计划修订与模板；动作仍以 run_steps 为准。"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RunWorkflow(Base):
    __tablename__ = "run_workflows"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True
    )
    phase: Mapped[str] = mapped_column(Text, nullable=False)
    current_state_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    active_plan_revision: Mapped[int | None] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    block_reason: Mapped[str | None] = mapped_column(Text)
    termination_reason: Mapped[str | None] = mapped_column(Text)
    resume_phase: Mapped[str | None] = mapped_column(Text)
    progress_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    resume_requests: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "current_state_id"],
            ["run_states.run_id", "run_states.state_id"],
            use_alter=True,
            name="fk_run_workflows_current_state",
        ),
        ForeignKeyConstraint(
            ["run_id", "active_plan_revision"],
            ["run_plan_revisions.run_id", "run_plan_revisions.revision"],
            use_alter=True,
            name="fk_run_workflows_active_plan",
        ),
        CheckConstraint("version >= 0", name="version_nonneg"),
    )


class RunPlanRevision(Base):
    __tablename__ = "run_plan_revisions"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_revision: Mapped[int | None] = mapped_column(Integer)
    plan: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    plan_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    patch_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    replan_action_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))

    __table_args__ = (
        CheckConstraint("revision >= 1", name="revision_positive"),
        ForeignKeyConstraint(
            ["run_id", "replan_action_id"],
            ["run_steps.run_id", "run_steps.step_id"],
            name="fk_run_plan_revisions_action",
        ),
        ForeignKeyConstraint(
            ["run_id", "parent_revision"],
            ["run_plan_revisions.run_id", "run_plan_revisions.revision"],
            name="fk_run_plan_revisions_parent",
        ),
    )


class RunState(Base):
    __tablename__ = "run_states"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("runs.run_id", ondelete="CASCADE"), primary_key=True
    )
    state_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="pending", server_default=text("'pending'")
    )
    inner_phase: Mapped[str] = mapped_column(Text, nullable=False)
    group_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    group_manifest: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    completed_groups: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    merged: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    assessment: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    approval_grant: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"

    template_id: Mapped[str] = mapped_column(Text, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    __table_args__ = (
        CheckConstraint("version >= 1", name="version_positive"),
        Index(
            "uq_prompt_templates_active",
            "template_id",
            unique=True,
            postgresql_where=text("active"),
        ),
    )

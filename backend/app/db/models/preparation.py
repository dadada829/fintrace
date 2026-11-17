"""准备领域的任务、不可变修订、事件和稳定启动意图。"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Preparation(Base):
    __tablename__ = "diligence_preparations"

    preparation_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    owner: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    product_principal: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    request_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    intent_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    intent: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    frozen: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(sa.Text, nullable=False, default="pending")
    revision: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    generation: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    checkpoint: Mapped[str] = mapped_column(sa.Text, nullable=False, default="accepted")
    attempts: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    lease_until: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    next_attempt_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )
    deadline: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )
    __table_args__ = (
        sa.UniqueConstraint("owner", "request_id"),
        sa.CheckConstraint(
            "status IN ('pending','running','waiting_dependency',"
            "'waiting_review','ready','failed')",
            name="preparation_status",
        ),
        sa.CheckConstraint(
            "revision > 0 AND generation >= 0 AND attempts >= 0", name="preparation_counters"
        ),
        sa.Index("ix_preparation_recovery", "status", "next_attempt_at", "lease_until"),
    )


class PreparationRevision(Base):
    __tablename__ = "diligence_preparation_revisions"
    preparation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        sa.ForeignKey(
            "diligence_preparations.preparation_id",
            name="fk_diligence_prep_revisions_preparations",
        ),
        primary_key=True,
    )
    revision: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


class PreparationEvent(Base):
    __tablename__ = "diligence_preparation_events"
    preparation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        sa.ForeignKey(
            "diligence_preparations.preparation_id",
            name="fk_diligence_prep_events_preparations",
        ),
        primary_key=True,
    )
    sequence: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


class PreparationLaunch(Base):
    __tablename__ = "diligence_preparation_launches"
    preparation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        sa.ForeignKey(
            "diligence_preparations.preparation_id",
            name="fk_diligence_prep_launches_preparations",
        ),
        primary_key=True,
    )
    revision: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    request_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False, unique=True)
    budget_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    budget: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    input_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    run_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), sa.ForeignKey("runs.run_id"))

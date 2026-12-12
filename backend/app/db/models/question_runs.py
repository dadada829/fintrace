"""Product authority and idempotency for annual-report question Runs."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, String, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AnnualQuestionRequest(Base):
    __tablename__ = "annual_question_requests"
    __table_args__ = (CheckConstraint("control_version >= 0", name="question_control_version"),)

    principal_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_id: Mapped[UUID] = mapped_column(primary_key=True)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("runs.run_id"), nullable=False, unique=True)
    source: Mapped[dict[str, Any] | list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    parsed: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paused: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    control_version: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    conversation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("conversation_sessions.session_id", ondelete="SET NULL"), nullable=True
    )

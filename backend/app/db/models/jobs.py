"""摄取任务状态（P1 的进度 / SSE / 中断续跑）。

与 L1 五张表的关系：`documents` 是**不可变的原始层**，本表是**高频可变的编排状态**；
失败重试产生新 job；进程中断恢复沿用 job 并增加 attempt，保留各次运行事件。
决策与取舍见 [ADR-0015](../../../docs/adr/0015-ingest-job-state-table.md)。

`progress` 用 jsonb 存各阶段水位（如 `{"pages": {"processed": 93, "total": 93}}`）：
阶段形状会随 P3/P5 变，每加一段写一次迁移不划算，而任务表不需要按 `progress` 查询。
代价是它没有 schema 约束 —— 由应用层保证，键名约定：

```text
progress[stage] = {"processed": int, "total": int}
stage ∈ {pages, tables, chunk, embed}；warnings 为显式解析/OCR 提示
```

**续跑的水位语义（容易误解，必须写在这里）**：`parse` 阶段不支持"半份文档"续跑
（L1 一次写入、不可变），它的 `processed` 只用于展示；真正的断点在 `chunk` / `embed`，
以已落库的记录数为准。见 ADR-0015 的"理由 3"。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_column


class JobStatus(StrEnum):
    """任务状态机。

    `pending → running → succeeded | failed | canceled`；`failed` / `canceled`
    之后可以重试（`attempt` +1，不允许原地复活，避免"这个任务到底成功没有"说不清）。
    """

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"


class JobStage(StrEnum):
    """摄取阶段 —— 对应 ROADMAP 的"页 / 表 / 切片 / embedding 四段进度"。

    页与表都属于 `parse`（一次解析同时产出两者），所以阶段是三个：
    `parse`（页+表）→ `chunk`（切片）→ `embed`（向量化）。
    """

    PARSE = "parse"
    CHUNK = "chunk"
    EMBED = "embed"


class ProcessingPolicy(StrEnum):
    UPLOAD = "upload"
    PARSE_ONLY = "parse_only"


class IngestJob(Base):
    """一次摄取任务。"""

    __tablename__ = "ingest_jobs"

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )
    file_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="任务的幂等键（与 documents.file_hash 同源）",
    )
    doc_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.doc_id", ondelete="CASCADE"),
        nullable=True,
        comment="落库后回填；解析完成前 document 还不存在",
    )
    status: Mapped[JobStatus] = mapped_column(
        enum_column(JobStatus, "job_status"),
        nullable=False,
        server_default=sa.text("'pending'"),
    )
    stage: Mapped[JobStage] = mapped_column(
        enum_column(JobStage, "job_stage"),
        nullable=False,
        server_default=sa.text("'parse'"),
        comment="当前阶段",
    )
    progress: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=sa.text("'{}'::jsonb"),
        comment='各阶段水位，如 {"parse": {"processed": 93, "total": 93}}',
    )
    attempt: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("1"), comment="重试时 +1"
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    filename: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    embed_requested: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=sa.text("false")
    )
    processing_policy: Mapped[ProcessingPolicy] = mapped_column(
        enum_column(ProcessingPolicy, "ingest_processing_policy"),
        nullable=False,
        server_default=sa.text("'upload'"),
    )
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.doc_id"), nullable=True
    )
    event_seq: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    trace_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    owner_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "processing_policy != 'parse_only' OR NOT embed_requested", name="parse_only_no_embed"
        ),
        # 同一份文件同时只允许一个未结束的任务（幂等/续跑的基础）。
        # 条件用字面量写：索引条件的枚举值必须与 JobStatus 的 value 一致 ——
        # 改成别的值时要同步改这里（DB 侧的 CHECK 用的是同一个枚举，两边会一起被测试盯住）。
        Index(
            "uq_ingest_jobs_active_file_hash",
            "file_hash",
            unique=True,
            postgresql_where=sa.text("status IN ('pending', 'running')"),
        ),
        Index("ix_ingest_jobs_status_created_at", "status", "created_at"),
    )


class IngestEvent(Base):
    """摄取进度的持久事件；序号仅在一个 job 内递增，与任务状态同事务写入。"""

    __tablename__ = "ingest_events"

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ingest_jobs.job_id", ondelete="CASCADE"), primary_key=True
    )
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


__all__ = ["IngestEvent", "IngestJob", "JobStage", "JobStatus", "ProcessingPolicy"]

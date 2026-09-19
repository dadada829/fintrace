"""P1：摄取任务状态表 `ingest_jobs`（进度 / SSE / 中断续跑）。

决策与取舍见 [ADR-0015](../../../docs/adr/0015-ingest-job-state-table.md)。
三点与 ORM（`app/db/models/jobs.py`）必须一致、也刻意不 import 它的地方：

1. **枚举列用 VARCHAR + CHECK**（`native_enum=False` + `create_constraint=True`），
   与 L1 五张表一致 —— 原生 ENUM 加成员要 `ALTER TYPE ... ADD VALUE`。
2. **部分唯一索引** `uq_ingest_jobs_active_file_hash`：`(file_hash) WHERE status IN
   ('pending','running')` —— 同一份文件同时只允许一个未结束的任务。
   索引条件里的枚举值是字面量，改状态机时要同步改（与 ORM 侧的 `postgresql_where` 对应）。
3. **`progress` 是 jsonb**：阶段形状会随 P3/P5 变，不为此写迁移；
   键名约定（`progress[stage] = {processed, total}`）由应用层保证。

`downgrade` 会删掉这张表（含任务记录）。任务记录是运维状态而非事实数据，
`documents` 与 L1 表不受影响（外键在 `doc_id` 上，且方向是 job → document）。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260919_2100_p1_ingest_jobs"
down_revision: str | None = "20260919_1930_p1_l1_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enum(name: str, *values: str) -> sa.Enum:
    """VARCHAR + CHECK 形式的枚举列（与 ORM 侧 `enum_column` 等价）。"""
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def upgrade() -> None:
    op.create_table(
        "ingest_jobs",
        sa.Column(
            "job_id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "file_hash",
            sa.String(length=64),
            nullable=False,
            comment="任务的幂等键（与 documents.file_hash 同源）",
        ),
        sa.Column(
            "doc_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="落库后回填；解析完成前 document 还不存在",
        ),
        sa.Column(
            "status",
            _enum("job_status", "pending", "running", "succeeded", "failed", "canceled"),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "stage",
            _enum("job_stage", "parse", "chunk", "embed"),
            nullable=False,
            server_default=sa.text("'parse'"),
            comment="当前阶段",
        ),
        sa.Column(
            "progress",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment='各阶段水位，如 {"parse": {"processed": 93, "total": 93}}',
        ),
        sa.Column(
            "attempt",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
            comment="重试时 +1",
        ),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["doc_id"], ["documents.doc_id"], name="fk_ingest_jobs_doc_id_documents", ondelete="CASCADE"
        ),
    )
    op.create_index(
        "uq_ingest_jobs_active_file_hash",
        "ingest_jobs",
        ["file_hash"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'running')"),
    )
    op.create_index(
        "ix_ingest_jobs_status_created_at", "ingest_jobs", ["status", "created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_ingest_jobs_status_created_at", table_name="ingest_jobs")
    op.drop_index("uq_ingest_jobs_active_file_hash", table_name="ingest_jobs")
    op.drop_table("ingest_jobs")

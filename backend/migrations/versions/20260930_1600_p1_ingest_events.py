"""P1：持久上传输入、摄取进度事件和显式 OCR 来源。"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260930_1600_p1_ingest_events"
down_revision: str | None = "eaf5d156c274"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _replace_check(table: str, name: str, column: str, values: tuple[str, ...]) -> None:
    op.drop_constraint(name, table, type_="check")
    options = ", ".join(repr(value) for value in values)
    op.create_check_constraint(name, table, f"{column} IN ({options})")


def upgrade() -> None:
    for column in (
        sa.Column("filename", sa.String(300), nullable=True),
        sa.Column("source_data", sa.LargeBinary(), nullable=True),
        sa.Column("embed_requested", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("event_seq", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("owner_token", sa.String(36), nullable=True),
    ):
        op.add_column("ingest_jobs", column)
    op.create_table(
        "ingest_events",
        sa.Column("job_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["ingest_jobs.job_id"],
            ondelete="CASCADE",
            name="fk_ingest_events_job_id_ingest_jobs",
        ),
    )
    _replace_check(
        "documents",
        "source_kind",
        "source_kind",
        ("html_filing", "native_pdf", "unknown", "scanned_pdf"),
    )
    for table in ("documents", "tables"):
        _replace_check(
            table, "extractor", "extractor", ("html_table", "pdf_lines", "pdf_text", "rapidocr")
        )


def downgrade() -> None:
    # 扫描件已有 L1 数据时必须先迁移或备份，不能悄悄改写其来源来满足旧 CHECK。
    _replace_check(
        "documents", "source_kind", "source_kind", ("html_filing", "native_pdf", "unknown")
    )
    for table in ("documents", "tables"):
        _replace_check(table, "extractor", "extractor", ("html_table", "pdf_lines", "pdf_text"))
    op.drop_table("ingest_events")
    for column in (
        "owner_token",
        "trace_id",
        "event_seq",
        "embed_requested",
        "source_data",
        "filename",
    ):
        op.drop_column("ingest_jobs", column)

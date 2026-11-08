"""ADR-0072: persist per-job processing and document revision context."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261108_2000_ingest_policy"
down_revision = "20261108_1800_esef_text_source"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ingest_jobs",
        sa.Column("processing_policy", sa.String(32), nullable=False, server_default="upload"),
    )
    op.create_check_constraint(
        "ingest_processing_policy", "ingest_jobs", "processing_policy IN ('upload', 'parse_only')"
    )
    op.create_check_constraint(
        "parse_only_no_embed",
        "ingest_jobs",
        "processing_policy != 'parse_only' OR NOT embed_requested",
    )
    op.add_column("ingest_jobs", sa.Column("supersedes_id", postgresql.UUID(as_uuid=True)))
    op.create_foreign_key(
        "fk_ingest_jobs_supersedes_id_documents",
        "ingest_jobs",
        "documents",
        ["supersedes_id"],
        ["doc_id"],
    )


def downgrade() -> None:
    retained_context = op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM ingest_jobs "
            "WHERE processing_policy != 'upload' OR supersedes_id IS NOT NULL)"
        )
    )
    if retained_context:
        raise RuntimeError("已有摄取任务保存获取处理策略或版本上下文，不能删除其持久契约")
    op.drop_constraint("fk_ingest_jobs_supersedes_id_documents", "ingest_jobs", type_="foreignkey")
    op.drop_column("ingest_jobs", "supersedes_id")
    op.drop_constraint("parse_only_no_embed", "ingest_jobs", type_="check")
    op.drop_constraint("ingest_processing_policy", "ingest_jobs", type_="check")
    op.drop_column("ingest_jobs", "processing_policy")

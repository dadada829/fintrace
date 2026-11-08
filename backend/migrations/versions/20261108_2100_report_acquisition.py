"""ADR-0072: acquisition intent, disclosure observations and durable P1 handoff."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "20261108_2100_acquisition"
down_revision = "20261108_2000_ingest_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_runs_goal_by_kind"), "runs", type_="check")
    op.create_check_constraint(
        "goal_by_kind",
        "runs",
        "(kind IN ('linear_audit', 'governed_tools', 'report_acquisition') AND goal IS NULL "
        "AND goal_locked_at IS NULL AND goal_sha256 IS NULL) OR "
        "(kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')",
    )
    op.drop_constraint(op.f("ck_runs_principal_requires_governance"), "runs", type_="check")
    op.create_check_constraint(
        "principal_requires_governance",
        "runs",
        "principal_id IS NULL OR kind = 'governed_tools' OR "
        "(kind = 'report_acquisition' AND "
        "coalesce(execution_config->>'execution_profile', '') = 'acquisition-v1') OR "
        "(kind = 'due_diligence' AND "
        "coalesce(jsonb_typeof(execution_config->'workflow_governance'), '') = 'object')",
    )
    op.create_table(
        "report_disclosures",
        sa.Column("disclosure_id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_id", sa.Text, nullable=False),
        sa.Column("candidate_id", sa.Text, nullable=False),
        sa.Column("attachment_id", sa.Text, nullable=False),
        sa.Column("source_record_sha256", sa.String(64), nullable=False),
        sa.Column("candidate", pg.JSONB, nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_id", "candidate_id", "attachment_id", "source_record_sha256"),
    )
    op.create_table(
        "report_document_bindings",
        sa.Column("binding_id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "disclosure_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("report_disclosures.disclosure_id"),
            nullable=False,
        ),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("byte_count", sa.BigInteger, nullable=False),
        sa.Column("download_receipt", pg.JSONB, nullable=False),
        sa.Column("doc_id", pg.UUID(as_uuid=True), sa.ForeignKey("documents.doc_id")),
        sa.Column("status", sa.Text, nullable=False, server_default="bytes_verified"),
        sa.Column(
            "parser_identity", pg.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("verification", pg.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.CheckConstraint("byte_count > 0", name="positive_byte_count"),
        sa.CheckConstraint(
            "status IN ('bytes_verified', 'content_verified', 'rejected')", name="binding_status"
        ),
        sa.CheckConstraint(
            "status != 'content_verified' OR (doc_id IS NOT NULL AND verification != '{}'::jsonb)",
            name="verified_document",
        ),
    )
    op.create_table(
        "acquisition_jobs",
        sa.Column("acquisition_id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("creator", sa.String(128), nullable=False),
        sa.Column("request_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("run_id", pg.UUID(as_uuid=True), sa.ForeignKey("runs.run_id"), nullable=False),
        sa.Column("intent", pg.JSONB, nullable=False),
        sa.Column("source_policy", pg.JSONB, nullable=False),
        sa.Column("issuer_record", pg.JSONB, nullable=False),
        sa.Column("stage", sa.Text, nullable=False, server_default="accepted"),
        sa.Column("reason", sa.Text),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("discovery", pg.JSONB),
        sa.Column(
            "binding_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("report_document_bindings.binding_id"),
        ),
        sa.Column("ingest_job_id", pg.UUID(as_uuid=True), sa.ForeignKey("ingest_jobs.job_id")),
        sa.Column(
            "handoff_history", pg.JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("supersedes_id", pg.UUID(as_uuid=True), sa.ForeignKey("documents.doc_id")),
        sa.Column("access_granted", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("creator", "request_id"),
        sa.UniqueConstraint("run_id"),
        sa.CheckConstraint("version > 0", name="positive_version"),
        sa.CheckConstraint(
            "NOT access_granted OR (binding_id IS NOT NULL AND stage = 'completed')",
            name="published_binding",
        ),
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM acquisition_jobs) OR "
            "EXISTS (SELECT 1 FROM runs WHERE kind = 'report_acquisition')"
        )
    ):
        raise RuntimeError("获取任务及来源交接记录已存在，不能删除持久契约")
    op.drop_table("acquisition_jobs")
    op.drop_table("report_document_bindings")
    op.drop_table("report_disclosures")
    op.drop_constraint(op.f("ck_runs_principal_requires_governance"), "runs", type_="check")
    op.create_check_constraint(
        "principal_requires_governance",
        "runs",
        "principal_id IS NULL OR kind = 'governed_tools' OR "
        "(kind = 'due_diligence' AND "
        "coalesce(jsonb_typeof(execution_config->'workflow_governance'), '') = 'object')",
    )
    op.drop_constraint(op.f("ck_runs_goal_by_kind"), "runs", type_="check")
    op.create_check_constraint(
        "goal_by_kind",
        "runs",
        "(kind IN ('linear_audit', 'governed_tools') AND goal IS NULL "
        "AND goal_locked_at IS NULL AND goal_sha256 IS NULL) OR "
        "(kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')",
    )

"""ADR-0075 opt-in product question Run and request identity."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "20261201_1930_question_run"
down_revision = "20261125_1000_chunk_hashes"
branch_labels = None
depends_on = None


def _kind_constraint(*, enabled: bool) -> None:
    kinds = "'linear_audit', 'governed_tools', 'report_acquisition'"
    if enabled:
        kinds += ", 'annual_report_question'"
    op.drop_constraint(op.f("ck_runs_goal_by_kind"), "runs", type_="check")
    op.create_check_constraint(
        "goal_by_kind",
        "runs",
        f"(kind IN ({kinds}) AND goal IS NULL "
        "AND goal_locked_at IS NULL AND goal_sha256 IS NULL) "
        "OR (kind = 'due_diligence' AND goal IS NOT NULL AND jsonb_typeof(goal) = 'object')",
    )


def upgrade() -> None:
    _kind_constraint(enabled=True)
    op.create_table(
        "annual_question_requests",
        sa.Column("principal_id", sa.String(128), primary_key=True),
        sa.Column("request_id", sa.Uuid(), primary_key=True),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("runs.run_id"), nullable=False, unique=True),
        sa.Column("source", pg.JSONB, nullable=False),
        sa.Column("parsed", pg.JSONB, nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    # The older kind constraint prevents downgrading while any question Run exists.
    _kind_constraint(enabled=False)
    op.drop_table("annual_question_requests")

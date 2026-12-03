"""ADR-0075 persist pause state and optimistic command version on the request."""

import sqlalchemy as sa
from alembic import op

revision = "20261201_2030_question_control"
down_revision = "20261201_1930_question_run"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "annual_question_requests",
        sa.Column("paused", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "annual_question_requests",
        sa.Column("control_version", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.create_check_constraint(
        "question_control_version", "annual_question_requests", "control_version >= 0"
    )


def downgrade() -> None:
    # Preserve the gate and the relationship between command receipts and their version.
    op.execute("LOCK TABLE annual_question_requests IN ACCESS EXCLUSIVE MODE")
    controlled = op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM annual_question_requests WHERE control_version > 0)")
    )
    if controlled:
        raise RuntimeError("存在问题任务控制回执，不能直接降级")
    op.drop_constraint(
        op.f("ck_annual_question_requests_question_control_version"),
        "annual_question_requests",
        type_="check",
    )
    op.drop_column("annual_question_requests", "control_version")
    op.drop_column("annual_question_requests", "paused")

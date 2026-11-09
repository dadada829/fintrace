"""ADR-0072: retain an operator's version choice without rewriting source evidence."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "20261109_1200_acq_confirmation"
down_revision = "20261108_2100_acquisition"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("acquisition_jobs", sa.Column("confirmation", pg.JSONB, nullable=True))


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS(SELECT 1 FROM acquisition_jobs WHERE confirmation IS NOT NULL)")
    ):
        raise RuntimeError("已有获取确认记录，不能删除持久证据")
    op.drop_column("acquisition_jobs", "confirmation")

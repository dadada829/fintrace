"""ADR-0079 attach the original question Run to its product conversation."""

import sqlalchemy as sa
from alembic import op

revision = "20261201_2100_question_link"
down_revision = "20261201_2030_question_control"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("annual_question_requests", sa.Column("conversation_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_annual_question_requests_conversation_id_conversation_sessions"),
        "annual_question_requests",
        "conversation_sessions",
        ["conversation_id"],
        ["session_id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    # Keep the context gate while any saved association requires it.
    op.execute("LOCK TABLE annual_question_requests IN ACCESS EXCLUSIVE MODE")
    linked = op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM annual_question_requests "
            "WHERE conversation_id IS NOT NULL)"
        )
    )
    if linked:
        raise RuntimeError("存在会话任务关联，不能直接降级")
    op.drop_constraint(
        op.f("fk_annual_question_requests_conversation_id_conversation_sessions"),
        "annual_question_requests",
        type_="foreignkey",
    )
    op.drop_column("annual_question_requests", "conversation_id")

"""Isolated M4 schema candidate. One typed preference and two revision counters."""

import sqlalchemy as sa
from alembic import op


def upgrade() -> None:
    op.create_table(
        "user_memories",
        sa.Column("principal_id", sa.String(128), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("settings_revision", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("preferred_scope", sa.String(16)),
        sa.Column("scope_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("scope_revision", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("scope_confirmed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "settings_revision>=0 AND scope_revision>=0", name="user_memory_revisions"
        ),
        sa.CheckConstraint(
            "(preferred_scope IS NULL AND scope_confirmed_at IS NULL AND NOT scope_active) OR "
            "(preferred_scope IS NOT NULL AND preferred_scope IN ('parent','consolidated') "
            "AND scope_confirmed_at IS NOT NULL AND scope_revision>0)",
            name="user_memory_confirmed_scope",
        ),
    )


def downgrade() -> None:
    op.drop_table("user_memories")

"""Add the L2 episode projection and its transactional index revision."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "20261202_1910_memory_episode"
down_revision = "20261202_1900_memory_focus"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "memory_episodes",
        sa.Column("episode_id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("memory_epoch", sa.Integer(), nullable=False),
        sa.Column("source_seq", sa.Integer(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("topic", sa.String(32), nullable=False),
        sa.Column("metric_code", sa.String(128)),
        sa.Column("intent", sa.String(32), nullable=False),
        sa.Column("period", JSONB(), nullable=False),
        sa.Column("evidence_refs", JSONB(), nullable=False),
        sa.Column("dependencies", JSONB(), nullable=False),
        sa.Column("terms", sa.ARRAY(sa.Text()), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="valid"),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("pending_index_revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("status IN ('valid', 'invalidated')", name="episode_status"),
        sa.CheckConstraint(
            "revision > 0 AND pending_index_revision = revision", name="episode_revision"
        ),
        sa.CheckConstraint("cardinality(terms) > 0", name="episode_terms"),
        sa.CheckConstraint(
            "CASE WHEN jsonb_typeof(dependencies) = 'array' "
            "AND jsonb_typeof(evidence_refs) = 'array' "
            "THEN jsonb_array_length(dependencies) > 0 AND jsonb_array_length(evidence_refs) > 0 "
            "ELSE false END",
            name="episode_evidence",
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "memory_epoch", "source_seq"],
            [
                "conversation_turns.session_id",
                "conversation_turns.memory_epoch",
                "conversation_turns.seq",
            ],
            name="fk_episode_source_turn",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("session_id", "source_seq", name="uq_episode_source_turn"),
    )
    op.create_index("ix_episode_session_epoch", "memory_episodes", ["session_id", "memory_epoch"])


def downgrade() -> None:
    op.drop_table("memory_episodes")

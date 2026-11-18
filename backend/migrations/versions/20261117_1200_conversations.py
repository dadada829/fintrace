"""ADR-0077 durable conversations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261117_1200_conversations"
down_revision = "20261116_1200_preparations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_sessions",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("principal_id", sa.Text(), nullable=False),
        sa.Column("title", sa.String(length=120), server_default="新会话", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("selected_doc_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("scope_revision", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "context",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("context_schema_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("context_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_turn_seq", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_admitted_turn_seq", sa.Integer(), server_default="0", nullable=False),
        sa.Column("active_turn_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status = 'deleted') = (deleted_at IS NOT NULL)",
            name=op.f("ck_conversation_sessions_deleted_status"),
        ),
        sa.CheckConstraint(
            "status <> 'deleted' OR active_turn_id IS NULL",
            name=op.f("ck_conversation_sessions_deleted_without_active_turn"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'deleted')",
            name=op.f("ck_conversation_sessions_conversation_status"),
        ),
        sa.CheckConstraint(
            "cardinality(selected_doc_ids) > 0",
            name=op.f("ck_conversation_sessions_nonempty_scope"),
        ),
        sa.CheckConstraint(
            "scope_revision >= 0 AND context_version >= 0 "
            "AND last_turn_seq BETWEEN 0 AND last_admitted_turn_seq",
            name=op.f("ck_conversation_sessions_nonnegative_revision"),
        ),
        sa.PrimaryKeyConstraint("session_id", name=op.f("pk_conversation_sessions")),
    )
    op.create_index(
        "ix_conversation_sessions_owner_cursor",
        "conversation_sessions",
        ["principal_id", "session_id"],
        unique=False,
    )
    op.create_table(
        "conversation_turns",
        sa.Column("turn_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("client_request_id", sa.Uuid(), nullable=False),
        sa.Column("request_sha256", sa.String(length=64), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column(
            "clarification",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("context_version_used", sa.Integer(), nullable=False),
        sa.Column("scope_revision_used", sa.Integer(), nullable=False),
        sa.Column("frozen_scope", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "parsed_question",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("resolver_version", sa.String(length=64), nullable=True),
        sa.Column("resolution_status", sa.String(length=16), nullable=True),
        sa.Column("question_id", sa.UUID(), nullable=False),
        sa.Column(
            "execution_status", sa.String(length=16), server_default="pending", nullable=False
        ),
        sa.Column("sufficiency", sa.String(length=16), nullable=True),
        sa.Column(
            "answer_snapshot",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "evidence_snapshot",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "source_dependencies",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("evidence_bundle_id", sa.String(length=128), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "execution_status IN ('pending', 'running', 'completed', 'failed', 'unknown')",
            name=op.f("ck_conversation_turns_conversation_execution_status"),
        ),
        sa.CheckConstraint("seq > 0", name=op.f("ck_conversation_turns_positive_seq")),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["product_questions.question_id"],
            name=op.f("fk_conversation_turns_question_id_product_questions"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["conversation_sessions.session_id"],
            name=op.f("fk_conversation_turns_session_id_conversation_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("turn_id", name=op.f("pk_conversation_turns")),
        sa.UniqueConstraint("question_id", name=op.f("uq_conversation_turns_question_id")),
        sa.UniqueConstraint(
            "session_id",
            "client_request_id",
            name=op.f("uq_conversation_turns_session_id_client_request_id"),
        ),
        sa.UniqueConstraint("session_id", "seq", name=op.f("uq_conversation_turns_session_id_seq")),
        sa.UniqueConstraint("session_id", "turn_id", name="uq_conversation_turns_session_turn"),
    )
    op.create_index(
        "uq_conversation_turns_inflight",
        "conversation_turns",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text("execution_status IN ('pending', 'running')"),
    )
    op.create_foreign_key(
        "fk_conversation_sessions_active_turn",
        "conversation_sessions",
        "conversation_turns",
        ["session_id", "active_turn_id"],
        ["session_id", "turn_id"],
        use_alter=True,
    )

    op.add_column("product_model_calls", sa.Column("conversation_turn_id", sa.Uuid()))
    op.add_column("product_model_calls", sa.Column("conversation_step", sa.String(64)))
    op.create_foreign_key(
        "fk_product_model_calls_conversation_turn_id_conversation_turns",
        "product_model_calls",
        "conversation_turns",
        ["conversation_turn_id"],
        ["turn_id"],
    )
    op.create_unique_constraint(
        "uq_product_model_calls_conversation_turn_id_conversation_step",
        "product_model_calls",
        ["conversation_turn_id", "conversation_step"],
    )
    op.create_check_constraint(
        op.f("ck_product_model_calls_conversation_call_identity"),
        "product_model_calls",
        "(conversation_turn_id IS NULL) = (conversation_step IS NULL)",
    )


def downgrade() -> None:
    op.drop_column("product_model_calls", "conversation_step")
    op.drop_column("product_model_calls", "conversation_turn_id")
    op.drop_constraint(
        "fk_conversation_sessions_active_turn", "conversation_sessions", type_="foreignkey"
    )
    op.drop_table("conversation_turns")
    op.drop_table("conversation_sessions")

"""ADR0074 durable preparation domain, separate from P4 runs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "20261116_1200_preparations"
down_revision = "20261109_1300_bm25_stats"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "diligence_preparations",
        sa.Column("preparation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("owner", sa.String(200), nullable=False),
        sa.Column("product_principal", sa.String(128), nullable=False),
        sa.Column("request_id", UUID(as_uuid=True), nullable=False),
        sa.Column("intent_sha256", sa.String(64), nullable=False),
        sa.Column("intent", JSONB, nullable=False),
        sa.Column("frozen", JSONB, nullable=False),
        sa.Column("status", sa.Text, nullable=False, server_default="pending"),
        sa.Column("revision", sa.Integer, nullable=False, server_default="1"),
        sa.Column("generation", sa.Integer, nullable=False, server_default="0"),
        sa.Column("checkpoint", sa.Text, nullable=False, server_default="accepted"),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("preparation_id", name="pk_diligence_preparations"),
        sa.UniqueConstraint(
            "owner", "request_id", name="uq_diligence_preparations_owner_request_id"
        ),
        sa.CheckConstraint(
            "status IN ('pending','running','waiting_dependency',"
            "'waiting_review','ready','failed')",
            name="ck_diligence_preparations_preparation_status",
        ),
        sa.CheckConstraint("revision > 0 AND generation >= 0 AND attempts >= 0",
                           name="ck_diligence_preparations_preparation_counters"),
    )
    op.create_index("ix_preparation_recovery",
                    "diligence_preparations", ["status", "next_attempt_at", "lease_until"])
    op.create_table(
        "diligence_preparation_revisions",
        sa.Column("preparation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint(
            "preparation_id", "revision", name="pk_diligence_preparation_revisions"
        ),
        sa.ForeignKeyConstraint(
            ["preparation_id"], ["diligence_preparations.preparation_id"],
            name="fk_diligence_prep_revisions_preparations",
        ),
    )
    op.create_table(
        "diligence_preparation_events",
        sa.Column("preparation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer, nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.PrimaryKeyConstraint(
            "preparation_id", "sequence", name="pk_diligence_preparation_events"
        ),
        sa.ForeignKeyConstraint(
            ["preparation_id"], ["diligence_preparations.preparation_id"],
            name="fk_diligence_prep_events_preparations",
        ),
    )
    op.create_table(
        "diligence_preparation_launches",
        sa.Column("preparation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("request_id", UUID(as_uuid=True), nullable=False),
        sa.Column("budget_sha256", sa.String(64), nullable=False),
        sa.Column("budget", JSONB, nullable=False),
        sa.Column("input_sha256", sa.String(64), nullable=False),
        sa.Column("run_id", UUID(as_uuid=True)),
        sa.PrimaryKeyConstraint(
            "preparation_id", "revision", name="pk_diligence_preparation_launches"
        ),
        sa.UniqueConstraint(
            "request_id", name="uq_diligence_preparation_launches_request_id"
        ),
        sa.ForeignKeyConstraint(
            ["preparation_id"], ["diligence_preparations.preparation_id"],
            name="fk_diligence_prep_launches_preparations",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["runs.run_id"],
            name="fk_diligence_preparation_launches_run_id_runs",
        ),
    )
    # 修订及事件只能追加；工作进程不能覆盖历史失败或资格证据。
    op.execute("""
        CREATE FUNCTION preparation_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'preparation history is immutable'; END $$
    """)
    for name in ("diligence_preparation_revisions", "diligence_preparation_events"):
        op.execute(
            f"CREATE TRIGGER preparation_immutable BEFORE UPDATE OR DELETE ON {name} "
            "FOR EACH ROW EXECUTE FUNCTION preparation_immutable()"
        )


def downgrade() -> None:
    op.drop_table("diligence_preparation_launches")
    op.drop_table("diligence_preparation_events")
    op.drop_table("diligence_preparation_revisions")
    op.drop_index("ix_preparation_recovery", table_name="diligence_preparations")
    op.drop_table("diligence_preparations")
    op.execute("DROP FUNCTION preparation_immutable()")

"""XBRL 保留发生额起点、币种与报告 accession，禁止年度覆盖季度。"""

from alembic import op
import sqlalchemy as sa

revision = "d9f4c045b163"
down_revision = "c8e3b034a052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("xbrl_facts", sa.Column("accession", sa.String(64), nullable=False, server_default="unknown"))
    op.alter_column("xbrl_facts", "accession", server_default=None)
    op.drop_constraint("uq_xbrl_facts_identity", "xbrl_facts", type_="unique")
    op.create_index("uq_xbrl_facts_identity", "xbrl_facts", ["entity_id", "concept", "period_end", "period_start", "unit", "scale", "currency", "accession"], unique=True, postgresql_nulls_not_distinct=True)


def downgrade() -> None:
    duplicate = op.get_bind().execute(sa.text("""
        SELECT 1 FROM xbrl_facts GROUP BY entity_id, concept, period_end, unit, scale
        HAVING count(*) > 1 LIMIT 1
    """)).first()
    if duplicate:
        raise RuntimeError("XBRL 有不同期间/报告记录，不能安全降级")
    op.drop_index("uq_xbrl_facts_identity", table_name="xbrl_facts")
    op.drop_column("xbrl_facts", "accession")
    op.create_unique_constraint("uq_xbrl_facts_identity", "xbrl_facts", ["entity_id", "concept", "period_end", "unit", "scale"])

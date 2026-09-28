"""当前事实身份纳入发生额起点、期间类型及币种。"""

from alembic import op
import sqlalchemy as sa

revision = "c8e3b034a052"
down_revision = "b7d2a023f941"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("uq_facts_identity", table_name="facts")
    op.create_index("uq_facts_identity", "facts", ["entity_id", "metric_code", "period_end", "scope", "unit", "scale", "period_type", "period_start", "currency"], unique=True,
        postgresql_where=sa.text("superseded_by IS NULL"), postgresql_nulls_not_distinct=True)


def downgrade() -> None:
    duplicate = op.get_bind().execute(sa.text("""
        SELECT 1 FROM facts WHERE superseded_by IS NULL
        GROUP BY entity_id, metric_code, period_end, scope, unit, scale
        HAVING count(*) > 1 LIMIT 1
    """)).first()
    if duplicate:
        raise RuntimeError("当前存在不同期间起点或币种的事实，不能安全降级到旧身份")
    op.drop_index("uq_facts_identity", table_name="facts")
    op.create_index("uq_facts_identity", "facts", ["entity_id", "metric_code", "period_end", "scope", "unit", "scale"], unique=True, postgresql_where=sa.text("superseded_by IS NULL"))

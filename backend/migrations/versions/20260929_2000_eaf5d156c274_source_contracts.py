"""来源寻址唯一性、原格数值精度与事实有效性约束（ADR-0025）。"""

from alembic import op
import sqlalchemy as sa

revision = "eaf5d156c274"
down_revision = "d9f4c045b163"
branch_labels = None
depends_on = None

CHECKS = {
    "ck_facts_positive_scale": "scale > 0",
    "ck_facts_confidence": "confidence >= 0 AND confidence <= 1",
    "ck_facts_finite_value": "value_num NOT IN ('NaN'::numeric, 'Infinity'::numeric, '-Infinity'::numeric)",
    "ck_facts_period_start": "period_start IS NULL OR (period_start <= period_end AND period_type <> 'point_in_time')",
}


def upgrade() -> None:
    # 约束验证失败时整笔 DDL 回滚；不能为了迁移成功删除已有来源或事实。
    op.alter_column("table_cells", "value_num", type_=sa.Numeric(), existing_type=sa.Numeric(28, 10))
    op.add_column("blocks", sa.Column("source_table_ordinal", sa.Integer(), nullable=True,
        comment="TABLE 块对应的源表序号；不依赖阅读顺序计数推断"))
    op.create_index("uq_blocks_doc_order", "blocks", ["doc_id", "order_index"], unique=True)
    op.drop_index("ix_tables_doc_id_ordinal", table_name="tables")
    op.create_index("ix_tables_doc_id_ordinal", "tables", ["doc_id", "ordinal"], unique=True)
    op.create_index("uq_chunks_table_intro", "chunks", ["table_id"], unique=True,
                    postgresql_where=sa.text("chunk_type = 'intro' AND table_id IS NOT NULL"))
    for name, condition in CHECKS.items():
        op.create_check_constraint(name, "facts", condition)


def downgrade() -> None:
    invalid = op.get_bind().execute(sa.text("""
        SELECT 1 FROM table_cells WHERE value_num <> round(value_num, 10)
        OR abs(value_num) >= 1000000000000000000 LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("原格值无法无损恢复为 numeric(28,10)，拒绝降级")
    for name in CHECKS:
        op.drop_constraint(name, "facts", type_="check")
    op.drop_index("uq_chunks_table_intro", table_name="chunks")
    op.drop_index("ix_tables_doc_id_ordinal", table_name="tables")
    op.create_index("ix_tables_doc_id_ordinal", "tables", ["doc_id", "ordinal"])
    op.drop_index("uq_blocks_doc_order", table_name="blocks")
    op.drop_column("blocks", "source_table_ordinal")
    op.alter_column("table_cells", "value_num", type_=sa.Numeric(28, 10), existing_type=sa.Numeric())

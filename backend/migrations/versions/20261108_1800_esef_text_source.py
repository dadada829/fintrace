"""区分 ESEF 定位文本与原始 HTML 表格的来源类型。"""

from alembic import op

revision = "20261108_1800_esef_text_source"
down_revision = "20261108_1200_lei_issuer"
branch_labels = None
depends_on = None


def _replace(values: tuple[str, ...]) -> None:
    choices = ", ".join(repr(value) for value in values)
    for table in ("documents", "tables"):
        name = f"ck_{table}_extractor"
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {name}")
        op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK (extractor IN ({choices}))")


def upgrade() -> None:
    _replace(("html_table", "html_text", "pdf_lines", "pdf_text", "rapidocr"))


def downgrade() -> None:
    # 旧约束明确拒绝已有定位文本，不能改写或删除来源来完成回退。
    _replace(("html_table", "pdf_lines", "pdf_text", "rapidocr"))

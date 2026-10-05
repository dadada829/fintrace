"""P3：blocks.source_anchor——HTML 可重放源锚点列（ADR-0029 §3 / F-05 落地）。

可行性实测见 docs/reviews/2026-10-05-p3-html-anchor-probe.md（11 份真实
样本：锚点非空、文档内唯一、两遍逐字一致）。本迁移只加列：

- HTML 路径的摄取从本 revision 起写入锚点；
- **不回填存量**：documents 不保存原始 HTML，回填需要重跑摄取（存量 HTML
  narrative gold 在重建前不冻结——已验证的缺口，不宣称已满足）；
- PDF 块该列为 NULL（定位走 page+bbox+引文哈希）；
- 失败注入/性能验证与 ORM 写入路径的测试见
  tests/test_p3_html_anchor.py 与 tests/test_p3_blocks_anchor_migration_integration.py。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261005_1200_p3_blocks_anchor"
down_revision: str | None = "20261004_1500_p3_chunk_fts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "blocks",
        sa.Column("source_anchor", sa.Text(), nullable=True),
    )
    # 列注释是 schema 契约（alembic check 会 diff）：op.add_column(comment=) 在
    # 本 alembic 版本不 emit COMMENT ON，必须显式执行（项目既有迁移陷阱②）。
    # 文本与 ORM 模型逐字一致——改模型注释必须同步这里。
    op.execute(
        "COMMENT ON COLUMN blocks.source_anchor IS "
        "'HTML 可重放源锚点（完整元素链+链内发射序号，2026-10-05 ADR-0029 §3）；"
        "PDF 块为 NULL（定位走 page+bbox+引文哈希）；存量 HTML 块未回填（无原始 HTML）'"
    )
    # blocks 索引收敛：P1 基线的 (doc_id, page_no, order_index) 里的 page_no
    # 可空且大多为 NULL（HTML 源无页概念），进索引没有选择性；ORM 模型已在
    # 同批工作树改动中收敛为 (doc_id, order_index)，此处补上对应迁移，保持
    # "schema 唯一权威=迁移、alembic check 零漂移"。
    op.drop_index("ix_blocks_doc_id_page_no_order_index", table_name="blocks")
    op.create_index(
        "ix_blocks_doc_id_page_no_order_index", "blocks", ["doc_id", "order_index"]
    )


def downgrade() -> None:
    op.drop_index("ix_blocks_doc_id_page_no_order_index", table_name="blocks")
    op.create_index(
        "ix_blocks_doc_id_page_no_order_index",
        "blocks",
        ["doc_id", "page_no", "order_index"],
    )
    op.drop_column("blocks", "source_anchor")

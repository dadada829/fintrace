"""P3：删除 blocks 上键集与唯一索引完全相同的冗余索引。

`20261005_1200_p3_blocks_anchor` 把 P1 基线的
`(doc_id, page_no, order_index)` 收敛成 `(doc_id, order_index)`——收敛完就与
唯一索引 `uq_blocks_doc_order` 逐字相同了。那一步该直接删掉索引，而不是换个
列集留着。三个理由：

1. **纯写放大**：blocks 是 L1 写入量最大的表，每次 INSERT/UPDATE 都要多维护
   一棵键完全相同的 btree；
2. **能力无增益**：非唯一索引不提供唯一索引没有的任何查询能力，删掉后同一批
   查询由 `uq_blocks_doc_order` 承接。注意理由**不是**"planner 不会选它"——
   实测（11723 行真实库）planner 确实会选这个非唯一索引，因为它当时体积更小；
   用它和用唯一索引等价，而维护两棵等价的树没有意义；
3. **名字误导**：`ix_blocks_doc_id_page_no_order_index` 里的 `page_no` 早已不在
   列集里，按名做 DROP / EXPLAIN 判断会被带偏。

ORM 侧同步从 `Block.__table_args__` 移除该 Index（schema 唯一权威 = 迁移，
`alembic check` 零漂移）。

downgrade 按 `(doc_id, order_index)` 建回来：只为可逆，不推荐停留——那正是本
迁移要消除的状态。
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20261011_0200_p3_drop_dup_idx"
down_revision: str | None = "20261005_1200_p3_blocks_anchor"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_blocks_doc_id_page_no_order_index", table_name="blocks")


def downgrade() -> None:
    op.create_index("ix_blocks_doc_id_page_no_order_index", "blocks", ["doc_id", "order_index"])

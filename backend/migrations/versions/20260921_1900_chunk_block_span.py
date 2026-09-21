"""P1：chunks 增加 text 片的版面块跨度列（min_block_order / max_block_order）。

背景（2026-09-21 审查 R-15）：`app/chunking/text.py` 一直产出
`first_block` / `last_block`（本片覆盖的版面块 `order_index` 范围，docstring
写明用途是 small-to-big），但 `app/ingest/store.py` 落库时把它们丢在了
chunking 层 —— 函数返回即释放，"留在 chunking 层"等于落库后就没了。
后果：P3/P4 想做"小块检索、大块喂模型"或用相邻块做上下文扩展时，库里没有
块范围可查，只能重跑解析；而 chunks 恰恰是"可重建层"，重跑一次成本不低。
同时 `chunks.block_id` 是一个受 FK 约束、恒为 NULL 的列 —— "看起来有、
其实没有"正是本项目反复忌讳的陷阱。

本迁移把跨度落下来：两个可空整数列，只对 text 片写入，row/intro 片为 NULL。
为什么是两个整数而不是给 `block_id` 赋值：一个 text 片本来就跨多个块，
单值 FK 表达不了范围；而 `blocks.order_index` 是文档内稳定序号，按
`(doc_id, order_index BETWEEN min AND max)` 即可取回这一片的全部版面块。

顺带修正 `block_id` 的列注释：旧注释只说"text 片预留；当前恒 NULL"，
没说清为什么 NULL、范围在哪 —— 后来者很可能先写一版依赖它的检索逻辑，
再发现查出来永远是空。

存量数据**不回填**：从 blocks 反推 chunk 边界不可靠（字数边界在 chunking 层），
正确做法是重建 chunks（可重建层）—— 删掉 text 片重跑摄取即可，无需为旧数据
编一套猜边界逻辑（"宁可缺失，不可猜错"）。

两个注意事项（都是本次实测踩到的）：

1. revision id 必须 ≤ 32 字符：`alembic_version.version_num` 是 varchar(32)，
   超长会在 UPDATE version_num 时炸 StringDataRightTruncation，且整个 upgrade
   事务回滚（列没加上、版本没动）。
2. 列注释是 schema 契约的一部分：`alembic check` 会 diff 注释
   （modify_comment），所以本迁移里的注释必须与 ORM（app/db/models/chunks.py）
   逐字一致，否则检查报漂移。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260921_1900_chunk_block_span"
down_revision: str | None = "20260920_1200_chunk_embeddings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 与 ORM（app/db/models/chunks.py）逐字一致 —— alembic check 会 diff 注释
_BLOCK_ID_COMMENT = (
    "单值版面块引用（text 片预留）；text 片跨多块，v1 恒 NULL，块跨度见 min/max_block_order"
)
_BLOCK_ID_COMMENT_OLD = "文本片所属版面块（text 片预留）；当前恒 NULL"
_MIN_BLOCK_COMMENT = "text 片覆盖的起始版面块 order_index；row/intro 片 NULL（small-to-big 用）"
_MAX_BLOCK_COMMENT = "text 片覆盖的结束版面块 order_index；row/intro 片 NULL（small-to-big 用）"


def upgrade() -> None:
    op.add_column(
        "chunks",
        sa.Column(
            "min_block_order",
            sa.Integer(),
            nullable=True,
            comment=_MIN_BLOCK_COMMENT,
        ),
    )
    op.add_column(
        "chunks",
        sa.Column(
            "max_block_order",
            sa.Integer(),
            nullable=True,
            comment=_MAX_BLOCK_COMMENT,
        ),
    )
    # 注释-only 的修改必须用 COMMENT ON：alembic 的 alter_column(new_comment=...)
    # 在只有注释变化时**不 emit 任何 SQL**（实测 existing_comment 传不传都一样），
    # 跑完迁移注释没变，alembic check 照样报漂移
    op.execute(f"COMMENT ON COLUMN chunks.block_id IS '{_BLOCK_ID_COMMENT}'")


def downgrade() -> None:
    op.execute(f"COMMENT ON COLUMN chunks.block_id IS '{_BLOCK_ID_COMMENT_OLD}'")
    op.drop_column("chunks", "max_block_order")
    op.drop_column("chunks", "min_block_order")

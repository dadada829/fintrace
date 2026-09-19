"""P1：chunks.chunk_type 枚举扩 text（text 片落库）。

背景：text_chunk（版面段落 → 文本片）按 ADR-0017 实现，输入是 blocks 层的
版面块（版面切分已落地）。chunk_type 的 VARCHAR+CHECK 白名单需要加 'text'
——与全项目枚举同一约定：加成员是一次普通的约束替换，不是原生 ENUM 的
ALTER TYPE。

`downgrade` 会先删除 text 片再恢复约束——text 片可由 blocks 重建（可重建层），
无数据保留语义。
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260920_1000_p1_chunk_type_text"
down_revision: str | None = "20260919_2230_p1_l2_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 注意：drop/create 都传**短名** "chunk_type"，命名约定会展开成
    # ck_chunks_chunk_type——显式传全名会被约定再加一层前缀（踩过：
    # ck_chunks_ck_chunks_chunk_type，drop 也一样会展开）
    # drop 同样传短名——命名约定对 drop/create 一视同仁都会展开
    op.drop_constraint("chunk_type", "chunks", type_="check")
    op.create_check_constraint(
        "chunk_type",
        "chunks",
        "chunk_type IN ('row', 'intro', 'text')",
    )


def downgrade() -> None:
    # 先删 text 片再恢复约束——否则存量 text 行会让约束创建失败
    op.execute("DELETE FROM chunks WHERE chunk_type = 'text'")
    op.drop_constraint("chunk_type", "chunks", type_="check")
    op.create_check_constraint(
        "chunk_type",
        "chunks",
        "chunk_type IN ('row', 'intro')",
    )

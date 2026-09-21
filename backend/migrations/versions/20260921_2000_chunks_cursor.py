"""P1：chunks(created_at, chunk_id) 索引 —— select_pending_chunks 的游标翻页（R-16）。

背景（2026-09-21 审查 R-16 实测）：`select_pending_chunks` 每次调用都是
"Seq Scan on chunks + Hash Anti Join + Sort"，11,586 行上 22~62 ms/次，
且**代价不随"已完成数量"下降**（计划与扫描行数都和第一次一样）。调用方
（run_ingest 的 embed 阶段、未来的正式向量化任务）每批调一次：100k 切片 /
batch 32 ≈ 3,125 次全表扫 + 排序，是分钟到十分钟级的纯数据库开销，且落在
"按量计费任务"的关键路径上（每次失败重跑都再付一次）。

修法是 keyset 游标：`WHERE (created_at, chunk_id) > (上一批末行)` +
`ORDER BY created_at, chunk_id`。要让 PG 把游标条件走索引（消掉 Sort 与
全表扫），排序键上必须有索引 —— 就是本迁移建的这个。

与 HNSW 索引不同，这个索引**不改变任何查询语义**（纯排序/范围加速）；
`downgrade` 删索引，查询仍正确、只是回到全表扫。
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260921_2000_chunks_cursor"
down_revision: str | None = "20260921_1900_chunk_block_span"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_chunks_created_id",
        "chunks",
        ["created_at", "chunk_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_chunks_created_id", table_name="chunks")

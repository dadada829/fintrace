"""P1：L2 检索层 `chunks` 表（切片落库）。

字段依据：[ADR-0017](../../../docs/adr/0017-table-row-chunk-format.md) 已确认项
（row_qi 配方 + has_header_path 固定字段）。与 L1 的关系：chunks 是**可重建层**
（切片模板变化后可整表删除重建），但仍与文档同事务写入，保证切片与 L1 原始
数据来自同一次解析。

与 ORM（`app/db/models/chunks.py`）必须保持一致、也**刻意不 import 它**的点
（迁移基本纪律，同 L1 迁移）：

1. **枚举列一律 VARCHAR + CHECK**（`native_enum=False` + `create_constraint=True`），
   与全项目枚举同一约定；`chunk_type` 随阶段扩充（text/summary）。
2. **主键默认值 `gen_random_uuid()`**：离线 SQL（`make sql`）与实际执行的 DDL
   完全一致。
3. **唯一约束 `(table_id, chunk_type, row_idx)`**：同一张表的同一行只有一个
   row 片；intro 片 `row_idx` 为 NULL（PG 唯一约束对 NULL 不去重，天然允许）。

`downgrade` 会删掉 chunks 表（含切片）：chunks 是可重建层，删除后可由
L1 数据重新生成，无"保留数据"的回退语义。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20260919_2230_p1_l2_chunks"
down_revision: str | None = "20260919_2100_p1_ingest_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enum(name: str, *values: str) -> sa.Enum:
    """VARCHAR + CHECK 形式的枚举列（与 ORM 侧 `enum_column` 等价）。"""
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _uuid(name: str, **kwargs: object) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), **kwargs)  # type: ignore[arg-type]


def upgrade() -> None:
    op.create_table(
        "chunks",
        _uuid("chunk_id", primary_key=True, server_default=sa.text("gen_random_uuid()")),
        _uuid("doc_id", nullable=False),
        _uuid(
            "table_id",
            nullable=True,
            comment="表格片所属表；text 片为 NULL",
        ),
        _uuid(
            "block_id",
            nullable=True,
            comment="文本片所属版面块（text 片预留）；当前恒 NULL",
        ),
        sa.Column(
            "chunk_type",
            _enum("chunk_type", "row", "intro"),
            nullable=False,
            comment="row=行片 / intro=表头片；text 随 blocks 接入",
        ),
        sa.Column(
            "text",
            sa.Text(),
            nullable=False,
            comment="切片正文（ADR-0017 模板，golden 测试钉死）",
        ),
        sa.Column(
            "row_idx",
            sa.Integer(),
            nullable=True,
            comment="row 片对应 table_cells.row_idx；intro 片 NULL",
        ),
        sa.Column(
            "has_header_path",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
            comment="False=表头探测失败的退化片，检索可降权",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["doc_id"], ["documents.doc_id"], name="fk_chunks_doc_id_documents", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["table_id"], ["tables.table_id"], name="fk_chunks_table_id_tables", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["block_id"], ["blocks.block_id"], name="fk_chunks_block_id_blocks", ondelete="CASCADE"
        ),
        sa.UniqueConstraint(
            "table_id", "chunk_type", "row_idx", name="uq_chunks_table_id_chunk_type_row_idx"
        ),
    )
    op.create_index("ix_chunks_doc_id", "chunks", ["doc_id"])
    op.create_index("ix_chunks_table_id", "chunks", ["table_id"])


def downgrade() -> None:
    op.drop_index("ix_chunks_table_id", table_name="chunks")
    op.drop_index("ix_chunks_doc_id", table_name="chunks")
    op.drop_table("chunks")

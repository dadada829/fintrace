"""L2 检索层：`chunks` 表（切片落库，P1）。

与 L1 的关系：chunks 是**可重建层**——切片模板或表头规则变化后可整表删除
重建（ADR-0017"模板即契约"），因此不参与 L1"一次写入不可变"的约束；
但仍与文档**同事务**写入，保证"这份文档的切片"与"L1 原始数据"来自同一次
解析（半份切片没有业务含义，同 ADR-0015 的 parse 语义）。

字段与 [ADR-0017](../../../docs/adr/0017-table-row-chunk-format.md) 已确认项的对应：

- `has_header_path`：退化片标记（表头探测失败的行片无段落/期间装饰），
  检索侧可据此降权；非空默认 true（已确认项 3）
- `chunk_type`：row（行片）/ intro（表头片）；text/summary 随阶段扩充——
  VARCHAR + CHECK，加成员是一次约束替换（与全项目枚举同一约定）
- `row_idx`：row 片指向 `table_cells.row_idx`；intro 片为 NULL
- `min_block_order` / `max_block_order`：text 片覆盖的版面块 `order_index`
  跨度（供 small-to-big 与相邻块扩展）；row/intro 片为 NULL
- `block_id`：单值版面块引用（text 片预留）。text 片跨多块，单值表达不了
  范围 —— v1 不写本列，块跨度见上一条；**检索侧不得依赖本列**（恒 NULL）

唯一约束 `(table_id, chunk_type, row_idx)`：同一张表的同一行只有一个 row 片；
intro 片 `row_idx` 为 NULL（PG 唯一约束对 NULL 不去重，天然允许多表头片形态）。
"""

from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.chunking.tables import ChunkType
from app.db.base import Base, enum_column


class Chunk(Base):
    """一个可检索单元（P1：表格行片与表头片；text 片随 blocks 接入）。"""

    __tablename__ = "chunks"

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )
    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.doc_id", ondelete="CASCADE"),
        nullable=False,
    )
    table_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tables.table_id", ondelete="CASCADE"),
        nullable=True,
        comment="表格片所属表；text 片为 NULL",
    )
    block_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("blocks.block_id", ondelete="CASCADE"),
        nullable=True,
        comment=(
            "单值版面块引用（text 片预留）；text 片跨多块，v1 恒 NULL，块跨度见 min/max_block_order"
        ),
    )
    chunk_type: Mapped[ChunkType] = mapped_column(
        enum_column(ChunkType, "chunk_type"),
        nullable=False,
        comment="row=行片 / intro=表头片；text 随 blocks 接入",
    )
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="切片正文（ADR-0017 模板，golden 测试钉死）",
    )
    row_idx: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="row 片对应 table_cells.row_idx；intro 片 NULL",
    )
    min_block_order: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="text 片覆盖的起始版面块 order_index；row/intro 片 NULL（small-to-big 用）",
    )
    max_block_order: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="text 片覆盖的结束版面块 order_index；row/intro 片 NULL（small-to-big 用）",
    )
    has_header_path: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=sa.text("true"),
        comment="False=表头探测失败的退化片，检索可降权",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index(
            "uq_chunks_table_intro",
            "table_id",
            unique=True,
            postgresql_where=sa.text("chunk_type = 'intro' AND table_id IS NOT NULL"),
        ),
        sa.UniqueConstraint(
            "table_id", "chunk_type", "row_idx", name="uq_chunks_table_id_chunk_type_row_idx"
        ),
        Index("ix_chunks_doc_id", "doc_id"),
        Index("ix_chunks_table_id", "table_id"),
        # select_pending_chunks 的排序键 + keyset 游标（2026-09-21 R-16）：
        # 没有它，每批待办挑选都是全表扫 + 排序
        Index("ix_chunks_created_id", "created_at", "chunk_id"),
    )


__all__ = ["Chunk", "ChunkType"]

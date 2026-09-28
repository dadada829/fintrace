"""重建表格切片时保持规范身份与事实关联，正文变化时使向量失效。"""

from __future__ import annotations

import uuid

from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.db.models.facts import Fact
from app.db.models.ingest import Table, TableCell
from app.ingest.models import TableData
from app.ingest.store import build_chunk_rows


async def rebuild_table_chunks(
    session: AsyncSession, *, document_id: uuid.UUID, table: TableData
) -> int:
    """事务由调用方给；拒绝以不同源格数据重建同一文档的切片。"""
    stored = (
        await session.execute(
            select(Table)
            .where(Table.doc_id == document_id, Table.ordinal == table.ordinal)
            .with_for_update()
        )
    ).scalar_one()
    cells = (
        (await session.execute(select(TableCell).where(TableCell.table_id == stored.table_id)))
        .scalars()
        .all()
    )
    if (stored.n_rows, stored.n_cols) != (table.n_rows, table.n_cols) or any(
        cell.norm_text != table.grid[cell.row_idx][cell.col_idx] for cell in cells
    ):
        raise ValueError("重建输入与已存源格不同，必须重新摄取文档")
    old_rows = (
        (
            await session.execute(
                select(Chunk).where(Chunk.table_id == stored.table_id).with_for_update()
            )
        )
        .scalars()
        .all()
    )
    old = {(row.chunk_type, row.row_idx): row for row in old_rows}
    if len(old) != len(old_rows):
        raise ValueError("已有切片规范身份存在歧义")
    new = build_chunk_rows(table, table_id=stored.table_id, doc_id=document_id)
    keys = {(row["chunk_type"], row["row_idx"]) for row in new}
    from app.db.models.chunk_embeddings import ChunkEmbedding

    for key, chunk in old.items():
        if key not in keys:
            linked = await session.scalar(
                select(Fact.fact_id).where(Fact.source_chunk_id == chunk.chunk_id).limit(1)
            )
            if linked:
                raise ValueError("重建将删除仍被事实引用的行片，已拒绝")
            await session.delete(chunk)
    for row in new:
        from app.chunking.tables import ChunkType

        row_key = (
            ChunkType(str(row["chunk_type"])),
            int(str(row["row_idx"])) if row["row_idx"] is not None else None,
        )
        existing_chunk = old.get(row_key)
        if existing_chunk is None:
            await session.execute(insert(Chunk).values(**row))
        else:
            if existing_chunk.text != row["text"]:
                await session.execute(
                    delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id == existing_chunk.chunk_id)
                )
            existing_chunk.text = str(row["text"])
            existing_chunk.has_header_path = bool(row["has_header_path"])
    await session.flush()
    return len(new)

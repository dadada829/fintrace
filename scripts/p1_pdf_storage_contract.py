"""完整 PDF 的每个 chunk/表格块都可解析，重放全部业务表零新增；借用回读事务。"""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking.tables import ChunkType
from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.ingest.models import BlockKind
from app.ingest.store import store_document

MODELS = (Document, Page, Block, Table, TableCell, Chunk)


async def counts(session: AsyncSession) -> dict[str, int]:
    return {
        model.__tablename__: await session.scalar(select(func.count()).select_from(model)) or 0
        for model in MODELS
    }


async def check_sources_and_replay(
    session: AsyncSession,
    samples: dict[str, Any],
    doc_ids: dict[str, uuid.UUID],
    cell_ids: dict[tuple[str, int, int, int], Any],
    tables: dict[tuple[str, int], Table],
) -> None:
    for ticker, sample in samples.items():
        doc_id = doc_ids[ticker]
        by_id = {table.table_id: table for (name, _), table in tables.items() if name == ticker}
        by_ordinal = {table.ordinal: table for table in by_id.values()}
        pages = set(await session.scalars(select(Page.page_no).where(Page.doc_id == doc_id)))
        blocks = {
            block.order_index: block
            for block in await session.scalars(select(Block).where(Block.doc_id == doc_id))
        }
        table_blocks = 0
        for block in blocks.values():
            if block.page_no not in pages:
                raise AssertionError(f"{ticker} block {block.order_index}: missing source page")
            if block.block_type == BlockKind.TABLE:
                if block.source_table_ordinal not in by_ordinal:
                    raise AssertionError(
                        f"{ticker} block {block.order_index}: missing source table"
                    )
                table_blocks += 1
        chunks = list(await session.scalars(select(Chunk).where(Chunk.doc_id == doc_id)))
        row_count = intro_count = text_count = 0
        for chunk in chunks:
            if chunk.chunk_type == ChunkType.TEXT:
                lo, hi = chunk.min_block_order, chunk.max_block_order
                if lo is None or hi is None or lo > hi or lo not in blocks or hi not in blocks:
                    raise AssertionError(
                        f"{ticker} text chunk {chunk.chunk_id}: invalid block span"
                    )
                if (
                    blocks[lo].block_type != BlockKind.PARA
                    or blocks[hi].block_type != BlockKind.PARA
                ):
                    raise AssertionError(
                        f"{ticker} text chunk {chunk.chunk_id}: non-text endpoints"
                    )
                text_count += 1
                continue
            table = by_id.get(chunk.table_id)
            if table is None:
                raise AssertionError(f"{ticker} chunk {chunk.chunk_id}: missing source table")
            if chunk.chunk_type == ChunkType.ROW:
                row = chunk.row_idx
                if row is None or not 0 <= row < table.n_rows:
                    raise AssertionError(f"{ticker} row chunk {chunk.chunk_id}: invalid row")
                if (ticker, table.ordinal, row, 0) not in cell_ids:
                    raise AssertionError(
                        f"{ticker} row chunk {chunk.chunk_id}: missing source cells"
                    )
                origins = (table.source_pages or {}).get("rows", {}).get(str(row), {})
                if not origins.get("pages") or not set(origins["pages"]) <= pages:
                    raise AssertionError(
                        f"{ticker} row chunk {chunk.chunk_id}: missing source page"
                    )
                row_count += 1
            elif chunk.chunk_type == ChunkType.INTRO and chunk.row_idx is None:
                intro_count += 1
            else:
                raise AssertionError(f"{ticker} chunk {chunk.chunk_id}: invalid source type")
        before = await counts(session)
        replay = await store_document(
            session, data=sample["data"], result=sample["result"], filename=sample["filename"]
        )
        after = await counts(session)
        if replay.created or replay.doc_id != doc_id or after != before:
            raise AssertionError(f"{ticker}: replay changed source identity or business row counts")
        print(
            json.dumps(
                {
                    "ticker": ticker,
                    "chunks_resolved": [len(chunks), len(chunks)],
                    "rows": row_count,
                    "intros": intro_count,
                    "texts": text_count,
                    "table_blocks_resolved": [table_blocks, table_blocks],
                    "replay_business_delta": {name: after[name] - before[name] for name in before},
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

"""融合前排除已证实无可用原文表头的概况候选；保留源完整性防线。"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import replace

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking.tables import ChunkType
from app.db.models.chunks import Chunk
from app.db.models.ingest import TableCell
from app.rag.fanout import FanoutResult

SOURCE_ELIGIBILITY_POLICY = "verified_intro_header_cells_before_rrf_v1"


async def filter_uncitable_intros(
    session: AsyncSession, fanout: FanoutResult, allowed_doc_ids: Collection[uuid.UUID]
) -> FanoutResult:
    """只按实际源格排除 intro；缺源/错范围及 row/text 留给后续完整性校验。"""
    if not allowed_doc_ids:
        raise ValueError("source eligibility requires explicit document scope")
    ids = {c.chunk_id for run in fanout.runs if run.status == "ok" for c in run.candidates}
    if not ids:
        return fanout
    headers = (
        select(TableCell.cell_id)
        .where(
            TableCell.table_id == Chunk.table_id,
            TableCell.is_header.is_(True),
            func.btrim(func.coalesce(TableCell.norm_text, "")) != "",
        )
        .exists()
    )
    cells = select(TableCell.cell_id).where(TableCell.table_id == Chunk.table_id).exists()
    stmt = select(Chunk.chunk_id).where(
        Chunk.chunk_id.in_(ids),
        Chunk.doc_id.in_(list(allowed_doc_ids)),
        Chunk.chunk_type == ChunkType.INTRO,
        Chunk.table_id.is_not(None),
        cells,
        ~headers,
    )
    excluded = set((await session.execute(stmt)).scalars().all())
    if not excluded:
        return fanout
    runs = []
    for run in fanout.runs:
        candidates = tuple(c for c in run.candidates if c.chunk_id not in excluded)
        count = len(run.candidates) - len(candidates)
        runs.append(
            replace(
                run,
                candidates=candidates,
                shortfall_reason="source_eligibility_filtered"
                if count and run.shortfall_reason is None
                else run.shortfall_reason,
                scan_config={
                    **run.scan_config,
                    "source_eligibility_policy": SOURCE_ELIGIBILITY_POLICY,
                    "returned_before_source_eligibility": len(run.candidates),
                    "excluded_headerless_intro_count": count,
                },
            )
            if count
            else run
        )
    return replace(fanout, runs=tuple(runs))

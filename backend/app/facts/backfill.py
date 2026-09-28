"""历史事实规范来源关联回填；严格按源格身份绑定，不提交事务。"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.chunks import Chunk
from app.db.models.facts import Fact
from app.db.models.ingest import Table, TableCell
from app.facts.committer import record_extraction_gaps
from app.facts.models import ExtractionGap


@dataclass
class BackfillReport:
    linked: int = 0
    unresolved: list[str] = field(default_factory=list)


async def backfill_source_chunks(session: AsyncSession) -> BackfillReport:
    await session.flush()
    report = BackfillReport()
    facts = (
        (
            await session.execute(
                select(Fact).where(Fact.source_chunk_id.is_(None)).with_for_update()
            )
        )
        .scalars()
        .all()
    )
    for fact in facts:
        source = (
            await session.execute(
                select(Table, TableCell)
                .join(TableCell, TableCell.table_id == Table.table_id)
                .where(TableCell.cell_id == fact.source_cell_id)
            )
        ).one_or_none()
        if source is None:
            report.unresolved.append(f"{fact.fact_id}: source_cell 不存在")
            continue
        table, cell = source
        reason = None
        if (table.ordinal, cell.row_idx, cell.col_idx) != (
            fact.source_table_ordinal,
            fact.source_row,
            fact.source_col,
        ):
            reason = "历史来源坐标与 source_cell 不一致"
        chunk = (
            await session.execute(
                select(Chunk.chunk_id).where(
                    Chunk.doc_id == table.doc_id,
                    Chunk.table_id == table.table_id,
                    Chunk.chunk_type == "row",
                    Chunk.row_idx == cell.row_idx,
                )
            )
        ).scalar_one_or_none()
        if chunk is None:
            reason = reason or "历史来源缺少规范 row chunk"
        if reason:
            report.unresolved.append(f"{fact.fact_id}: {reason}")
            await record_extraction_gaps(
                session,
                entity_id=fact.entity_id,
                document_id=table.doc_id,
                gaps=[ExtractionGap(fact.label, reason, table.ordinal, cell.row_idx)],
            )
        else:
            fact.source_chunk_id = chunk
            report.linked += 1
    return report


async def inspect_source_chunks(session: AsyncSession) -> tuple[int, int]:
    """只读：返回全部事实数和待回填事实数。"""
    from sqlalchemy import func

    total = await session.scalar(select(func.count()).select_from(Fact))
    missing = await session.scalar(
        select(func.count()).select_from(Fact).where(Fact.source_chunk_id.is_(None))
    )
    return int(total or 0), int(missing or 0)

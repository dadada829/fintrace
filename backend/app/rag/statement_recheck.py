"""Bounded, source-bound comparison of Fact dependencies with statement rows."""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.facts.metric_dict import by_code
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.rag.evaluation import (
    StatementRecheck,
    comparable_unit,
    qualify_table_item,
    within_rounding_tolerance,
)
from app.rag.hydration import (
    HydrationContext,
    OriginalSourceLoader,
    StructuredHydration,
    attach_original_pdf_context,
    hydrate_table_chunk,
    load_hydration_snapshot,
)
from app.rag.lexical import statement_rows
from app.rag.models import ParsedQuery, PeriodWindow, RouteChannel, StructuredOutcome
from app.rag.rerank_stage import RankedItem

_ROW_LIMIT = 48


async def recheck_statement_rows(
    factory: async_sessionmaker[AsyncSession],
    parsed: ParsedQuery,
    outcome: StructuredOutcome,
    hydration: StructuredHydration | None,
    *,
    parser_version: str,
    deadline: float,
    original_source: OriginalSourceLoader | None = None,
) -> StatementRecheck | None:
    """Check each hydrated dependency in its own authorized immutable report version."""
    if (
        hydration is None
        or outcome.numeric is None
        or outcome.channel
        not in {
            RouteChannel.FACTS,
            RouteChannel.CALCULATION,
        }
    ):
        return None
    numeric = outcome.numeric
    fact_ids = (
        set(numeric.input_fact_ids)
        if outcome.channel is RouteChannel.CALCULATION
        else {numeric.fact_id}
    )
    dependencies = [item for item in hydration.items if item.fact.fact_id in fact_ids]
    if not dependencies:
        return None
    allowed = parsed.constraints.allowed_doc_ids
    documents = tuple(
        sorted({item.fact.doc_id for item in dependencies if item.fact.doc_id in allowed})
    )
    examined = qualified = 0
    conflicts = []
    incomplete = None
    candidates_by_metric: dict[tuple[UUID, str], set[UUID]] = {}
    try:
        async with asyncio.timeout(max(0, deadline - time.monotonic())):
            for dependency in dependencies:
                fact = dependency.fact
                metric = by_code(fact.metric_code)
                if fact.doc_id not in allowed or metric is None or metric.is_computed:
                    continue
                # A year inferred from a bare label cannot establish the same fiscal identity.
                if fact.period_precision != PeriodPrecision.EXACT:
                    continue
                period = PeriodWindow(
                    PeriodType(fact.period_type),
                    fact.period_start,
                    fact.period_end,
                    PeriodPrecision.EXACT,
                )
                key = (fact.doc_id, fact.metric_code)
                context = HydrationContext(frozenset({fact.doc_id}), parser_version)
                async with factory() as db:
                    if key not in candidates_by_metric:
                        candidates_by_metric[key] = await statement_rows(db, (fact.doc_id,), metric)
                    ids = candidates_by_metric[key]
                    if len(ids) + examined > _ROW_LIMIT:
                        incomplete = "TABLE_STRUCTURE_UNCERTAIN：同版报表的冲突检查超出候选上限"
                        break
                    if not ids:
                        continue
                    snapshot = await load_hydration_snapshot(
                        db,
                        chunk_ids=ids,
                        doc_ids=context.allowed_doc_ids,
                        include_fiscal_notes=original_source is not None
                        and period.has_annual_week_length,
                    )
                document = snapshot.documents.get(fact.doc_id)
                if document is None or (
                    document.file_hash != dependency.fragment.document_hash
                    or document.version != dependency.fragment.source_version
                ):
                    incomplete = "SOURCE_CELL_MISSING：事实来源版本与复核原格不一致"
                    continue
                read_pdf = (
                    original_source is not None
                    and period.period_type is PeriodType.DURATION
                    and any(
                        cell.page_no and cell.bbox
                        for cell in snapshot.cells
                        if cell.value_num is not None
                    )
                )
                if read_pdf:
                    snapshot = await attach_original_pdf_context(
                        snapshot, original_source, context.allowed_doc_ids
                    )
                stated_identity = replace(
                    parsed,
                    constraints=replace(
                        parsed.constraints,
                        allowed_doc_ids=context.allowed_doc_ids,
                        metric_code=fact.metric_code,
                        scope=Scope(fact.scope),
                        currency=fact.currency,
                        period=period,
                    ),
                )
                for rank, chunk_id in enumerate(sorted(ids), start=1):
                    examined += 1
                    chunk = snapshot.chunks.get(chunk_id)
                    if chunk is None:
                        incomplete = "SOURCE_CELL_MISSING：候选源表行在复核前已不可用"
                        continue
                    hydrated = hydrate_table_chunk(
                        chunk, RankedItem(chunk_id, chunk.text, rank, 0), snapshot, context
                    )
                    if hydrated.item is None:
                        incomplete = "SOURCE_CELL_MISSING：候选源表行无法回查"
                        continue
                    table, gap = qualify_table_item(
                        hydrated.item, stated_identity, verify_statement=True
                    )
                    if not table.has_answer_value or table.period_start != fact.period_start:
                        if (
                            read_pdf
                            and snapshot.context_warnings
                            and gap is not None
                            and gap.startswith("PERIOD_UNRESOLVED")
                            and any(cell.locator.page_no for cell in hydrated.item.numeric_cells)
                        ):
                            incomplete = (
                                "SOURCE_CELL_MISSING：无法读取冲突复核所需的同版 PDF 期间原文"
                            )
                        continue
                    if table.unit is None or table.scale is None:
                        continue
                    if table.currency != fact.currency or comparable_unit(
                        table.unit, table.scale, table.currency
                    ) != comparable_unit(fact.unit, fact.scale, fact.currency):
                        incomplete = "UNIT_UNRESOLVED：同版源表与事实的单位不可直接比较"
                        continue
                    value = table.scaled_value
                    if value is None:
                        continue
                    qualified += 1
                    if not within_rounding_tolerance(value, fact.scaled_value):
                        conflicts.append(
                            replace(
                                table,
                                entity_id=fact.entity_id,
                                pre_rerank_rank=None,
                                final_rank=None,
                                rrf_score=None,
                                scoring_source=None,
                            )
                        )
    except TimeoutError:
        incomplete = "同版报表的冲突复核超过请求截止时间"
    return StatementRecheck(documents, examined, qualified, tuple(conflicts), incomplete)

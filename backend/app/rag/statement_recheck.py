"""Bounded, source-bound comparison of Fact dependencies with statement rows."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from dataclasses import replace
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import aliased

from app.db.models.ingest import Block, Document, Table, TableCell
from app.facts.metric_dict import ANNUAL_COMPARISON_BASE, by_code
from app.facts.models import PeriodPrecision, PeriodType, Scope
from app.facts.official_reference import OfficialReferenceManifest
from app.ingest.html_authority import layout_heading_text
from app.ingest.models import Extractor, StatementKind
from app.ingest.normalize import parse_number
from app.ingest.statements import chinese_scoped_statement_title, consolidated_statement_heading
from app.rag.evaluation import (
    EvidenceItem,
    StatementRecheck,
    _cell_locator_str,
    comparable_unit,
    qualify_table_item,
    within_rounding_tolerance,
)
from app.rag.hydration import (
    HydratedFact,
    HydratedTable,
    HydrationContext,
    HydrationFailure,
    HydrationSnapshot,
    OriginalSourceLoader,
    SourceFragment,
    SourceLocator,
    StructuredHydration,
    attach_original_pdf_context,
    hydrate_table_chunk,
    load_hydration_snapshot,
    normalize_quote,
    quote_hash,
)
from app.rag.lexical import matches_statement_label, statement_rows
from app.rag.models import ParsedQuery, PeriodWindow, RouteChannel, StructuredOutcome
from app.rag.original_pdf import OriginalPdfPageCache
from app.rag.rerank_stage import RankedItem

_ROW_LIMIT = 48
_MISSING_VARIANT_ROW = "TABLE_STRUCTURE_UNCERTAIN：已确认同版的来源缺少可比原格，冲突复核未完成"
_LAYOUT_KINDS = {
    "income": StatementKind.INCOME_STATEMENT,
    "balance": StatementKind.BALANCE_SHEET,
    "cash_flow": StatementKind.CASH_FLOW,
}


def _clipped_copy_of_fact(
    row: HydratedTable,
    answer: EvidenceItem,
    dependency: HydratedFact,
    snapshot: HydrationSnapshot,
) -> bool:
    """Prove that a conflicting PDF amount is a cut-off copy of the same Fact cell."""
    origin = dependency.fragment
    if row.fragment.report_version != origin.report_version:
        return False
    cells = row.statement_cells if row.statement_cells is not None else row.numeric_cells
    cell = next(
        (
            cell
            for cell in cells
            if cell.locator.table_ordinal is not None
            and cell.locator.row_idx is not None
            and cell.locator.col_idx is not None
            and _cell_locator_str(cell) == answer.numeric_cell_locator
        ),
        None,
    )
    if cell is None or cell.locator.page_no is None or not cell.locator.bbox or not cell.raw_text:
        return False
    page = cell.locator.page_no
    left, top, right, bottom = cell.locator.bbox
    words = [
        region
        for region in snapshot.original_pages.get((origin.doc_id, page), ())
        if region.kind == "word"
        and region.bbox[0] < right
        and region.bbox[2] > left
        and top <= (region.bbox[1] + region.bbox[3]) / 2 < bottom
        and parse_number(region.quote) is not None
    ]
    if len(words) != 1:
        return False
    (word,) = words
    whole = normalize_quote(word.quote)
    clipped = normalize_quote(cell.raw_text)
    value = parse_number(whole)
    x0, y0, x1, y1 = word.bbox
    return (
        x0 < left - 0.5
        and x1 <= right + 0.5
        and value is not None
        and answer.scale is not None
        and value * answer.scale == dependency.fact.scaled_value
        and parse_number(clipped) == cell.value
        and whole == origin.quote_normalized
        and whole != clipped
        and whole.endswith(clipped)
        and any(
            locator.page_no == page
            and locator.bbox is not None
            and locator.bbox[0] <= x0 < x1 <= locator.bbox[2]
            and locator.bbox[1] <= (y0 + y1) / 2 < locator.bbox[3]
            for locator in origin.locators
        )
    )


async def _adjacent_statement_headings(
    db: AsyncSession, context: HydrationContext, kind: StatementKind
) -> dict[UUID, tuple[str, SourceLocator]]:
    """Recover a caption for stored HTML parsed before layout captions were attached."""
    heading = aliased(Table)
    data_block, heading_block = aliased(Block), aliased(Block)
    rows = (
        await db.execute(
            select(
                Table.table_id,
                heading.ordinal,
                TableCell.row_idx,
                TableCell.col_idx,
                TableCell.raw_text,
            )
            .select_from(Table)
            .join(
                heading,
                and_(heading.doc_id == Table.doc_id, heading.ordinal == Table.ordinal - 1),
            )
            .join(
                data_block,
                and_(
                    data_block.doc_id == Table.doc_id,
                    data_block.source_table_ordinal == Table.ordinal,
                ),
            )
            .join(
                heading_block,
                and_(
                    heading_block.doc_id == heading.doc_id,
                    heading_block.source_table_ordinal == heading.ordinal,
                    heading_block.order_index == data_block.order_index - 1,
                ),
            )
            .join(TableCell, TableCell.table_id == heading.table_id)
            .where(
                Table.doc_id.in_(context.allowed_doc_ids),
                Table.extractor == Extractor.HTML_TABLE,
                Table.statement_kind == kind,
                Table.title.is_(None),
                heading.statement_kind == StatementKind.OTHER,
                heading.n_rows <= 4,
                data_block.block_type == "table",
                heading_block.block_type == "table",
                TableCell.raw_text.is_not(None),
            )
            .order_by(Table.table_id, TableCell.row_idx, TableCell.col_idx)
        )
    ).all()
    cells: dict[UUID, list[tuple[str, SourceLocator]]] = defaultdict(list)
    for table_id, ordinal, row_idx, col_idx, raw in rows:
        if raw:
            cells[table_id].append(
                (raw, SourceLocator(table_ordinal=ordinal, row_idx=row_idx, col_idx=col_idx))
            )
    qualified = {}
    for table_id, values in cells.items():
        title = layout_heading_text(raw for raw, _ in values)
        if title and _LAYOUT_KINDS.get(consolidated_statement_heading(title) or "") == kind:
            qualified[table_id] = next(one for one in values if " ".join(one[0].split()) == title)
    return qualified


async def recheck_statement_rows(
    factory: async_sessionmaker[AsyncSession],
    parsed: ParsedQuery,
    outcome: StructuredOutcome,
    hydration: StructuredHydration | None,
    *,
    parser_version: str,
    deadline: float,
    original_source: OriginalSourceLoader | None = None,
    official_references: OfficialReferenceManifest | None = None,
    pdf_pages: OriginalPdfPageCache | None = None,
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
    documents = {item.fact.doc_id for item in dependencies if item.fact.doc_id in allowed}
    examined = qualified = clipped_rows = 0
    conflicts = []
    incomplete = None
    candidates_by_metric: dict[tuple[UUID, str, str | None], set[UUID]] = {}
    try:
        async with asyncio.timeout(max(0, deadline - time.monotonic())):
            filing_documents: list[tuple[UUID, str, int]] = []
            if official_references is not None and len(allowed) > 1:
                async with factory() as db:
                    rows = (
                        await db.execute(
                            select(Document.doc_id, Document.file_hash, Document.version).where(
                                Document.doc_id.in_(allowed)
                            )
                        )
                    ).all()
                    filing_documents = [
                        (doc_id, file_hash, version) for doc_id, file_hash, version in rows
                    ]
            for dependency in dependencies:
                fact = dependency.fact
                metric = by_code(ANNUAL_COMPARISON_BASE.get(fact.metric_code, fact.metric_code))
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
                origin = dependency.fragment
                expected_versions = {fact.doc_id: (origin.document_hash, origin.source_version)}
                if (
                    official_references is not None
                    and (filing := official_references.filing_version(origin.document_hash))
                    is not None
                ):
                    expected_versions.update(
                        (doc_id, (file_hash, version))
                        for doc_id, file_hash, version in filing_documents
                        if doc_id != fact.doc_id
                        and version == origin.source_version
                        and official_references.filing_version(file_hash) == filing
                    )
                documents.update(expected_versions)
                context = HydrationContext(frozenset(expected_versions), parser_version)
                pending_variants = set(expected_versions) - {fact.doc_id}
                bound_label = dependency.source_row_label
                concept = (
                    dependency.inline_concept
                    if pending_variants
                    and bound_label
                    and not matches_statement_label(metric, bound_label)
                    else None
                )
                source_label = bound_label if concept is not None else None
                key = (fact.doc_id, metric.code, source_label)
                async with factory() as db:
                    headings = (
                        await _adjacent_statement_headings(db, context, metric.statement)
                        if pending_variants
                        else {}
                    )
                    if key not in candidates_by_metric:
                        scope = tuple(sorted(expected_versions))
                        candidates_by_metric[key] = (
                            await statement_rows(
                                db,
                                scope,
                                metric,
                                scoped_table_ids=headings.keys(),
                                source_row_label=source_label,
                            )
                            if headings or source_label is not None
                            else await statement_rows(db, scope, metric)
                        )
                    ids = candidates_by_metric[key]
                    if len(ids) + examined > _ROW_LIMIT:
                        incomplete = "TABLE_STRUCTURE_UNCERTAIN：同版报表的冲突检查超出候选上限"
                        break
                    if not ids:
                        if pending_variants:
                            incomplete = _MISSING_VARIANT_ROW
                        continue
                    snapshot = await load_hydration_snapshot(
                        db,
                        chunk_ids=ids,
                        doc_ids=context.allowed_doc_ids,
                        include_fiscal_notes=original_source is not None
                        and period.has_annual_week_length,
                    )
                if any(
                    (document := snapshot.documents.get(doc_id)) is None
                    or (document.file_hash, document.version) != expected
                    for doc_id, expected in expected_versions.items()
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
                scoped_pdf = original_source is not None and any(
                    table.page_no is not None and chinese_scoped_statement_title(table.title or "")
                    for table in snapshot.tables.values()
                )
                if read_pdf or scoped_pdf or (pending_variants and original_source is not None):
                    snapshot = await attach_original_pdf_context(
                        snapshot, original_source, context.allowed_doc_ids, pdf_pages=pdf_pages
                    )
                stated_identity = replace(
                    parsed,
                    constraints=replace(
                        parsed.constraints,
                        allowed_doc_ids=context.allowed_doc_ids,
                        metric_code=metric.code,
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
                        if hydrated.failure in {
                            HydrationFailure.STATEMENT_BOUNDARY,
                            HydrationFailure.CLIPPED_ROW_LABEL,
                        }:
                            continue
                        incomplete = "SOURCE_CELL_MISSING：候选源表行无法回查"
                        continue
                    row = hydrated.item
                    if (
                        headings
                        and chunk.table_id is not None
                        and (heading := headings.get(chunk.table_id)) is not None
                    ):
                        title, locator = heading
                        normalized = normalize_quote(title)
                        source: SourceFragment = replace(
                            row.fragment,
                            quote=title,
                            quote_normalized=normalized,
                            quote_hash=quote_hash(normalized),
                            locators=(locator,),
                        )
                        row = replace(
                            row,
                            table_title=title,
                            context_fragments=(*row.context_fragments, source),
                        )
                    table, gap = qualify_table_item(
                        row, stated_identity, verify_statement=True, required_inline_concept=concept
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
                    disagrees = not within_rounding_tolerance(value, fact.scaled_value)
                    if (
                        disagrees
                        and scoped_pdf
                        and _clipped_copy_of_fact(row, table, dependency, snapshot)
                    ):
                        clipped_rows += 1
                        continue
                    pending_variants.discard(table.source_fragments[0].doc_id)
                    qualified += 1
                    if disagrees:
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
                if pending_variants and incomplete is None:
                    incomplete = _MISSING_VARIANT_ROW
    except TimeoutError:
        incomplete = "同版报表的冲突复核超过请求截止时间"
    return StatementRecheck(
        tuple(sorted(documents)), examined, qualified, tuple(conflicts), incomplete, clipped_rows
    )

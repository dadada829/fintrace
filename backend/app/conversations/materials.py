"""Read current document identity and verified resolver metadata from selected documents."""

from collections import defaultdict
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.conversations.resolver import AnnualPeriod, SelectedDocument
from app.conversations.schemas import SourceIdentity
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document, Table, TableCell
from app.errors import RunStateConflictError
from app.facts.models import PeriodPrecision, PeriodType
from app.rag.hydration import LOCATOR_VERSION
from app.rag.models import PeriodWindow
from app.rag.query_analysis import shift_year


async def current_sources(db: AsyncSession, doc_ids: set[UUID]) -> frozenset[SourceIdentity]:
    result = await db.execute(
        select(Document.doc_id, Document.file_hash, Document.version).where(
            Document.doc_id.in_(doc_ids)
        )
    )
    # Match the current P3 hydration identity. Document does not store parser version.
    return frozenset(
        SourceIdentity(
            doc_id=doc_id,
            document_hash=file_hash,
            source_version=version,
            parser_version=__version__,
            locator_version=LOCATOR_VERSION,
        )
        for doc_id, file_hash, version in result
    )


async def load_selected(
    db: AsyncSession, sources: frozenset[SourceIdentity]
) -> tuple[SelectedDocument, ...]:
    doc_ids = {source.doc_id for source in sources}
    jobs = await db.execute(
        select(
            FactProductionJob.doc_id,
            Entity.entity_id,
            Entity.name,
            Entity.ticker,
            FactProductionJob.entity_value,
            FactProductionJob.issuer_evidence,
        )
        .join(Entity, Entity.entity_id == FactProductionJob.entity_id)
        .join(Document, Document.doc_id == FactProductionJob.doc_id)
        .where(
            FactProductionJob.doc_id.in_(doc_ids),
            FactProductionJob.status == "succeeded",
            FactProductionJob.source_file_sha256 == Document.file_hash,
        )
    )
    bindings: dict[UUID, dict[UUID, set[str]]] = defaultdict(lambda: defaultdict(set))
    for doc_id, entity_id, name, ticker, identifier, evidence in jobs:
        reported = (evidence.get("identity") or {}).get("name")
        bindings[doc_id][entity_id].update(
            value
            for value in (name, ticker, identifier, reported)
            if isinstance(value, str) and value
        )
    periods = await db.execute(
        select(Table.doc_id, Fact.entity_id, Fact.period_start, Fact.period_end)
        .join(TableCell, TableCell.table_id == Table.table_id)
        .join(Fact, Fact.source_cell_id == TableCell.cell_id)
        .where(
            Table.doc_id.in_(doc_ids),
            Fact.period_type == PeriodType.DURATION,
            Fact.period_precision == PeriodPrecision.EXACT,
            Fact.superseded_by.is_(None),
            Fact.xbrl_agreement != "mismatch",
        )
        .distinct()
    )
    annual: dict[UUID, set[AnnualPeriod]] = defaultdict(set)
    calendar: dict[UUID, set[bool]] = defaultdict(set)
    for doc_id, entity_id, start, end in periods:
        if (
            start is None
            or start != shift_year(end) + timedelta(days=1)
            or set(bindings[doc_id]) != {entity_id}
        ):
            continue
        is_calendar = (start.month, start.day, end.month, end.day) == (1, 1, 12, 31)
        calendar[doc_id].add(is_calendar)
        if is_calendar:
            annual[doc_id].add(
                AnnualPeriod(
                    end.year, PeriodWindow(PeriodType.DURATION, start, end, PeriodPrecision.EXACT)
                )
            )
    docs = []
    for source in sorted(sources, key=lambda one: one.doc_id):
        key = source.doc_id
        entity_id = next(iter(bindings[key])) if len(bindings[key]) == 1 else None
        if len(bindings[key]) > 1:
            # The caller must not treat a conflicting document as an anonymous document
            # attached to a unique issuer in the remaining scope.
            raise RunStateConflictError("所选报告的主体绑定存在冲突")
        calendar_year_end = next(iter(calendar[key])) if len(calendar[key]) == 1 else None
        docs.append(
            SelectedDocument(
                source,
                entity_id,
                tuple(sorted(bindings[key][entity_id])) if entity_id is not None else (),
                calendar_year_end,
                tuple(sorted(annual[key], key=lambda one: one.fiscal_year)),
            )
        )
    return tuple(docs)

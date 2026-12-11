"""Read current document identity and verified resolver metadata from selected documents."""

import re
from collections import defaultdict
from datetime import timedelta
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.conversations.resolver import AnnualPeriod, SelectedDocument
from app.conversations.schemas import SourceIdentity
from app.db.models.fact_jobs import FactProductionJob
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.errors import RunStateConflictError
from app.facts.models import PeriodPrecision, PeriodType
from app.ingest.models import BlockKind, SourceKind
from app.rag.hydration import LOCATOR_VERSION
from app.rag.models import PeriodWindow
from app.rag.query_analysis import shift_year

_A_SHARE_NAME_STEM = re.compile(
    r"([\u3400-\u9fff]{4,}?)(?:股份有限公司|股份公司|有限责任公司|有限公司)"
)
_A_SHARE_MARKETS = {"cn-sse", "cn-szse", "cn-bse"}
_STOCK_SHORT_NAME_ROW = re.compile(
    r"(?:股票|证券)简称\s*[:：]?\s*(\*?ST\s*)?"
    r"([\u3400-\u9fff][\u3400-\u9fffA-Za-z0-9]{1,19})\s+"
    r"(?:股票|证券)代码\s*[:：]?\s*([0-9]{6})",
    re.IGNORECASE,
)
_COVER_STOCK_SHORT_NAME_ROW = re.compile(
    r"公司代码\s*[:：]\s*([0-9]{6})\s+公司简称\s*[:：]\s*(\*?ST\s*)?"
    r"([\u3400-\u9fff][\u3400-\u9fffA-Za-z0-9]{1,19})",
    re.IGNORECASE,
)


def _a_share_name_stem(name: str) -> str:
    match = _A_SHARE_NAME_STEM.fullmatch(name)
    return match[1] if match else ""


def _stock_short_name(text: str, code: str, *, cover: bool = False) -> str | None:
    # Accept a complete issuer declaration row. A short-name field alone does
    # not establish which security the disclosure describes.
    normalized = " ".join(text.split())
    match = _STOCK_SHORT_NAME_ROW.fullmatch(normalized)
    if match is not None and match[3] == code:
        return (match[1] or "").strip() + match[2]
    if cover and (match := _COVER_STOCK_SHORT_NAME_ROW.fullmatch(normalized)) and match[1] == code:
        return (match[2] or "").strip() + match[3]
    return None


async def _declared_stock_short_names(
    db: AsyncSession, codes: dict[UUID, set[str]]
) -> dict[UUID, str]:
    verified = {doc_id: next(iter(values)) for doc_id, values in codes.items() if len(values) == 1}
    if not verified:
        return {}
    # Bound the block search before joining pages. Otherwise PostgreSQL can drive
    # the join from every text-layer page and rescan each selected report repeatedly.
    candidates_query = (
        select(Block.doc_id, Block.text, Block.page_no)
        .where(
            Block.doc_id.in_(verified),
            Block.page_no.between(1, 12),
            Block.block_type == BlockKind.PARA,
            Block.bbox.is_not(None),
            or_(
                Block.text.startswith("股票简称"),
                Block.text.startswith("证券简称"),
                and_(Block.page_no == 1, Block.text.startswith("公司代码")),
            ),
        )
        .cte("stock_name_candidates")
        .prefix_with("MATERIALIZED", dialect="postgresql")
    )
    rows = await db.execute(
        select(candidates_query.c.doc_id, candidates_query.c.text, candidates_query.c.page_no)
        .join(
            Page,
            and_(
                Page.doc_id == candidates_query.c.doc_id, Page.page_no == candidates_query.c.page_no
            ),
        )
        .join(Document, Document.doc_id == candidates_query.c.doc_id)
        .where(
            Document.source_kind.in_((SourceKind.NATIVE_PDF, SourceKind.SCANNED_PDF)),
            Page.text_layer_ok.is_(True),
        )
    )
    candidates: dict[UUID, set[str]] = defaultdict(set)
    for doc_id, text, page_no in rows:
        if text and (alias := _stock_short_name(text, verified[doc_id], cover=page_no == 1)):
            candidates[doc_id].add(alias)
    return {
        doc_id: next(iter(aliases)) for doc_id, aliases in candidates.items() if len(aliases) == 1
    }


async def current_sources(
    db: AsyncSession, doc_ids: set[UUID], *, lock: bool = False
) -> frozenset[SourceIdentity]:
    query = select(Document.doc_id, Document.file_hash, Document.version).where(
        Document.doc_id.in_(doc_ids)
    )
    if lock:
        query = query.order_by(Document.doc_id).with_for_update(read=True, of=Document)
    result = await db.execute(query)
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
            FactProductionJob.entity_namespace,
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
    codes: dict[UUID, set[str]] = defaultdict(set)
    for doc_id, entity_id, name, ticker, namespace, identifier, evidence in jobs:
        reported = (evidence.get("identity") or {}).get("name")
        stem = (
            _a_share_name_stem(name)
            if namespace in _A_SHARE_MARKETS and isinstance(name, str)
            else ""
        )
        bindings[doc_id][entity_id].update(
            value
            for value in (name, ticker, identifier, reported, stem)
            if isinstance(value, str) and value
        )
        if namespace in _A_SHARE_MARKETS and identifier:
            codes[doc_id].add(identifier)
    for doc_id, short_name in (await _declared_stock_short_names(db, codes)).items():
        if len(bindings[doc_id]) == 1:
            next(iter(bindings[doc_id].values())).add(short_name)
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

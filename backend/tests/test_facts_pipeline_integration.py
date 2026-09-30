"""真实报表快照 → L1/L2 → P2 → 查询/计算；真实数据库，结束 rollback。"""

import json
from copy import deepcopy
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.config.settings import EnvSettings
from app.db.models.facts import Entity
from app.db.models.ingest import TableCell
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.chunk_lifecycle import rebuild_table_chunks
from app.facts.committer import commit_facts
from app.facts.extractor import extract_table
from app.facts.models import PeriodType, Scope
from app.facts.pipeline import run_facts_pipeline
from app.facts.query import query_facts
from app.facts.xbrl import parse_companyfacts
from app.ingest.models import PageData, ParseResult, SourceKind, StatementKind, TableData
from app.ingest.quality import compute_quality
from app.ingest.store import store_document

pytestmark = pytest.mark.integration
FIXTURES = Path(__file__).parent / "fixtures/p2"


@pytest_asyncio.fixture
async def session():
    init_engine(EnvSettings().database_url)
    try:
        async with get_session_factory()() as session:
            yield session
            await session.rollback()
    finally:
        await dispose_engine()


async def seed(session):
    raw = json.loads((FIXTURES / "msft-10k-tables.json").read_text(encoding="utf-8"))[1]
    table = TableData(
        grid=raw["grid"],
        header_rows=raw["header_rows"],
        ordinal=25,
        title="Consolidated balance sheets",
        statement_kind=StatementKind.BALANCE_SHEET,
        unit="million",
        scale=1_000_000,
        currency="USD",
        cell_periods={
            tuple(map(int, k.split(","))): tuple(v) for k, v in raw["cell_periods"].items()
        },
        cell_concepts={tuple(map(int, k.split(","))): v for k, v in raw["cell_concepts"].items()},
    )
    table.quality = compute_quality(table)
    parsed = ParseResult(
        source_kind=SourceKind.HTML_FILING, pages=[PageData(page_no=0, tables=[table])]
    )
    stored = await store_document(
        session,
        data=json.dumps(raw).encode(),
        result=parsed,
        filename="msft-real-table-fixture.json",
    )
    entity = Entity(name="MSFT-P2-real-roundtrip", ticker="MSFT", reporting_currency="USD")
    session.add(entity)
    await session.flush()
    return entity, stored.doc_id, parsed, table


async def test_candidate_value_must_equal_its_real_source_cell(session):
    entity, doc, _, table = await seed(session)
    candidates = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    assets = next(candidate for candidate in candidates if candidate.metric_code == "total_assets")
    assert assets.value is not None
    forged = replace(assets, value=assets.value + 1)
    report = await commit_facts(
        session, entity_id=entity.entity_id, document_id=doc, candidates=[forged]
    )
    assert report.written == 0
    assert report.gaps == 1
    assert await query_facts(session, entity_id=entity.entity_id, metric_code="total_assets") == []


async def test_real_pipeline_preserves_cell_value_and_computes_ratio(session):
    entity, doc, parsed, _ = await seed(session)
    observations = parse_companyfacts(
        json.loads((FIXTURES / "789019-companyfacts.json").read_text(encoding="utf-8"))
    )
    observations = [
        obs
        for obs in observations
        if obs.period_start is None and obs.period_end.year in {2024, 2025}
    ]
    report = await run_facts_pipeline(
        session,
        entity_id=entity.entity_id,
        document_id=doc,
        parsed=parsed,
        entity_key="789019",
        observations=observations,
    )
    assert report.commit.written > 0 and report.commit.unresolved_cells == 0
    assets = await query_facts(
        session,
        entity_id=entity.entity_id,
        metric_code="total_assets",
        period_end=date(2025, 6, 30),
        currency="USD",
    )
    assert len(assets) == 1 and assets[0].value == Decimal("619003")
    source = (
        await session.execute(
            select(TableCell).where(TableCell.cell_id == assets[0].source.cell_id)
        )
    ).scalar_one()
    assert source.value_num == assets[0].value and assets[0].source.chunk_id
    assert assets[0].xbrl_agreement == "match"
    ratio = next(
        r
        for r in report.calculations
        if r.metric_code == "debt_to_assets" and assets[0].fact_id in r.input_fact_ids
    )
    assert ratio.value == Decimal("275524") / Decimal("619003")
    second = await run_facts_pipeline(
        session,
        entity_id=entity.entity_id,
        document_id=doc,
        parsed=parsed,
        entity_key="789019",
        observations=observations,
    )
    assert second.commit.written == 0 and second.extraction_gaps_written == 0


async def test_quarter_and_year_with_same_end_remain_separate(session):
    entity, doc, _, table = await seed(session)
    candidate = next(
        c
        for c in extract_table(table, scope=Scope.CONSOLIDATED).candidates
        if c.metric_code == "total_assets"
    )
    # 机制测试：两个发生额身份分别使用可寻址原格。
    fy = replace(
        candidate,
        metric_code="net_income",
        period_type=PeriodType.DURATION,
        period_start=date(2025, 1, 1),
    )
    q = replace(fy, period_start=date(2025, 4, 1))
    await run_facts_pipeline(
        session,
        entity_id=entity.entity_id,
        document_id=doc,
        parsed=ParseResult(source_kind=SourceKind.HTML_FILING),
        entity_key="fixture",
    )
    report = await commit_facts(
        session, entity_id=entity.entity_id, document_id=doc, candidates=[fy, q]
    )
    assert report.written == 2
    await session.flush()
    rows = await query_facts(
        session, entity_id=entity.entity_id, metric_code="net_income", period_start=date(2025, 4, 1)
    )
    assert len(rows) == 1 and rows[0].period_start == date(2025, 4, 1)


async def test_rebuild_keeps_fact_chunk_identity_and_rejects_changed_source(session):
    entity, doc, parsed, table = await seed(session)
    await run_facts_pipeline(
        session, entity_id=entity.entity_id, document_id=doc, parsed=parsed, entity_key="789019"
    )
    before = await query_facts(session, entity_id=entity.entity_id, metric_code="total_assets")
    ids = {fact.fact_id: fact.source.chunk_id for fact in before}
    await rebuild_table_chunks(session, document_id=doc, table=table)
    after = await query_facts(session, entity_id=entity.entity_id, metric_code="total_assets")
    assert {fact.fact_id: fact.source.chunk_id for fact in after} == ids
    changed = deepcopy(table)
    changed.grid[27][3] = "0"
    with pytest.raises(ValueError, match="源格不同"):
        await rebuild_table_chunks(session, document_id=doc, table=changed)

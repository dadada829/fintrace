"""本轮 MSFT 真实异值输入：缺口账目与重跑必须保持一致。"""

import json
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import func, select

from app.config.settings import EnvSettings
from app.db.models.facts import Entity, FactGap
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.committer import commit_facts, seed_metric_dict
from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.ingest.models import PageData, ParseResult, SourceKind, StatementKind, TableData
from app.ingest.quality import compute_quality
from app.ingest.store import store_document

pytestmark = pytest.mark.integration
FIXTURE = Path(__file__).parent / "fixtures/p2/msft-net-income-conflict-v1.json"


@pytest_asyncio.fixture
async def real_conflict():
    raw = json.loads(FIXTURE.read_bytes())
    tables, candidates = [], []
    for record in raw["tables"]:
        table = TableData(
            grid=record["grid"],
            ordinal=record["ordinal"],
            title=record["title"],
            header_rows=record["header_rows"],
            statement_kind=StatementKind(record["statement_kind"]),
            unit=record["unit"],
            scale=record["scale"],
            currency=record["currency"],
            source_authority=record["source_authority"],
            cell_periods={
                tuple(map(int, k.split(","))): tuple(v) for k, v in record["cell_periods"].items()
            },
            cell_concepts={
                tuple(map(int, k.split(","))): v for k, v in record["cell_concepts"].items()
            },
            cell_currencies={
                tuple(map(int, k.split(","))): v for k, v in record["cell_currencies"].items()
            },
        )
        table.quality = compute_quality(table)
        tables.append(table)
        candidates.extend(
            c
            for c in extract_table(table, scope=Scope(record["scope"])).candidates
            if c.metric_code == "net_income"
        )
    init_engine(EnvSettings().database_url)
    try:
        async with get_session_factory()() as session:
            await seed_metric_dict(session)
            stored = await store_document(
                session,
                data=FIXTURE.read_bytes(),
                filename=FIXTURE.name,
                result=ParseResult(
                    source_kind=SourceKind.HTML_FILING, pages=[PageData(page_no=0, tables=tables)]
                ),
            )
            entity = Entity(name="MSFT-real-conflict-acceptance")
            session.add(entity)
            await session.flush()
            yield session, entity.entity_id, stored.doc_id, candidates
            await session.rollback()
    finally:
        await dispose_engine()


async def test_facts_real_conflict_report_counts_actual_new_gap_rows(real_conflict):
    session, entity_id, document_id, candidates = real_conflict
    report = await commit_facts(
        session, entity_id=entity_id, document_id=document_id, candidates=candidates
    )
    await session.flush()
    actual = await session.scalar(
        select(func.count()).select_from(FactGap).where(FactGap.entity_id == entity_id)
    )
    assert report.rejected_conflicts == 2 and actual == 1
    assert report.gaps == actual


async def test_facts_real_conflict_replay_does_not_change_gap_reason_or_count(real_conflict):
    session, entity_id, document_id, candidates = real_conflict
    await commit_facts(session, entity_id=entity_id, document_id=document_id, candidates=candidates)
    await session.flush()
    before = (
        (await session.execute(select(FactGap).where(FactGap.entity_id == entity_id)))
        .scalars()
        .all()
    )
    replay = await commit_facts(
        session, entity_id=entity_id, document_id=document_id, candidates=candidates
    )
    await session.flush()
    after = (
        (await session.execute(select(FactGap).where(FactGap.entity_id == entity_id)))
        .scalars()
        .all()
    )
    assert replay.written == 0 and replay.gaps == 0 and replay.rejected_conflicts == 2
    assert [(g.gap_id, g.reason) for g in before] == [(g.gap_id, g.reason) for g in after]


@pytest.mark.parametrize(
    "legacy",
    [
        "同批异值冲突：按权威度保留候选，拒收此来源",
        "跨表异值冲突：现有来源权威度更高或相同，拒收候选",
    ],
)
async def test_facts_real_conflict_legacy_reason_is_preserved_without_new_gap(
    real_conflict, legacy
):
    session, entity_id, document_id, candidates = real_conflict
    await commit_facts(session, entity_id=entity_id, document_id=document_id, candidates=candidates)
    await session.flush()
    existing = (
        await session.execute(select(FactGap).where(FactGap.entity_id == entity_id))
    ).scalar_one()
    original_id = existing.gap_id
    existing.reason = legacy
    await session.flush()
    replay = await commit_facts(
        session, entity_id=entity_id, document_id=document_id, candidates=candidates
    )
    await session.flush()
    assert replay.gaps == 0
    rows = (
        (await session.execute(select(FactGap).where(FactGap.entity_id == entity_id)))
        .scalars()
        .all()
    )
    assert [(g.gap_id, g.reason) for g in rows] == [(original_id, legacy)]

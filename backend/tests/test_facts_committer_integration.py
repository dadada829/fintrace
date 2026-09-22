"""真实 PostgreSQL 上的 Facts Committer 测试（**不需要网络**）。

**默认不跑**（标记 `integration`）：

```bash
.venv/Scripts/python.exe -m pytest -m integration tests/test_facts_committer_integration.py
```

约定（同其他集成测试）：全程一个事务、结束 rollback。

验的是单测覆盖不到、只在真库上成立的行为：

1. **同值重复不计冲突**（P2-3）：同身份同值的第二个候选记 `duplicates`，
   `rejected_conflicts` 不动，库里仍然一行；
2. **异值才是冲突**：同身份不同值 → `rejected_conflicts`，先到者保留；
3. **库内已有同值事实再提交**同样记 duplicates（跨批次那条路径）；
4. **溯源闭环**：`(ordinal, row, col)` → `table_cells.cell_id` 解析失败时
   候选进 `fact_gaps` 而不是 facts。

P2-1/P2-3 的落库级数字由 `scripts/p2_facts_e2e.py` 出（6 份真实申报），
这里只钉最小机制。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio

from app.config.settings import EnvSettings
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Document, Table, TableCell
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.committer import commit_facts, seed_metric_dict
from app.facts.models import ExtractorKind, FactCandidate, PeriodType, Scope
from app.ingest.models import Extractor, SourceKind

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def session():
    settings = EnvSettings()
    init_engine(settings.database_url)
    factory = get_session_factory()
    async with factory() as s:
        yield s
        await s.rollback()
    await dispose_engine()


async def _seed(session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """metric_dict + entity + document + table + 两个 table_cells。"""
    await seed_metric_dict(session)
    entity = Entity(name="integration-committer-test")
    session.add(entity)
    await session.flush()
    doc = Document(file_hash="1" * 64, source_kind=SourceKind.HTML_FILING, filename="t.htm")
    session.add(doc)
    await session.flush()
    table = Table(doc_id=doc.doc_id, ordinal=1, n_rows=5, n_cols=3, extractor=Extractor.HTML_TABLE)
    session.add(table)
    await session.flush()
    cells = []
    for row_idx in (2, 3):
        cell = TableCell(table_id=table.table_id, row_idx=row_idx, col_idx=1, raw_text="x")
        session.add(cell)
        cells.append(cell)
    await session.flush()
    return entity.entity_id, doc.doc_id, cells


def _candidate(cell_row: int, value: Decimal, **overrides) -> FactCandidate:
    defaults = {
        "metric_code": "total_assets",
        "value": value,
        "source_table_ordinal": 1,
        "source_cell": (cell_row, 1),
        "label": "Total assets",
        "period_end": date(2025, 12, 31),
        "period_type": PeriodType.POINT_IN_TIME,
        "scope": Scope.CONSOLIDATED,
        "unit": "million",
        "scale": 1_000_000,
        "extractor": ExtractorKind.RULE,
    }
    defaults.update(overrides)
    return FactCandidate(**defaults)


class TestCommitFactsOnRealDb:
    async def test_same_value_is_duplicate_not_conflict(self, session):
        """P2-3：同身份同值 → duplicates，不是 conflicts；库里只有一行。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[
                _candidate(2, Decimal("4424900"), label="Total assets"),
                _candidate(3, Decimal("4424900"), label="Selected data Total assets"),
            ],
        )
        assert report.written == 1
        assert report.duplicates == 1
        assert report.rejected_conflicts == 0
        assert "同值" in report.summary()
        await session.flush()
        rows = (await session.execute(_all_facts(entity_id))).scalars().all()
        assert len(rows) == 1
        assert rows[0].value_num == Decimal("4424900")

    async def test_different_value_is_conflict_keeps_first(self, session):
        """同身份异值 → conflicts；先到者留下（值不翻）。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[
                _candidate(2, Decimal("4424900"), label="Total assets"),
                _candidate(3, Decimal("710044"), label="Total assets (parent-ish row)"),
            ],
        )
        assert report.written == 1
        assert report.duplicates == 0
        assert report.rejected_conflicts == 1
        await session.flush()
        rows = (await session.execute(_all_facts(entity_id))).scalars().all()
        assert [r.value_num for r in rows] == [Decimal("4424900")]

    async def test_existing_same_value_across_batches_is_duplicate(self, session):
        """跨批次：库里已有同值事实，再提交同样记 duplicates 而不是冲突。"""
        entity_id, doc_id, _cells = await _seed(session)
        first = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"))],
        )
        assert first.written == 1
        await session.flush()
        second = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(3, Decimal("4424900"), label="再来一次同值")],
        )
        assert second.written == 0
        assert second.duplicates == 1
        assert second.rejected_conflicts == 0

    async def test_unresolvable_source_cell_lands_in_gaps(self, session):
        """溯源失败 → fact_gaps，不写 facts（坐标 (99, 1) 不存在）。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"), source_cell=(99, 1))],
        )
        assert report.written == 0
        assert report.unresolved_cells == 1
        await session.flush()
        gaps = (await session.execute(_all_gaps(entity_id))).scalars().all()
        assert len(gaps) == 1
        assert "溯源失败" in gaps[0].reason

    async def test_incomplete_caliber_lands_in_gaps(self, session):
        """口径不全 → fact_gaps（I5：缺口径不进 facts）。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"), scope=None)],
        )
        assert report.written == 0
        assert report.gaps == 1
        await session.flush()
        assert (
            "scope"
            in (await session.execute(_all_gaps(entity_id))).scalars().all()[0].missing_fields
        )


def _all_facts(entity_id: uuid.UUID):
    from sqlalchemy import select

    return select(Fact).where(Fact.entity_id == entity_id)


def _all_gaps(entity_id: uuid.UUID):
    from sqlalchemy import select

    return select(FactGap).where(FactGap.entity_id == entity_id)

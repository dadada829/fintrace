"""真实 PostgreSQL 上的 `query_facts` 集成测试（**不需要网络**）。

**默认不跑**（标记 `integration`，同 README 质量门口径）：

```bash
.venv/Scripts/python.exe -m pytest -m integration tests/test_facts_query_integration.py
```

约定（同 test_embedding_store_integration.py）：全程一个事务、结束 rollback；
库不可达时由 `scripts/run_integration.py` 统一起步（打印 SKIP 并退出 0）。

验的是单测编译校验够不着的四件事（P2-2 的契约）：
1. `scope` 过滤真的把合并口径与母公司口径分开（jpm 4,424,900 vs 710,044
   这类数量级差是 P2-1 的原始痛点）；
2. `superseded_by` 旧事实默认不可见、显式要才返回；
3. 多期间/多来源时的**确定性排序**（rank → confidence → period_end → fact_id）；
4. `to_view` 的坐标能回读到 `table_cells`（溯源闭环）。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio

from app.config.settings import EnvSettings
from app.db.models.facts import Entity, Fact
from app.db.models.ingest import Document, Table, TableCell
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.committer import seed_metric_dict
from app.facts.query import query_facts, resolve_entity_id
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


async def _seed(session) -> tuple[uuid.UUID, uuid.UUID, int]:
    """最小依赖链：metric_dict → document → table → table_cell → entity。

    返回 `(entity_id, cell_id, table_ordinal)`。`seed_metric_dict` 是幂等的
    （库里已有的跳过），顺带验了这条路径。
    """
    await seed_metric_dict(session)

    entity = Entity(name="integration-query-test")
    session.add(entity)
    await session.flush()

    doc = Document(
        file_hash="0" * 64,
        source_kind=SourceKind.HTML_FILING,
        filename="integration-query-test.htm",
    )
    session.add(doc)
    await session.flush()

    table = Table(
        doc_id=doc.doc_id,
        ordinal=24,
        n_rows=20,
        n_cols=10,
        title="Consolidated Balance Sheets",
        extractor=Extractor.HTML_TABLE,
    )
    session.add(table)
    await session.flush()

    cell = TableCell(table_id=table.table_id, row_idx=17, col_idx=4, raw_text="4,424,900")
    session.add(cell)
    await session.flush()
    return entity.entity_id, cell.cell_id, table.ordinal


async def _fact(session, *, entity_id, cell_id, **overrides) -> Fact:
    defaults = {
        "entity_id": entity_id,
        "metric_code": "total_assets",
        "scope": "consolidated",
        "period_type": "point_in_time",
        "period_end": date(2025, 12, 31),
        "unit": "million",
        "scale": 1_000_000,
        "value_num": Decimal("4424900"),
        "source_cell_id": cell_id,
        "source_table_ordinal": 24,
        "source_row": 17,
        "source_col": 4,
        "label": "Total assets",
        "extractor": "rule",
        "confidence": Decimal("0.9"),
        "unit_source": "table",
        "period_precision": "exact",
    }
    defaults.update(overrides)
    fact = Fact(**defaults)
    session.add(fact)
    await session.flush()
    return fact


class TestQueryFactsOnRealDb:
    async def test_scope_filter_separates_calibers(self, session):
        """合并口径与母公司口径必须可分开（P2-1 的原始痛点）。"""
        entity_id, cell_id, _ordinal = await _seed(session)
        await _fact(session, entity_id=entity_id, cell_id=cell_id, value_num=Decimal("4424900"))
        await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            scope="parent",
            value_num=Decimal("710044"),
        )
        consolidated = await query_facts(
            session, entity_id=entity_id, metric_code="total_assets", scope="consolidated"
        )
        parent = await query_facts(
            session, entity_id=entity_id, metric_code="total_assets", scope="parent"
        )
        both = await query_facts(session, entity_id=entity_id, metric_code="total_assets")
        assert [v.value for v in consolidated] == [Decimal("4424900")]
        assert [v.value for v in parent] == [Decimal("710044")]
        assert len(both) == 2
        assert {v.scope for v in both} == {"consolidated", "parent"}

    async def test_period_filter_and_order(self, session):
        """多期间时 period_end 倒序，且 period_end 过滤精确生效。"""
        entity_id, cell_id, _ordinal = await _seed(session)
        await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            period_end=date(2024, 12, 31),
            value_num=Decimal("4002814"),
        )
        await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            period_end=date(2025, 12, 31),
            value_num=Decimal("4424900"),
        )
        views = await query_facts(session, entity_id=entity_id, metric_code="total_assets")
        assert [v.period_end for v in views] == [date(2025, 12, 31), date(2024, 12, 31)]
        only_2024 = await query_facts(
            session, entity_id=entity_id, metric_code="total_assets", period_end=date(2024, 12, 31)
        )
        assert [v.value for v in only_2024] == [Decimal("4002814")]

    async def test_superseded_hidden_unless_requested(self, session):
        """旧事实（superseded_by 非空）默认不可见；显式要才返回。"""
        entity_id, cell_id, _ordinal = await _seed(session)
        old = await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            period_end=date(2024, 12, 31),
            value_num=Decimal("4002814"),
        )
        new = await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            period_end=date(2025, 12, 31),
            value_num=Decimal("4424900"),
        )
        old.superseded_by = new.fact_id
        await session.flush()
        visible = await query_facts(session, entity_id=entity_id, metric_code="total_assets")
        assert all(v.fact_id != old.fact_id for v in visible)
        assert [v.period_end for v in visible] == [date(2025, 12, 31)]
        with_old = await query_facts(
            session, entity_id=entity_id, metric_code="total_assets", include_superseded=True
        )
        assert any(v.fact_id == old.fact_id for v in with_old)

    async def test_same_identity_supersede_is_writable(self, session):
        """F-03：更正公告（同身份版本链）现在写得进去。

        失败样例（修复前真实输出）：同身份插新行即
        `UniqueViolationError ... uq_facts_identity` —— 版本链的写入路径
        根本不存在。现有 `test_superseded_hidden_unless_requested` 用不同
        period_end 造旧/新两行，绕开了身份碰撞，从没测过这条路径。
        """
        entity_id, cell_id, _ordinal = await _seed(session)
        old = await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            period_end=date(2024, 12, 31),
            value_num=Decimal("4002814"),
        )
        new = await _fact(
            session,
            entity_id=entity_id,
            cell_id=cell_id,
            period_end=date(2024, 12, 31),
            value_num=Decimal("4002815"),  # 更正后的值
            label="Total assets (restated)",
            superseded_by=old.fact_id,  # 先作为非当前行插入，避免两个当前值同时存在
        )
        old.superseded_by = new.fact_id
        await session.flush()
        new.superseded_by = None
        await session.flush()

        visible = await query_facts(
            session, entity_id=entity_id, metric_code="total_assets", period_end=date(2024, 12, 31)
        )
        assert [v.fact_id for v in visible] == [new.fact_id]
        assert [v.value for v in visible] == [Decimal("4002815")]
        with_old = await query_facts(
            session,
            entity_id=entity_id,
            metric_code="total_assets",
            period_end=date(2024, 12, 31),
            include_superseded=True,
        )
        assert {v.fact_id for v in with_old} == {old.fact_id, new.fact_id}

    async def test_second_live_row_still_violates_identity(self, session):
        """对照：未取代的同身份第二行仍然被唯一索引拒（防线没被部分索引拆掉）。"""
        entity_id, cell_id, _ordinal = await _seed(session)
        await _fact(session, entity_id=entity_id, cell_id=cell_id)
        from sqlalchemy.exc import IntegrityError

        with pytest.raises(IntegrityError):
            await _fact(session, entity_id=entity_id, cell_id=cell_id)
        await session.rollback()

    async def test_source_traceback_resolves_to_cell(self, session):
        """坐标回读：source_cell_id 必须指向 table_cells 里真实存在的那一格。"""
        entity_id, cell_id, ordinal = await _seed(session)
        await _fact(session, entity_id=entity_id, cell_id=cell_id)
        views = await query_facts(session, entity_id=entity_id, metric_code="total_assets")
        assert len(views) == 1
        view = views[0]
        assert view.source.cell_id == cell_id
        assert (view.source.table_ordinal, view.source.row, view.source.col) == (ordinal, 17, 4)
        assert view.scaled_value == Decimal("4424900000000")
        assert view.source.chunk_id is None  # 回填未做（P2-2 记录的已知状态）

    async def test_resolve_entity_id(self, session):
        entity_id, _cell_id, _ordinal = await _seed(session)
        assert await resolve_entity_id(session, "integration-query-test") == entity_id
        assert await resolve_entity_id(session, "不存在的公司") is None

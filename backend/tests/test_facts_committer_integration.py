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
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.facts import Entity, Fact, FactGap
from app.db.models.ingest import Document, Table, TableCell
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.backfill import backfill_source_chunks
from app.facts.committer import commit_facts, record_extraction_gaps, seed_metric_dict
from app.facts.models import (
    ExtractionGap,
    ExtractorKind,
    FactCandidate,
    PeriodPrecision,
    PeriodType,
    Scope,
    UnitSource,
)
from app.ingest.models import Extractor, SourceKind

pytestmark = pytest.mark.integration


async def test_higher_authority_supersedes_with_real_version_chain(session):
    entity, doc, _ = await _seed(session, ("100", "200"))
    low = _candidate(2, Decimal("100"), source_authority="mda", source_format="html_table")
    high = _candidate(3, Decimal("200"), source_authority="statement", source_format="html_table")
    await commit_facts(session, entity_id=entity, document_id=doc, candidates=[low])
    report = await commit_facts(session, entity_id=entity, document_id=doc, candidates=[high])
    assert report.superseded == 1
    rows = (await session.execute(select(Fact).where(Fact.entity_id == entity))).scalars().all()
    current = [fact for fact in rows if fact.superseded_by is None]
    assert len(rows) == 2 and len(current) == 1
    assert current[0].value_num == 200
    assert next(f for f in rows if f.value_num == 100).superseded_by == current[0].fact_id
    assert current[0].chosen_reason


@pytest.mark.parametrize("reverse", [False, True])
async def test_batch_authority_is_independent_of_input_order(session, reverse):
    entity, doc, _ = await _seed(session, ("100", "200"))
    low = _candidate(2, Decimal("100"), source_authority="mda")
    high = _candidate(3, Decimal("200"), source_authority="statement")
    candidates = [high, low] if reverse else [low, high]
    report = await commit_facts(session, entity_id=entity, document_id=doc, candidates=candidates)
    await session.flush()
    fact = (await session.execute(select(Fact).where(Fact.entity_id == entity))).scalar_one()
    assert fact.value_num == 200
    assert report.rejected_conflicts == 1
    gap = (await session.execute(select(FactGap).where(FactGap.entity_id == entity))).scalar_one()
    assert "冲突" in gap.reason


async def test_history_backfill_uses_cell_and_diagnoses_bad_coordinates(session):
    entity, doc, _ = await _seed(session, ("100", "200"))
    await commit_facts(
        session, entity_id=entity, document_id=doc, candidates=[_candidate(2, Decimal("100"))]
    )
    await session.flush()
    fact = (await session.execute(select(Fact).where(Fact.entity_id == entity))).scalar_one()
    fact.source_chunk_id = None
    report = await backfill_source_chunks(session)
    assert report.linked >= 1 and fact.source_chunk_id
    fact.source_chunk_id = None
    fact.source_row = 4
    report = await backfill_source_chunks(session)
    assert any(str(fact.fact_id) in reason for reason in report.unresolved)
    assert fact.source_chunk_id is None


@pytest_asyncio.fixture
async def session():
    settings = EnvSettings()
    init_engine(settings.database_url)
    factory = get_session_factory()
    async with factory() as s:
        yield s
        await s.rollback()
    await dispose_engine()


async def _seed(
    session, values=("4424900", "4424900")
) -> tuple[uuid.UUID, uuid.UUID, list[TableCell]]:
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
    cells: list[TableCell] = []
    for row_idx, value in zip((2, 3), values, strict=True):
        cell = TableCell(
            table_id=table.table_id,
            row_idx=row_idx,
            col_idx=1,
            raw_text=value,
            norm_text=value,
            value_num=Decimal(value),
        )
        session.add(cell)
        session.add(
            Chunk(
                doc_id=doc.doc_id,
                table_id=table.table_id,
                chunk_type="row",
                text=f"row {row_idx}",
                row_idx=row_idx,
            )
        )
        cells.append(cell)
    await session.flush()
    return entity.entity_id, doc.doc_id, cells


def _candidate(cell_row: int, value: Decimal, **overrides: Any) -> FactCandidate:
    """基准候选 + 覆盖字段。

    用 `dataclasses.replace` 而不是 `FactCandidate(**defaults)`：dict 字面量
    混了 str / Decimal / tuple / date / 枚举，mypy 推断成 `dict[str, object]`，
    展开进构造函数每个参数报一次类型错（一次 13 个错误）。`Any` 是覆盖参数的
    应有类型 —— 测试就是要用任意字段覆盖，字段对错由被测代码负责。
    """
    base = FactCandidate(
        metric_code="total_assets",
        value=value,
        source_table_ordinal=1,
        source_cell=(cell_row, 1),
        label="Total assets",
        period_end=date(2025, 12, 31),
        period_type=PeriodType.POINT_IN_TIME,
        period_precision=PeriodPrecision.EXACT,
        scope=Scope.CONSOLIDATED,
        unit="million",
        scale=1_000_000,
        # currency 是口径五件套之一，缺它走 fact_gaps 而不是 facts
        # （`FactCandidate.missing()` 与读侧 validation/calculations 对齐后，
        # 2026-10-10 起 currency 从"可选"变成"必需"——本夹具必须显式给）。
        currency="USD",
        unit_source=UnitSource.TABLE,
        extractor=ExtractorKind.RULE,
    )
    return replace(base, **overrides)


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
        entity_id, doc_id, _cells = await _seed(session, ("4424900", "710044"))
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

    async def test_fact_keeps_row_chunk_source(self, session):
        """事实必须回指同一表同一行的 canonical row chunk。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"))],
        )
        assert report.written == 1
        await session.flush()
        fact = (await session.execute(_all_facts(entity_id))).scalars().one()
        chunk = (
            await session.execute(select(Chunk).where(Chunk.chunk_id == fact.source_chunk_id))
        ).scalar_one()
        assert chunk.chunk_type == "row"
        assert chunk.row_idx == fact.source_row == 2

    async def test_missing_row_chunk_lands_in_gaps(self, session):
        """cell 存在但 row chunk 缺失时不得静默写入事实。"""
        entity_id, doc_id, cells = await _seed(session)
        table_id = cells[0].table_id
        session.add(
            TableCell(
                table_id=table_id,
                row_idx=4,
                col_idx=1,
                raw_text="4424900",
                value_num=Decimal("4424900"),
            )
        )
        await session.flush()
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(4, Decimal("4424900"))],
        )
        assert report.written == 0
        assert report.unresolved_cells == 1
        await session.flush()
        gap = (await session.execute(_all_gaps(entity_id))).scalars().one()
        assert "row chunk" in gap.reason
        assert gap.missing_fields == ["source_chunk"]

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


class TestSameTransactionRerun:
    """F-01（2026-09-23）：同一事务内多次 commit_facts 也要幂等。

    失败样例（修复前真实输出）：第二次调用 `写入 1`（应为 duplicates=1），
    flush 时 `UniqueViolationError: ... uq_facts_identity`。根因是 session
    `autoflush=False`，第二次的 SELECT 看不到第一次 pending 的 Fact。
    修复 = `commit_facts` 入口先 flush；本类两条用例钉住它。
    """

    async def test_rerun_same_value_is_duplicate_not_crash(self, session):
        entity_id, doc_id, _cells = await _seed(session)
        first = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"))],
        )
        # 故意不 flush：调用方没有任何额外操作，直接再提交一次
        second = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"), label="再来一次同值")],
        )
        assert first.written == 1
        assert second.written == 0
        assert second.duplicates == 1
        assert second.rejected_conflicts == 0
        await session.flush()  # 修复前这里炸 uq_facts_identity
        rows = (await session.execute(_all_facts(entity_id))).scalars().all()
        assert len(rows) == 1

    async def test_rerun_different_value_is_conflict_not_crash(self, session):
        """同事务重跑异值 → 冲突拒收、先到者留下，而不是 flush 时崩。"""
        entity_id, doc_id, _cells = await _seed(session, ("4424900", "710044"))
        await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"))],
        )
        second = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(3, Decimal("710044"), label="重跑改了值")],
        )
        assert second.written == 0
        assert second.rejected_conflicts == 1
        await session.flush()
        rows = (await session.execute(_all_facts(entity_id))).scalars().all()
        assert [r.value_num for r in rows] == [Decimal("4424900")]


class TestGapIdempotency:
    """F-07（2026-09-23）：committer 自己的 gap 路径也要重跑不翻倍。

    失败样例（修复前真实输出）：同一事务两次提交同一不全候选，两次报告都是
    "缺口 1"，fact_gaps 落到 **2 行** —— facts 侧有唯一索引兜底、gaps 侧什么都没有，
    重跑一次缺口统计就漂一次。现在所有 gap 写入走同一个自然键去重记录器。
    """

    async def test_repeated_incomplete_candidate_writes_one_gap(self, session):
        entity_id, doc_id, _cells = await _seed(session)
        incomplete = [_candidate(2, Decimal("4424900"), scope=None)]
        first = await commit_facts(
            session, entity_id=entity_id, document_id=doc_id, candidates=incomplete
        )
        second = await commit_facts(
            session, entity_id=entity_id, document_id=doc_id, candidates=incomplete
        )
        assert first.gaps == 1
        assert second.gaps == 0  # 同一行缺口第二次不再新写
        await session.flush()
        assert len((await session.execute(_all_gaps(entity_id))).scalars().all()) == 1


class TestSourceMarking:
    """F-06（2026-09-23）：period_precision / unit_source 由候选显式给。

    失败样例（修复前真实行为）：候选 confidence=0.7 但期间其实是 exact 的，
    落库后 `unit_source=inherited` 且 `period_precision=year` —— 一个阈值
    同时错标两个字段。现在候选说什么就写什么；没说的进 fact_gaps 不猜。
    """

    async def test_explicit_marks_are_written_verbatim(self, session):
        """候选显式给 inherited + year → 库里就是 inherited + year（不推导）。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[
                _candidate(
                    2,
                    Decimal("4424900"),
                    period_precision=PeriodPrecision.YEAR,
                    unit_source=UnitSource.INHERITED,
                )
            ],
        )
        assert report.written == 1
        await session.flush()
        row = (await session.execute(_all_facts(entity_id))).scalars().one()
        assert row.period_precision == "year"
        assert row.unit_source == "inherited"

    async def test_unmarked_precision_lands_in_gap_not_guessed(self, session):
        """没给 period_precision → gap；修复前会按 confidence 反推一个值。"""
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"), period_precision=None)],
        )
        assert report.written == 0
        assert report.gaps == 1
        await session.flush()
        gaps = (await session.execute(_all_gaps(entity_id))).scalars().all()
        assert "来源标记缺失" in gaps[0].reason
        assert "period_precision" in gaps[0].missing_fields

    async def test_unmarked_unit_source_lands_in_gap(self, session):
        entity_id, doc_id, _cells = await _seed(session)
        report = await commit_facts(
            session,
            entity_id=entity_id,
            document_id=doc_id,
            candidates=[_candidate(2, Decimal("4424900"), unit_source=None)],
        )
        assert report.written == 0
        assert report.gaps == 1
        await session.flush()
        gaps = (await session.execute(_all_gaps(entity_id))).scalars().all()
        assert "unit_source" in gaps[0].missing_fields


class TestRecordExtractionGaps:
    """F-02（2026-09-23）：抽取层缺口必须落 fact_gaps，且重跑不翻倍。

    修复前 aapl-10k 实测：抽取层 121 条缺口 → fact_gaps 落库 0 条
    （调用方统一写成 `candidates, _gaps = extract_facts(...)`）。
    """

    @staticmethod
    def _gaps():
        return [
            ExtractionGap("Vendor non-trade receivables", "标签未匹配到指标", 0, 3),
            ExtractionGap("", "other 表不抽：期间形态未验证", 1, None),
        ]

    async def test_gaps_land_with_their_source(self, session):
        entity_id, doc_id, _cells = await _seed(session)
        written = await record_extraction_gaps(
            session, entity_id=entity_id, document_id=doc_id, gaps=self._gaps()
        )
        assert written == 2
        await session.flush()
        rows = (await session.execute(_all_gaps(entity_id))).scalars().all()
        assert len(rows) == 2
        by_label = {row.label: row for row in rows}
        # 出处必须落库：表号 + 行号（表级缺口行为 None）
        assert by_label["Vendor non-trade receivables"].source_table_ordinal == 0
        assert by_label["Vendor non-trade receivables"].source_row == 3
        assert by_label[""].source_table_ordinal == 1
        assert by_label[""].source_row is None

    async def test_rerun_does_not_double_gaps(self, session):
        """重跑同一文档：只补不删（fact_gaps 无唯一约束，F-07 待拍板）。"""
        entity_id, doc_id, _cells = await _seed(session)
        first = await record_extraction_gaps(
            session, entity_id=entity_id, document_id=doc_id, gaps=self._gaps()
        )
        second = await record_extraction_gaps(
            session, entity_id=entity_id, document_id=doc_id, gaps=self._gaps()
        )
        assert first == 2
        assert second == 0
        await session.flush()
        assert len((await session.execute(_all_gaps(entity_id))).scalars().all()) == 2

    async def test_empty_gaps_writes_nothing(self, session):
        entity_id, doc_id, _cells = await _seed(session)
        assert (
            await record_extraction_gaps(session, entity_id=entity_id, document_id=doc_id, gaps=[])
            == 0
        )

    async def test_real_sample_extraction_gaps_all_land(self, session, samples_html):
        """端到端形状：真实样本抽取层缺口数 == 落库 fact_gaps 行数。

        修复前这里是 121 → 0。样本来自 `var/samples/`（conftest 的
        `samples_html`），没有 samples_html 时跳过（CI 无样本目录）。
        """
        from app.facts.extractor import extract_facts
        from app.ingest.parser import parse_html_filing

        sample = next((p for p in samples_html if p.stem == "aapl-10k"), None)
        if sample is None:
            pytest.skip("本地无 aapl-10k 样本")
        entity_id, doc_id, _cells = await _seed(session)
        parsed = parse_html_filing(sample.read_bytes(), filename=sample.name)
        _candidates, gaps = extract_facts(parsed.tables, parsed.blocks)
        assert len(gaps) > 50, f"缺口太少（{len(gaps)}），断言没有覆盖力"
        written = await record_extraction_gaps(
            session, entity_id=entity_id, document_id=doc_id, gaps=gaps
        )
        assert written == len(gaps)


def _all_facts(entity_id: uuid.UUID):
    from sqlalchemy import select

    return select(Fact).where(Fact.entity_id == entity_id)


def _all_gaps(entity_id: uuid.UUID):
    from sqlalchemy import select

    return select(FactGap).where(FactGap.entity_id == entity_id)

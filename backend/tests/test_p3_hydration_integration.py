"""P3 Hydration 集成测试：隔离 schema 内验证批量装载 + 四类来源回原文。

用**生产 builder** authored 行（`ingest/store.py` 的 `build_*_rows` +
`chunking` 的 `chunk_table` / `text_chunks`）灌进临时 schema 再水合——
hydration 读到的是真实颗粒度的块/格/片，不是手写近似值；不降级开发库
（临时 schema + 整体 rollback，模式同 `test_p3_step5_integration.py`）。
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import insert, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking.text import text_chunks
from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document, Table, TableCell
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.facts.query import FactSource, FactView
from app.ingest.models import (
    BBox,
    BlockData,
    BlockKind,
    Extractor,
    ExtractQuality,
    StatementKind,
    TableData,
)
from app.ingest.store import (
    build_block_rows,
    build_cell_rows,
    build_chunk_rows,
    build_table_row,
    build_text_chunk_rows,
)
from app.rag.facts_scope import ScopedFactView
from app.rag.hydration import (
    HydrationContext,
    hydrate_ranking_chain,
    hydrate_structured_facts,
    load_hydration_snapshot,
)
from app.rag.rerank_stage import RankedItem, RankingChain

pytestmark = pytest.mark.integration

# asyncpg 的 prepared statement 不支持一次多命令：DDL 拆成逐条执行
# asyncpg 的 prepared statement 不支持一次多命令：DDL 拆成逐条执行
_SCHEMA_DDL = [
    """
    CREATE TABLE documents (
        doc_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        file_hash varchar(64) NOT NULL UNIQUE,
        version integer NOT NULL DEFAULT 1
    )
    """,
    """
    CREATE TABLE blocks (
        block_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        doc_id uuid NOT NULL,
        page_no integer,
        block_type text NOT NULL,
        bbox jsonb,
        order_index integer NOT NULL,
        source_table_ordinal integer,
        parent_block_id uuid,
        text text,
        source_anchor text
    )
    """,
    """
    CREATE TABLE tables (
        table_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        doc_id uuid NOT NULL,
        page_no integer,
        ordinal integer NOT NULL,
        title text,
        n_rows integer NOT NULL DEFAULT 0,
        n_cols integer NOT NULL DEFAULT 0,
        header_rows integer NOT NULL DEFAULT 0,
        data_col_start integer NOT NULL DEFAULT 0,
        data_col_end integer NOT NULL DEFAULT 0,
        statement_kind text NOT NULL DEFAULT 'other',
        extractor text NOT NULL DEFAULT 'html_table',
        extract_quality jsonb NOT NULL DEFAULT '{}'::jsonb,
        unit varchar(50),
        scale integer,
        currency varchar(10),
        period_hint varchar(100),
        spans_pages integer[] NOT NULL DEFAULT '{}'::int[],
        source_pages jsonb
    )
    """,
    """
    CREATE TABLE table_cells (
        cell_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        table_id uuid NOT NULL,
        row_idx integer NOT NULL,
        col_idx integer NOT NULL,
        row_span integer NOT NULL DEFAULT 1,
        col_span integer NOT NULL DEFAULT 1,
        header_path text[],
        raw_text text,
        norm_text text,
        value_num numeric,
        value_type text NOT NULL DEFAULT 'empty',
        is_header boolean NOT NULL DEFAULT false,
        bbox jsonb,
        page_no integer
    )
    """,
    """
    CREATE TABLE chunks (
        chunk_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        doc_id uuid NOT NULL,
        table_id uuid,
        block_id uuid,
        chunk_type text NOT NULL,
        text text NOT NULL,
        row_idx integer,
        min_block_order integer,
        max_block_order integer,
        has_header_path boolean NOT NULL DEFAULT true,
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
]


def _table_data() -> TableData:
    """一张跨页合并的利润表（12/13 两页，header 1 行 + 数据 1 行）。"""
    return TableData(
        grid=[
            ["合并利润表", None, "2024年", "2023年"],
            ["营业收入", None, "416,161", "358,294"],
        ],
        spans={},
        cell_bboxes={
            (0, 0): BBox(1.0, 1.0, 90.0, 12.0),
            (0, 2): BBox(91.0, 1.0, 130.0, 12.0),
            (0, 3): BBox(131.0, 1.0, 170.0, 12.0),
            (1, 0): BBox(1.0, 13.0, 90.0, 24.0),
            (1, 2): BBox(91.0, 13.0, 130.0, 24.0),
            (1, 3): BBox(131.0, 13.0, 170.0, 24.0),
        },
        title="合并利润表",
        page_no=12,
        ordinal=0,
        pages=[12, 13],
        # 数据行跨页：原始页 12 与 13，各带一个行级 bbox
        row_pages=[[12], [12, 13]],
        row_bboxes=[[None], [BBox(1.0, 13.0, 90.0, 24.0), BBox(2.0, 30.0, 80.0, 40.0)]],
        row_origins=[{"table": 0, "row": 0}, {"table": 0, "row": 1}],
        header_rows=1,
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.HTML_TABLE,
        quality=ExtractQuality(),
        unit="million",
        scale=1000000,
        currency="CNY",
    )


def _narrative_blocks() -> list[BlockData]:
    return [
        BlockData(block_type=BlockKind.TITLE, order_index=0, text="重大风险", heading_level=1),
        BlockData(
            block_type=BlockKind.PARA,
            order_index=1,
            text="原材料价格波动可能影响毛利率。",
            page_no=9,
            bbox=BBox(10.0, 20.0, 300.0, 40.0),
        ),
        BlockData(
            block_type=BlockKind.PARA,
            order_index=2,
            text="汇率波动带来不确定性。",
            page_no=9,
            bbox=BBox(12.0, 30.0, 280.0, 50.0),
        ),
    ]


async def _insert(session: AsyncSession, table, rows: list[dict[str, object]]) -> None:
    for row in rows:
        await session.execute(insert(table).values(**row))


def _fact_view(cell_id: uuid.UUID, doc_id: uuid.UUID, *, row: int = 1, col: int = 2) -> FactView:
    return FactView(
        fact_id=uuid.uuid4(),
        entity_id=uuid.uuid4(),
        metric_code="revenue",
        scope="consolidated",
        period_type="duration",
        period_end=date(2024, 12, 31),
        period_start=date(2024, 1, 1),
        unit="million",
        scale=1000000,
        currency="CNY",
        value=Decimal("416161"),
        label="营业收入",
        extractor="html_table",
        confidence=Decimal("0.99"),
        unit_source="table",
        period_precision="exact",
        xbrl_agreement="na",
        source=FactSource(table_ordinal=0, row=row, col=col, cell_id=cell_id, chunk_id=None),
        chosen_reason=None,
        source_authority="audited",
        source_format="html_filing",
    )


async def test_hydration_full_chain_in_isolated_schema():
    """真实 builder 产出行 → 装载快照 → 四类来源全部水合。"""
    init_engine(EnvSettings().database_url)
    factory = get_session_factory()
    schema = "p3_hyd_" + uuid.uuid4().hex
    doc_id = uuid.uuid4()
    other_doc_id = uuid.uuid4()
    table_id = uuid.uuid4()
    table = _table_data()
    blocks = _narrative_blocks()

    try:
        async with factory() as session:
            await session.execute(text(f'CREATE SCHEMA "{schema}"'))
            await session.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
            for ddl in _SCHEMA_DDL:
                await session.execute(text(ddl))

            await _insert(
                session,
                Document,
                [
                    {"doc_id": doc_id, "file_hash": "a" * 64, "version": 1},
                    # 范围外文档：同结构一份，用于验证 scope 硬门
                    {"doc_id": other_doc_id, "file_hash": "b" * 64, "version": 1},
                ],
            )
            await _insert(
                session,
                Table,
                [
                    build_table_row(table, table_id=table_id, doc_id=doc_id),
                ],
            )
            cell_rows = build_cell_rows(table, table_id=table_id)
            for row in cell_rows:
                row["cell_id"] = uuid.uuid4()
            await _insert(session, TableCell, cell_rows)

            await _insert(session, Block, build_block_rows(blocks, doc_id=doc_id))
            chunk_rows = build_chunk_rows(table, table_id=table_id, doc_id=doc_id)
            chunk_rows += build_text_chunk_rows(text_chunks(blocks), doc_id=doc_id)
            for row in chunk_rows:
                row["chunk_id"] = uuid.uuid4()
            await _insert(session, Chunk, chunk_rows)

            by_kind: dict[str, dict[str, object]] = {}
            for row in chunk_rows:
                kind = str(row["chunk_type"])
                by_kind.setdefault(kind, row)
            row_chunk_id = uuid.UUID(str(by_kind["row"]["chunk_id"]))
            intro_chunk_id = uuid.UUID(str(by_kind["intro"]["chunk_id"]))
            text_chunk_id = uuid.UUID(str(by_kind["text"]["chunk_id"]))

            # 数值源格：营业收入行的 2024 列（cell_id 由装载时注入）
            value_cell = next(
                row for row in cell_rows if int(row["row_idx"]) == 1 and int(row["col_idx"]) == 2
            )
            value_cell_id = uuid.UUID(str(value_cell["cell_id"]))

            ranked = [
                RankedItem(
                    chunk_id=text_chunk_id,
                    text=str(by_kind["text"]["text"]),
                    pre_rerank_rank=1,
                    rrf_score=0.032,
                    rerank_score=0.91,
                    rerank_rank=1,
                    scoring_source="rerank",
                ),
                RankedItem(
                    chunk_id=row_chunk_id,
                    text=str(by_kind["row"]["text"]),
                    pre_rerank_rank=2,
                    rrf_score=0.031,
                    rerank_score=0.88,
                    rerank_rank=2,
                    scoring_source="rerank",
                ),
                RankedItem(
                    chunk_id=intro_chunk_id,
                    text=str(by_kind["intro"]["text"]),
                    pre_rerank_rank=3,
                    rrf_score=0.030,
                    rerank_score=0.80,
                    rerank_rank=3,
                    scoring_source="rerank",
                ),
            ]
            chain = RankingChain(
                query="2024 年营业收入是多少",
                items=tuple(ranked),
                reranked_ids=tuple(item.chunk_id for item in ranked),
                # 3 条 < Top-8：delivered 即全部三条（水合不应判定为补足）
                delivered_ids=tuple(item.chunk_id for item in ranked),
                degraded=False,
                reason_code=None,
                model="fake-rerank",
            )
            context = HydrationContext(
                allowed_doc_ids=frozenset({doc_id}), parser_version="integration-v1"
            )
            snapshot = await load_hydration_snapshot(
                session,
                chunk_ids=[item.chunk_id for item in ranked],
                fact_cell_ids=[value_cell_id],
                doc_ids={doc_id},
            )
            assert set(snapshot.chunks) == {row_chunk_id, intro_chunk_id, text_chunk_id}
            assert len(snapshot.cells) >= 4  # 全部格 + 表头格

            ranking = hydrate_ranking_chain(snapshot, chain, context)
            assert ranking.dropped == ()
            assert ranking.requested == 3
            assert len(ranking.items) == 3
            assert ranking.refilled is False

            narrative = ranking.items[0]
            assert narrative.fragment.quote == (
                "原材料价格波动可能影响毛利率。 汇率波动带来不确定性。"
            )
            # section prefix 不当引文：quote 以正文开头
            assert not narrative.fragment.quote.startswith("重大风险")
            assert [locator.page_no for locator in narrative.fragment.locators] == [9, 9]
            assert narrative.fragment.locators[0].bbox == [10.0, 20.0, 300.0, 40.0]

            row_item = ranking.items[1]
            assert row_item.kind == "row"
            assert row_item.fragment.quote == "营业收入 | 416,161 | 358,294"
            assert "常见问法" not in row_item.fragment.quote
            assert [cell.value for cell in row_item.numeric_cells] == [
                Decimal("416161"),
                Decimal("358294"),
            ]
            assert row_item.period_headers == ("2024年", "2023年")
            # 跨页原始坐标来自 tables.source_pages
            assert row_item.source_row_pages == (12, 13)
            assert row_item.source_row_bboxes == ([1.0, 13.0, 90.0, 24.0], [2.0, 30.0, 80.0, 40.0])
            assert row_item.source_row_origin == {"table": 0, "row": 1}
            assert row_item.numeric_cells[0].locator.table_ordinal == 0

            intro_item = ranking.items[2]
            assert intro_item.kind == "intro"
            assert intro_item.numeric_cells == ()
            assert intro_item.fragment.quote == "合并利润表 | 2024年 | 2023年"

            # fact：hash 复核通过与真实源格坐标
            fact = ScopedFactView(
                fact=_fact_view(value_cell_id, doc_id, row=1, col=2),
                doc_id=doc_id,
                file_hash="a" * 64,
            )
            structured = hydrate_structured_facts(snapshot, [fact], context)
            assert structured.dropped == ()
            hydrated_fact = structured.items[0]
            assert hydrated_fact.fragment.quote == "416,161"
            locator = hydrated_fact.fragment.locators[0]
            assert (locator.table_ordinal, locator.row_idx, locator.col_idx) == (0, 1, 2)
            assert locator.page_no == 12

            # 范围外文档的 chunk 不在快照里：喂一个伪造 id 验证硬门
            outside = RankingChain(
                query="q",
                items=(
                    RankedItem(chunk_id=other_doc_id, text="x", pre_rerank_rank=1, rrf_score=0.01),
                ),
                reranked_ids=(other_doc_id,),
                delivered_ids=(other_doc_id,),
                degraded=False,
                reason_code=None,
                model="fake-rerank",
            )
            outside_result = hydrate_ranking_chain(snapshot, outside, context)
            assert outside_result.items == ()
            assert outside_result.dropped[0].failure.value == "source_deleted"

            await session.rollback()
    finally:
        await dispose_engine()


async def test_fact_only_snapshot_loads_source_table():
    """F-01：纯事实/计算请求（无 chunk）也要装载源格所属表。

    事实/计算路径调用 `load_hydration_snapshot(chunk_ids=(),
    fact_cell_ids=...)`：table_ids 只能从源格回推。只从 chunk 推导时一张
    表都装不到，`hydrate_fact` 把合法来源误判成 `source_deleted`——直接
    事实与计算的全部输入回查都会变成"证据不足"。
    """
    init_engine(EnvSettings().database_url)
    factory = get_session_factory()
    schema = "p3_hyd_fact_" + uuid.uuid4().hex
    doc_id = uuid.uuid4()
    table_id = uuid.uuid4()
    table = _table_data()

    try:
        async with factory() as session:
            await session.execute(text(f'CREATE SCHEMA "{schema}"'))
            await session.execute(text(f'SET LOCAL search_path TO "{schema}", public'))
            for ddl in _SCHEMA_DDL:
                await session.execute(text(ddl))

            await _insert(
                session,
                Document,
                [{"doc_id": doc_id, "file_hash": "a" * 64, "version": 1}],
            )
            await _insert(
                session,
                Table,
                [build_table_row(table, table_id=table_id, doc_id=doc_id)],
            )
            cell_rows = build_cell_rows(table, table_id=table_id)
            for row in cell_rows:
                row["cell_id"] = uuid.uuid4()
            await _insert(session, TableCell, cell_rows)
            value_cell = next(
                row for row in cell_rows if int(row["row_idx"]) == 1 and int(row["col_idx"]) == 2
            )
            value_cell_id = uuid.UUID(str(value_cell["cell_id"]))

            snapshot = await load_hydration_snapshot(
                session,
                chunk_ids=(),  # 纯事实请求：没有排名链候选
                fact_cell_ids={value_cell_id},
                doc_ids={doc_id},
            )
            # F-01 修复点：源格所属表被装载（此前 loaded_tables == 0）
            assert set(snapshot.tables) == {table_id}
            assert snapshot.documents[doc_id].file_hash == "a" * 64

            fact = ScopedFactView(
                fact=_fact_view(value_cell_id, doc_id, row=1, col=2),
                doc_id=doc_id,
                file_hash="a" * 64,
            )
            context = HydrationContext(
                allowed_doc_ids=frozenset({doc_id}), parser_version="integration-v1"
            )
            result = hydrate_structured_facts(snapshot, [fact], context)
            assert result.dropped == ()  # 不再误判 source_deleted
            assert len(result.items) == 1
            hydrated = result.items[0]
            assert hydrated.fragment.quote == "416,161"
            assert hydrated.fragment.locators[0].table_ordinal == 0
            assert hydrated.fragment.locators[0].row_idx == 1

            await session.rollback()
    finally:
        await dispose_engine()

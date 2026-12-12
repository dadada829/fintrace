"""真实 PostgreSQL 上的落库集成测试。

**默认不跑**（标记 `integration`，与 README 的质量门口径一致：单元测试不依赖外部服务）：

```bash
.venv/Scripts/python.exe -m pytest -m integration tests/test_ingest_store_integration.py
```

三条约定：
1. 全程在**一个事务**里，结束时 rollback —— 不给开发库留数据（落库函数本身不 commit，
   事务边界由调用方给，这正是它的设计）。
2. 用 `.env` 里的真实 DSN（`EnvSettings().database_url`）；读不到就 skip，而不是失败。
3. 覆盖三条最容易"看起来对"的行为：幂等去重、版本链、真实年报（aapl-10k）的
   行数一致性 —— 后者的表/单元格规模（13k 格）顺带验证批量插入路径。
"""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest
import pytest_asyncio
from pydantic import ValidationError
from pydantic_settings import SettingsError
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from app.chunking import ChunkType
from app.config.settings import EnvSettings
from app.db.models.chunks import Chunk
from app.db.models.ingest import Block, Document, Page, Table, TableCell
from app.db.models.jobs import IngestJob, JobStage, JobStatus
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.ingest import parse_document
from app.ingest.normalize import parse_number
from app.ingest.store import content_hash, store_document


@pytest.mark.parametrize("source", ["html", "pdf"])
async def test_p1_repaired_source_contract_roundtrip_and_replay(session, source):
    """真实 rowspan 与续表修复经真库回读；重放不增加业务行。"""
    import json

    from app.ingest.models import BlockKind
    from app.ingest.parser import parse_pdf

    if source == "html":
        fixture = json.loads(
            (Path(__file__).parent / "fixtures/p1/jpm-rowspan-tail.json").read_text(
                encoding="utf-8"
            )
        )
        data = fixture["html"].encode("utf-8")
        result = parse_document(data, filename="jpm-rowspan-tail.htm")
    else:
        data = (SAMPLES.parent / "a-share/000001-annual.pdf").read_bytes()
        result = parse_pdf(data, page_numbers={126, 127, 128})
    await _clear_existing_document(session, data)
    outcome = await store_document(session, data=data, result=result)
    assert outcome.created
    tables = list(
        (await session.scalars(select(Table).where(Table.doc_id == outcome.doc_id))).all()
    )
    by_ordinal = {table.ordinal: table for table in tables}
    stored_blocks = list(
        (await session.scalars(select(Block).where(Block.doc_id == outcome.doc_id))).all()
    )
    assert stored_blocks
    if source == "html":
        table = by_ordinal[0]
        text = await session.scalar(
            select(TableCell.norm_text).where(
                TableCell.table_id == table.table_id,
                TableCell.row_idx == 2,
                TableCell.col_idx == 6,
            )
        )
        assert text == "Regulatory Minimum ratios(a)"
    else:
        assert any("合并" in warning for warning in result.warnings)
        assert all(
            block.source_table_ordinal in by_ordinal
            for block in stored_blocks
            if block.block_type == BlockKind.TABLE
        )
        merged = next(table for table in tables if len(table.spans_pages) > 1)
        assert any(
            row["origin"]["table_ordinal"] != merged.ordinal
            for row in merged.source_pages["rows"].values()
        )
    counted = (Document, Page, Table, TableCell, Block, Chunk)
    before = [await _count(session, model) for model in counted]
    replay = await store_document(session, data=data, result=result)
    after = [await _count(session, model) for model in counted]
    assert not replay.created and replay.doc_id == outcome.doc_id
    assert before == after


pytestmark = pytest.mark.integration

SAMPLES = Path(__file__).resolve().parents[1] / "var" / "samples" / "html"
FILING = (
    b"<html><body><table>"
    b'<tr><td colspan="3"></td></tr>'
    b"<tr><td></td><td>September 27, 2025</td><td>September 28, 2024</td></tr>"
    b"<tr><td>Cash and cash equivalents</td><td>29,943</td><td>30,737</td></tr>"
    b"<tr><td>Total assets</td><td>364,980</td><td>352,583</td></tr>"
    b"<tr><td>Total liabilities and shareholders&rsquo; equity</td>"
    b"<td>364,980</td><td>352,583</td></tr>"
    b"</table></body></html>"
)


@pytest_asyncio.fixture
async def session():
    """真实库上的会话；结束时 rollback，不留数据。"""
    try:
        url = EnvSettings().database_url
    except (ValidationError, SettingsError) as exc:  # 没有 .env / 缺变量
        pytest.skip(f"未配置 FINTRACE_DATABASE_URL：{exc}")

    init_engine(url)
    factory = get_session_factory()
    async with factory() as db:
        try:
            yield db
        finally:
            await db.rollback()
    await dispose_engine()


async def _count(session, model, **filters) -> int:
    stmt = select(func.count()).select_from(model)
    for column, value in filters.items():
        stmt = stmt.where(getattr(model, column) == value)
    return (await session.scalar(stmt)) or 0


async def _clear_existing_document(session, data: bytes) -> None:
    """删掉库里同内容的文档，让"从无到有落库"的测试能重跑。

    链路评测（scripts/run_ingest.py）会把真实年报落进开发库；之后再跑这些
    真实样本的落库测试，store_document 直接命中幂等去重（created=False、
    计数全 0），断言"计数与解析结果一致"便失败 —— 那是假警报：被测行为没变，
    只是库里先有了同一份数据。删除发生在测试自己的事务里，teardown 时
    rollback，库里的真实年报不受影响（documents 的从表都是 CASCADE）。
    """
    file_hash = content_hash(data)
    existing = await session.scalar(select(Document.doc_id).where(Document.file_hash == file_hash))
    if existing is not None:
        await session.execute(delete(Document).where(Document.doc_id == existing))


class TestIdempotency:
    async def test_second_store_of_same_bytes_is_deduplicated(self, session):
        result = parse_document(FILING, filename="bs.htm")

        first = await store_document(session, data=FILING, result=result, filename="bs.htm")
        assert first.created is True
        assert first.n_tables == 1
        assert first.n_cells == result.tables[0].n_rows * result.tables[0].n_cols

        second = await store_document(session, data=FILING, result=result, filename="bs.htm")
        assert second.created is False
        assert second.doc_id == first.doc_id
        assert second.n_tables == 0  # 没有重复写入

        assert await _count(session, Document, file_hash=content_hash(FILING)) == 1
        assert await _count(session, Table, doc_id=first.doc_id) == 1

    async def test_html_document_has_no_pages(self, session):
        """HTML 申报没有页的概念：占位页（page_no=0）不能落库。"""
        result = parse_document(FILING, filename="bs.htm")
        outcome = await store_document(session, data=FILING, result=result)
        assert outcome.n_pages == 0
        assert await _count(session, Page, doc_id=outcome.doc_id) == 0

    async def test_cells_are_addressable_by_logical_coordinates(self, session):
        result = parse_document(FILING, filename="bs.htm")
        outcome = await store_document(session, data=FILING, result=result)

        table_id = await session.scalar(
            select(Table.table_id).where(Table.doc_id == outcome.doc_id)
        )
        assert table_id is not None
        assert await _count(session, TableCell, table_id=table_id) == outcome.n_cells

        # 逻辑坐标 → 取值的访问模式（下游最主要的用法）：
        # grid 第 3 行是 "Total assets"，第 1 列是首个期间列
        row = (
            await session.execute(
                select(TableCell.norm_text, TableCell.value_num, TableCell.header_path).where(
                    TableCell.table_id == table_id,
                    TableCell.row_idx == 3,
                    TableCell.col_idx == 1,
                )
            )
        ).one()
        assert row.norm_text == "364,980"
        assert row.value_num == 364980
        assert row.header_path == ["September 27, 2025"]


class TestVersionChain:
    async def test_supersedes_bumps_version(self, session):
        result = parse_document(FILING, filename="bs.htm")
        original = await store_document(session, data=FILING, result=result, filename="bs.htm")

        corrected = FILING.replace(b"29,943", b"29,944")
        corrected_result = parse_document(corrected, filename="bs-corrected.htm")
        revision = await store_document(
            session,
            data=corrected,
            result=corrected_result,
            filename="bs-corrected.htm",
            supersedes_id=original.doc_id,
        )

        version, supersedes = (
            await session.execute(
                select(Document.version, Document.supersedes_id).where(
                    Document.doc_id == revision.doc_id
                )
            )
        ).one()
        assert version == 2
        assert supersedes == original.doc_id

    async def test_unknown_supersedes_id_is_rejected(self, session):
        result = parse_document(FILING, filename="bs.htm")
        with pytest.raises(ValueError, match="不存在"):
            await store_document(
                session,
                data=FILING,
                result=result,
                supersedes_id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
            )


class TestIngestJobs:
    """`ingest_jobs` 的约束（ADR-0015）：同一文件只允许一个未结束的任务。"""

    async def test_second_active_job_for_same_file_is_rejected(self, session):
        file_hash = "a" * 64
        session.add(IngestJob(file_hash=file_hash, status=JobStatus.RUNNING, stage=JobStage.PARSE))
        await session.flush()

        with pytest.raises(IntegrityError):
            # 用 SAVEPOINT 包住：违反约束后 PostgreSQL 会中止整个事务，
            # 不嵌套保存点的话，后面所有语句都会报"事务已中止"
            async with session.begin_nested():
                session.add(
                    IngestJob(file_hash=file_hash, status=JobStatus.PENDING, stage=JobStage.PARSE)
                )
                await session.flush()

    async def test_new_job_allowed_after_previous_finished(self, session):
        file_hash = "b" * 64
        session.add(
            IngestJob(
                file_hash=file_hash,
                status=JobStatus.SUCCEEDED,
                stage=JobStage.EMBED,
                finished_at=datetime.now(UTC),
            )
        )
        await session.flush()

        retry = IngestJob(file_hash=file_hash, status=JobStatus.RUNNING, stage=JobStage.PARSE)
        session.add(retry)
        await session.flush()  # 不应冲突：已结束的任务不占用"进行中"这个唯一槽位

        assert retry.attempt == 1
        assert retry.progress == {}

    async def test_progress_jsonb_round_trip(self, session):
        job = IngestJob(
            file_hash="c" * 64,
            status=JobStatus.RUNNING,
            stage=JobStage.CHUNK,
            progress={
                "parse": {"processed": 93, "total": 93},
                "chunk": {"processed": 120, "total": 480},
            },
        )
        session.add(job)
        await session.flush()
        await session.refresh(job)

        assert job.progress["chunk"]["processed"] == 120
        assert job.status is JobStatus.RUNNING

    async def test_invalid_status_is_rejected_by_check(self, session):
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await session.execute(
                    text(
                        "insert into ingest_jobs (file_hash, status) values (:h, 'not_a_status')"
                    ).bindparams(h="d" * 64)
                )


class TestChunks:
    """切片落库（ADR-0017 row_qi）：与 L1 同事务，计数与内容可校验。"""

    async def test_chunks_are_stored_with_document(self, session):
        result = parse_document(FILING, filename="bs.htm")
        outcome = await store_document(session, data=FILING, result=result, filename="bs.htm")

        # FILING：3 个数值行 → 3 行片；每表 1 张 intro 片
        assert outcome.n_chunks == 4
        assert await _count(session, Chunk, doc_id=outcome.doc_id) == 4

        rows = (
            await session.execute(
                select(Chunk.chunk_type, Chunk.row_idx, Chunk.text, Chunk.has_header_path).where(
                    Chunk.doc_id == outcome.doc_id
                )
            )
        ).all()
        intros = [r for r in rows if r.chunk_type is ChunkType.INTRO]
        assert len(intros) == 1 and intros[0].row_idx is None
        total_assets = next(r for r in rows if "Total assets" in r.text)
        assert "364980" in total_assets.text and total_assets.has_header_path

    async def test_dedup_does_not_duplicate_chunks(self, session):
        result = parse_document(FILING, filename="bs.htm")
        first = await store_document(session, data=FILING, result=result, filename="bs.htm")
        second = await store_document(session, data=FILING, result=result, filename="bs.htm")

        assert second.created is False and second.n_chunks == 0
        assert await _count(session, Chunk, doc_id=first.doc_id) == first.n_chunks

    async def test_real_filing_chunk_counts_match(self, session):
        """真实年报（aapl-10k）：三类片计数一致——row/intro/text。"""
        data = (SAMPLES / "aapl-10k.htm").read_bytes()
        await _clear_existing_document(session, data)
        result = parse_document(data, filename="aapl-10k.htm")
        outcome = await store_document(session, data=data, result=result, filename="aapl-10k.htm")

        chunk_rows = (
            await session.execute(
                select(Chunk.chunk_type, Table.ordinal)
                .outerjoin(Table, Table.table_id == Chunk.table_id)
                .where(Chunk.doc_id == outcome.doc_id)
            )
        ).all()
        assert outcome.n_chunks == len(chunk_rows)
        # 这份 10-K 还包含证券登记、两段审计说明、附件清单和签名五张纯文字表。
        expected = tables_with_numeric_rows_of(result) | {7, 53, 54, 59, 61}
        assert {n for kind, n in chunk_rows if kind == ChunkType.ROW} == expected
        assert Counter(n for kind, n in chunk_rows if kind == ChunkType.INTRO) == Counter(expected)
        assert any(kind == ChunkType.TEXT for kind, _ in chunk_rows)

    async def test_text_chunks_carry_block_span(self, session):
        """text 片的块跨度落库后可查（2026-09-21 审查 R-15）。

        验三件事：① text 片的 min/max_block_order 非空且与 blocks 表里的
        order_index 范围对得上（按跨度取块能取回非空集合）；② row/intro 片
        跨度为 NULL（只有 text 片跨块）；③ block_id 仍恒 NULL（单值 FK 表达
        不了范围，这是设计而非遗漏）。
        """
        html = (
            "<html><body><h1>ITEM 1. BUSINESS</h1>"
            "<p>第一段正文，讲公司做什么。</p><p>第二段正文，接着讲。</p>"
            "<h2>OVERVIEW</h2><p>第三段正文，在二级标题下。</p>"
            "<table><tr><td></td><td>2025</td></tr>"
            "<tr><td>Revenue</td><td>1,234</td></tr></table></body></html>"
        ).encode()
        result = parse_document(html, filename="span.htm")
        outcome = await store_document(session, data=html, result=result, filename="span.htm")
        assert await _count(session, Chunk, chunk_type=ChunkType.TEXT, doc_id=outcome.doc_id) > 0

        text_chunks = (
            await session.execute(
                select(
                    Chunk.chunk_id,
                    Chunk.min_block_order,
                    Chunk.max_block_order,
                    Chunk.block_id,
                ).where(Chunk.doc_id == outcome.doc_id, Chunk.chunk_type == ChunkType.TEXT)
            )
        ).all()
        assert text_chunks
        for row in text_chunks:
            assert row.min_block_order is not None and row.max_block_order is not None
            assert row.min_block_order <= row.max_block_order
            assert row.block_id is None  # 单值 FK 表达不了跨块范围

        # 跨度真的能用：按 (min, max) 圈 blocks 取回了这一片的版面块
        first = text_chunks[0]
        covered = await session.scalar(
            select(func.count())
            .select_from(Block)
            .where(
                Block.doc_id == outcome.doc_id,
                Block.order_index >= first.min_block_order,
                Block.order_index <= first.max_block_order,
            )
        )
        assert covered and covered >= 1

        # 非 text 片不带跨度：列只对 text 片有意义
        table_chunks = (
            await session.execute(
                select(Chunk.min_block_order, Chunk.max_block_order).where(
                    Chunk.doc_id == outcome.doc_id,
                    Chunk.chunk_type != ChunkType.TEXT,
                )
            )
        ).all()
        assert table_chunks
        assert all(r.min_block_order is None and r.max_block_order is None for r in table_chunks)


def tables_with_numeric_rows_of(result):
    """返回正文行包含独立数值单元格的表序号。"""
    return {
        table.ordinal
        for table in result.tables
        if any(
            cell is not None and parse_number(cell) is not None
            for row in table.grid[table.header_rows :]
            for cell in row
        )
    }


class TestPdfPages:
    async def test_pdf_pages_are_stored_with_geometry(self, session):
        """PDF 路径要落 `pages`（HTML 源不落）—— 页宽高是高亮坐标换算的基准。"""
        import pymupdf

        doc = pymupdf.open()
        for index in range(2):
            page = doc.new_page()
            page.insert_text((72, 72), f"Page {index + 1} with 1,234")
        data = doc.tobytes()
        doc.close()

        result = parse_document(data, filename="tiny.pdf")
        outcome = await store_document(session, data=data, result=result, filename="tiny.pdf")

        assert outcome.n_pages == 2
        rows = (
            await session.execute(
                select(Page.page_no, Page.width, Page.height, Page.text_layer_ok)
                .where(Page.doc_id == outcome.doc_id)
                .order_by(Page.page_no)
            )
        ).all()
        assert [row.page_no for row in rows] == [1, 2]
        assert float(rows[0].width) > 0
        assert rows[0].text_layer_ok is True


class TestRealFiling:
    @pytest.mark.skipif(
        not (SAMPLES / "aapl-10k.htm").exists(), reason="需要 backend/var/samples 里的真实样本"
    )
    async def test_apple_filing_round_trip(self, session):
        """真实年报（13k 格）：落库计数一致，且三大表能被 SQL 查回来。"""
        data = (SAMPLES / "aapl-10k.htm").read_bytes()
        await _clear_existing_document(session, data)
        result = parse_document(data, filename="aapl-10k.htm")
        outcome = await store_document(session, data=data, result=result, filename="aapl-10k.htm")

        expected_cells = sum(table.n_rows * table.n_cols for table in result.tables)
        assert outcome.n_cells == expected_cells
        assert await _count(session, Table, doc_id=outcome.doc_id) == len(result.tables)

        rows = (
            await session.execute(
                select(Table.statement_kind, func.count(TableCell.cell_id))
                .join(TableCell, TableCell.table_id == Table.table_id)
                .where(Table.doc_id == outcome.doc_id)
                .group_by(Table.statement_kind)
            )
        ).all()
        by_kind = {str(kind): count for kind, count in rows}
        # 三大表都在，且各自有非零单元格
        assert by_kind.get("balance_sheet", 0) > 0
        assert by_kind.get("income_statement", 0) > 0
        assert by_kind.get("cash_flow", 0) > 0

    async def test_apple_filing_blocks_are_stored(self, session):
        """版面块随文档落库：aapl 申报无 heading 标签 → 标题树为空是设计行为。"""
        data = (SAMPLES / "aapl-10k.htm").read_bytes()
        await _clear_existing_document(session, data)
        result = parse_document(data, filename="aapl-10k.htm")
        outcome = await store_document(session, data=data, result=result, filename="aapl-10k.htm")

        assert outcome.n_blocks == len(result.blocks) > 0
        assert await _count(session, Block, doc_id=outcome.doc_id) == outcome.n_blocks

        rows = (
            await session.execute(
                select(Block.block_type, Block.parent_block_id, Block.order_index).where(
                    Block.doc_id == outcome.doc_id
                )
            )
        ).all()
        # 类型分布与解析结果逐类一致（实测 aapl：para 646 / table 62 / figure 2——
        # figure 来自申报里的 <img>）；AAPL 无 heading 标签 → 标题树为空
        expected = Counter(str(b.block_type) for b in result.blocks)
        actual = Counter(str(r.block_type) for r in rows)
        assert actual == expected
        assert "title" not in actual
        assert all(r.parent_block_id is None for r in rows)
        assert sorted(r.order_index for r in rows) == list(range(len(rows)))

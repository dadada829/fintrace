"""P3 Hydration 单测（v1.3 方案 §十四 / ADR-0029 §3 / F-01 / F-05）：不连库。

纯函数层直接喂 `HydrationSnapshot` 快照，钉死四类来源的回原文行为与受控
失败路径：quote 保真（section prefix / row_qi 模板不得伪装引文）、scope
复核、hash 不符、源删除、重复引文消歧、沿同次排名补足。
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.facts.models import PeriodType, Scope
from app.facts.query import FactSource, FactView
from app.rag.evaluation import qualify_table_item
from app.rag.facts_scope import ScopedFactView
from app.rag.hydration import (
    QUOTE_NORMALIZATION_VERSION,
    HydrationContext,
    HydrationFailure,
    HydrationSnapshot,
    attach_original_pdf_context,
    hydrate_fact,
    hydrate_narrative_chunk,
    hydrate_ranking_chain,
    hydrate_structured_facts,
    hydrate_table_chunk,
    normalize_quote,
    quote_hash,
)
from app.rag.hydration import (
    LoadedBlock as Block,
)
from app.rag.hydration import (
    LoadedCell as Cell,
)
from app.rag.hydration import (
    LoadedChunk as Chunk,
)
from app.rag.hydration import (
    LoadedDocument as Doc,
)
from app.rag.hydration import (
    LoadedTable as Table,
)
from app.rag.original_html import OriginalHtmlRegion
from app.rag.original_pdf import OriginalPdfRegion
from app.rag.query_analysis import ExplicitConstraints, analyze
from app.rag.rerank_stage import RankedItem, RankingChain

DOC = uuid.UUID(int=0xD0C)
OTHER = uuid.UUID(int=0xB0C)
HTML_DOC = uuid.UUID(int=0x47C)
TABLE = uuid.UUID(int=0x7A8)
CELL_A = uuid.UUID(int=0xA)
CELL_B = uuid.UUID(int=0xB)
CELL_416 = uuid.UUID(int=0x12)  # 416,161 数值格（row=3, col=1）
ALLOWED = frozenset({DOC})
HASH = "a" * 64


def _ctx(**overrides: object) -> HydrationContext:
    base: dict[str, object] = {
        "allowed_doc_ids": ALLOWED,
        "parser_version": "pytest-parser-v1",
    }
    base.update(overrides)
    return HydrationContext(**base)  # type: ignore[arg-type]


def _snapshot(
    chunks=(),
    blocks=(),
    cells=(),
    tables=(),
    documents=(),
    anchors=None,
) -> HydrationSnapshot:
    return HydrationSnapshot(
        chunks={chunk.chunk_id: chunk for chunk in chunks},
        blocks=tuple(blocks),
        cells=tuple(cells),
        tables={table.table_id: table for table in tables},
        documents={doc.doc_id: doc for doc in documents},
        table_anchors=dict(anchors or {}),
    )


def _ranked(chunk_id: uuid.UUID, *, pre: int = 1, rerank: int | None = None) -> RankedItem:
    return RankedItem(
        chunk_id=chunk_id,
        text="q",
        pre_rerank_rank=pre,
        rrf_score=0.05 * pre,
        rerank_score=0.9 if rerank else None,
        rerank_rank=rerank,
        scoring_source="rerank" if rerank else "rrf",
    )


def _chain(items: list[RankedItem], *, delivered: int = 8) -> RankingChain:
    return RankingChain(
        query="q",
        items=tuple(items),
        reranked_ids=tuple(item.chunk_id for item in items),
        delivered_ids=tuple(item.chunk_id for item in items[:delivered]),
        degraded=False,
        reason_code=None,
        model="fake",
    )


# ---------------------------------------------------------------------------
# 夹具：narrative（PDF 与 HTML 两种坐标形态）
# ---------------------------------------------------------------------------

PDF_BLOCKS = (
    Block(
        doc_id=DOC,
        order_index=2,
        block_type="title",
        text="重大风险",
        page_no=9,
        bbox=None,
        source_anchor=None,
    ),
    Block(
        doc_id=DOC,
        order_index=3,
        block_type="para",
        text="原材料价格波动可能影响毛利率",
        page_no=9,
        bbox=[10.0, 20.0, 300.0, 40.0],
        source_anchor=None,
    ),
    Block(
        doc_id=DOC,
        order_index=4,
        block_type="para",
        text="汇率波动带来不确定性",
        page_no=10,
        bbox=[12.0, 30.0, 280.0, 50.0],
        source_anchor=None,
    ),
    Block(
        doc_id=DOC,
        order_index=5,
        block_type="table",
        text="",
        page_no=10,
        bbox=None,
        source_anchor=None,
    ),
)

_JOINED = "原材料价格波动可能影响毛利率 汇率波动带来不确定性"


def _text_chunk(text: str | None = None, *, doc_id: uuid.UUID = DOC) -> Chunk:
    return Chunk(
        chunk_id=uuid.UUID(int=0xC1),
        doc_id=doc_id,
        table_id=None,
        chunk_type="text",
        text=text if text is not None else f"重大风险 / 市场风险：{_JOINED}",
        row_idx=None,
        min_block_order=3,
        max_block_order=4,
    )


HTML_BLOCKS = (
    Block(
        doc_id=HTML_DOC,
        order_index=3,
        block_type="para",
        text="流动性保持充裕",
        page_no=None,
        bbox=None,
        source_anchor="html[1]>body[1]>div[2]>p[7]#3",
    ),
    Block(
        doc_id=HTML_DOC,
        order_index=4,
        block_type="para",
        text="融资渠道多元",
        page_no=None,
        bbox=None,
        source_anchor="html[1]>body[1]>div[2]>p[9]#1",
    ),
)


def _html_text_chunk(*, doc_id: uuid.UUID = DOC) -> Chunk:
    return Chunk(
        chunk_id=uuid.UUID(int=0xC2),
        doc_id=doc_id,
        table_id=None,
        chunk_type="text",
        text="公司亮点：流动性保持充裕 融资渠道多元",
        row_idx=None,
        min_block_order=3,
        max_block_order=4,
    )


# ---------------------------------------------------------------------------
# 夹具：table row / intro
# ---------------------------------------------------------------------------

ROW_CELLS = (
    Cell(
        cell_id=CELL_A,
        table_id=TABLE,
        row_idx=0,
        col_idx=0,
        raw_text="合并利润表",
        norm_text="合并利润表",
        value_num=None,
        header_path=(),
        bbox=[1.0, 2.0, 3.0, 4.0],
        page_no=12,
        is_header=True,
    ),
    Cell(
        cell_id=uuid.UUID(int=0x11),
        table_id=TABLE,
        row_idx=0,
        col_idx=2,
        raw_text="2024年",
        norm_text="2024年",
        value_num=None,
        header_path=("利润表", "2024年"),
        bbox=[5.0, 2.0, 6.0, 4.0],
        page_no=12,
        is_header=True,
    ),
    # 数据行（row_idx=3）
    Cell(
        cell_id=CELL_B,
        table_id=TABLE,
        row_idx=3,
        col_idx=0,
        raw_text="营业收入",
        norm_text="营业收入",
        value_num=None,
        header_path=(),
        bbox=None,
        page_no=12,
        is_header=False,
    ),
    Cell(
        cell_id=uuid.UUID(int=0x12),
        table_id=TABLE,
        row_idx=3,
        col_idx=1,
        raw_text="416,161",
        norm_text="416,161",
        value_num=Decimal("416161"),
        header_path=("利润表", "2024年"),
        bbox=[7.0, 60.0, 8.0, 61.0],
        page_no=12,
        is_header=False,
    ),
    Cell(
        cell_id=uuid.UUID(int=0x13),
        table_id=TABLE,
        row_idx=3,
        col_idx=2,
        raw_text="358,294",
        norm_text="358,294",
        value_num=Decimal("358294"),
        header_path=("利润表", "2023年"),
        bbox=[9.0, 60.0, 10.0, 61.0],
        page_no=12,
        is_header=False,
    ),
    Cell(
        cell_id=uuid.UUID(int=0x14),
        table_id=TABLE,
        row_idx=3,
        col_idx=3,
        raw_text="",
        norm_text="",
        value_num=None,
        header_path=(),
        bbox=None,
        page_no=12,
        is_header=False,
    ),
)

ROW_QI_TEXT = (
    "合并利润表。营业收入：2024年 为 416161；2023年 为 358294"
    "（单位：million，币种：CNY）。 "
    "常见问法：营业收入 是多少？营业收入 在 2024年 / 2023年 是多少？"
)


def _row_chunk() -> Chunk:
    return Chunk(
        chunk_id=uuid.UUID(int=0xC3),
        doc_id=DOC,
        table_id=TABLE,
        chunk_type="row",
        text=ROW_QI_TEXT,
        row_idx=3,
        min_block_order=None,
        max_block_order=None,
    )


def _intro_chunk() -> Chunk:
    return Chunk(
        chunk_id=uuid.UUID(int=0xC4),
        doc_id=DOC,
        table_id=TABLE,
        chunk_type="intro",
        text="合并利润表（利润表）。涵盖期间：2024年、2023年。（单位：million，币种：CNY）。",
        row_idx=None,
        min_block_order=None,
        max_block_order=None,
    )


def _table_row(*, source_pages=None) -> Table:
    return Table(
        table_id=TABLE,
        doc_id=DOC,
        ordinal=0,
        title="合并利润表",
        unit="million",
        scale=1000000,
        currency="CNY",
        page_no=12,
        source_pages=source_pages,
    )


CROSS_PAGE = {
    "rows": {
        "3": {
            "pages": [12, 13],
            "bboxes": [[10.0, 20.0, 300.0, 40.0], None],
            "origin": {"table": 0, "row": 3},
        }
    }
}


# ---------------------------------------------------------------------------
# 夹具：fact
# ---------------------------------------------------------------------------


def _fact_view(*, cell_id=None, row=3, col=1, table_ordinal=0) -> FactView:
    return FactView(
        fact_id=uuid.UUID(int=0xF1),
        entity_id=uuid.UUID(int=0xE1),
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
        source=FactSource(
            table_ordinal=table_ordinal,
            row=row,
            col=col,
            cell_id=cell_id,
            chunk_id=None,
        ),
        chosen_reason=None,
        source_authority="audited",
        source_format="html_filing",
    )


def _scoped_fact(view: FactView, *, doc_id: uuid.UUID = DOC, file_hash: str = HASH):
    return ScopedFactView(fact=view, doc_id=doc_id, file_hash=file_hash)


def _base_snapshot() -> HydrationSnapshot:
    return _snapshot(
        documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        tables=[_table_row()],
    )


# ---------------------------------------------------------------------------
# normalize_quote / quote_hash
# ---------------------------------------------------------------------------


class TestQuoteNormalization:
    def test_whitespace_and_punctuation_equivalence(self) -> None:
        assert normalize_quote("  1,234\n\n2 ") == "1,234 2"  # 连续空白折叠
        assert normalize_quote("stockholders’ equity") == "stockholders' equity"  # 弯引号
        assert normalize_quote("a\u3000b") == "a b"  # 全角空格
        assert normalize_quote("  –—\u2212  ") == "---"  # 等价替换不做分隔

    def test_financial_symbols_are_never_dropped(self) -> None:
        """负号/小数点/百分号/括号/比较符不得被归一化抹掉（§十八）。"""
        for original in ("(1,234)", "-1.5", "12.5%", "≤99%", "3<5", "1,234,567.89"):
            assert normalize_quote(original) == original

    def test_hash_is_stable_and_sensitive(self) -> None:
        first = quote_hash(normalize_quote("营业收入 416,161"))
        assert first == quote_hash(normalize_quote("营业收入  416,161"))
        assert first != quote_hash(normalize_quote("营业收入 416,162"))


# ---------------------------------------------------------------------------
# HydrationContext 契约
# ---------------------------------------------------------------------------


class TestContext:
    def test_empty_scope_rejected(self) -> None:
        with pytest.raises(ValueError, match="allowed_doc_ids"):
            HydrationContext(allowed_doc_ids=frozenset(), parser_version="v1")

    def test_empty_parser_version_rejected(self) -> None:
        with pytest.raises(ValueError, match="parser_version"):
            HydrationContext(allowed_doc_ids=ALLOWED, parser_version="   ")


# ---------------------------------------------------------------------------
# narrative
# ---------------------------------------------------------------------------


class TestNarrative:
    def test_multi_block_pdf_locators(self) -> None:
        result = hydrate_narrative_chunk(
            _text_chunk(),
            _ranked(uuid.UUID(int=0xC1), pre=1, rerank=1),
            _snapshot(blocks=PDF_BLOCKS, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        item = result.item
        assert item is not None and result.failure is None
        # quote 来自块原文（不含 section prefix）
        assert item.fragment.quote == _JOINED
        assert "重大风险" not in item.fragment.quote
        assert item.fragment.quote_normalized == normalize_quote(_JOINED)
        assert item.fragment.document_hash == HASH
        assert item.fragment.source_version == 1
        assert item.fragment.quote_normalization_version == QUOTE_NORMALIZATION_VERSION
        # 两个覆盖块 → 两个 locator（page 9 / 10，各自 bbox）
        assert [locator.page_no for locator in item.fragment.locators] == [9, 10]
        assert item.fragment.locators[0].bbox == [10.0, 20.0, 300.0, 40.0]
        # title / table 块不进 locator（只取 para）
        assert [locator.block_order for locator in item.fragment.locators] == [3, 4]
        assert item.pre_rerank_rank == 1 and item.final_rank == 1
        assert item.scoring_source == "rerank" and item.rerank_score == 0.9

    def test_html_blocks_keep_page_null_with_anchor(self) -> None:
        """HTML：page_no/bbox 保持 NULL，以源锚点定位，不编页码（F-05）。"""
        result = hydrate_narrative_chunk(
            _html_text_chunk(doc_id=HTML_DOC),
            _ranked(uuid.UUID(int=0xC2)),
            _snapshot(
                blocks=HTML_BLOCKS,
                documents=[
                    Doc(doc_id=DOC, file_hash=HASH, version=1),
                    Doc(doc_id=HTML_DOC, file_hash="e" * 64, version=1),
                ],
            ),
            _ctx(allowed_doc_ids=frozenset({DOC, HTML_DOC})),
        )
        item = result.item
        assert item is not None
        assert item.fragment.quote == "流动性保持充裕 融资渠道多元"
        assert [locator.page_no for locator in item.fragment.locators] == [None, None]
        assert [locator.bbox for locator in item.fragment.locators] == [None, None]
        assert item.fragment.locators[0].source_anchor == "html[1]>body[1]>div[2]>p[7]#3"

    def test_single_block_no_prefix(self) -> None:
        """无标题前缀的文首片：quote 与检索文本相同 but 仍来自块。"""
        blocks = (
            Block(
                doc_id=DOC,
                order_index=1,
                block_type="para",
                text="公司主营业务为白酒生产",
                page_no=3,
                bbox=[1.0, 1.0, 2.0, 2.0],
                source_anchor=None,
            ),
        )
        chunk = Chunk(
            chunk_id=uuid.UUID(int=0xC5),
            doc_id=DOC,
            table_id=None,
            chunk_type="text",
            text="公司主营业务为白酒生产",
            row_idx=None,
            min_block_order=1,
            max_block_order=1,
        )
        result = hydrate_narrative_chunk(
            chunk,
            _ranked(chunk.chunk_id),
            _snapshot(blocks=blocks, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        assert result.item is not None
        assert result.item.fragment.quote == "公司主营业务为白酒生产"

    def test_chunk_block_drift_fails_quote_mismatch(self) -> None:
        """跨度内出现 chunk 没用过的块 → 后缀校验失败，不交付。"""
        blocks = (
            *PDF_BLOCKS[1:3],
            Block(
                doc_id=DOC,
                order_index=4,
                block_type="para",
                text="额外段落",
                page_no=10,
                bbox=None,
                source_anchor=None,
            ),
        )
        result = hydrate_narrative_chunk(
            _text_chunk(),
            _ranked(uuid.UUID(int=0xC1)),
            _snapshot(blocks=blocks, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        assert result.item is None
        assert result.failure is HydrationFailure.QUOTE_MISMATCH

    def test_missing_block_span_fails(self) -> None:
        chunk = Chunk(
            chunk_id=uuid.UUID(int=0xC6),
            doc_id=DOC,
            table_id=None,
            chunk_type="text",
            text="x",
            row_idx=None,
            min_block_order=None,
            max_block_order=None,
        )
        result = hydrate_narrative_chunk(
            chunk,
            _ranked(chunk.chunk_id),
            _snapshot(blocks=PDF_BLOCKS, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        assert result.failure is HydrationFailure.LOCATOR_MISSING

    def test_blocks_deleted_fails(self) -> None:
        result = hydrate_narrative_chunk(
            _text_chunk(),
            _ranked(uuid.UUID(int=0xC1)),
            _snapshot(blocks=(), documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        assert result.failure is HydrationFailure.SOURCE_DELETED

    def test_scope_violation(self) -> None:
        chunk = _text_chunk(doc_id=OTHER)
        result = hydrate_narrative_chunk(
            chunk,
            _ranked(chunk.chunk_id),
            _snapshot(
                blocks=PDF_BLOCKS,
                documents=[
                    Doc(doc_id=DOC, file_hash=HASH, version=1),
                    Doc(doc_id=OTHER, file_hash="c" * 64, version=1),
                ],
            ),
            _ctx(),
        )
        assert result.failure is HydrationFailure.SCOPE_VIOLATION

    def test_duplicate_quote_with_anchors_is_fine(self) -> None:
        """重复引文但两处都有稳定锚点（PDF 页码）→ 可消歧，两个 locator。"""
        blocks = (
            Block(
                doc_id=DOC,
                order_index=3,
                block_type="para",
                text="同上",
                page_no=9,
                bbox=None,
                source_anchor=None,
            ),
            Block(
                doc_id=DOC,
                order_index=4,
                block_type="para",
                text="同上",
                page_no=10,
                bbox=None,
                source_anchor=None,
            ),
        )
        chunk = Chunk(
            chunk_id=uuid.UUID(int=0xC7),
            doc_id=DOC,
            table_id=None,
            chunk_type="text",
            text="摘要：同上 同上",
            row_idx=None,
            min_block_order=3,
            max_block_order=4,
        )
        result = hydrate_narrative_chunk(
            chunk,
            _ranked(chunk.chunk_id),
            _snapshot(blocks=blocks, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        item = result.item
        assert item is not None
        assert [locator.page_no for locator in item.fragment.locators] == [9, 10]

    def test_duplicate_quote_without_anchor_fails(self) -> None:
        """同一引文一处无稳定锚点（存量 HTML 未回填）→ 无法消歧，受控失败。"""
        blocks = (
            Block(
                doc_id=DOC,
                order_index=3,
                block_type="para",
                text="同上",
                page_no=None,
                bbox=None,
                source_anchor="html[1]>body[1]>p[1]#1",
            ),
            Block(
                doc_id=DOC,
                order_index=4,
                block_type="para",
                text="同上",
                page_no=None,
                bbox=None,
                source_anchor=None,
            ),
        )
        chunk = Chunk(
            chunk_id=uuid.UUID(int=0xC8),
            doc_id=DOC,
            table_id=None,
            chunk_type="text",
            text="摘要：同上 同上",
            row_idx=None,
            min_block_order=3,
            max_block_order=4,
        )
        result = hydrate_narrative_chunk(
            chunk,
            _ranked(chunk.chunk_id),
            _snapshot(blocks=blocks, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]),
            _ctx(),
        )
        assert result.failure is HydrationFailure.DUPLICATE_QUOTE_AMBIGUOUS


# ---------------------------------------------------------------------------
# table
# ---------------------------------------------------------------------------


class TestTableRow:
    @pytest.mark.parametrize(
        ("parent_label", "caption", "expected"),
        [
            ("Earnings per share:", "In millions, except per share data", True),
            ("Weighted average shares:", "In millions, except per share data", False),
            ("Earnings per share:", "In millions", False),
            ("Earnings per share:", "In millions, except per share data in cents", False),
        ],
    )
    def test_diluted_row_requires_original_parent_and_unit(
        self, parent_label: str, caption: str, expected: bool
    ) -> None:
        header = replace(ROW_CELLS[1], bbox=[325, 48, 365, 57])
        label = replace(
            ROW_CELLS[2], raw_text="Diluted", norm_text="Diluted", bbox=[27, 104, 65, 115]
        )
        amount = replace(
            ROW_CELLS[3],
            raw_text="2.54",
            norm_text="2.54",
            value_num=Decimal("2.54"),
            header_path=("Calendar year ended December 31, 2024",),
            bbox=[325, 104, 365, 115],
        )
        row = replace(_row_chunk(), text="Diluted: 2.54")
        table = replace(
            _table_row(),
            title="Consolidated Statements of Income",
            statement_kind="income_statement",
        )
        snapshot = replace(
            _snapshot(cells=[header, label, amount], tables=[table], documents=[Doc(DOC, HASH, 1)]),
            original_pages={
                (DOC, 12): (
                    OriginalPdfRegion(12, (28, 28, 300, 39), caption, "line"),
                    OriginalPdfRegion(12, (18, 75, 164, 85), parent_label, "line"),
                    OriginalPdfRegion(12, (27, 88, 63, 98), "Basic", "line"),
                    OriginalPdfRegion(12, (333, 103, 353, 116), "2.54", "line"),
                )
            },
        )
        hydrated = hydrate_table_chunk(row, _ranked(row.chunk_id), snapshot, _ctx()).item
        assert hydrated is not None
        assert hydrated.row_label == "Diluted"
        assert hydrated.statement_cells is not None
        assert hydrated.statement_cells[0].locator.bbox == amount.bbox
        query = analyze(
            "Diluted earnings per share",
            explicit=ExplicitConstraints(
                allowed_doc_ids=[DOC],
                entity_id=uuid.UUID(int=0xE1),
                metric_code="diluted_eps",
                currency="CNY",
                scope=Scope.CONSOLIDATED,
                period_start=date(2024, 1, 1),
                period_end=date(2024, 12, 31),
                period_type=PeriodType.DURATION,
            ),
        )
        item, gap = qualify_table_item(hydrated, query, verify_statement=True)
        assert item.has_answer_value is expected
        if expected:
            assert (item.value, item.unit, item.scale) == (Decimal("2.54"), "per_share", 1)
            assert {parent_label, caption} <= {source.quote for source in item.source_fragments}
            assert any(
                locator.col_idx == 1 and locator.bbox == [333, 103, 353, 116]
                for locator in item.source_fragments[0].locators
            )
        else:
            assert gap and gap.startswith(("MISSING_METRIC", "UNIT_UNRESOLVED"))

    @pytest.mark.parametrize(
        ("raw", "failure"),
        [
            (None, HydrationFailure.SOURCE_DELETED),
            (b"%PDF-1.7 wrong source", HydrationFailure.HASH_MISMATCH),
            (b"<html>wrong source</html>", HydrationFailure.HASH_MISMATCH),
        ],
    )
    async def test_ranked_table_drops_rows_when_original_integrity_fails(
        self, raw: bytes | None, failure: HydrationFailure
    ) -> None:
        row = _row_chunk()
        snapshot = _snapshot(
            chunks=[row],
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )

        async def load_original(doc_id: uuid.UUID, source_hash: str) -> bytes | None:
            assert (doc_id, source_hash) == (DOC, HASH)
            return raw

        verified = await attach_original_pdf_context(snapshot, load_original, ALLOWED)
        result = hydrate_table_chunk(row, _ranked(row.chunk_id), verified, _ctx())
        assert result.failure is failure
        assert result.item is None

    def test_full_hydration(self) -> None:
        snapshot = _base_snapshot()
        snapshot = _snapshot(
            chunks=[_row_chunk()],
            cells=ROW_CELLS,
            tables=[_table_row(source_pages=CROSS_PAGE)],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
            anchors={(DOC, 0): "html[1]>body[1]>table[3]#2"},
        )
        result = hydrate_table_chunk(
            _row_chunk(), _ranked(uuid.UUID(int=0xC3), pre=2, rerank=3), snapshot, _ctx()
        )
        item = result.item
        assert item is not None and result.failure is None
        assert item.kind == "row"
        # quote 是行原文（raw_text 保真拼接），**不含** row_qi 模板
        assert item.fragment.quote == "营业收入 | 416,161 | 358,294"
        assert "常见问法" not in item.fragment.quote
        assert "为" not in item.fragment.quote
        assert item.row_label == "营业收入"
        # 数值格：值 + 期间列头 + cell 定位符
        assert [cell.value for cell in item.numeric_cells] == [Decimal("416161"), Decimal("358294")]
        assert [cell.col_idx for cell in item.numeric_cells] == [1, 2]
        assert item.numeric_cells[0].raw_text == "416,161"
        assert item.period_headers == ("2024年", "2023年")
        locator = item.numeric_cells[0].locator
        assert (locator.table_ordinal, locator.row_idx, locator.col_idx) == (0, 3, 1)
        assert locator.page_no == 12 and locator.bbox == [7.0, 60.0, 8.0, 61.0]
        assert locator.source_anchor is None
        # 表级口径与 HTML 源锚点
        assert (item.unit, item.scale, item.currency) == ("million", 1000000, "CNY")
        assert item.table_anchor == "html[1]>body[1]>table[3]#2"
        # 跨页原始坐标（source_pages）
        assert item.source_row_pages == (12, 13)
        assert item.source_row_bboxes == ([10.0, 20.0, 300.0, 40.0], None)
        assert item.source_row_origin == {"table": 0, "row": 3}

    def test_html_table_cells_keep_persisted_table_anchor_and_coordinates(self) -> None:
        anchor = "html[1]>body[1]>table[3]#2"
        snapshot = _snapshot(
            chunks=[_row_chunk()],
            cells=[replace(cell, page_no=None, bbox=None) for cell in ROW_CELLS],
            tables=[replace(_table_row(), page_no=None)],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
            anchors={(DOC, 0): anchor},
        )
        snapshot = replace(
            snapshot,
            original_html_cells={
                (DOC, 0, 3, 1): OriginalHtmlRegion("416,161", table_ordinal=0, row_idx=3, col_idx=1)
            },
        )
        result = hydrate_table_chunk(_row_chunk(), _ranked(uuid.UUID(int=0xC3)), snapshot, _ctx())
        assert result.item is not None
        numeric = result.item.numeric_cells[0].locator
        assert (numeric.table_ordinal, numeric.row_idx, numeric.col_idx) == (0, 3, 1)
        assert numeric in result.item.fragment.locators
        assert all(
            locator.source_anchor == anchor and locator.page_no is None and locator.bbox is None
            for locator in result.item.fragment.locators
        )
        (original_value,) = (
            fragment for fragment in result.item.context_fragments if fragment.quote == "416,161"
        )
        assert original_value.locators == (numeric,)
        assert all(
            locator.source_anchor == anchor
            for fragment in result.item.context_fragments
            for locator in fragment.locators
        )

    def test_label_not_in_chunk_text_fails(self) -> None:
        """行标签未出现在检索文本 = chunk 与 cells 不同步。"""
        drifted = Chunk(
            chunk_id=uuid.UUID(int=0xC3),
            doc_id=DOC,
            table_id=TABLE,
            chunk_type="row",
            text="合并资产负债表。资产总计：为 999（单位：million）。",
            row_idx=3,
            min_block_order=None,
            max_block_order=None,
        )
        snapshot = _snapshot(
            chunks=[drifted],
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_table_chunk(drifted, _ranked(drifted.chunk_id), snapshot, _ctx())
        assert result.failure is HydrationFailure.QUOTE_MISMATCH

    def test_row_cells_deleted_fails(self) -> None:
        snapshot = _snapshot(
            chunks=[_row_chunk()],
            cells=(),
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_table_chunk(_row_chunk(), _ranked(uuid.UUID(int=0xC3)), snapshot, _ctx())
        assert result.failure is HydrationFailure.SOURCE_DELETED

    def test_missing_row_idx_fails(self) -> None:
        chunk = Chunk(
            chunk_id=uuid.UUID(int=0xC9),
            doc_id=DOC,
            table_id=TABLE,
            chunk_type="row",
            text=ROW_QI_TEXT,
            row_idx=None,
            min_block_order=None,
            max_block_order=None,
        )
        snapshot = _base_snapshot()
        result = hydrate_table_chunk(chunk, _ranked(chunk.chunk_id), snapshot, _ctx())
        assert result.failure is HydrationFailure.LOCATOR_MISSING

    def test_missing_table_id_fails(self) -> None:
        chunk = Chunk(
            chunk_id=uuid.UUID(int=0xCA),
            doc_id=DOC,
            table_id=None,
            chunk_type="row",
            text=ROW_QI_TEXT,
            row_idx=3,
            min_block_order=None,
            max_block_order=None,
        )
        result = hydrate_table_chunk(chunk, _ranked(chunk.chunk_id), _base_snapshot(), _ctx())
        assert result.failure is HydrationFailure.LOCATOR_MISSING

    def test_table_deleted_fails(self) -> None:
        snapshot = _snapshot(
            chunks=[_row_chunk()],
            cells=ROW_CELLS,
            tables=(),
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_table_chunk(_row_chunk(), _ranked(uuid.UUID(int=0xC3)), snapshot, _ctx())
        assert result.failure is HydrationFailure.SOURCE_DELETED

    def test_table_doc_mismatch_is_scope_violation(self) -> None:
        """chunk 与 table 分属不同文档 = 跨文档污染，显式判范围违规。"""
        cross_table = Table(
            table_id=TABLE,
            doc_id=OTHER,
            ordinal=0,
            title="他家的表",
            unit="million",
            scale=1000000,
            currency="CNY",
            page_no=1,
            source_pages=None,
        )
        snapshot = _snapshot(
            chunks=[_row_chunk()],
            cells=ROW_CELLS,
            tables=[cross_table],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_table_chunk(_row_chunk(), _ranked(uuid.UUID(int=0xC3)), snapshot, _ctx())
        assert result.failure is HydrationFailure.SCOPE_VIOLATION


class TestTableIntro:
    def test_intro_quote_from_header_cells(self) -> None:
        snapshot = _snapshot(
            chunks=[_intro_chunk()],
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_table_chunk(_intro_chunk(), _ranked(uuid.UUID(int=0xC4)), snapshot, _ctx())
        item = result.item
        assert item is not None and result.failure is None
        assert item.kind == "intro"
        # quote 来自表头格原文（row_idx=0 的两个非空格）
        assert item.fragment.quote == "合并利润表 | 2024年"
        assert item.row_label == "合并利润表"
        # intro 片没有答案数值槽（ADR-0029 §2）
        assert item.numeric_cells == ()
        assert item.period_headers == ("2024年",)
        assert len(item.fragment.locators) == 2

    def test_intro_without_header_cells_fails(self) -> None:
        snapshot = _snapshot(
            chunks=[_intro_chunk()],
            cells=ROW_CELLS[2:],
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_table_chunk(_intro_chunk(), _ranked(uuid.UUID(int=0xC4)), snapshot, _ctx())
        assert result.failure is HydrationFailure.QUOTE_MISMATCH


# ---------------------------------------------------------------------------
# fact
# ---------------------------------------------------------------------------


class TestFact:
    def test_full_hydration(self) -> None:
        snapshot = _snapshot(
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416)), snapshot, _ctx())
        item = result.item
        assert item is not None and result.failure is None
        assert item.fact.fact_id == uuid.UUID(int=0xF1)
        assert item.fragment.quote == "416,161"
        locator = item.fragment.locators[0]
        assert (locator.table_ordinal, locator.row_idx, locator.col_idx) == (0, 3, 1)
        assert item.fragment.document_hash == HASH

    def test_context_quotes_have_their_own_cell_coordinates(self) -> None:
        foreign = replace(ROW_CELLS[2], cell_id=uuid.UUID(int=0xBAD), table_id=OTHER)
        snapshot = _snapshot(
            cells=(*ROW_CELLS, foreign),
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416)), snapshot, _ctx())
        assert result.item is not None
        fragments = result.item.context_fragments
        assert [f.quote for f in fragments] == ["营业收入", "358,294", "合并利润表", "2024年"]
        assert [(f.locators[0].row_idx, f.locators[0].col_idx) for f in fragments] == [
            (3, 0),
            (3, 2),
            (0, 0),
            (0, 2),
        ]
        assert all(f.doc_id == DOC and f.document_hash == HASH for f in fragments)
        assert all(f.quote_hash == quote_hash(normalize_quote(f.quote)) for f in fragments)

    def test_missing_headers_do_not_become_metadata_quotes(self) -> None:
        snapshot = _snapshot(
            cells=[ROW_CELLS[3]],  # 仅有数字格，header_path 仍带 2024年
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416)), snapshot, _ctx())
        assert result.item is not None
        assert result.item.context_fragments == ()

    def test_hash_mismatch_fails(self) -> None:
        snapshot = _snapshot(
            documents=[Doc(doc_id=DOC, file_hash="b" * 64, version=1)], tables=[_table_row()]
        )
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416)), snapshot, _ctx())
        assert result.failure is HydrationFailure.HASH_MISMATCH
        assert "b" * 12 in result.detail

    def test_legacy_fact_without_cell_fails(self) -> None:
        snapshot = _base_snapshot()
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=None)), snapshot, _ctx())
        assert result.failure is HydrationFailure.LOCATOR_MISSING

    def test_source_cell_deleted_fails(self) -> None:
        snapshot = _base_snapshot()  # cells 为空
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416)), snapshot, _ctx())
        assert result.failure is HydrationFailure.SOURCE_DELETED

    def test_coordinate_mismatch_fails(self) -> None:
        snapshot = _snapshot(
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416, row=4)), snapshot, _ctx())
        assert result.failure is HydrationFailure.QUOTE_MISMATCH

    def test_table_ordinal_mismatch_fails(self) -> None:
        snapshot = _snapshot(
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        result = hydrate_fact(
            _scoped_fact(_fact_view(cell_id=CELL_416, table_ordinal=3)), snapshot, _ctx()
        )
        assert result.failure is HydrationFailure.QUOTE_MISMATCH

    def test_doc_scope_violation(self) -> None:
        snapshot = _snapshot(
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[
                Doc(doc_id=DOC, file_hash=HASH, version=1),
                Doc(doc_id=OTHER, file_hash="d" * 64, version=1),
            ],
        )
        fact = _scoped_fact(_fact_view(cell_id=CELL_416), doc_id=OTHER, file_hash="d" * 64)
        result = hydrate_fact(fact, snapshot, _ctx())
        assert result.failure is HydrationFailure.SCOPE_VIOLATION

    def test_document_deleted_fails(self) -> None:
        snapshot = _snapshot(cells=ROW_CELLS, tables=[_table_row()], documents=())
        result = hydrate_fact(_scoped_fact(_fact_view(cell_id=CELL_416)), snapshot, _ctx())
        assert result.failure is HydrationFailure.SOURCE_DELETED


# ---------------------------------------------------------------------------
# 排名链与结构化侧
# ---------------------------------------------------------------------------


class TestRankingChain:
    def _chain_snapshot(self) -> HydrationSnapshot:
        return _snapshot(
            chunks=[
                _text_chunk(),
                _row_chunk(),
                _html_text_chunk(doc_id=HTML_DOC),
                Chunk(
                    chunk_id=uuid.UUID(int=0xCB),
                    doc_id=DOC,
                    table_id=TABLE,
                    chunk_type="row",
                    text="合并利润表。营业成本：为 1（单位：million）。",
                    row_idx=99,
                    min_block_order=None,
                    max_block_order=None,
                ),
            ],
            blocks=(*PDF_BLOCKS, *HTML_BLOCKS),
            cells=ROW_CELLS,
            tables=[_table_row(source_pages=CROSS_PAGE)],
            documents=[
                Doc(doc_id=DOC, file_hash=HASH, version=1),
                Doc(doc_id=HTML_DOC, file_hash="e" * 64, version=1),
            ],
            anchors={(DOC, 0): "html[1]>body[1]>table[3]#2"},
        )

    def test_all_ok_delivers_first_n(self) -> None:
        items = [
            _ranked(c, pre=i + 1, rerank=i + 1)
            for i, c in enumerate([uuid.UUID(int=0xC1), uuid.UUID(int=0xC2)])
        ]
        scope = frozenset({DOC, HTML_DOC})
        hydration = hydrate_ranking_chain(
            self._chain_snapshot(), _chain(items, delivered=2), _ctx(allowed_doc_ids=scope)
        )
        assert [item.chunk_id for item in hydration.items] == [
            uuid.UUID(int=0xC1),
            uuid.UUID(int=0xC2),
        ]
        assert hydration.dropped == ()
        assert hydration.requested == 2
        assert hydration.refilled is False

    @pytest.mark.parametrize("context_in_scope", [True, False])
    def test_disclosure_context_keeps_one_slot_after_original_check(self, context_in_scope):
        context, first, second = (uuid.UUID(int=i) for i in (0xC2, 0xC1, 0xC3))
        items = [
            _ranked(chunk_id, pre=rank, rerank=rank)
            for rank, chunk_id in enumerate((first, second, context), 1)
        ]
        scope = frozenset({DOC, HTML_DOC}) if context_in_scope else frozenset({DOC})
        chain = replace(
            _chain(items, delivered=2),
            delivered_ids=(first, context),
            disclosure_context_id=context,
        )
        hydration = hydrate_ranking_chain(
            self._chain_snapshot(),
            chain,
            _ctx(allowed_doc_ids=scope),
            deliver_n=2,
        )
        assert [item.chunk_id for item in hydration.items] == [
            first,
            context if context_in_scope else second,
        ]
        assert [item.final_rank for item in hydration.items] == [1, 3 if context_in_scope else 2]
        assert hydration.refilled is not context_in_scope

    def test_disclosure_table_anchor_keeps_its_original_rank(self):
        first, context, second = (uuid.UUID(int=i) for i in (0xC1, 0xC3, 0xC2))
        items = [
            _ranked(chunk_id, pre=rank, rerank=rank)
            for rank, chunk_id in enumerate((first, second, context), 1)
        ]
        chain = replace(
            _chain(items, delivered=2),
            delivered_ids=(first, context),
            disclosure_context_id=context,
        )
        hydration = hydrate_ranking_chain(
            self._chain_snapshot(),
            chain,
            _ctx(allowed_doc_ids=frozenset({DOC, HTML_DOC})),
            deliver_n=2,
        )
        assert [(item.chunk_id, item.final_rank) for item in hydration.items] == [
            (first, 1),
            (context, 3),
        ]

    def test_failure_refills_along_ranking(self) -> None:
        """rank2 失败（行格已删）→ 剔除并向原排名后补足，记录原因。"""
        items = [
            _ranked(uuid.UUID(int=0xC1), pre=1, rerank=1),
            _ranked(uuid.UUID(int=0xCB), pre=2, rerank=2),  # row_idx=99：无格
            _ranked(uuid.UUID(int=0xC3), pre=3, rerank=3),
        ]
        scope = frozenset({DOC, HTML_DOC})
        hydration = hydrate_ranking_chain(
            self._chain_snapshot(), _chain(items, delivered=2), _ctx(allowed_doc_ids=scope)
        )
        assert [item.chunk_id for item in hydration.items] == [
            uuid.UUID(int=0xC1),
            uuid.UUID(int=0xC3),
        ]
        assert [drop.key for drop in hydration.dropped] == [str(uuid.UUID(int=0xCB))]
        assert hydration.dropped[0].failure is HydrationFailure.SOURCE_DELETED
        assert hydration.dropped[0].source_type == "table"
        # 补足了原 delivered 集之外的条目
        assert hydration.refilled is True

    def test_no_padding_when_all_fail(self) -> None:
        items = [
            _ranked(uuid.UUID(int=0xCB), pre=1, rerank=1),
            _ranked(uuid.UUID(int=0xCC), pre=2, rerank=2),  # 不在快照里
        ]
        hydration = hydrate_ranking_chain(
            self._chain_snapshot(), _chain(items, delivered=2), _ctx()
        )
        assert hydration.items == ()
        assert len(hydration.dropped) == 2
        assert hydration.dropped[1].failure is HydrationFailure.SOURCE_DELETED
        assert hydration.dropped[1].source_type == "unknown"
        assert hydration.refilled is False

    def test_deliver_n_cap(self) -> None:
        ids = [uuid.UUID(int=0x100 + i) for i in range(10)]
        chunks = tuple(
            Chunk(
                chunk_id=chunk_id,
                doc_id=DOC,
                table_id=None,
                chunk_type="text",
                text="摘要：流动性保持充裕",
                row_idx=None,
                min_block_order=3,
                max_block_order=3,
            )
            for chunk_id in ids
        )
        blocks = (
            Block(
                doc_id=DOC,
                order_index=3,
                block_type="para",
                text="流动性保持充裕",
                page_no=1,
                bbox=None,
                source_anchor=None,
            ),
        )
        snapshot = _snapshot(
            chunks=chunks, blocks=blocks, documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)]
        )
        items = [_ranked(c, pre=i + 1, rerank=i + 1) for i, c in enumerate(ids)]
        hydration = hydrate_ranking_chain(snapshot, _chain(items, delivered=10), _ctx())
        assert len(hydration.items) == 8  # Top-8 交付，不因水合失败放宽
        assert hydration.requested == 10  # 但全部 10 条都水合并留痕

    def test_degraded_chain_hydrates_rrf_fallback(self) -> None:
        """F-02：rerank 降级（reranked_ids 为空）不得把已有证据丢出 hydration。

        未配置 / 失败 / 缺条 / 预算不足的降级链，`delivered_ids` 仍是原 RRF
        候选——"失败回退原 RRF"必须延伸到装载与回查：hydration 消费
        effective_top（降级时 = 原 RRF 前十），不是空 reranked 集。
        """
        items = [
            _ranked(c, pre=i + 1, rerank=None)
            for i, c in enumerate([uuid.UUID(int=0xC1), uuid.UUID(int=0xC2), uuid.UUID(int=0xC3)])
        ]
        degraded_chain = RankingChain(
            query="q",
            items=tuple(items),
            reranked_ids=(),  # 降级链没有 rerank 名次
            delivered_ids=tuple(item.chunk_id for item in items),
            degraded=True,
            reason_code="rerank_unconfigured",
            model=None,
        )
        scope = frozenset({DOC, HTML_DOC})
        hydration = hydrate_ranking_chain(
            self._chain_snapshot(), degraded_chain, _ctx(allowed_doc_ids=scope)
        )
        # 三条 RRF 候选全部水合成功、全部留痕（不是"降级 = 没有证据"）
        assert [item.chunk_id for item in hydration.items] == [
            uuid.UUID(int=0xC1),
            uuid.UUID(int=0xC2),
            uuid.UUID(int=0xC3),
        ]
        assert hydration.requested == 3
        assert hydration.dropped == ()


class TestStructuredFacts:
    def test_partial_failure_recorded(self) -> None:
        snapshot = _snapshot(
            cells=ROW_CELLS,
            tables=[_table_row()],
            documents=[Doc(doc_id=DOC, file_hash=HASH, version=1)],
        )
        good = _scoped_fact(_fact_view(cell_id=CELL_416))
        broken = _scoped_fact(_fact_view(cell_id=None))
        result = hydrate_structured_facts(snapshot, [good, broken], _ctx())
        assert len(result.items) == 1
        assert result.items[0].fact.fact_id == good.fact_id
        assert [drop.key for drop in result.dropped] == [str(broken.fact_id)]
        assert result.dropped[0].failure is HydrationFailure.LOCATOR_MISSING
        assert result.requested == 2

"""解析门面（`parser.py`）的测试。

重点守一条**实测发现的静默缺口**：`parse_pdf` 曾经直接返回 `extract_pages` 的结果，
没有走 `_enrich_table`，于是 PDF 路径的 `TableData.quality` 停在默认值
（`numeric_ratio=0.0`、`is_rectangular=True`）—— 质量闸门等于没跑，
而"闸门没跑"与"全部低质量"在数据上长得一模一样（实测时把它误读成了后者）。
"""

from __future__ import annotations

from app.ingest.models import (
    Extractor,
    PageData,
    ParseResult,
    SourceKind,
    StatementKind,
    TableData,
)
from app.ingest.parser import detect_source_kind, parse_pdf


class TestDetectSourceKind:
    def test_html_table_content_wins_over_extension(self):
        assert detect_source_kind(b"<html><table><tr><td>1</td></tr></table>") is (
            SourceKind.HTML_FILING
        )

    def test_pdf_magic_bytes(self):
        assert detect_source_kind(b"%PDF-1.7\n%...", "unknown.bin") is SourceKind.NATIVE_PDF

    def test_extension_is_fallback_only(self):
        assert detect_source_kind(b"no table here", "filing.htm") is SourceKind.HTML_FILING
        assert detect_source_kind(b"no table here", "filing.pdf") is SourceKind.NATIVE_PDF

    def test_unknown_when_nothing_matches(self):
        assert detect_source_kind(b"\x00\x01", "blob.bin") is SourceKind.UNKNOWN


class TestPdfPathEnrichment:
    """回归：PDF 回退路径必须和主路径一样跑分类与质量闸门。"""

    @staticmethod
    def _stub_result() -> ParseResult:
        table = TableData(
            grid=[
                ["", None, None],
                ["", "September 27, 2025", "September 28, 2024"],
                ["ASSETS:", "", ""],
                ["Total assets", "1,000", "900"],
                ["Total liabilities", "400", "300"],
            ],
            page_no=1,
            pages=[1],
            extractor=Extractor.PDF_TEXT,
        )
        return ParseResult(
            source_kind=SourceKind.NATIVE_PDF,
            extractor=Extractor.PDF_TEXT,
            pages=[PageData(page_no=1, tables=[table])],
        )

    def test_quality_gate_runs_on_pdf_tables(self, monkeypatch):
        monkeypatch.setattr(
            "app.ingest.pdf_tables.extract_pages",
            lambda data, filename=None: self._stub_result(),
        )
        result = parse_pdf(b"%PDF-1.7", filename="stub.pdf")
        table = result.tables[0]
        # 默认值恰好是 0.0 —— 断言 > 0 才能区分"闸门跑了"与"闸门没跑"
        assert table.quality.numeric_ratio > 0
        assert table.statement_kind is StatementKind.BALANCE_SHEET
        assert table.header_rows > 0

    def test_page_no_is_preserved(self, monkeypatch):
        monkeypatch.setattr(
            "app.ingest.pdf_tables.extract_pages",
            lambda data, filename=None: self._stub_result(),
        )
        result = parse_pdf(b"%PDF-1.7", filename="stub.pdf")
        assert result.pages[0].tables[0].page_no == 1

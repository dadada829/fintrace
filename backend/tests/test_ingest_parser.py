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
from app.ingest.parser import (
    _strip_tags,
    detect_source_kind,
    parse_document,
    parse_html_filing,
    parse_pdf,
)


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


def test_original_reporting_currency_disambiguates_bare_dollars():
    html = b"""
    <html><p>The consolidated financial statements are presented in Australian dollars.</p>
    <xbrli:unit id="report"><xbrli:measure>iso4217:AUD</xbrli:measure></xbrli:unit>
    <table>
      <tr><td>$m</td><td>2025</td></tr>
      <tr><td>Fee income</td><td><ix:nonfraction unitRef="report">120</ix:nonfraction></td></tr>
    </table></html>
    """
    assert parse_html_filing(html).tables[0].currency == "AUD"
    assert parse_html_filing(html.replace(b"$m", b"US$m")).tables[0].currency == "USD"
    assert (
        parse_html_filing(html.replace(b"iso4217:AUD", b"iso4217:CAD")).tables[0].currency == "USD"
    )


def test_hidden_dollar_row_does_not_override_original_monetary_unit():
    html = b"""
    <html><xbrli:unit id="JPY"><xbrli:measure>iso4217:JPY</xbrli:measure></xbrli:unit>
    <table>
      <tr style="visibility: hidden"><td></td><td>$</td><td></td></tr>
      <tr><td></td><td colspan="2">2024 (In millions)</td></tr>
      <tr><td>Fee income</td><td>&#165;</td>
          <td><ix:nonfraction unitRef="JPY">120</ix:nonfraction></td></tr>
    </table></html>
    """
    hidden = parse_html_filing(html).tables[0]
    shown = parse_html_filing(html.replace(b"visibility: hidden", b"visibility: visible")).tables[0]
    assert hidden.grid == shown.grid
    assert hidden.raw_text_at(0, 1) == "$"
    assert hidden.currency == "JPY"
    assert shown.currency == "USD"


class TestHtmlDecoding:
    """编码探测回归（F-04）：GBK 按 UTF-8 硬解码会把中文整体静默删除。"""

    def test_declared_charset_in_meta_is_honored(self):
        text = "单位：人民币千元"
        html = (
            '<html><head><meta charset="gbk"></head><body>'
            "<table><tr><td>科目</td><td>1</td></tr>"
            "<tr><td>金额</td><td>2</td></tr></table>"
            f"<p>{text}</p></body></html>"
        ).encode("gbk")
        result = parse_html_filing(html, filename="gbk.htm")
        assert text in result.pages[0].text
        assert result.warnings == []

    def test_declared_encoding_in_xml_declaration_is_honored(self):
        text = "经营活动产生的现金流量净额"
        html = (
            f'<?xml version="1.0" encoding="gbk"?><html><body><p>{text}</p></body></html>'
        ).encode("gbk")
        result = parse_html_filing(html, filename="gbk.xml.htm")
        assert text in result.pages[0].text

    def test_undeclared_non_utf8_degrades_with_warning_not_silently(self):
        """无声明且非 UTF-8：内容出现 U+FFFD 是降级，但必须留痕——
        静默 errors="ignore" 的形态是"中文消失且无任何线索"。"""
        text = "单位：人民币千元"
        html = f"<html><body><p>{text}</p></body></html>".encode("gbk")
        result = parse_html_filing(html, filename="gbk-no-decl.htm")
        assert result.warnings, "解码降级必须留痕"
        assert "UTF-8(replace)" in result.warnings[0]
        assert text not in result.pages[0].text  # 字节确实无法还原

    def test_wrong_declaration_falls_back_with_warning(self):
        """声明的编码不存在：回退 UTF-8 解码并留痕，而不是崩溃。"""
        html = (
            b'<html><head><meta charset="x-not-a-codec"></head><body><p>revenue</p></body></html>'
        )
        result = parse_html_filing(html)
        assert any("x-not-a-codec" in w for w in result.warnings)
        assert "revenue" in result.pages[0].text

    def test_utf8_bom_is_consumed(self):
        html = (
            "<html><body><table><tr><td>a</td><td>1</td></tr>"
            "<tr><td>b</td><td>2</td></tr></table>"
            "<p>abc</p></body></html>"
        ).encode("utf-8-sig")
        result = parse_html_filing(html)
        assert result.warnings == []
        assert "abc" in result.pages[0].text
        assert "\ufeff" not in result.pages[0].text


class TestStripTags:
    """检索用页文本的净化回归（F-05）：实体必须解码，注释必须删除。"""

    def test_entities_are_decoded(self):
        out = _strip_tags("<p>AT&amp;T&nbsp;revenue&#37;</p>")
        assert "AT&amp;T" not in out
        assert "AT&T" in out
        assert "revenue%" in out

    def test_comments_removed_even_with_gt_inside(self):
        out = _strip_tags("a<!-- x > y --><p>b</p>")
        assert "x > y" not in out
        assert "a" in out
        assert "b" in out

    def test_script_and_style_removed(self):
        out = _strip_tags("<script>var a=1;</script><style>.x{}</style><p>keep</p>")
        assert "var a=1" not in out
        assert ".x{}" not in out
        assert "keep" in out

    def test_entity_escaped_markup_stays_text(self):
        """`&lt;` 解码成文本形式的 "<"：不再二次解析，留在纯文本里是安全的。"""
        assert "1 < 2" in _strip_tags("<p>1 &lt; 2</p>")


class TestUnknownSource:
    def test_unknown_source_has_no_extractor(self):
        """来源未知时 extractor 必须为 None（落库 NULL）——
        写 html_table 等于对"没解析过"的文档谎报了抽取器。"""
        result = parse_document(b"\x00\x01", filename="blob.bin")
        assert result.source_kind is SourceKind.UNKNOWN
        assert result.extractor is None
        assert result.warnings  # 降级留痕

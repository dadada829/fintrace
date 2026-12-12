"""版面块切分测试（HTML 与 PDF 两条路径）。

规则与阈值全部来自真实样本探针（AAPL/MSFT 的 h1~h6 为 0、
Apple PDF 正文标题与正文同字号 9.0），见 app/ingest/layout.py docstring。
"""

from __future__ import annotations

from app.ingest.layout import html_blocks, pdf_page_blocks
from app.ingest.models import BBox, BlockKind


class TestHtmlBlocks:
    def test_block_types_in_document_order(self):
        html = """
<html><body>
  <h1>Item 7. MD&amp;A</h1>
  <p>First paragraph text.</p>
  <div>Direct div text.</div>
  <table><tr><td>x</td></tr></table>
  <p>After table.</p>
  <img src="x.png"/>
</body></html>
"""
        blocks = html_blocks(html)
        assert [(b.block_type, b.text) for b in blocks] == [
            (BlockKind.TITLE, "Item 7. MD&A"),
            (BlockKind.PARA, "First paragraph text."),
            (BlockKind.PARA, "Direct div text."),
            (BlockKind.TABLE, ""),
            (BlockKind.PARA, "After table."),
            (BlockKind.FIGURE, ""),
        ]
        assert [b.order_index for b in blocks] == list(range(6))

    def test_heading_level_and_title_tree_inputs(self):
        """JD 20-F 形态：标题只有 h5——层级必须带出（store 据此推导父块）。"""
        html = "<html><body><h5>Risk Factors</h5><p>text</p></body></html>"
        blocks = html_blocks(html)
        assert blocks[0].block_type is BlockKind.TITLE
        assert blocks[0].heading_level == 5
        assert blocks[1].block_type is BlockKind.PARA

    def test_div_boundary_splits_paragraphs(self):
        """AAPL 形态：85% 的文本直含在 div 里——div 边界必须断开段落。"""
        html = "<html><body><div>第一段。</div><div>第二段。</div></body></html>"
        blocks = html_blocks(html)
        assert [b.text for b in blocks] == ["第一段。", "第二段。"]
        assert all(b.block_type is BlockKind.PARA for b in blocks)

    def test_table_inner_text_is_suppressed(self):
        """表格内容归 table_cells，块里只留一个 table 标记块。"""
        html = (
            "<html><body><table><tr><td>单元格文字</td></tr>"
            "<tr><td>第二行</td></tr></table></body></html>"
        )
        blocks = html_blocks(html)
        assert len(blocks) == 1
        assert blocks[0].block_type is BlockKind.TABLE

    def test_script_style_and_entities(self):
        html = "<html><body><script>var a=1;</script><p>AT&amp;T&nbsp;10&#37;</p></body></html>"
        blocks = html_blocks(html)
        # &nbsp; 在 normalize_text 中折叠为普通空格（设计行为，与表格路径一致）
        assert blocks[0].text == "AT&T 10%"
        assert "var a=1" not in blocks[0].text

    def test_ix_hidden_panel_is_suppressed(self):
        """Inline XBRL 的 ix:header 隐藏头部必须整体抑制（真实缺陷回归）。

        AAPL 10-K FY2024 的隐藏头部漏进过段落：只抑制 ix:hidden 不够——
        context/unit 定义（ix:resources）在 </ix:hidden> 之后、</ix:header>
        之前，会剩下 13k 字符的 'iso4217:USD xbrli:shares …' 垃圾段落。
        """
        html = (
            "<html><body>"
            "<ix:header>"
            "<ix:hidden><ix:nonNumeric>0000320193</ix:nonNumeric></ix:hidden>"
            "<ix:resources><xbrli:context><identifier>iso4217:USD</identifier>"
            "</xbrli:context></ix:resources>"
            "</ix:header>"
            "<div>真实正文段落。</div>"
            "</body></html>"
        )
        blocks = html_blocks(html)
        assert [b.text for b in blocks] == ["真实正文段落。"]
        assert all("0000320193" not in b.text for b in blocks)
        assert all("iso4217:USD" not in b.text for b in blocks)

    def test_ix_hidden_does_not_leak_after_close(self):
        """ix:header 闭合后正文必须恢复采集——抑制不能一路吞到底。"""
        html = (
            "<ix:header><ix:hidden><ix:nonNumeric>meta</ix:nonNumeric>"
            "</ix:hidden><ix:resources><xbrli:context>x</xbrli:context>"
            "</ix:resources></ix:header>"
            "<div>第一段。</div><div>第二段。</div>"
        )
        blocks = html_blocks(html)
        assert [b.text for b in blocks] == ["第一段。", "第二段。"]

    def test_no_heading_tags_means_no_title_blocks(self):
        """实测结论的钉子：AAPL/MSFT 的申报没有任何 h1~h6——
        标题树在这些申报上为空是设计行为（宁缺勿错）。"""
        html = "<html><body><div>正文而已</div></body></html>"
        blocks = html_blocks(html)
        assert [b.block_type for b in blocks] == [BlockKind.PARA]
        assert all(b.heading_level is None for b in blocks)


class TestPdfPageBlocks:
    """page.get_text('dict') 的假 dict → 版式块分类。页高 800。"""

    def _dict(self, blocks: list[dict]) -> dict:
        return {"blocks": blocks}

    @staticmethod
    def _text_block(bbox: tuple, text: str, *, size: float = 9.0, bold: bool = False) -> dict:
        flags = 16 if bold else 0
        return {
            "type": 0,
            "bbox": bbox,
            "lines": [{"spans": [{"text": text, "size": size, "flags": flags}]}],
        }

    def test_pdf_nul_keeps_an_explicit_boundary_between_digits(self):
        block = self._text_block((20, 100, 360, 115), "说明\x00金额 12\x0034")
        (paragraph,) = pdf_page_blocks(self._dict([block]), [], page_no=2, page_height=800)
        assert paragraph.text == "说明\ufffd金额 12\ufffd34"
        assert paragraph.page_no == 2

    def test_classification_by_zone_size_and_tables(self):
        # 表格区域 y 200~300；页高 800：页眉区 <64，页脚区 >736
        page_dict = self._dict(
            [
                self._text_block((10, 10, 300, 40), "页眉文字"),  # y1=40 < 64 → header
                self._text_block(
                    (10, 100, 300, 140), "Supply of Components", size=12.0
                ),  # 12 ≥ 9*1.25 → title
                self._text_block((10, 150, 300, 200), "正文段落"),  # para
                self._text_block((100, 210, 400, 260), "表格里的文字"),  # 表格区内 → 抑制
                self._text_block((10, 750, 300, 780), "页脚文字"),  # y0=750 > 736 → footer
                {"type": 1, "bbox": (400, 400, 500, 500)},  # image → figure
            ]
        )
        table_bboxes = [BBox(90, 200, 420, 300)]
        blocks = pdf_page_blocks(page_dict, table_bboxes, page_no=3, page_height=800.0)
        # 按 (y0, x0) 排序 = 阅读顺序；'Supply of Components' 字号 12 ≥ 9×1.25 → 标题
        assert [(b.block_type, b.page_no) for b in blocks] == [
            (BlockKind.HEADER, 3),
            (BlockKind.TITLE, 3),
            (BlockKind.PARA, 3),
            (BlockKind.TABLE, 3),
            (BlockKind.FIGURE, 3),
            (BlockKind.FOOTER, 3),
        ]
        texts = [b.text for b in blocks if b.text]
        assert texts == ["页眉文字", "Supply of Components", "正文段落", "页脚文字"]

    def test_bold_short_line_is_title(self):
        page_dict = self._dict(
            [
                self._text_block((10, 100, 300, 120), "Supply of Components", bold=True),
                self._text_block((10, 130, 300, 150), "正文段落", size=9.0),
            ]
        )
        blocks = pdf_page_blocks(page_dict, [], page_no=1, page_height=800.0)
        assert blocks[0].block_type is BlockKind.TITLE
        assert blocks[0].heading_level == 1
        assert blocks[1].block_type is BlockKind.PARA

    def test_table_region_suppresses_overlapping_text(self):
        page_dict = self._dict([self._text_block((100, 220, 400, 280), "表格内文字")])
        blocks = pdf_page_blocks(page_dict, [BBox(90, 200, 420, 300)], page_no=1, page_height=800.0)
        # 文字被抑制后只剩表格块
        assert [b.block_type for b in blocks] == [BlockKind.TABLE]

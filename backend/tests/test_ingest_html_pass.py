"""单遍 HTML 解析的等价性与"只解析一遍"证明（2026-09-21 优化审查 O-01）。

`parse_html_filing` 曾把同一份 HTML 喂给两个独立 `HTMLParser`（表格收集器与
版面块收集器），同一份 9.6 MB 字符串被完整词法解析两遍 —— 实测占 `parse_html_filing`
耗时的 68%。`app/ingest/html_pass.py` 改成一个驱动器转发回调。

这组测试守两件事：

1. **输出不变**：单遍结果与分别调用两个抽取函数的结果**逐字段相同**
   （`TableData` / `BlockData` 是 dataclass，`==` 比较全部字段）。样本刻意选得脏：
   嵌套表、colspan/rowspan 继承、`<br>` 断行、注释与 script 里的假 table、
   ix:header/ix:hidden 抑制、实体引用（`&amp;` / `&nbsp;` / `&#65;`）、未闭合标签。
2. **真的只有一遍**：用计数包装 `HTMLParser.feed` 钉住 —— 谁把第二遍加回来，测试就红。
   这一条不是"实现细节洁癖"：78% 的 parse 时间就在这一次词法解析里，而输出不变
   是它唯一的安全前提，两者必须一起被守住。
"""

from __future__ import annotations

from html.parser import HTMLParser

import pytest

from app.ingest.html_pass import extract_tables_and_blocks
from app.ingest.html_tables import extract_tables
from app.ingest.layout import html_blocks

TRICKY = """<!DOCTYPE html>
<html><head><style>.x { color: red; }</style>
<!-- comment holding <table><tr><td>fake</td><td>0</td></tr></table> -->
<script>var s = "<table><tr><td>js</td><td>0</td></tr></table>";</script>
</head><body>
<h1>Consolidated Balance Sheets</h1>
<ix:header><ix:hidden><ix:nonNumeric name="dei:EntityRegistrantName">ACME</ix:nonNumeric>
</ix:hidden><ix:resources><xbrli:context id="c1"/></ix:resources></ix:header>
<p>All amounts &amp; shares in millions &nbsp;&#65;</p>
<table>
  <tr><td rowspan="2">Assets &amp; equity</td><td>2025</td><td>2024</td></tr>
  <tr><td>1,234</td><td>1,100</td></tr>
  <tr><td colspan="2">Total<br>liabilities</td><td>9,999</td></tr>
  <tr><td><table><tr><td>inner</td><td>7</td></tr><tr><td>x</td><td>8</td></tr></table></td>
      <td>1</td><td>2</td></tr>
</table>
<table><tr><td>too small</td></tr></table>
<p>trailing para</p>
</body></html>"""


class TestEquivalence:
    def test_hidden_tables_preserve_visible_table_identity(self) -> None:
        html = """<ix:header><ix:hidden>
        <table><tr><td>hidden</td></tr></table>
        </ix:hidden></ix:header><p>Borrowing balances</p>
        <table><tr><td>Debt</td><td>2024</td></tr>
        <tr><td>Total</td><td>100</td></tr></table>
        <p>Future maturities</p>
        <table><tr><td>2025</td><td>50</td></tr>
        <tr><td>2026</td><td>50</td></tr></table>"""
        tables, blocks = extract_tables_and_blocks(html)
        visible = [block for block in blocks if block.source_table_ordinal is not None]
        assert [block.source_table_ordinal for block in visible] == [t.ordinal for t in tables]
        assert [block.source_table_ordinal for block in visible] == [1, 2]
        for table in tables:
            block_index = next(
                i for i, block in enumerate(blocks) if block.source_table_ordinal == table.ordinal
            )
            assert blocks[block_index - 1].text == (
                "Borrowing balances" if table.grid[0][0] == "Debt" else "Future maturities"
            )

    def test_tables_are_field_identical(self) -> None:
        tables, _ = extract_tables_and_blocks(TRICKY)

        assert tables == extract_tables(TRICKY)
        assert tables, "样本里应至少抽出一张表（否则这条测试等于空转）"

    def test_blocks_are_field_identical(self) -> None:
        _, blocks = extract_tables_and_blocks(TRICKY)

        assert blocks == html_blocks(TRICKY)
        assert blocks, "样本里应至少产出一个版面块"

    def test_rowspan_and_colspan_semantics_survive(self) -> None:
        """单遍路径下跨度语义照旧：rowspan 向下继承、colspan 展开为 covered。

        样本里有嵌套表，内层会独立成表（既有行为，见 html_tables 的模块说明），
        所以按"有跨度的那张"取外层，而不是按下标。
        """
        tables, _ = extract_tables_and_blocks(TRICKY)
        outer = next(table for table in tables if table.spans)

        assert outer.grid[0][0] == "Assets & equity"
        assert outer.grid[1][0] == "Assets & equity"  # rowspan=2：第 2 行继承锚点文本
        assert outer.grid[2][1] is None  # colspan=2 的第二个位置是 covered（不是重复文本）
        assert outer.spans[(0, 0)] == (2, 1)
        assert outer.spans[(2, 0)] == (1, 2)

    def test_empty_html_yields_empty_results(self) -> None:
        assert extract_tables_and_blocks("") == ([], [])

    def test_repeated_calls_do_not_share_state(self) -> None:
        """两次调用的结果相等但对象独立（收集器状态没有跨调用泄漏）。"""
        first_tables, first_blocks = extract_tables_and_blocks(TRICKY)
        second_tables, second_blocks = extract_tables_and_blocks(TRICKY)

        assert first_tables == second_tables
        assert first_tables is not second_tables
        assert first_blocks is not second_blocks


class TestSinglePass:
    def test_html_is_lexed_exactly_once(self, monkeypatch: pytest.MonkeyPatch) -> None:
        feeds: list[int] = []
        original = HTMLParser.feed

        def counting_feed(self: HTMLParser, data: str):
            feeds.append(len(data))
            return original(self, data)

        monkeypatch.setattr(HTMLParser, "feed", counting_feed)

        extract_tables_and_blocks(TRICKY)

        assert len(feeds) == 1, f"期望只解析一遍，实际 feed 了 {len(feeds)} 次：{feeds}"

    def test_separate_calls_are_the_two_pass_baseline(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """对照组：分别调用两个函数确实是两遍（说明上一条测的是真差别，不是恒真）。"""
        feeds: list[int] = []
        original = HTMLParser.feed

        def counting_feed(self: HTMLParser, data: str):
            feeds.append(len(data))
            return original(self, data)

        monkeypatch.setattr(HTMLParser, "feed", counting_feed)

        extract_tables(TRICKY)
        html_blocks(TRICKY)

        assert len(feeds) == 2

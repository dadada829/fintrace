"""表头探测与 `header_path` 的回归测试。

这一组守的是**在真实样本上实测出来的两个坑**（都不是"代码风格"问题）：

1. **前导空行**：真实申报的三大表第 0 行整行为空（实测 aapl-10k 的 62 张表里
   54 张、msft-10k 的 83 张里 80 张如此）。第一版从第 0 行起计数，
   于是深度直接停在 0 —— `header_path` 永远是 NULL，而"表头还原没做"与
   "这张表没有表头"在结果上无法区分（静默失败）。
2. **非报表的目录页**：补上"跳过前导空行"之后，aapl-10k 的**目录页**
   又会被算成 3 级表头（目录里有页码 = 有数字，能骗过"表头后必须跟数据行"
   这条规则）—— 正是 header.py docstring 里记录的 v1 失败形态。
   v1 用语义门控一刀切（other 表不探测）；ADR-0016 起改为**分层**：
   强路径（三大表）不变，other 表走弱路径（目录/封面/深度三道否决器），
   见 TestLoosePathOtherTables。
"""

from __future__ import annotations

from app.ingest import parse_html_filing
from app.ingest.header import (
    MAX_HEADER_ROWS,
    build_header_paths,
    detect_header_rows,
    detect_header_rows_loose,
    header_path_levels,
)
from app.ingest.models import StatementKind, TableData

# 与真实申报同构的最小样本：前导整行空 + 期间行 + 科目行 + 数据行。
# 列数固定为 3，便于断言 header_path 落在第几列。
BALANCE_SHEET_FIXTURE = """
<html><body><table>
  <tr><td colspan="3"></td></tr>
  <tr><td></td><td>September 27, 2025</td><td>September 28, 2024</td></tr>
  <tr><td>ASSETS:</td><td></td><td></td></tr>
  <tr><td>Cash and cash equivalents</td><td>29,943</td><td>30,737</td></tr>
  <tr><td>Total assets</td><td>364,980</td><td>352,583</td></tr>
  <tr><td>Total liabilities and shareholders&rsquo; equity</td><td>364,980</td><td>352,583</td></tr>
</table></body></html>
"""

# aapl-10k 目录页的真实形态：有页码（= 数字），所以"表头后必须跟数据行"挡不住它。
TOC_FIXTURE = """
<html><body><table>
  <tr><td>Part I</td><td>Page</td></tr>
  <tr><td>Item 1. Business</td><td>5</td></tr>
  <tr><td>Item 1A. Risk Factors</td><td>12</td></tr>
  <tr><td>Item 7. MD&amp;A</td><td>30</td></tr>
</table></body></html>
"""

# SEC 申报常见的 colspan 期间行："Years ended" 横跨两个期间列（BABA 20-F 的
# Company/Parent 同理）。第一版只做纵向继承，右侧列的 header_path 会丢掉这一级。
COLOSPAN_PERIOD_FIXTURE = """
<html><body><table>
  <tr><td></td><td colspan="2">Years ended</td></tr>
  <tr><td></td><td>September 27, 2025</td><td>September 28, 2024</td></tr>
  <tr><td>Cash and cash equivalents</td><td>29,943</td><td>30,737</td></tr>
  <tr><td>Total assets</td><td>364,980</td><td>352,583</td></tr>
  <tr><td>Total liabilities</td><td>100,000</td><td>90,000</td></tr>
</table></body></html>
"""


def _table(grid: list[list[str | None]]) -> TableData:
    return TableData(grid=grid)


class TestLeadingBlankRows:
    def test_header_is_detected_after_leading_blank_row(self):
        """核心断言：第 0 行整行为空时，表头仍必须被探测到（真实三大表形态）。"""
        table = _table(
            [
                [None, None, None],
                ["", "September 27, 2025", "September 28, 2024"],
                ["ASSETS:", "", ""],
                ["Cash and cash equivalents", "29,943", "30,737"],
                ["Total assets", "364,980", "352,583"],
            ]
        )
        # 空行也计入下标语义（前 3 行属于表头），所以是 1 + 2 = 3
        assert detect_header_rows(table) == 3

    def test_skipped_blank_rows_stay_in_header_range(self):
        """两个前导空行同样成立，且返回值把空行算进去（下游据此标 is_header）。"""
        table = _table(
            [
                ["", None, None],
                [None, None, None],
                ["", "Years ended", ""],
                ["", "September 27, 2025", "September 28, 2024"],
                ["Net sales", "1,234", "1,000"],
            ]
        )
        assert detect_header_rows(table) == 4

    def test_all_blank_table_has_no_header(self):
        assert detect_header_rows(_table([["", None], [None, None]])) == 0

    def test_header_without_data_rows_is_rejected(self):
        """封面页形态：整张表都是文字，没有数字行 → 不算表头。"""
        cover = _table(
            [
                [None, None],
                ["(Mark One)", None],
                ["REGISTRATION STATEMENT", None],
                ["Alibaba Group Holding Limited", None],
            ]
        )
        assert detect_header_rows(cover) == 0

    def test_depth_is_bounded_by_max_header_rows(self):
        """深度受 MAX_HEADER_ROWS 限制：文字型长表不能无界地算成表头。"""
        rows: list[list[str | None]] = [["", ""]]
        rows += [[f"label {i}", ""] for i in range(MAX_HEADER_ROWS + 5)]
        rows.append(["value", "1"])
        depth = detect_header_rows(_table(rows))
        assert depth <= MAX_HEADER_ROWS + 1


class TestHeaderPathFromRealShape:
    def test_balance_sheet_header_path_carries_period(self):
        """端到端：真实形态的资产负债表要产出带期间的 header_path。"""
        result = parse_html_filing(BALANCE_SHEET_FIXTURE.encode("utf-8"), filename="bs.htm")
        assert len(result.tables) == 1
        table = result.tables[0]
        assert table.statement_kind is StatementKind.BALANCE_SHEET
        assert table.header_rows == 3
        paths = build_header_paths(table)
        assert paths[1] == "September 27, 2025"
        assert paths[2] == "September 28, 2024"

    def test_bilingual_header_with_bare_year_extends(self):
        """BABA 20-F 形态：`Year ended March 31,` / `2023` / `RMB` / `(in millions)`。

        裸年份行（'2023'）曾把连续计数打断在 2 级——纯年份行规则（1900~2100）
        补齐整段表头。这是落库验证文档记载过的目标 path 形态。"""
        html = """
<html><body><table>
  <tr><td></td><td></td></tr>
  <tr><td></td><td>Year ended March 31,</td></tr>
  <tr><td></td><td>2023</td></tr>
  <tr><td></td><td>RMB</td></tr>
  <tr><td></td><td>(in millions)</td></tr>
  <tr><td>Revenue</td><td>868,687</td></tr>
  <tr><td>Net income</td><td>100,000</td></tr>
</table></body></html>
"""
        result = parse_html_filing(html.encode("utf-8"), filename="baba.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.INCOME_STATEMENT
        assert table.header_rows == 5
        paths = build_header_paths(table)
        assert paths[1] == "Year ended March 31, / 2023 / RMB / (in millions)"


class TestColspanHorizontalInheritance:
    """colspan 锚点的文本必须**横向**传播到被覆盖的列。

    只做纵向（沿本列上一行）继承时，`<td colspan="2">Years ended</td>` 右侧列的
    `header_path` 会丢掉 "Years ended" 这一级 —— 而期间行/主体行横跨多列是
    SEC 申报的常见形态。横向解析出的文本还要回填给纵向，rowspan+colspan
    组合（跨列 rowspan 锚点的被覆盖列在下一行是 None）才能继续向下传。
    """

    def test_end_to_end_colspan_period_row(self):
        """端到端：colspan 期间行的两个数值列都要拿到 "Years ended"。"""
        result = parse_html_filing(COLOSPAN_PERIOD_FIXTURE.encode("utf-8"), filename="bs.htm")
        assert len(result.tables) == 1
        table = result.tables[0]
        assert table.statement_kind is StatementKind.BALANCE_SHEET
        assert table.header_rows == 2
        paths = build_header_paths(table)
        assert paths[1] == "Years ended / September 27, 2025"
        assert paths[2] == "Years ended / September 28, 2024"

    def test_docstring_example_three_columns_share_anchor(self):
        """`["2024", None, None]` 表示 2024 覆盖三列 —— 三列的 path 都应含 2024。"""
        table = TableData(
            grid=[["2024", None, None], ["Q1", "Q2", "Q3"], ["Revenue", "10", "20"]],
            spans={(0, 0): (1, 3)},
            header_rows=2,
        )
        levels = header_path_levels(table)
        assert levels[0] == ["2024", "Q1"]
        assert levels[1] == ["2024", "Q2"]
        assert levels[2] == ["2024", "Q3"]

    def test_rowspan_colspan_combo_carries_down(self):
        """跨列 rowspan 锚点：下一行的被覆盖列靠纵向沿用，且文本来自横向解析。"""
        table = TableData(
            grid=[["Region", None, "2024"], [None, None, "Q1"]],
            spans={(0, 0): (2, 2)},
            header_rows=2,
        )
        levels = header_path_levels(table)
        assert levels[0] == ["Region"]
        assert levels[1] == ["Region"]
        assert levels[2] == ["2024", "Q1"]

    def test_blank_colspan_anchor_does_not_propagate(self):
        """占位空白行（colspan 的空 td）不是标签，不能把它传播进任何列的 path。"""
        table = TableData(
            grid=[["", None, None], ["", "2024", "2023"], ["Revenue", "10", "20"]],
            spans={(0, 0): (1, 3)},
            header_rows=2,
        )
        levels = header_path_levels(table)
        assert levels[1] == ["2024"]
        assert levels[2] == ["2023"]


class TestLoosePathOtherTables:
    """ADR-0016 弱路径：other 表（实测占 94%，附注/分部表在其中）的分层探测。

    三道否决器各对应一个在 5 份真实年报上实测到的误报形态，
    失败样例在这里全部变成回归用例。
    """

    COVER_FIXTURE = """
<html><body><table>
  <tr><td>Delaware</td><td>(State or other jurisdiction of incorporation or organization)</td></tr>
  <tr><td>One Apple Park Way</td><td></td></tr>
  <tr><td>Shares outstanding</td><td>15,116,786,000</td></tr>
</table></body></html>
"""

    NOTE_FIXTURE = """
<html><body><table>
  <tr><td>Employee Breakdown by Region</td><td></td><td></td></tr>
  <tr><td>Region</td><td>Employees</td><td></td></tr>
  <tr><td>North America</td><td>185,208</td><td></td></tr>
  <tr><td>Europe</td><td>28,000</td><td></td></tr>
</table></body></html>
"""

    def test_note_table_gets_header_via_loose_path(self):
        """核心收益：附注表（other）也拿到 header_path——基线是 0。"""
        result = parse_html_filing(self.NOTE_FIXTURE.encode("utf-8"), filename="note.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert table.header_rows == 2
        assert build_header_paths(table)[0] == "Employee Breakdown by Region / Region"

    def test_cover_page_rejected_by_signature(self):
        """实测误报：封面表带股本数，强判据给出 2 级"表头"——监管措辞签名拦下。"""
        result = parse_html_filing(self.COVER_FIXTURE.encode("utf-8"), filename="cover.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert detect_header_rows(table) == 2  # 裸判据确实会被封面骗过
        assert table.header_rows == 0  # 封面签名否决

    def test_short_toc_rejected_by_signature(self):
        """实测误报：短目录（4 行，无总行数门槛可依）——签名与行数无关。"""
        toc = _table(
            [
                ["Part I", "Page"],
                ["Item 1. Business", "5"],
                ["Item 1A. Risk Factors", "12"],
                ["Item 7. MD&A", "30"],
            ]
        )
        assert detect_header_rows(toc) == 1
        assert detect_header_rows_loose(toc) == 0

    def test_depth_cap_rejects_deep_headers_entirely(self):
        """深度上限 7：超过即**整体放弃**——不截断，截断会把数据行错标成表头。"""
        rows = [[f"label {i}", ""] for i in range(8)]
        rows.append(["value", "1"])
        deep = _table(rows)
        assert detect_header_rows(deep) == 8
        assert detect_header_rows_loose(deep) == 0

    def test_loose_keeps_real_deep_note_table(self):
        """深度 5 的真实深表头要保留（实测 JPM HQLA / BABA 双语形态）。"""
        deep = _table(
            [
                ["", "", ""],
                ["", "", ""],
                ["", "", "Three months ended"],
                ["", "", "December 31, 2025"],
                ["Average amount", "", "Parent Company"],
                ["HQLA", "1,000", "900"],
            ]
        )
        assert detect_header_rows_loose(deep) == 5

    BARE_YEAR_FIXTURE = """
<html><body><table>
  <tr><td></td><td></td><td></td></tr>
  <tr><td></td><td>2025</td><td>2024</td></tr>
  <tr><td>Fair value, end of year</td><td>1,234</td><td>1,000</td></tr>
</table></body></html>
"""

    def test_bare_year_header_row_is_detected(self):
        """第二轮实测补丁：裸年份表头（'2025'）被 parse_number 当成数字，
        骗过"不含数字"判据——纯年份行规则（1900~2100）恢复它。
        页码 1~999 与年份区间不相交，目录签名不受影响。"""
        result = parse_html_filing(self.BARE_YEAR_FIXTURE.encode("utf-8"), filename="years.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert table.header_rows == 2
        paths = build_header_paths(table)
        assert paths[1] == "2025"
        assert paths[2] == "2024"

    def test_year_with_text_fragment_header_is_detected(self):
        """第四轮实测补丁（JPM 形态）：`December 31,` 与 `2025` 分在两个格——
        行内数字全为年份即可，文本碎片不打断表头计数。"""
        html = """
<html><body><table>
  <tr><td></td><td></td></tr>
  <tr><td>December 31, (in millions)</td><td>2025</td></tr>
  <tr><td>Assets</td><td></td></tr>
  <tr><td>Cash and due from banks</td><td>$21,742</td></tr>
</table></body></html>
"""
        result = parse_html_filing(html.encode("utf-8"), filename="jpm.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert table.header_rows == 3
        paths = build_header_paths(table)
        assert paths[0] == "December 31, (in millions) / Assets"
        assert paths[1] == "2025"

    JD_FPAGE_FIXTURE = """
<html><body><table>
  <tr><td></td><td></td></tr>
  <tr><td></td><td>Notes</td></tr>
  <tr><td></td><td>December 31,</td></tr>
  <tr><td></td><td>2024</td></tr>
  <tr><td></td><td>RMB</td></tr>
  <tr><td>ASSETS</td><td></td></tr>
  <tr><td>Current assets</td><td></td></tr>
  <tr><td>Cash and cash equivalents</td><td>4</td></tr>
</table></body></html>
"""

    def test_jd_fpage_seven_level_header_survives_cap(self):
        """第五轮实测补丁（JD 20-F 形态）：Notes/期间/币种/ASSETS 层级的真表头
        共 7 行（含前导空行）——深度上限 7 必须放行（上限 6 时整表被放弃）。"""
        result = parse_html_filing(self.JD_FPAGE_FIXTURE.encode("utf-8"), filename="jd.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert table.header_rows == 7
        paths = build_header_paths(table)
        assert paths[1] == "Notes / December 31, / 2024 / RMB"

    ROMAN_TOC_FIXTURE = """
<html><body><table>
  <tr><td></td><td></td></tr>
  <tr><td>EXPLANATORY NOTE</td><td>ii</td></tr>
  <tr><td>PART I</td><td>1</td></tr>
  <tr><td>FORWARD-LOOKING STATEMENTS</td><td>v</td></tr>
  <tr><td>CONVENTIONS</td><td>vi</td></tr>
  <tr><td>GLOSSARY</td><td>vii</td></tr>
  <tr><td>PART II</td><td>3</td></tr>
</table></body></html>
"""

    def test_roman_numeral_toc_rejected_by_signature(self):
        """第五轮实测补丁（BABA 20-F 前置目录形态）：罗马数字页码 `ii`/`v`/`vi`
        被 parse_number 判为文字，整数页码签名看不到——罗马分支补上。
        注意罗马行与阿拉伯页码行混排时全局单调会断，两种页码各自单调即可。"""
        result = parse_html_filing(self.ROMAN_TOC_FIXTURE.encode("utf-8"), filename="roman-toc.htm")
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert table.header_rows == 0
        assert build_header_paths(table) == {}


class TestNonStatementTables:
    def test_toc_page_gets_no_header(self):
        """目录页不得被打上表头（否则 header_path 会变成 ['Part I', 'Item 1.'] 这种垃圾）。"""
        result = parse_html_filing(TOC_FIXTURE.encode("utf-8"), filename="toc.htm")
        assert len(result.tables) == 1
        table = result.tables[0]
        assert table.statement_kind is StatementKind.OTHER
        assert table.header_rows == 0
        assert build_header_paths(table) == {}

    def test_detect_header_rows_alone_would_be_fooled(self):
        """把门控拿掉就会踩坑 —— 这条断言记录"为什么门控必须在调用方"。

        没有 `statement_kind` 门控时，目录页的页码会满足"表头后必须跟数据行"，
        于是被算成 3 级表头（= header.py docstring 里的 aapl-10k 实测形态）。
        """
        toc = _table(
            [
                ["Part I", "Page"],
                ["Item 1.", "Business"],
                ["Item 1A.", "Risk Factors"],
                ["Item 7.", "30"],
            ]
        )
        assert detect_header_rows(toc) == 3

"""结构化表格抽取测试（主路径）。

这一组守的是 ADR-0014 里那两条"第一版做错了"的硬要求：
`colspan` 必须补 `None`（不是重复文本）、`rowspan` 必须向下继承。
两个错误都会让列对齐失真，而**表现是"表格看起来有数据"** ——
所以必须有断言钉住矩阵形状与数值落位，不能只看"找到了表"。
"""

from __future__ import annotations

from app.ingest.html_tables import extract_tables

# 与真实申报同构的最小样本：外层是布局表，内层是数据表（SEC 申报的典型嵌套）
NESTED_FIXTURE = """
<table><tr><td>
  <table>
    <tr><td>Assets</td><td>2024</td><td>2023</td></tr>
    <tr><td>Cash</td><td>1,234</td><td>1,000</td></tr>
  </table>
</td></tr></table>
"""


def _grid(html: str) -> list[list[str | None]]:
    tables = extract_tables(html)
    assert tables, "未抽取到任何表"
    return tables[0].grid


class TestColspanExpansion:
    def test_colspan_pads_with_none_not_duplicate_text(self):
        """核心断言：跨格文本不能重复到每个被跨的格子里。

        重复填文本的后果（实测踩到）：`ASSETS:` 在 12 格里重复出现，
        而 `Total liabilities and shareholders' equity` 这类跨格长文本被撕裂，
        导致按行文本匹配锚点全部失败。
        """
        html = """
        <table>
          <tr><td colspan="3">ASSETS:</td></tr>
          <tr><td>Cash</td><td>1</td><td>2</td></tr>
        </table>
        """
        grid = _grid(html)
        assert grid[0] == ["ASSETS:", None, None]
        assert grid[0].count("ASSETS:") == 1

    def test_colspan_keeps_row_length_rectangular(self):
        html = """
        <table>
          <tr><td colspan="2">Year ended</td><td>Total</td></tr>
          <tr><td>a</td><td>1</td><td>2</td></tr>
        </table>
        """
        grid = _grid(html)
        assert len({len(row) for row in grid}) == 1, f"行长不一致：{[len(r) for r in grid]}"


class TestRowspanInheritance:
    def test_rowspan_text_inherits_downward(self):
        """行合并的文本必须向下继承，否则列号错位、数值落到错误的列。"""
        html = """
        <table>
          <tr><td rowspan="2">Current assets</td><td>Cash</td><td>1</td></tr>
          <tr><td>Receivables</td><td>2</td></tr>
        </table>
        """
        grid = _grid(html)
        assert len({len(row) for row in grid}) == 1
        # 第 0 列在第 1 行应继承 "Current assets"
        assert grid[1][0] == "Current assets"
        # 数值必须仍在各自的列上（列号没有错位）
        assert grid[0][1:] == ["Cash", "1"]
        assert grid[1][1:] == ["Receivables", "2"]

    def test_rowspan_and_colspan_combined(self):
        """两者交错是最容易出错的情形（会出现跳列）。"""
        html = """
        <table>
          <tr><td rowspan="2">Region</td><td colspan="2">Revenue</td></tr>
          <tr><td>2024</td><td>2023</td></tr>
          <tr><td>APAC</td><td>10</td><td>20</td></tr>
        </table>
        """
        grid = _grid(html)
        assert len({len(row) for row in grid}) == 1, f"行长不一致：{[len(r) for r in grid]}"
        assert grid[0][0] == "Region"
        assert grid[1][0] == "Region"  # rowspan 继承
        assert grid[2] == ["APAC", "10", "20"]


class TestStructurePreservation:
    def test_spans_recorded_on_anchor_cells_only(self):
        """跨度只写在锚点格（ADR-0012 语义澄清第 1 条）。"""
        html = """
        <table>
          <tr><td colspan="3">Header</td></tr>
          <tr><td>a</td><td>b</td><td>c</td></tr>
        </table>
        """
        table = extract_tables(html)[0]
        assert table.spans.get((0, 0)) == (1, 3)
        # 被覆盖的位置不应有自己的 span 条目
        assert (0, 1) not in table.spans
        assert (0, 2) not in table.spans

    def test_rowspan_recorded(self):
        html = """
        <table>
          <tr><td rowspan="2">A</td><td>1</td></tr>
          <tr><td>2</td></tr>
        </table>
        """
        table = extract_tables(html)[0]
        assert table.spans.get((0, 0)) == (2, 1)

    def test_nested_tables_are_separate(self):
        """嵌套表必须独立成表，不能污染外层。"""
        tables = extract_tables(NESTED_FIXTURE)
        # 外层是 1x1，被最小尺寸门槛（2 行 × 2 列）挡掉；只留内层
        assert len(tables) == 1
        assert tables[0].grid == [["Assets", "2024", "2023"], ["Cash", "1,234", "1,000"]]

    def test_layout_tables_are_skipped(self):
        """单格布局表在申报里占绝大多数，不能当数据表（否则表数虚高数十倍）。"""
        html = "<table><tr><td>cover page text</td></tr></table>"
        assert extract_tables(html) == []

    def test_ordinal_is_assigned_in_source_order(self):
        """ordinal 是 HTML 路径的高亮寻址键（该路径没有 PDF 坐标）。"""
        html = """
        <table><tr><td>a</td><td>1</td></tr><tr><td>b</td><td>2</td></tr></table>
        <table><tr><td>c</td><td>3</td></tr><tr><td>d</td><td>4</td></tr></table>
        """
        tables = extract_tables(html)
        assert [t.ordinal for t in tables] == [0, 1]
        assert tables[0].grid[0][0] == "a"
        assert tables[1].grid[0][0] == "c"

    def test_text_is_normalized_on_extraction(self):
        """抽取即归一化（弯引号等），否则下游锚点匹配会踩同一个坑。"""
        html = """
        <table>
          <tr><td>Stockholders\u2019 equity</td><td>1</td></tr>
          <tr><td>Total\u00a0assets</td><td>2</td></tr>
        </table>
        """
        grid = _grid(html)
        assert grid[0][0] == "Stockholders' equity"
        assert grid[1][0] == "Total assets"

    def test_no_pdf_coordinates_on_html_path(self):
        """HTML 源没有 PDF 坐标 —— 这是已知限制，用断言把它固定下来。

        不要因为这个断言失败就去"补一个假的 bbox"：高亮的替代方案是
        ordinal + (row, col) + 原始 HTML（见 html_tables 模块 docstring 与 TODO）。
        """
        table = extract_tables(NESTED_FIXTURE)[0]
        assert table.cell_bboxes == {}
        assert table.page_no is None


class TestPaddingSignal:
    """F-02 回归：源结构不规整（发生补齐）必须成为可见信号，不能被抹平。

    补齐把 is_rectangular 恢复成 True，于是"源表本就参差"的唯一证据就是
    padded 标记——它必须一路传到 extract_quality（jsonb）。
    """

    def test_ragged_rows_are_padded_and_flagged(self):
        html = """
        <table>
          <tr><td>Cash</td><td>1</td></tr>
          <tr><td>Other</td></tr>
        </table>
        """
        table = extract_tables(html)[0]
        assert table.padded is True
        assert table.grid[1] == ["Other", ""]
        assert all(len(row) == 2 for row in table.grid)

    def test_clean_table_is_not_padded(self):
        html = "<table><tr><td>a</td><td>1</td></tr><tr><td>b</td><td>2</td></tr></table>"
        assert extract_tables(html)[0].padded is False


class TestNestedTablesKnownLimitation:
    """F-03（TODO 5.8）：嵌套表的**当前**行为被钉住——修复时改这里。

    `<table>` 进入时无条件重置 `_row` / `_pending`，于是：
    1. 外层正在构建的"宿主行"被整体丢弃（3 行只剩 2 行）；
    2. 跨嵌套边界的 rowspan 继承丢失（'Segment' 的 rowspan=2 只传了一行），
       后续行可能整体左移一列。
    对"布局表包数据表"的 SEC 申报，内层数据表能幸存，代价由外层布局表承担；
    修复方向（栈上保存外层行状态）与触发条件记在 TODO 5.8。
    """

    def test_nested_table_drops_host_row_and_pending(self):
        html = """
        <table>
          <tr><td rowspan="2">Segment</td><td>2024</td></tr>
          <tr><td>
            <table><tr><td>i1</td><td>1</td></tr><tr><td>i2</td><td>2</td></tr></table>
          </td></tr>
          <tr><td>APAC</td><td>10</td></tr>
        </table>
        """
        tables = extract_tables(html)
        assert len(tables) == 2
        inner, outer = tables[0], tables[1]
        assert inner.grid == [["i1", "1"], ["i2", "2"]]
        assert outer.grid == [["Segment", "2024"], ["APAC", "10"]], (
            f"嵌套表行为发生变化：{outer.grid}——如果是修复了 F-03，请同步更新本测试与 TODO 5.8"
        )

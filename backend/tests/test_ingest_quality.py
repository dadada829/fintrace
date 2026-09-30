"""抽取质量闸门与报表分类的测试。

守两条**实测踩到的**规则（都不是"代码风格"问题，都是在真实年报上翻车后改的）：

1. **锚点匹配必须看整张表**：MSFT FY2025 的现金流量表把
   `Net cash used in investing` 放在第 **50** 行（idx=50，全表 62 行）。
   曾默认只看前 40 行，词组被截断拆散 → 这张表永远匹配不上，
   表现是"表在，但定位不到"。
2. **多类型命中时按具体程度取**：同一张 MSFT 现金流量表同时命中
   `("net income", "revenue")`（17 字符）与
   `("net cash from operations", "net cash used in investing")`（50 字符）。
   按"词组里的词数"算是 2:2 平局，字典序在前的 `income_statement` 会赢 ——
   而那张表第 6~11 行是 `Operations / Net income / Adjustments to reconcile ...`。
"""

from __future__ import annotations

from app.ingest.models import StatementKind, TableData
from app.ingest.quality import compute_quality, match_anchors


def _grid_from(text_rows: list[str], *, n_cols: int = 3) -> list[list[str | None]]:
    """把若干行文本铺成 n_cols 的矩阵（首列放文本，其余留空）。"""
    return [[text, *([""] * (n_cols - 1))] for text in text_rows]


class TestAnchorMatching:
    def test_anchors_beyond_row_40_are_still_seen(self):
        """现金流量表的行名可以落在第 50 行 —— 截断到 40 行会让词组匹配不上。"""
        rows = _grid_from(
            ["Operations", "Net cash from operations", "9,000"]
            + [f"filler line {i}" for i in range(48)]
            + ["Net cash used in investing", "(3,000)"]
            + ["Financing", "(1,000)"]
        )
        table = TableData(grid=rows)
        kind, hits = match_anchors(table)
        assert kind is StatementKind.CASH_FLOW
        assert hits == ("net cash from operations", "net cash used in investing")

    def test_specificity_wins_over_dict_order(self):
        """平局时按命中字符数取更具体的那个，而不是按 ANCHORS 的书写顺序。"""
        table = TableData(
            grid=_grid_from(
                [
                    "Net income",
                    "Total revenue",
                    "Net cash from operations",
                    "Net cash used in investing",
                ]
            )
        )
        kind, hits = match_anchors(table)
        assert kind is StatementKind.CASH_FLOW
        assert sum(len(word) for word in hits) > sum(len(w) for w in ("net income", "revenue"))

    def test_a_share_quarter_income_statement_head_is_enough_to_classify_first_page(self):
        table = TableData(
            grid=[
                ["项目", "本期发生额", "上期发生额"],
                ["一、营业总收入", "100", "90"],
                ["二、营业总成本", "80", "70"],
            ]
        )

        kind, hits = match_anchors(table)

        assert kind is StatementKind.INCOME_STATEMENT
        assert "营业总收入" in hits

    def test_a_share_quarter_cash_flow_first_page_is_classified_by_its_section(self):
        table = TableData(
            grid=[
                ["项目", "本期发生额", "上期发生额"],
                ["一、经营活动产生的现金流量：", "", ""],
                ["销售商品、提供劳务收到的现金", "100", "90"],
            ]
        )

        kind, hits = match_anchors(table)

        assert kind is StatementKind.CASH_FLOW
        assert "经营活动产生的现金流量" in hits

    def test_change_explanation_summary_is_not_classified_as_cash_flow(self):
        table = TableData(
            grid=[
                [
                    "资产负债表项目",
                    "2024 年9 月30 日",
                    "2023 年12 月31 日",
                    "变动率",
                    "重大变化说明",
                ],
                ["经营活动产生的现金流量净额", "100", "90", "11.11%", "经营活动变化"],
            ]
        )

        kind, hits = match_anchors(table)

        assert kind is StatementKind.OTHER
        assert hits == ()


class TestDataColumnRange:
    """`data_col_start/end` 的语义：**数值列**范围（2026-09-19 按实测改过）。

    第一版按"有内容的列"取首尾，在真实表上退化成 `(0, n_cols)` ——
    aapl 利润表 18 列里有内容的是 `[0, 3, 4, 9, 10, 15, 16]`（含标签列与占位列），
    首尾是 `(0, 18)`；而数值列是 `[3, 4, 9, 10, 15, 16]`，首尾 `(3, 17)`。
    """

    def test_range_covers_numeric_columns_only(self):
        table = TableData(
            grid=[
                # 列:  0(标签)  1(空占位)  2               3         4(空)  5
                ["Net sales:", "", "Years ended", "", "", ""],
                ["", "", "September 27, 2025", "294,866", "", "294,866"],
                ["Services", "", "", "96,169", "", "96,169"],
            ]
        )
        assert table.numeric_column_counts() == [0, 0, 0, 2, 0, 2]
        assert table.data_col_range() == (3, 6)

    def test_bare_year_header_counts_as_numeric(self):
        """已知的粗粒度：表头里的**纯年份**（`2024`）也会被算成数值列。

        实测 SEC 申报的期间表头写作 `September 27, 2025`（不可解析为数字），
        所以不受影响；A 股常见的 `2024` / `2024年` 形态会把表头列计入范围 ——
        TODO 5.1 的 A 股复测要确认这一点是否影响下游取列。
        """
        table = TableData(grid=[["科目", "2024", "2023"], ["营业收入", "1,234", "1,000"]])
        assert table.numeric_column_counts() == [0, 2, 2]

    def test_table_without_numbers_has_no_data_columns(self):
        table = TableData(grid=[["科目", "说明"], ["现金", "无"]])
        assert table.data_col_range() == (0, 0)


class TestQualityGate:
    def test_text_only_table_is_low_quality(self):
        """纯文字表（find_tables 切碎的典型形态）必须被拦下。"""
        quality = compute_quality(TableData(grid=_grid_from(["Current as", "sets:", "Total"])))
        assert quality.numeric_ratio == 0.0
        assert quality.is_low_quality

    def test_numeric_table_is_not_low_quality(self):
        table = TableData(
            grid=[["Cash", "29,943", "30,737"], ["Total assets", "364,980", "352,583"]]
        )
        quality = compute_quality(table)
        assert quality.numeric_ratio > 0.15
        assert not quality.is_low_quality

    def test_covered_cells_are_excluded_from_denominator(self):
        """`None`（被合并覆盖）不算分母，`""`（源表确实为空）算 —— ADR-0012 的三态。"""
        quality = compute_quality(TableData(grid=[["1,234", None], ["", None]]))
        assert quality.numeric_ratio == 0.5

    def test_non_rectangular_is_low_quality(self):
        quality = compute_quality(TableData(grid=[["a", "b"], ["c"]]))
        assert not quality.is_rectangular
        assert quality.is_low_quality


class TestPaddingFlowsToQuality:
    """F-02 回归：padded 必须进 ExtractQuality 并出现在 as_dict（落库 jsonb）里。

    补齐会把 is_rectangular 恢复成 True，padded 是"源结构本就参差"的唯一证据；
    它刻意**不**参与 is_low_quality 判定（轻微参差不应把整表拦下），但必须可见。
    """

    def test_padded_is_recorded_in_quality_dict(self):
        table = TableData(grid=[["Cash", "1"], ["Other"]], padded=True)
        quality = compute_quality(table)
        assert quality.padded is True
        assert quality.as_dict()["padded"] is True

    def test_padded_does_not_flip_low_quality_by_itself(self):
        """矩形且数字占比达标的补齐表：padded 可见，但不因此被拦下。"""
        table = TableData(grid=[["Cash", "1,000"], ["Other", "2,000"]], padded=True)
        quality = compute_quality(table)
        assert quality.padded is True
        assert quality.is_rectangular is True
        assert quality.is_low_quality is False

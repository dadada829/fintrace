"""2026-10-03 首次正式验收暴露的保留集抽取缺口回归（强生/耐克/海尔/长城）。

四条修复全部来自真实保留成员（金标准 806 条不动，只修生产）：
- `statements.STATEMENT_TITLE` 统一 + `is_statement_title_line`：pdf_context 的旧副本
  既认不出丢了"母"字的"公司资产负债表"（长城母公司报表被缝进合并表），也认不出
  英文复数标题；强生带公司名前缀和括号注释的装饰标题也挂不上。
- `quality.ANCHORS` 现金Flow两组新措辞：耐克无标题现金流表（"Cash provided
  (used) by ..."）与强生跨表拆分的末表（筹资小计 + 汇率影响 + 现金净增加）。
- `metric_dict` 别名与排除：强生/耐克真实行措辞 + 现金流量表"期初现金"行装的是
  上期期末余额，按本期期间归属即错值。
- `pdf_guard` 附注格式"(六)1"与 `compute_quality` 幻影列不计密度分母（海尔）。
"""

from __future__ import annotations

import sys

import pytest

from app.facts.metric_dict import match_metric
from app.facts.models import MetricDef, PeriodType
from app.facts.pdf_guard import pdf_row_error
from app.ingest.models import Extractor, StatementKind, TableData
from app.ingest.parser import parse_html_filing
from app.ingest.quality import compute_quality, match_anchors
from app.ingest.statements import STATEMENT_TITLE, is_statement_title_line

JNJ_EARNINGS_TITLE = (
    "Johnson & Johnson and subsidiaries consolidated statements of earnings "
    "(Dollars and Shares in Millions Except Per Share Amounts) (Note 1)"
)


class TestStatementTitleUnification:
    def test_drifted_title_forms_all_recognized(self):
        # 长城 PDF 文本层丢了"母"字（旧 pdf_context 副本只认"母公司"）。
        assert STATEMENT_TITLE.search("公司资产负债表")
        # 旧副本只有单数 "statement of cash flows?"，复数报表标题认不出。
        assert STATEMENT_TITLE.search("Consolidated Statements of Cash Flows")
        # 旧副本没有紧凑形态（Consolidated + Income Statement，无 statements of）。
        assert STATEMENT_TITLE.search("Consolidated Income Statement")
        # 中文谓词齐全、英文复数与原形态都仍然认得出（并集不是替换）。
        assert STATEMENT_TITLE.search("母公司资产负债表")
        assert STATEMENT_TITLE.search("consolidated statements of operations")

    def test_decorated_title_line_is_a_title_line(self):
        core = "consolidated statements of earnings"
        assert is_statement_title_line(
            JNJ_EARNINGS_TITLE, core, registrant_name="Johnson & Johnson"
        )
        assert is_statement_title_line(
            "Consolidated Statements of Operations",
            core.replace("statements of earnings", "statements of operations"),
        )
        # 续表形态：括号/续页装饰去掉后仍是标题。
        assert is_statement_title_line("Consolidated Statements of Earnings (continued)", core)

    def test_prose_mentioning_a_statement_title_is_not_a_title_line(self):
        core = "consolidated statements of earnings"
        assert not is_statement_title_line(
            "see our consolidated statements of earnings for details", core
        )
        assert not is_statement_title_line(
            "the consolidated statements of earnings is attached as exhibit 13", core
        )

    def test_jnj_decorated_title_attaches_and_classifies_the_earnings_table(self):
        html = (
            "<html><body>"
            '<ix:header><ix:nonNumeric name="dei:EntityRegistrantName">'
            "Johnson &amp; Johnson</ix:nonNumeric></ix:header>"
            f"<p>{JNJ_EARNINGS_TITLE}</p>"
            "<table><tr><td>Sales to customers</td><td>88,821</td></tr>"
            "<tr><td>Cost of products sold</td><td>27,471</td></tr></table>"
            "</body></html>"
        )
        result = parse_html_filing(html.encode(), filename="jnj-2024.htm")
        table = result.pages[0].tables[0]
        assert table.title == JNJ_EARNINGS_TITLE
        assert table.statement_kind is StatementKind.INCOME_STATEMENT
        assert table.source_authority == "statement"


class TestCashFlowAnchorVocabulary:
    def test_nike_untitled_cash_flow_table_matches(self):
        table = TableData(
            grid=[
                ["Cash provided (used) by operations", "", "7,429"],
                ["Cash provided (used) by investing activities", "", "894"],
                ["Cash provided (used) by financing activities", "", "(5,888)"],
            ]
        )
        assert match_anchors(table)[0] is StatementKind.CASH_FLOW

    def test_jnj_split_cash_flow_ending_table_matches(self):
        table = TableData(
            grid=[
                ["Net cash used by financing activities", "", "(3,132)"],
                ["Effect of exchange rate changes on cash and cash equivalents", "", "(289)"],
                ["Increase/(Decrease) in cash and cash equivalents", "", "2,246"],
            ]
        )
        assert match_anchors(table)[0] is StatementKind.CASH_FLOW


class TestHoldoutMetricVocabulary:
    @pytest.mark.parametrize(
        ("label", "code"),
        [
            ("Provision for taxes on income (Note 8)", "income_tax_expense"),
            ("Total net earnings per share - basic", "basic_eps"),
            ("Total net earnings per share - diluted", "diluted_eps"),
            ("Net cash used by financing activities", "cff_financing"),
            ("Cash provided (used) by operations", "cfo_operating"),
            ("Cash provided (used) by investing activities", "cfi_investing"),
            ("Cash provided (used) by financing activities", "cff_financing"),
        ],
    )
    def test_holdout_label_wordings_match(self, label: str, code: str):
        metric = match_metric(label)
        assert metric is not None
        assert metric.code == code

    @pytest.mark.parametrize(
        "label",
        [
            # 现金流量表结尾的期初行装的是上期期末余额，期间列写着本期（强生续表实测）。
            "Cash and cash equivalents, beginning of year",
            "Cash and cash equivalents from continuing operations, beginning of period",
            "Cash and cash equivalents from discontinued operations, beginning of period",
        ],
    )
    def test_cash_beginning_rows_are_not_cash_facts(self, label: str):
        assert match_metric(label) is None

    def test_cash_end_of_year_row_still_matches(self):
        assert match_metric("Cash and cash equivalents, end of year").code == (
            "cash_and_equivalents"
        )


class TestPdfGuardNoteAndPhantomColumns:
    @staticmethod
    def _great_wall_row_table() -> TableData:
        # 长城汽车合并资产负债表真实形态：附注列是"(六)1"（中文数字括注 + 条目号）。
        table = TableData(
            grid=[
                ["项目", "附注", "2024 年12 月31 日", "2023 年12 月31 日"],
                ["货币资金", "(六)1", "30,740,975,160.65", "38,337,235,066.54"],
            ],
            extractor=Extractor.PDF_LINES,
            label_column=0,
        )
        table.quality = compute_quality(table)
        return table

    def test_parenthesized_chinese_note_is_not_a_text_fragment(self):
        table = self._great_wall_row_table()
        metric = MetricDef(
            code="cash_and_equivalents",
            name_cn="货币资金",
            name_en="Cash and cash equivalents",
            statement=StatementKind.BALANCE_SHEET,
            period_type=PeriodType.POINT_IN_TIME,
            aliases=("cash and cash equivalents", "货币资金"),
        )
        assert pdf_row_error(table, 1, metric, {2, 3}) is None

    def test_all_blank_columns_do_not_drag_density_below_the_gate(self):
        # 海尔智家真实形态：find_tables 把拆分日期表头当作独立 x 簇，整张表多出
        # 4 条 105 行全空的幻影列，numeric_ratio 从 0.44 稀释到 0.115 撞门。
        phantom = ["", "", "", ""]
        table = TableData(
            grid=[
                ["货币资金", "", "55,583,842,589.70", *phantom],
                ["应收账款", "", "26,473,001,745.01", *phantom],
            ]
        )
        quality = compute_quality(table)
        assert quality.numeric_ratio == pytest.approx(0.5)
        assert not quality.is_low_quality
        # 密度修正不动网格本身：原格坐标是冻结金标准的引用键。
        assert table.n_cols == 7


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

"""P2 通道 A（确定性事实抽取）的测试（2026-09-22 首批 + P2-1 第二批）。

第一批守的是**本轮实测确认过**的行为，以及本轮踩到并修掉的三个 bug：

1. 月份正则不能把 `Gross margin` 判成三月（MSFT 财年 6 月底曾因此被填成 3 月 31）；
2. 包含匹配必须按词边界（`current assets` 曾在 `non-current assets` 里跨词命中，
   把 AAPL 的 "Total assets" 判成 "Total current assets"）；
3. 期间列要扩展到**列组**（年份表头在 `$` 列上方、数值在右边一列）。

另外守一条**溯源不变量**：候选的值必须与它声称的源格一致（`test_source_cell_matches_value`）。
这条是 957/957 实测过的，也是 `facts.source_cell_id` 之所以可信的前提。

P2-1（2026-09-22 第二批）守"A 类冲突：同名不同数"的四层防线，每条都对应
`docs/reviews/2026-09-22-p2-facts-e2e.md` §2 的实测实例：

1. `MetricDef.exclude` 排除短语（负债+夹层+权益 / 准本金率行 / 收购日账面 /
   before 变体 / attributable 变体 / 每股行 / 现金+短投合并行）；
2. **报表类型门**：现金流量表的变动行不许以资产负债表科目落库（baba 的
   Merchant deposits -560 vs 负债余额 12,737 —— 两行标签逐字相同，只有
   "数字出自哪张报表"能区分）；
3. **实体级表不进合并口径**：VIE 引导句 / 母公司披露句式 / Condensed 单体标题；
4. **裸标签优先**：小节前缀只在裸标签谁都不中时才发言（否则
   `Operating expenses` 小节下的 `Operating income` 行会被前缀抢成
   total_operating_expenses）。
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal

import pytest

from app.facts.extractor import extract_facts, extract_table, resolve_scopes
from app.facts.metric_dict import all_metrics, by_code, match_metric, normalize_label
from app.facts.models import PeriodPrecision, PeriodType, Scope, UnitSource
from app.facts.pdf_guard import pdf_row_error
from app.ingest.models import (
    BlockData,
    BlockKind,
    Extractor,
    ExtractQuality,
    StatementKind,
    TableData,
)
from app.ingest.parser import parse_html_filing
from app.ingest.periods import _month_day_of, detect_period_columns


@pytest.mark.parametrize(
    "label",
    [
        "负债和所有者权益（或\n股东权益）总计",
        "负债及所有者权益(或股东权益)总计",
    ],
)
def test_chinese_statement_total_with_equivalent_equity_label(label):
    metric = match_metric(label)
    assert metric is not None and metric.code == "total_liabilities_and_equity"
    qualified = match_metric("负债和所有者权益（不含少数股东权益）总计")
    assert qualified is None or qualified.code != "total_liabilities_and_equity"


def test_attributable_income_ignores_the_presentation_of_negative_values():
    metric = match_metric('1.归属于母公司股东的净利润（净\n亏损以"-"号填列）')
    assert metric is not None and metric.code == "net_income_attributable_parent"


@pytest.mark.parametrize(
    ("heading", "note", "accepted"),
    [
        ("附注", "七、79（4）", True),
        ("附注", "七、79(4)", True),
        ("项目说明", "七、79（4）", False),
        ("附注", "七、79（4） 200", False),
    ],
)
def test_pdf_numbered_note_subitem_requires_the_actual_note_column(heading, note, accepted):
    table = TableData(
        grid=[["项目", heading, "2024年度"], ["六、期末现金及现金等价物余额", note, "100"]],
        header_rows=1,
        statement_kind=StatementKind.CASH_FLOW,
        extractor=Extractor.PDF_LINES,
        quality=ExtractQuality(numeric_ratio=0.5),
    )
    metric = by_code("cash_at_end_of_period")
    assert metric is not None
    assert (pdf_row_error(table, 1, metric, {2}) is None) is accepted


def test_cash_flow_closing_balance_uses_column_end_without_duration():
    table = TableData(
        grid=[
            ["项目", "2024年度", "2023年度"],
            ["经营活动产生的现金流量净额", "18.00", "20.00"],
            ["六、期末现金及现金等价物余额", "100.00", "82.00"],
        ],
        title="合并现金流量表",
        header_rows=1,
        statement_kind=StatementKind.CASH_FLOW,
        extractor=Extractor.PDF_LINES,
        unit="元",
        scale=1,
        currency="CNY",
        quality=ExtractQuality(numeric_ratio=0.67),
    )
    facts = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    balances = [f for f in facts if f.metric_code == "cash_at_end_of_period"]
    assert [(f.period_end, f.value) for f in balances] == [
        (date(2024, 12, 31), Decimal("100")),
        (date(2023, 12, 31), Decimal("82")),
    ]
    assert all(
        f.period_type is PeriodType.POINT_IN_TIME and f.period_start is None for f in balances
    )
    flows = [f for f in facts if f.metric_code == "cfo_operating"]
    assert [f.period_start for f in flows] == [date(2024, 1, 1), date(2023, 1, 1)]


@pytest.mark.parametrize(
    ("title", "opening_label", "expected"),
    [
        ("合并资产负债表", "2023年12月31日", True),
        ("合并资产负债表", "2023年6月30日", False),
        ("母公司资产负债表", "2023年12月31日", False),
    ],
)
def test_annual_comparative_cell_is_preserved_for_opening_balance(title, opening_label, expected):
    table = TableData(
        grid=[["项目", "2024年12月31日", opening_label], ["资产总计", "100.00", "80.00"]],
        title=title,
        header_rows=1,
        statement_kind=StatementKind.BALANCE_SHEET,
        extractor=Extractor.PDF_LINES,
        unit="元",
        scale=1,
        currency="CNY",
        quality=ExtractQuality(numeric_ratio=0.67),
    )
    facts = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    openings = [f for f in facts if f.metric_code == "opening_total_assets"]
    assert bool(openings) is expected
    if expected:
        (opening,) = openings
        assert (opening.period_end, opening.source_cell, opening.value) == (
            date(2023, 12, 31),
            (1, 2),
            Decimal("80.00"),
        )
    year_over_year = [
        f for f in facts if f.metric_code.startswith(("annual_current_", "annual_comparative_"))
    ]
    assert bool(year_over_year) is expected
    if expected:
        assert [(f.metric_code, f.source_cell, f.value) for f in year_over_year] == [
            ("annual_current_total_assets", (1, 1), Decimal("100.00")),
            ("annual_comparative_total_assets", (1, 2), Decimal("80.00")),
        ]


def _table(
    grid: list[list[str | None]],
    *,
    kind: StatementKind = StatementKind.INCOME_STATEMENT,
    ordinal: int = 0,
    unit: str | None = "million",
    scale: int | None = 1_000_000,
) -> TableData:
    return TableData(
        grid=grid,
        statement_kind=kind,
        ordinal=ordinal,
        unit=unit,
        scale=scale,
        extractor=__import__("app.ingest.models", fromlist=["Extractor"]).Extractor.HTML_TABLE,
    )


# 显式标注：这个 mypy 版本把"有的行带 None、有的不带"的嵌套 list 字面量
# join 成 list[object]（内联 [["a", None], ["b", "c"]] 也 reveal 成 list[object]），
# 不标注就过不了 _table 的参数类型。形状与 MSFT 实测一致：年份表头在 col 1/5，
# `$` 各占一列（col 2/6），数值在 col 3/7 —— 年份与数值错开一列是 SEC 申报的常态。
_REVENUE_TABLE: list[list[str | None]] = [
    ["(In millions, except per share data)", "2025", None, None, None, "2024", None, None],
    ["Total revenue", "", "$", "1,234", "", "", "$", "1,100"],
    ["Cost of revenues", "", "", "567", "", "", "", "500"],
    ["Net income", "", "", "89", "", "", "", "80"],
]


@pytest.mark.parametrize(
    ("label", "authority", "scope", "expected_codes"),
    [
        ("Net Sales", "statement", Scope.CONSOLIDATED, {"total_revenue", "net_sales"}),
        ("Net Sales", "mda", Scope.CONSOLIDATED, {"total_revenue"}),
        ("Net Sales", "statement", Scope.PARENT, {"total_revenue"}),
        ("Total Revenue", "statement", Scope.CONSOLIDATED, {"total_revenue"}),
    ],
)
def test_generic_xbrl_revenues_preserves_explicit_primary_net_sales(
    label, authority, scope, expected_codes
):
    table = _table([["USD in millions", "2024"], [label, "100"]])
    table.currency = "USD"
    table.source_authority = authority
    table.cell_currencies[(1, 1)] = "USD"
    table.cell_concepts[(1, 1)] = "Revenues"
    table.cell_periods[(1, 1)] = ("2024-12-31", "2024-01-01")

    facts = extract_table(table, scope=scope).candidates
    assert {fact.metric_code for fact in facts} == expected_codes
    assert {fact.source_cell for fact in facts} == {(1, 1)}
    assert {fact.period_start for fact in facts} == {date(2024, 1, 1)}


@pytest.mark.parametrize(
    ("label", "authority", "prior_amount_row", "eligible"),
    [
        ("Revenues", "statement", False, True),
        ("Contract revenues", "statement", False, True),
        ("Contract revenues", "mda", False, False),
        ("Contract revenues", "statement", True, False),
    ],
)
def test_shared_revenue_concept_requires_the_explicit_primary_top_line(
    label, authority, prior_amount_row, eligible
):
    rows = [["", "2024"]]
    if prior_amount_row:
        rows.append(["Other information", "5"])
    rows.append([label, "100"])
    table = _table(rows)
    table.title = "Consolidated Statements of Operations"
    table.currency = "USD"
    table.source_authority = authority
    position = len(rows) - 1, 1
    table.cell_currencies[position] = "USD"
    table.cell_concepts[position] = "RevenueFromContractWithCustomerExcludingAssessedTax"
    table.cell_periods[position] = ("2024-12-31", "2024-01-01")

    codes = {f.metric_code for f in extract_table(table).candidates if f.source_cell == position}
    assert codes == ({"total_revenue"} if eligible else set())


class TestMonthParsing:
    def test_full_month_names(self):
        assert _month_day_of("June 30,") == (6, 30)
        assert _month_day_of("September 30, 2025") == (9, 30)
        # 无日 → None（日由调用方按该年该月真月末补，不在解析层拍 31）
        assert _month_day_of("March") == (3, None)

    def test_three_letter_abbreviations(self):
        assert _month_day_of("Dec 31,") == (12, 31)

    def test_chinese_dates_and_years(self):
        assert _month_day_of("2024年12月31日") == (12, 31)
        assert _month_day_of("2024 年12 月31 日") == (12, 31)
        assert _month_day_of("2024年12月") == (12, None)
        assert _month_day_of("12月31日") == (12, 31)

    def test_chinese_year_is_detected_in_period_columns(self):
        table = _table(
            [["2024 年", "2024年12月31日"], ["营业收入", "1", "2"]],
            kind=StatementKind.INCOME_STATEMENT,
        )
        periods = detect_period_columns(table)
        assert periods[0].period_end == date(2024, 12, 31)
        assert periods[0].precision == "year"
        assert periods[1].period_end == date(2024, 12, 31)
        assert periods[1].precision == "exact"

    def test_chinese_month_range_sets_quarter_end_and_start(self):
        table = _table(
            [["项目", "2024年1-3月", "2023年1-3月"], ["营业收入", "10", "9"]],
            kind=StatementKind.INCOME_STATEMENT,
        )
        table.period_labels = {1: "2024年1-3月", 2: "2023年1-3月"}

        periods = detect_period_columns(table)

        assert periods[1].period_end == date(2024, 3, 31)
        assert periods[1].period_start == date(2024, 1, 1)
        assert periods[1].precision == "exact"
        assert periods[2].period_end == date(2023, 3, 31)
        assert periods[2].period_start == date(2023, 1, 1)

    @pytest.mark.parametrize(
        ("current_label", "prior_label", "current_end", "current_start"),
        [
            (
                "2024 年第一季度",
                "2023 年第一季度",
                date(2024, 3, 31),
                date(2024, 1, 1),
            ),
            (
                "2024 年前三季度（1-9 月）",
                "2023 年前三季度（1-9 月）",
                date(2024, 9, 30),
                date(2024, 1, 1),
            ),
        ],
    )
    def test_chinese_quarter_words_override_year_only_pdf_hints(
        self, current_label, prior_label, current_end, current_start
    ):
        table = _table(
            [["项目", current_label, prior_label], ["营业收入", "100", "90"]],
            kind=StatementKind.INCOME_STATEMENT,
        )
        table.header_rows = 1
        table.period_labels = {1: "2024年", 2: "2023年"}

        periods = detect_period_columns(table)

        assert periods[1].period_end == current_end
        assert periods[1].period_start == current_start
        assert periods[1].precision == "exact"
        assert periods[2].period_end.year == current_end.year - 1
        assert periods[2].period_end.month == current_end.month
        assert periods[2].period_start == date(current_start.year - 1, 1, 1)
        assert periods[2].precision == "exact"

    @pytest.mark.parametrize(
        ("kind", "current_header", "prior_header", "current_end", "prior_end"),
        [
            (
                StatementKind.BALANCE_SHEET,
                "期末余额",
                "期初余额",
                date(2024, 3, 31),
                date(2023, 12, 31),
            ),
            (
                StatementKind.INCOME_STATEMENT,
                "本期发生额",
                "上期发生额",
                date(2024, 3, 31),
                date(2023, 3, 31),
            ),
        ],
    )
    def test_quarter_filing_context_maps_standard_a_share_headers(
        self, kind, current_header, prior_header, current_end, prior_end
    ):
        label = "货币资金" if kind is StatementKind.BALANCE_SHEET else "营业收入"
        table = _table(
            [
                ["", "项目", "", "", current_header, "", "", prior_header, ""],
                ["", label, "", "100", "", "", "90", "", ""],
            ],
            kind=kind,
        )
        table.header_rows = 1
        table.filing_period_end = date(2024, 3, 31)

        periods = detect_period_columns(table)

        assert periods[3].period_end == current_end
        assert periods[6].period_end == prior_end
        assert periods[3].precision == periods[6].precision == "exact"
        if kind is StatementKind.INCOME_STATEMENT:
            assert periods[3].period_start == date(2024, 1, 1)
            assert periods[6].period_start == date(2023, 1, 1)

    def test_pdf_year_header_to_right_of_amount_maps_each_year_correctly(self):
        table = _table(
            [
                ["", "项目", "", "", "2024 年度", "", "", "2023 年度"],
                ["", "营业收入", "", "100", "", "", "90", ""],
            ],
            kind=StatementKind.INCOME_STATEMENT,
        )
        table.label_column = 1

        result = extract_table(table)

        assert [candidate.value for candidate in result.candidates] == [
            Decimal("100"),
            Decimal("90"),
        ]
        assert [candidate.period_end for candidate in result.candidates] == [
            date(2024, 12, 31),
            date(2023, 12, 31),
        ]
        assert [candidate.period_start for candidate in result.candidates] == [
            date(2024, 1, 1),
            date(2023, 1, 1),
        ]
        assert all(
            candidate.period_precision is PeriodPrecision.EXACT for candidate in result.candidates
        )

    def test_word_starting_with_month_name_is_not_a_month(self):
        """`Gross margin` / `Operating margin` 不是三月（实测踩到，见模块 docstring）。"""
        assert _month_day_of("Gross margin") is None
        assert _month_day_of("Operating margin") is None
        assert _month_day_of("Mayonnaise sales") is None  # may + onnaise


class TestSourceMarking:
    """F-06（2026-09-23）：候选必须**显式**带 period_precision 与 unit_source。

    修复前这两个字段在 committer 里由 `confidence < 0.8` 推导：
    期间精度是"只写年份"，单位来源是"继承来的"—— 一个数同时决定两个语义。
    表自有单位 + 只写年份的表会被错标 inherited；通道 B 一降 confidence
    两个字段一起错。现在抽取层按列精度与表的 unit_source 直填。
    """

    def test_precision_follows_column(self):
        """year 精度的列出 year 候选，exact 列出 exact 候选。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "June 30, 2024", None, None],
                ["Total revenue", "", "", "1,234", "", "", "", "1,100"],
            ],
            ordinal=0,
        )
        result = extract_table(table)
        by_period = {c.period_end: c for c in result.candidates}
        assert by_period[date(2025, 12, 31)].period_precision is PeriodPrecision.YEAR
        assert by_period[date(2024, 6, 30)].period_precision is PeriodPrecision.EXACT

    def test_unit_source_follows_table_marking(self):
        """表自带 → TABLE；unit_inherit 补的 → INHERITED。"""
        own = _table([["2025"], ["Total revenue", "1"]], ordinal=0)
        assert all(c.unit_source is UnitSource.TABLE for c in extract_table(own).candidates)
        # _table 默认 unit_source="table"，这里手动打 inherited 模拟继承后的表
        inherited = _table([["2025"], ["Total revenue", "1"]], ordinal=0)
        inherited.unit_source = "inherited"
        assert all(
            c.unit_source is UnitSource.INHERITED for c in extract_table(inherited).candidates
        )

    def test_unit_missing_leaves_unit_source_unmarked(self):
        """单位都没解析出来：不猜来源（候选本来就因口径不全进 gaps）。"""
        table = _table([["2025"], ["Total revenue", "1"]], ordinal=0, unit=None, scale=None)
        result = extract_table(table)
        assert result.candidates
        assert all(c.unit_source is None for c in result.candidates)


class TestMonthYearSwallowing:
    """F-05（2026-09-23）："月 + 4位年" 不许把年的前两位吞成日。

    失败样例（修复前真实输出）：`_month_day_of("February 2025") == (2, 20)` →
    period_end 静默变成 2025-02-20。真实语料命中 122 处（gs `As of December 2025`、
    jd 表271 `May 2035`、ko 表8 `October 2022`…），当前全部落在 other 表不可达，
    新语料（A 股/港股）一出现就是静默错日期。
    """

    def test_month_plus_year_has_no_day(self):
        assert _month_day_of("February 2025") == (2, None)
        assert _month_day_of("September 2024") == (9, None)
        assert _month_day_of("May 2035") == (5, None)  # jd-20f 表271 原样
        assert _month_day_of("As of December 2025") == (12, None)
        assert _month_day_of("June 2025 财年") == (6, None)
        # 日期区间：只取段的起始月，不许吞到 20xx 的数字
        assert _month_day_of("March 2025-January 2031") == (3, None)

    def test_month_only_uses_real_month_end_not_thirty_first(self):
        """无日时取该年该月真月末 —— 30 天月份不再构造出 `date(y, m, 31)` 崩掉。"""
        for cell, year, month, day in [
            ("November", 2025, 11, 30),
            ("September", 2025, 9, 30),
            ("April", 2025, 4, 30),
            ("June", 2025, 6, 30),
            ("February", 2025, 2, 28),
            ("February", 2024, 2, 29),  # 闰年
            ("March", 2025, 3, 31),
        ]:
            month_num, day_num = _month_day_of(cell)
            assert (month_num, day_num) == (month, None)
            from app.ingest.periods import _period_end

            assert _period_end(year, month_num, day_num) == date(year, month, day)

    def test_detect_period_columns_month_year_header(self):
        """表头只写"月 年"：period_end 落在该月真月末、标 exact。"""
        table = _table(
            [["February 2025", "2024"], ["Total assets", "1", "2"]],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        periods = detect_period_columns(table)
        assert periods[0].period_end == date(2025, 2, 28)
        assert periods[0].precision == "exact"
        # col 1 的纯年份向左继承 col 0 的月份（"月份写行首"的既有设计）→ 2024 年 2 月末
        assert periods[1].period_end == date(2024, 2, 29)
        assert periods[1].precision == "exact"

    def test_pure_year_without_any_month_is_still_year_precision(self):
        """对照：整行没有任何月份时才是 year 精度（12-31 是补的）。"""
        table = _table(
            [["2025", "2024"], ["Total assets", "1", "2"]],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        periods = detect_period_columns(table)
        assert periods[1].period_end == date(2024, 12, 31)
        assert periods[1].precision == "year"

    def test_detect_period_columns_bare_month_with_year_does_not_crash(self):
        """裸 30 天月份 + 同年份：修复前 `date(2025, 11, 31)` ValueError 崩整份抽取。"""
        table = _table(
            [["November", None, "2025"], ["Total assets", "", "", "1"]],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        periods = detect_period_columns(table)
        assert periods[2].period_end == date(2025, 11, 30)


class TestMetricMatching:
    def test_exact_label_hits_first(self):
        assert match_metric("Total assets").code == "total_assets"

    @pytest.mark.parametrize(
        ("label", "expected"),
        [
            ("投资活动使用的现金流量净额", "cfi_investing"),
            ("筹资活动使用的现金流量净额", "cff_financing"),
            ("筹资活动(使用)/产生的现金流量净额", "cff_financing"),
        ],
    )
    def test_cash_used_labels_keep_the_statement_metric(self, label, expected):
        from app.rag.lexical import matches_statement_label

        metric = match_metric(label)
        assert metric is not None and metric.code == expected
        assert matches_statement_label(metric, label)

    def test_word_boundary_prevents_cross_word_alias(self):
        """`current assets` 不许在 `non-current assets` 里命中（实测踩到）。"""
        assert match_metric("Total non-current assets") is None or (
            match_metric("Total non-current assets").code != "total_current_assets"
        )
        assert match_metric("Total current assets").code == "total_current_assets"

    def test_section_prefix_does_not_steal_the_match(self):
        """AAPL 的 `Non-current assets` 小节 + `Total assets` 行 → total_assets。"""
        normalized = normalize_label("Non-current assets Total assets")
        assert match_metric(normalized).code == "total_assets"

    def test_segment_rows_do_not_match_total_revenue(self):
        """BABA 的 VIE 明细表里 `Revenue from third parties` 不是营业总收入。"""
        assert match_metric("Revenue from third parties") is None
        assert match_metric("Revenue from group companies") is None
        assert match_metric("Total net revenue").code == "total_revenue"

    def test_unknown_label_returns_none(self):
        assert match_metric("Vendor non-trade receivables") is None

    def test_dictionary_has_no_duplicate_aliases(self):
        seen: dict[str, str] = {}
        for metric in all_metrics():
            for alias in metric.aliases:
                assert alias not in seen or seen[alias] == metric.code, (
                    f"别名 {alias!r} 同时指向 {seen.get(alias)} 与 {metric.code}"
                )
                seen[alias] = metric.code

    def test_computed_metrics_have_formula(self):
        for metric in all_metrics():
            if metric.is_computed:
                assert metric.calc_formula

    def test_metric_name_en_matches_its_own_definition(self):
        """字典自洽：可抽取指标的英文名匹配自己，历史只读代码保持不可匹配。

        这条同时盯住两样东西：别名的拼写变迁（name_en 改了而别名没跟），
        以及 exclude 短语误伤自己的指标名（加了排除却发现 name_en 也中招）。
        """
        for metric in all_metrics():
            if not metric.aliases:
                # 无抽取别名的历史只读指标应可展示，但不能通过显示名重新产生候选。
                assert match_metric(metric.name_en) is None
                continue
            if metric.is_computed:
                continue  # 比例指标不参与直接抽取
            matched = match_metric(metric.name_en)
            assert matched is not None, (
                f"{metric.code} 的 name_en {metric.name_en!r} 匹配不到任何指标"
            )
            assert matched.code == metric.code, (
                f"{metric.code} 的 name_en {metric.name_en!r} 匹配到了 {matched.code}"
            )

    def test_exclude_entries_are_normalized(self):
        """排除短语必须已归一化（小写 / 去首尾空白）—— 否则静默失效。"""
        for metric in all_metrics():
            for phrase in metric.exclude:
                assert phrase == normalize_label(phrase), (
                    f"{metric.code} 的排除短语 {phrase!r} 未归一化"
                )


class TestExcludeList:
    """P2-1 第一层：`MetricDef.exclude` —— "同名不同数"的短语防线。

    每个用例都是 e2e 实测里点名的真实行（或同句式变体），失败样例直接变用例。
    """

    def test_liabilities_plus_mezzanine_is_not_total_liabilities(self):
        """baba 表13/14 + jd 表81：负债+夹层+权益的合计行。

        它的值等于资产总计（baba 1,804,227），被 `total liabilities` 前缀
        抢中后与真值 714,121 撞唯一索引。
        """
        assert match_metric("Total liabilities, mezzanine equity and equity") is None
        assert match_metric("Total liabilities, mezzanine equity and shareholders' equity") is None
        assert match_metric("Total liabilities").code == "total_liabilities"
        assert match_metric("Total current liabilities").code == "total_current_liabilities"

    def test_allowance_ratio_row_is_not_total_loans(self):
        """jpm 表64：`Allowance for loan losses to total retained loans` 1.83%。

        比率行以裸别名 "loans" 命中，与真值 1,493,429 撞唯一索引。
        """
        assert match_metric("Allowance for loan losses to total retained loans") is None
        assert match_metric("Total loans").code == "total_loans"
        assert match_metric("Loans").code == "total_loans"

    def test_acquired_or_fair_value_rows_are_not_total_assets(self):
        """jpm 企业合并附注 / 公允价值层级附注的"总资产"行。"""
        assert match_metric("Total assets acquired") is None
        assert match_metric("Total assets measured at fair value on a recurring basis") is None
        assert match_metric("Total assets measured at fair value on a nonrecurring basis") is None
        assert match_metric("Total assets").code == "total_assets"

    def test_exclude_skips_to_next_longer_candidate(self):
        """排除不是终点：更长的其他指标别名仍可接住（msft/amzn/jpm 实测）。

        `Total liabilities and stockholders' equity` 该归位
        total_liabilities_and_equity，而不是变成缺口。
        """
        assert (
            match_metric("Total liabilities and stockholders' equity").code
            == "total_liabilities_and_equity"
        )
        assert (
            match_metric("Total liabilities and shareholders' equity").code
            == "total_liabilities_and_equity"
        )
        assert match_metric("Total liabilities and equity").code == "total_liabilities_and_equity"

    def test_deposits_keeps_merchant_deposits(self):
        """e2e 原文建议"exclude merchant deposits"——实测是错的，钉住别那么改。

        baba 表25 的 `Merchant deposits` 12,737 是真实资产负债表科目，
        要治的是现金流量表里的变动行（-560），由报表类型门负责（见
        `TestStatementKindGate`）。给 deposits 加 exclude 会把正确的那条也杀掉。
        """
        deposits = next(m for m in all_metrics() if m.code == "deposits")
        assert deposits.exclude == ()
        assert match_metric("Merchant deposits").code == "deposits"

    def test_income_tax_expense_excludes_before_variant(self):
        """aapl：`Income before provision for income taxes`（税前利润）曾以
        "provision for income taxes" 别名抢中所得税费用，两值相差 6 倍。"""
        assert match_metric("Income before provision for income taxes") is None
        assert match_metric("Provision for income taxes").code == "income_tax_expense"
        assert match_metric("Income tax expense").code == "income_tax_expense"

    def test_net_income_excludes_attributable_and_per_share(self):
        """baba/jd：attributable 变体；jd 表238：每股收益行。"""
        assert match_metric("Net income attributable to ordinary shareholders") is None
        assert match_metric("Net income per share Basic") is None
        assert match_metric("Net income per share Diluted") is None
        assert match_metric("Net income").code == "net_income"
        # attributable 的正主仍由长别名接住（更长先试）
        assert (
            match_metric("Net income attributable to parent").code
            == "net_income_attributable_parent"
        )

    def test_net_income_excludes_chinese_non_recurring(self):
        """F-04（2026-09-23，A 股）：扣非净利润不是净利润。

        失败样例（修复前真实输出）：`match_metric("扣除非经常性损益后的净利润").code
        == "net_income"` —— 中文没有词边界，"净利润"别名把扣非行整条收编。
        扣非值与净利润不同口径，first-writer-wins 会让扣非值留下、真值被当冲突拒收。
        激活条件：该行所在表被分类为 income_statement（A 股期间列修好后）。
        """
        assert match_metric("扣除非经常性损益后的净利润") is None
        assert match_metric("扣非净利润") is None
        assert match_metric("归属于母公司股东的扣除非经常性损益后的净利润") is None
        # 正主不受影响
        assert match_metric("净利润").code == "net_income"
        assert match_metric("Net income").code == "net_income"
        assert match_metric("归属于母公司股东的净利润").code == "net_income_attributable_parent"

    def test_cash_and_equivalents_excludes_combined_row(self):
        """`Cash and cash equivalents and short-term investments`（合并行）
        会覆盖纯现金行，与它撞唯一索引。"""
        assert match_metric("Cash and cash equivalents and short-term investments") is None
        assert match_metric("Cash and cash equivalents").code == "cash_and_equivalents"
        assert match_metric("Short-term investments").code == "short_term_investments"

    def test_combined_cash_row_excluded_with_comma_too(self):
        """合并行的逗号形态（msft `Total cash, cash equivalents, and short-term
        investments` / ko `Total Cash, Cash Equivalents and Short-Term
        Investments` 实测）—— 两个指标都不接：它既不是纯现金也不是纯短投。"""
        assert match_metric("Total cash, cash equivalents, and short-term investments") is None
        assert match_metric("Total cash, cash equivalents and short-term investments") is None
        assert match_metric("Cash and cash equivalents").code == "cash_and_equivalents"

    def test_total_stockholders_equity_apostrophe_variant(self):
        """jpm 表648 实测：缺撇号变体别名时，`Total stockholders' equity`
        裸标签匹配落空，被小节前缀兜底抢成别的指标（"Short-term borrowings"
        节下的该行曾以 short_term_borrowings 落库，值还是母公司权益合计）。"""
        assert match_metric("Total stockholders' equity").code == "total_equity"
        assert match_metric("Total stockholders equity").code == "total_equity"

    def test_acquired_and_assumed_rows_are_not_totals(self):
        """jpm 企业合并附注的两行收购日账面数（表653 实测）。"""
        assert match_metric("Total liabilities assumed") is None
        assert match_metric("Total liabilities").code == "total_liabilities"


class TestTotalRowPriority:
    """P2-4 判据落地：同表同指标多行时，该指标**自己的合计行**胜出。

    实测依据（`scripts/p2_eval_set.py` §A 判据，10 份样本）：修复前
    291 个适用组里 38 组选错 —— aapl 的 `Net sales Products`(307,003) 排在
    `Total net sales`(416,161) 前面，`query_facts` 会返回分部值。
    """

    @staticmethod
    def _income(rows: list[list[str | None]]) -> TableData:
        header = ["(In millions)", "2025", None, None, None, "2024", None, None]
        return _table([header, *rows], kind=StatementKind.INCOME_STATEMENT, ordinal=0)

    def test_total_row_wins_over_segment_rows(self):
        """aapl 形态：Products / Services / Total 三行同指标，只留 Total。"""
        table = self._income(
            [
                ["Net sales:", None, None, None, None, None, None, None],
                ["Products", "", "", "307,003", "", "", "", "294,866"],
                ["Services", "", "", "109,158", "", "", "", "96,169"],
                ["Total net sales", "", "", "416,161", "", "", "", "391,035"],
            ]
        )
        result = extract_table(table)
        values = {(c.period_end, c.value) for c in result.candidates}
        assert values == {
            (date(2025, 12, 31), Decimal("416161")),
            (date(2024, 12, 31), Decimal("391035")),
        }
        # F-03 后，未证实的分部标签不再借 Net sales 小节生成候选；
        # 在匹配阶段就拒绝并逐行留缺口，完整合计行仍须保留上述正确金额。
        unmatched = {gap.row for gap in result.gaps if gap.reason == "标签未匹配到指标"}
        assert {2, 3} <= unmatched

    def test_total_row_wins_over_section_pollution_rows(self):
        """aapl 实测：`Operating expenses` 节下的 `Other income/(expense), net`
        与 `Income before provision for income taxes` 都被节名抢中
        total_operating_expenses —— 合计行必须赢。"""
        table = self._income(
            [
                ["Operating expenses:", None, None, None, None, None, None, None],
                ["Research and development", "", "", "10", "", "", "", "9"],
                ["Total operating expenses", "", "", "20", "", "", "", "18"],
                ["Other income/(expense), net", "", "", "5", "", "", "", "4"],
                ["Income before provision for income taxes", "", "", "30", "", "", "", "27"],
            ]
        )
        result = extract_table(table)
        by_metric: dict[str, list[Decimal]] = {}
        for c in result.candidates:
            by_metric.setdefault(c.metric_code, []).append(c.value)
        assert by_metric["total_operating_expenses"] == [Decimal("20"), Decimal("18")]

    def test_combined_total_row_does_not_take_pure_metric(self):
        """msft/ko 实测：`Total cash, cash equivalents, and short-term
        investments` 的头部名词是 cash，不是 short-term investments ——
        它不许接管纯短期投资行（94,565 vs 64,323）。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Current assets:", None, None, None, None, None, None, None],
                ["Cash and cash equivalents", "", "", "11,000", "", "", "", "10,000"],
                ["Short-term investments", "", "", "64,323", "", "", "", "57,228"],
                [
                    "Total cash, cash equivalents, and short-term investments",
                    "",
                    "",
                    "94,565",
                    "",
                    "",
                    "",
                    "75,543",
                ],
            ],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        result = extract_table(table)
        by_metric: dict[str, list[Decimal]] = {}
        for c in result.candidates:
            by_metric.setdefault(c.metric_code, []).append(c.value)
        # 纯行保留；合并行在 metric_dict 层已被排除（不产候选）
        assert by_metric["short_term_investments"] == [Decimal("64323"), Decimal("57228")]
        assert by_metric["cash_and_equivalents"] == [Decimal("11000"), Decimal("10000")]

    def test_rows_without_own_total_row_all_survive(self):
        """没有自有合计行时全部保留（宁缺勿滥：规则只在该有合计时说话）。"""
        table = self._income(
            [
                ["Interest income", "", "", "10", "", "", "", "9"],
                ["Interest expense", "", "", "5", "", "", "", "4"],
            ]
        )
        result = extract_table(table)
        codes = sorted(c.metric_code for c in result.candidates)
        assert codes == [
            "interest_expense",
            "interest_expense",
            "interest_income",
            "interest_income",
        ]

    def test_combined_total_row_before_pure_total_row(self):
        """合并行排在纯合计行**前面**时，赢的仍必须是纯合计行。

        边界判定的判别用例：`Total operating expenses and other costs` 以别名
        前缀命中 total_operating_expenses，但它不是该指标的合计（and other
        costs 是续词）。没有边界判定（纯前缀匹配）时它会赢 —— 值就错了。
        """
        table = self._income(
            [
                ["Total operating expenses and other costs", "", "", "30", "", "", "", "27"],
                ["Total operating expenses", "", "", "20", "", "", "", "18"],
            ]
        )
        result = extract_table(table)
        values = [(c.period_end, c.value) for c in result.candidates]
        assert values == [
            (date(2025, 12, 31), Decimal("20")),
            (date(2024, 12, 31), Decimal("18")),
        ]

    def test_section_fallback_cannot_steal_a_total_row_of_another_metric(self):
        """jpm 表648 实测：`Short-term borrowings` 节下的
        `Total stockholders' equity` 行归 total_equity，不许被节名
        抢成 short_term_borrowings（值还是母公司权益合计 362,438）。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Short-term borrowings", "", "", "13,656", "", "", "", "12,349"],
                ["Total stockholders' equity", "", "", "362,438", "", "", "", "344,758"],
            ],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        result = extract_table(table)
        by_metric: dict[str, list[Decimal]] = {}
        for c in result.candidates:
            by_metric.setdefault(c.metric_code, []).append(c.value)
        assert by_metric["total_equity"] == [Decimal("362438"), Decimal("344758")]
        #  borrowings 只剩借款行自己的值 —— 权益合计（362,438）不许混进来
        assert by_metric["short_term_borrowings"] == [Decimal("13656"), Decimal("12349")]


class TestExtractTable:
    def test_period_column_group_expansion(self):
        """年份在 `$` 列上方、数值在右边一列 —— 取值列必须拿到期间。"""
        table = _table(_REVENUE_TABLE, ordinal=0)
        periods = detect_period_columns(table)
        assert periods[1].period_end == date(2025, 12, 31)
        assert periods[2].period_end == date(2025, 12, 31)  # 同一列组
        assert periods[5].period_end == date(2024, 12, 31)

    def test_tied_left_and_right_period_layout_emits_warning(self, caplog):
        table = _table(
            [
                ["", "2023年度", None, None, "2024年度"],
                ["营业收入", "", "1,000", "", ""],
            ],
            ordinal=0,
        )

        with caplog.at_level(logging.WARNING, logger="app.facts.calendar"):
            periods = detect_period_columns(table)

        # col 2 is both right of the 2023 heading and left of the 2024 heading.
        assert periods[2].period_end == date(2023, 12, 31)
        assert "period_column_layout_vote_tied" in caplog.text

    def test_extracts_both_periods_of_a_row(self):
        table = _table(_REVENUE_TABLE, ordinal=0)
        result = extract_table(table)
        revenue = [c for c in result.candidates if c.metric_code == "total_revenue"]
        assert len(revenue) == 2
        by_period = {c.period_end: c.value for c in revenue}
        assert by_period[date(2025, 12, 31)] == Decimal("1234")
        assert by_period[date(2024, 12, 31)] == Decimal("1100")

    def test_caliber_fields_come_from_table(self):
        table = _table(_REVENUE_TABLE, ordinal=0)
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        assert all(c.unit == "million" and c.scale == 1_000_000 for c in result.candidates)
        assert all(c.scope is Scope.CONSOLIDATED for c in result.candidates)
        assert all(c.period_type is PeriodType.DURATION for c in result.candidates)

    def test_balance_sheet_is_point_in_time(self):
        table = _table(
            [["2025", "2024"], ["Total assets", "1,000", "900"]],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        result = extract_table(table)
        assert all(c.period_type is PeriodType.POINT_IN_TIME for c in result.candidates)

    def test_segment_columns_only_take_consolidated(self):
        """BABA 的 VIE 表：只有 Consolidated Total 列能出事实。"""
        table = _table(
            [
                [
                    "For the year ended March 31, 2025",
                    "Parent",
                    None,
                    "Other Subsidiaries",
                    None,
                    "Consolidated Total",
                    None,
                    None,
                ],
                ["Total revenue", "10", None, "833,583", None, "996,347", None, None],
            ],
            ordinal=0,
        )
        # 分部列模式下取值列从 Consolidated Total（col 5）起 —— 断在这一行上，
        # 说明"只认合并口径列"的规则被改坏了。
        assert sorted(detect_period_columns(table)) == [5, 6, 7]
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        revenue = [c for c in result.candidates if c.metric_code == "total_revenue"]
        assert len(revenue) == 1
        assert revenue[0].value == Decimal("996347")
        assert revenue[0].source_cell[1] >= 5  # 只从 Consolidated 列起取值

    def test_other_tables_are_skipped_with_reason(self):
        table = _table([["a", "1"]], kind=StatementKind.OTHER, ordinal=0)
        result = extract_table(table)
        assert result.candidates == ()
        assert result.gaps and "other" in result.gaps[0].reason

    def test_unmatched_label_becomes_gap(self):
        table = _table([["2025", "2024"], ["Vendor non-trade receivables", "1", "2"]], ordinal=0)
        result = extract_table(table)
        assert result.candidates == ()
        assert any("未匹配" in gap.reason for gap in result.gaps)

    def test_missing_unit_lands_in_gap_not_in_facts(self):
        """TODO 5.6 的前提：没跑单位继承的表，口径不全 → 进 gaps 而不是猜。"""
        table = _table(_REVENUE_TABLE, ordinal=0, unit=None, scale=None)
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        assert result.candidates  # 候选仍然产出
        assert all(not c.is_complete() for c in result.candidates)
        assert all("unit" in c.missing() for c in result.candidates)


class TestExtractionGaps:
    """F-02（2026-09-23）：抽取层缺口必须带出处 —— 它们是 fact_gaps 的落库原料。

    修复前 `gaps` 是裸 `(label, reason)` 元组、`extract_facts` 还把它丢在调用方
    的 `_gaps` 里；实测 aapl-10k 抽取 121 条缺口 → fact_gaps 落库 0 条。
    现在每条缺口带 `table_ordinal`（落库后查得回来）与 `row`（行级缺口）。
    """

    def test_row_level_gap_carries_table_and_row(self):
        """行级缺口（标签未匹配）必须带表号与行号。"""
        table = _table([["2025", "2024"], ["Vendor non-trade receivables", "1", "2"]], ordinal=7)
        result = extract_table(table)
        # 表头行 "2025" 自己也是未匹配缺口（row=0）——真实行为，不是缺陷
        gaps = [gap for gap in result.gaps if gap.label == "Vendor non-trade receivables"]
        assert len(gaps) == 1
        assert gaps[0].table_ordinal == 7
        assert gaps[0].row == 1  # 表头占第 0 行

    def test_table_level_gap_has_no_row(self):
        """表级缺口（整张表不抽 / 期间未识别）没有行 —— None 不是"默认 0"。"""
        other = _table([["a", "1"]], kind=StatementKind.OTHER, ordinal=3)
        result = extract_table(other)
        assert result.gaps[0].table_ordinal == 3
        assert result.gaps[0].row is None

        no_period = _table([["Total assets", "1"]], ordinal=4)
        gap = extract_table(no_period).gaps[0]
        assert "未识别出期间列" in gap.reason
        assert gap.table_ordinal == 4
        assert gap.row is None

    def test_extract_facts_gaps_carry_each_tables_ordinal(self):
        """`extract_facts` 聚合时必须把每张表的 ordinal 带给它的缺口。"""
        tables = [
            _table([["2025"], ["Vendor non-trade receivables", "1"]], ordinal=0),
            _table(
                [["2025"], ["Total assets", "10"], ["Vendor non-trade receivables", "1"]],
                kind=StatementKind.BALANCE_SHEET,
                ordinal=5,
            ),
        ]
        candidates, gaps = extract_facts(tables)
        assert any(c.metric_code == "total_assets" for c in candidates)
        ordinals = {gap.table_ordinal for gap in gaps}
        assert ordinals == {0, 5}  # 每张表的缺口挂自己的 ordinal，不许混


class TestStatementKindGate:
    """P2-1 第二层：报表类型门 —— 指标声明的报表类型必须与表一致。

    治的是"同一指标名下混着不同计算口径的值"里最大的一类：现金流量表的
    **变动行**以词面命中资产负债表科目，与期末余额撞唯一索引。
    """

    def test_cash_flow_change_row_does_not_make_balance_sheet_metric(self):
        """baba 实测：表25 负债余额 12,737 vs 表30 现金流转出 -560。

        两行的标签逐字相同（`Merchant deposits`），排除短语治不了 ——
        能区分它们的只有"数字出自哪张报表"。
        """
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Merchant deposits", "", "", "-560", "", "", "", "274"],
            ],
            kind=StatementKind.CASH_FLOW,
            ordinal=0,
        )
        result = extract_table(table)
        assert all(c.metric_code != "deposits" for c in result.candidates)
        assert any("报表类型不符" in gap.reason for gap in result.gaps)

    def test_cash_flow_statement_keeps_its_own_metrics(self):
        """门不误伤现金 flow 表自己的指标（cfo/cfi/cff/net change）。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Net cash provided by operating activities", "", "", "1,000", "", "", "", "900"],
                ["Net cash used in investing activities", "", "", "-500", "", "", "", "-400"],
            ],
            kind=StatementKind.CASH_FLOW,
            ordinal=0,
        )
        result = extract_table(table)
        codes = {c.metric_code for c in result.candidates}
        assert codes == {"cfo_operating", "cfi_investing"}
        assert len(result.candidates) == 4  # 两行 × 两个期间

    def test_net_income_row_in_cash_flow_is_gated_out(self):
        """现金流量表开头的 `Net income`（调节起点）不落 net_income 事实。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Net income", "", "", "100", "", "", "", "90"],
            ],
            kind=StatementKind.CASH_FLOW,
            ordinal=0,
        )
        result = extract_table(table)
        assert all(c.metric_code != "net_income" for c in result.candidates)
        assert any("报表类型不符" in gap.reason for gap in result.gaps)

    def test_balance_sheet_metric_from_balance_sheet_table_passes(self):
        """对照：资产负债表自己的科目不受门影响（防"把门做成一刀切"）。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Total liabilities", "", "", "500", "", "", "", "480"],
            ],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        result = extract_table(table)
        assert [c.metric_code for c in result.candidates] == ["total_liabilities"] * 2
        assert [c.value for c in result.candidates] == [Decimal("500"), Decimal("480")]


class TestBareLabelBeforeSectionPrefix:
    """P2-1 第四层：裸标签优先，小节前缀只在裸标签谁都不中时发言。"""

    @staticmethod
    def _income_table(rows: list[list[str | None]]) -> TableData:
        return _table(rows, kind=StatementKind.INCOME_STATEMENT, ordinal=0)

    def test_section_name_alias_does_not_steal_the_row(self):
        """aapl 实测：`Operating expenses` 小节下的 `Operating income` 行。

        先试拼了前缀的长标签时，"operating expenses"（小节名里的别名）会抢中
        total_operating_expenses；裸标签优先后正确归位 operating_income。
        """
        table = self._income_table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Operating expenses:", None, None, None, None, None, None, None],
                ["Research and development", "", "", "10", "", "", "", ""],
                ["Total operating expenses", "", "", "20", "", "", "", ""],
                ["Operating income", "", "", "30", "", "", "", ""],
                ["Other income/(expense), net", "", "", "5", "", "", "", ""],
            ]
        )
        result = extract_table(table)
        by_metric = {c.metric_code for c in result.candidates}
        assert by_metric == {
            "research_and_development",
            "total_operating_expenses",
            "operating_income",
        }
        values = {(c.metric_code, c.value) for c in result.candidates}
        assert ("operating_income", Decimal("30")) in values
        assert ("total_operating_expenses", Decimal("20")) in values

    def test_section_prefix_still_rescues_generic_row_labels(self):
        """前缀兜底仍要有：小节里只有一个 `Total` 的行靠它命中
        `current assets total` 别名（aapl 无边框表的常见形态）。"""
        table = _table(
            [
                ["(In millions)", "2025", None, None, None, "2024", None, None],
                ["Current assets:", None, None, None, None, None, None, None],
                ["Total", "", "", "100", "", "", "", ""],
            ],
            kind=StatementKind.BALANCE_SHEET,
            ordinal=0,
        )
        result = extract_table(table)
        assert [c.metric_code for c in result.candidates] == ["total_current_assets"]

    def test_restrictive_attribution_section_overrides_bare_net_income_label(self):
        """美的 2024 年报把归母修饰语与“净利润”拆成相邻两行。"""
        table = self._income_table(
            [
                ["项目", "2024年度", "2023年度"],
                ["净利润", "38,757,214", "33,745,352"],
                ["归属于母公司股东的", None, None],
                ["净利润", "38,537,237", "33,719,935"],
            ]
        )

        result = extract_table(table)

        values = {(candidate.metric_code, candidate.value) for candidate in result.candidates}
        assert ("net_income", Decimal("38757214")) in values
        assert ("net_income_attributable_parent", Decimal("38537237")) in values
        parent = next(
            candidate
            for candidate in result.candidates
            if candidate.metric_code == "net_income_attributable_parent"
        )
        assert parent.label == "归属于母公司股东的 净利润"

    def test_direct_metric_match_keeps_raw_label_without_stale_section_prefix(self):
        """直接命中的标签不继承跨行 PDF 标签尾词（MSFT PDF 第 129 页实测）。"""
        table = _table(
            [
                ["(In millions)", "June 30, 2025", None, None, None, "June 30, 2024", None, None],
                ["Equity and other investments", None, None, None, None, None, None, None],
                ["Goodwill", "", "", "119,509", "", "", "", "119,220"],
                ["Total assets", "", "$", "619,003", "", "", "$", "512,163"],
            ],
            kind=StatementKind.BALANCE_SHEET,
        )

        result = extract_table(table)

        raw_labels = {(candidate.metric_code, candidate.label) for candidate in result.candidates}
        assert ("goodwill", "Goodwill") in raw_labels
        assert ("total_assets", "Total assets") in raw_labels

    def test_total_row_ends_section_prefix_before_unrelated_rows(self):
        """JPM 分部摘要的 Employees 行不应继承上一节的 Net income/(loss)。"""
        table = self._income_table(
            [
                [None, "2023", None],
                ["Net income/(loss)", None, None],
                ["Treasury and CIO", "4,206", None],
                ["Other Corporate", "(1,385)", None],
                ["Total net income/(loss)", "2,821", None],
                ["Employees", "47,530", None],
            ]
        )

        result = extract_table(table)

        assert not any(
            candidate.metric_code == "net_income" and candidate.source_cell == (5, 1)
            for candidate in result.candidates
        )


class TestEntityLevelTables:
    """P2-1 第三层：实体级简明表（VIE / 母公司 / 单体 condensed）不进合并口径。

    实测来源：baba 表33（VIE 表总资产 159,545 曾以 consolidated 与真值
    1,764,829 撞索引）、jpm 表333、gs 表460（Group Inc. condensed）。
    """

    # baba [977] 的原句（VIE 引导句）
    _VIE_INTRO = (
        "The following financial information of the consolidated VIEs and their "
        "subsidiaries was recorded in the accompanying consolidated financial statements"
    )
    # jd [3603] 的原句（母公司披露句式）
    _PARENT_ONLY = (
        "and concluded that it was applicable for the Company to disclose the "
        "financial information for the parent company only."
    )
    # jd [3604] 的原句尾部（把已生效的母公司小节改回合并的元凶）
    _CONSOLIDATED_MENTION = (
        "... except for those which have been separately disclosed in the "
        "consolidated financial statements."
    )
    # baba [1813] 的标题
    _PARENT_TITLE = "Parent company only condensed financial information"

    def _one_table(self) -> list[TableData]:
        return [_table(_REVENUE_TABLE, ordinal=0)]

    def test_vie_intro_suppresses_document_fallback(self):
        """VIE 引导句之后，连文档级合并回退都禁用 —— 表未解析（进 gaps）。"""
        tables = self._one_table()
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text="The Goldman Sachs Group, Inc. (the parent company), a Delaware "
                "corporation, together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.PARA, 1, text=self._VIE_INTRO),
            BlockData(BlockKind.TABLE, 2),
        ]
        assert resolve_scopes(tables, blocks) == {}

    def test_vie_state_survives_page_furniture_only(self):
        """页码 / 目录家具穿得过去；换话题的正文穿不过去。

        文档级合并回退先立起来（注册主体介绍句），这样"VIE 状态是否还活着"
        才有可判定的差别：活着 → 未解析；死了 → 落回复退的合并口径。
        """
        tables = [
            _table(_REVENUE_TABLE, ordinal=0),
            _table(_REVENUE_TABLE, ordinal=1),
            _table(_REVENUE_TABLE, ordinal=2),
        ]
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text="The Goldman Sachs Group, Inc. (the parent company), a Delaware "
                "corporation, together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.PARA, 1, text=self._VIE_INTRO),
            BlockData(BlockKind.TABLE, 2),  # 表0：紧贴引导句，VIE
            BlockData(BlockKind.PARA, 3, text="F-18"),
            BlockData(BlockKind.PARA, 4, text="Table of Contents"),
            BlockData(BlockKind.TABLE, 5),  # 表1：只隔页眉家具，仍 VIE
            BlockData(
                BlockKind.PARA,
                6,
                text="Revenue is recognized when the customer obtains control of the "
                "promised services, in an amount that reflects the consideration we "
                "expect to be entitled to in exchange for those services.",
            ),
            BlockData(BlockKind.TABLE, 7),  # 表2：正文终结 VIE → 文档级合并
        ]
        assert resolve_scopes(tables, blocks) == {2: Scope.CONSOLIDATED}

    def test_substantive_text_ends_vie_state(self):
        """VIE 集群之后来了正文，后面的表回到正常解析路径。"""
        tables = [
            _table(_REVENUE_TABLE, ordinal=0),
            _table(_REVENUE_TABLE, ordinal=1),
        ]
        blocks = [
            # 注册主体介绍句先立文档级合并口径（detect_document_scope）
            BlockData(
                BlockKind.PARA,
                0,
                text="The Goldman Sachs Group, Inc. (the parent company), a Delaware "
                "corporation, together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.PARA, 1, text=self._VIE_INTRO),
            BlockData(BlockKind.TABLE, 2),  # 表0：VIE 引导句紧贴 → 未解析
            BlockData(
                BlockKind.PARA,
                3,
                text="Revenue is recognized when the customer obtains control of the "
                "promised services, in an amount that reflects the consideration we "
                "expect to be entitled to in exchange for those services.",
            ),
            BlockData(BlockKind.TABLE, 4),  # 表1：VIE 状态已结束 → 文档级合并
        ]
        assert resolve_scopes(tables, blocks) == {1: Scope.CONSOLIDATED}

    def test_parent_disclosure_beats_later_consolidated_mention(self):
        """jd [3603]/[3604]：母公司小节后面的引用句不许把状态改回合并。"""
        tables = self._one_table()
        blocks = [
            BlockData(BlockKind.PARA, 0, text=self._PARENT_ONLY),
            BlockData(BlockKind.PARA, 1, text=self._CONSOLIDATED_MENTION),
            BlockData(BlockKind.TABLE, 2),
        ]
        assert resolve_scopes(tables, blocks) == {0: Scope.PARENT}

    def test_bare_parent_mention_is_not_a_marker(self):
        """jpm [257] 式正文提 "Parent Company" 不是口径信号（实测噪声段）。"""
        tables = self._one_table()
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text='Federal Reserve rules require JPMorgan Chase & Co. (the "Parent '
                'Company") to maintain minimum levels of unsecured external long-term '
                "debt and total loss-absorbing capacity.",
            ),
            BlockData(BlockKind.TABLE, 1),
        ]
        assert resolve_scopes(tables, blocks) == {}

    def test_condensed_entity_title_is_parent(self):
        """gs `Group Inc. - Condensed Balance Sheets`（实测母公司简明表标题）。"""
        tables = self._one_table()
        blocks = [
            BlockData(BlockKind.TITLE, 0, text="Group Inc. - Condensed Balance Sheets"),
            BlockData(BlockKind.TABLE, 1),
        ]
        assert resolve_scopes(tables, blocks) == {0: Scope.PARENT}

    def test_condensed_consolidated_title_is_not_parent(self):
        """jd `Selected Condensed Consolidated Balance Sheets Information`
        含合并列——不是单体口径；标题里的 "consolidated" 是弱信号，
        立为 consolidated（由更长先试原则，它不该被 total_current_assets 之类
        的短别名抢走，这里只验它不是 parent）。"""
        tables = self._one_table()
        blocks = [
            BlockData(
                BlockKind.TITLE,
                0,
                text="Selected Condensed Consolidated Balance Sheets Information",
            ),
            BlockData(BlockKind.TABLE, 1),
        ]
        assert resolve_scopes(tables, blocks) == {0: Scope.CONSOLIDATED}

    def test_strong_parent_marker_overrides_vie_state(self):
        """baba：VIE 小节（F-18）之后几百页才是母公司小节 —— parent 句式
        必须能把 VIE 状态盖掉，否则母公司表全变未解析。"""
        tables = [
            _table(_REVENUE_TABLE, ordinal=0),
            _table(_REVENUE_TABLE, ordinal=1),
        ]
        blocks = [
            BlockData(BlockKind.PARA, 0, text=self._VIE_INTRO),
            BlockData(BlockKind.TABLE, 1),  # 表0：VIE → 未解析
            BlockData(BlockKind.PARA, 2, text=self._PARENT_TITLE),
            BlockData(BlockKind.TABLE, 3),  # 表1：parent 句式盖掉 VIE
        ]
        assert resolve_scopes(tables, blocks) == {1: Scope.PARENT}

    def test_free_text_vie_mention_is_not_an_intro(self):
        """jd [2339] 式风险段提 VIEs 不是引导句（"following table ... VIEs"
        才算）—— 否则整份文档被 VIE 状态锁死。"""
        tables = self._one_table()
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text="Risks in relations to the VIE structure. The Company believes "
                "that the contractual arrangements among its subsidiaries, the VIEs "
                "and their owners are in compliance with the current PRC laws.",
            ),
            BlockData(
                BlockKind.PARA,
                1,
                text="The Goldman Sachs Group, Inc. (the parent company), a Delaware "
                "corporation, together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.TABLE, 2),
        ]
        assert resolve_scopes(tables, blocks) == {0: Scope.CONSOLIDATED}


class TestScopeResolution:
    @pytest.mark.parametrize(
        "heading,scope",
        [
            ("CONSOLIDATED STATEMENTS OF CASH FLOWS", Scope.CONSOLIDATED),
            ("See the consolidated statements of cash flows.", Scope.PARENT),
        ],
    )
    def test_full_group_heading_ends_parent_disclosure(self, heading, scope):
        tables = [_table(_REVENUE_TABLE, ordinal=0)]
        blocks = [
            BlockData(BlockKind.TITLE, 0, text="Parent company only financial information"),
            BlockData(BlockKind.PARA, 1, text=heading),
            BlockData(BlockKind.TABLE, 2),
        ]
        assert resolve_scopes(tables, blocks) == {0: scope}

    def test_obligor_financial_tables_and_footnotes_do_not_restore_group_scope(self):
        tables = [_table(_REVENUE_TABLE, ordinal=i) for i in range(3)]
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text="The parent company together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.TITLE, 1, text="Summarized Guarantor Financial Information"),
            BlockData(BlockKind.TABLE, 2, source_table_ordinal=0),
            BlockData(
                BlockKind.PARA,
                3,
                text=(
                    "Includes net loss from intercompany transactions with "
                    "Non-Obligor Subsidiaries, "
                    "consisting of interest expense and shared services."
                ),
            ),
            BlockData(BlockKind.PARA, 4, text="Table of Contents"),
            BlockData(
                BlockKind.PARA,
                5,
                text=(
                    "The following table presents summarized balance sheet information "
                    "for the Obligor Group as of the dates indicated:"
                ),
            ),
            BlockData(BlockKind.TABLE, 6, source_table_ordinal=1),
            BlockData(BlockKind.TITLE, 7, text="Consolidated Balance Sheets"),
            BlockData(BlockKind.TABLE, 8, source_table_ordinal=2),
        ]
        assert resolve_scopes(tables, blocks) == {2: Scope.CONSOLIDATED}

    def test_section_marker_propagates_to_following_tables(self):
        """BABA 的 `Parent company only condensed financial information` 小节标题
        必须让它后面的表拿 PARENT —— 措辞在块里，不在表内。"""
        tables = [_table(_REVENUE_TABLE, ordinal=0)]
        blocks = [
            BlockData(
                BlockKind.TITLE, 0, text="Parent company only condensed financial information"
            ),
            BlockData(BlockKind.TABLE, 1),
        ]
        assert resolve_scopes(tables, blocks) == {0: Scope.PARENT}

    def test_document_level_fallback(self):
        tables = [_table(_REVENUE_TABLE, ordinal=0)]
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text="The Goldman Sachs Group, Inc. (the parent company), a Delaware "
                "corporation, together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.TABLE, 1),
        ]
        assert resolve_scopes(tables, blocks) == {0: Scope.CONSOLIDATED}

    def test_table_own_marker_wins(self):
        tables = [_table(_REVENUE_TABLE, ordinal=0)]
        tables[0].title = "Parent company only balance sheet"
        blocks = [
            BlockData(
                BlockKind.PARA,
                0,
                text="(the parent company) together with its consolidated subsidiaries",
            ),
            BlockData(BlockKind.TABLE, 1),
        ]
        assert resolve_scopes(tables, blocks)[0] is Scope.PARENT

    def test_no_signal_stays_unresolved(self):
        tables = [_table(_REVENUE_TABLE, ordinal=0)]
        blocks = [BlockData(BlockKind.TITLE, 0, text="Revenue"), BlockData(BlockKind.TABLE, 1)]
        assert resolve_scopes(tables, blocks) == {}


class TestRealFilingInvariants:
    """真实样本上的不变量（不绑定具体公司，只绑定"值必须与源格一致"）。"""

    def test_source_cell_matches_value(self, samples_html):
        mismatches = 0
        mismatch_details = []
        total = 0
        for path in samples_html:
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            by_ordinal = {t.ordinal: t for t in result.tables}
            candidates, _gaps = extract_facts(result.tables, result.blocks)
            from app.ingest.normalize import parse_number

            for candidate in candidates:
                total += 1
                table = by_ordinal[candidate.source_table_ordinal]
                cell = table.grid[candidate.source_cell[0]][candidate.source_cell[1]]
                visible = parse_number(cell)
                if visible != candidate.value:
                    from app.facts.note_cashflows import CASH_FLOW_METRICS
                    from app.facts.note_debt import DEBT_METRICS
                    from app.facts.note_durations import EXPENSE_METRICS
                    from app.facts.note_semantics import note_candidate_reason

                    deduction = (
                        candidate.metric_code
                        in {"long_term_debt_current", "short_term_borrowings", *EXPENSE_METRICS}
                        and visible is not None
                        and visible < 0
                        and candidate.value == -visible
                    )
                    fixed_zero = candidate.value == 0 and (cell or "").strip() in {"-", "–", "—"}
                    evidence = table.inline_source_evidence
                    if (
                        candidate.source_authority == "note"
                        and candidate.metric_code
                        in DEBT_METRICS | EXPENSE_METRICS | CASH_FLOW_METRICS
                        and (deduction or fixed_zero)
                        and evidence is not None
                        and evidence.scope_context is not None
                        and note_candidate_reason(
                            table,
                            candidate,
                            entity_cik=evidence.scope_context["cik"],
                            source_hash=evidence.source_sha256,
                        )
                        is None
                    ):
                        # 原格不改值；只有完整原件证明的费用/余额减项及标准零变换可例外。
                        continue
                    mismatches += 1
                    mismatch_details.append(
                        (
                            path.name,
                            candidate.metric_code,
                            candidate.source_cell,
                            cell,
                            candidate.value,
                        )
                    )
        assert total > 100, f"真实样本候选太少（{total}），测试没有覆盖力"
        assert mismatches == 0, f"{mismatches}/{total} 条候选的值与源格不一致：{mismatch_details}"

    def test_every_candidate_has_complete_caliber(self, samples_html):
        """除实体级表外，每个候选的口径必须齐备。

        P2-1 后唯一允许的缺口是 `scope`：VIE / 母公司单体表故意不给 scope
        （不猜合并），这些候选由 Committer 写进 `fact_gaps` 而不是 `facts`。
        unit / scale / 期间 / 源格 仍然必须齐备 —— 单位继承（TODO 5.6）已覆盖。
        """
        for path in samples_html:
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            candidates, _gaps = extract_facts(result.tables, result.blocks)
            for candidate in candidates:
                assert candidate.is_complete() or candidate.missing() == ("scope",), (
                    f"{path.stem} {candidate.metric_code} 缺口径 {candidate.missing()}"
                )

    def test_total_row_wins_within_table(self, samples_html):
        """P2-4 表内判据：合计行还在的组里，不许有分部行/污染行的值活下来。

        这是 `scripts/p2_eval_set.py` §A 的测试版（同口径、同判定）。修复前
        10 份样本 291 个适用组里 38 组选错；现在必须 0。
        """
        if not samples_html:
            pytest.skip("本地无样本")
        from collections import defaultdict

        from app.facts.metric_dict import by_code, normalize_label

        def _is_own_total(label_norm: str, code: str) -> bool:
            if not label_norm.startswith("total"):
                return False
            metric = by_code(code)
            if metric is None:
                return False
            for alias in metric.aliases:
                for candidate in (alias, f"total {alias}"):
                    if not label_norm.startswith(candidate):
                        continue
                    tail = label_norm[len(candidate) :]
                    if not tail or tail == "s" or tail[0] in "(:;,）":
                        return True
            return False

        bad: list[str] = []
        for path in samples_html:
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            scopes = resolve_scopes(result.tables, result.blocks)
            for table in result.tables:
                if table.statement_kind.value == "other":
                    continue
                table_result = extract_table(table, scope=scopes.get(table.ordinal))
                groups: dict[tuple, list] = defaultdict(list)
                for candidate in table_result.candidates:
                    raw = ""
                    if candidate.source_cell is not None:
                        row_idx = candidate.source_cell[0]
                        if row_idx < len(table.grid) and table.grid[row_idx]:
                            raw = table.grid[row_idx][0] or ""
                    groups[(candidate.metric_code, candidate.period_end)].append(
                        (candidate, raw or candidate.label)
                    )
                for (code, period_end), group in groups.items():
                    total_values = {
                        c.value for c, raw in group if _is_own_total(normalize_label(raw), code)
                    }
                    if not total_values:
                        continue
                    survivors = [c for c, _raw in group if c.value not in total_values]
                    if survivors:
                        bad.append(
                            f"{path.stem} 表{table.ordinal} {code} {period_end}: "
                            f"合计行 {sorted(total_values, key=str)} 但存活 "
                            f"{[(str(c.value), c.label) for c in survivors]}"
                        )
        assert not bad, "合计行优先被破坏（§A 判据）：\n" + "\n".join(bad[:10])

    def test_named_conflicts_stay_separated(self, samples_html):
        """P2-1 四个点名实例在真实样本上不再同身份撞车。

        A 类冲突的定义（e2e 记录 §2）：同一 `(metric_code, period_end, scope,
        unit, scale)` 下出现多个不同值。这里逐实例断言。
        """
        if not samples_html:
            pytest.skip("本地无样本")
        from collections import defaultdict

        by_sample: dict[str, list] = defaultdict(list)
        for path in samples_html:
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            by_sample[path.stem] = extract_facts(result.tables, result.blocks)[0]

        def values(sample: str, code: str, period, scope: Scope) -> list[Decimal]:
            return [
                c.value
                for c in by_sample[sample]
                if c.metric_code == code
                and c.period_end == period
                and c.scope is scope
                and c.unit == "million"
                and c.scale == 1_000_000
            ]

        # ① total_liabilities：baba 的 "负债+夹层+权益" 合计（1,804,227）不再出现
        assert Decimal("1804227") not in values(
            "baba-20f", "total_liabilities", date(2025, 3, 31), Scope.CONSOLIDATED
        )
        assert Decimal("714121") in values(
            "baba-20f", "total_liabilities", date(2025, 3, 31), Scope.CONSOLIDATED
        )
        # ② total_assets：baba VIE 表（159,545）不再以 consolidated 出现
        assert Decimal("159545") not in values(
            "baba-20f", "total_assets", date(2024, 3, 31), Scope.CONSOLIDATED
        )
        assert Decimal("1764829") in values(
            "baba-20f", "total_assets", date(2024, 3, 31), Scope.CONSOLIDATED
        )
        # ③ total_loans：jpm 的损失准备率行（1.83）不再出现
        assert Decimal("1.83") not in values(
            "jpm-10k", "total_loans", date(2025, 12, 31), Scope.CONSOLIDATED
        )
        # ④ deposits：baba 现金流转出行（-560）不再出现，负债余额（12,737）保留
        assert Decimal("-560") not in values(
            "baba-20f", "deposits", date(2024, 3, 31), Scope.CONSOLIDATED
        )
        assert Decimal("12737") in values(
            "baba-20f", "deposits", date(2024, 3, 31), Scope.CONSOLIDATED
        )
        # 顺带钉住 jd 母公司表：只有 parent scope， consolidated 身份下不再有它的值
        assert Decimal("271631") not in values(
            "jd-20f", "total_assets", date(2024, 12, 31), Scope.CONSOLIDATED
        )
        assert Decimal("271631") in values(
            "jd-20f", "total_assets", date(2024, 12, 31), Scope.PARENT
        )

    def test_missing_currency_lands_in_gap_not_in_facts(self) -> None:
        """缺币种与缺单位同路：写入门必须和读侧口径一致。

        修复前 `missing()` 不含 currency，缺币种候选能过 `is_complete()` 落库，
        而读侧的 `facts/validation.py` 与 `facts/calculations.py` 都把"缺币种"
        判成不可用——同一个字段在写和读两边答案相反。
        """
        table = _table(_REVENUE_TABLE, ordinal=0)
        table.currency = None
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        assert result.candidates
        assert all("currency" in c.missing() for c in result.candidates)
        assert all(not c.is_complete() for c in result.candidates)

    def test_non_positive_scale_is_reported_independently_of_currency(self) -> None:
        """`scale<=0` 与 `currency=None` 是两个独立缺口，不许互相吞掉。

        加 currency 检查时第一版把它并进了 scale 的 if/elif，导致"scale=0 且
        currency 齐备"不再报缺口——一个 scale=0 的候选会被当成口径齐备写进
        facts，而 `scaled_value = value * scale` 会算出 0。
        """
        table = _table(_REVENUE_TABLE, ordinal=0)
        table.scale = 0
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        assert result.candidates
        assert all("positive_scale" in c.missing() for c in result.candidates)
        assert all(not c.is_complete() for c in result.candidates)

    def test_both_scale_and_currency_gaps_are_reported_together(self) -> None:
        table = _table(_REVENUE_TABLE, ordinal=0)
        table.scale = None
        table.currency = None
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        assert result.candidates
        for candidate in result.candidates:
            missing = candidate.missing()
            assert "scale" in missing
            assert "currency" in missing

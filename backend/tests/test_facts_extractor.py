"""P2 通道 A（确定性事实抽取）的测试（2026-09-22 首批）。

这组测试守的是**本轮实测确认过**的行为，以及本轮踩到并修掉的三个 bug：

1. 月份正则不能把 `Gross margin` 判成三月（MSFT 财年 6 月底曾因此被填成 3 月 31）；
2. 包含匹配必须按词边界（`current assets` 曾在 `non-current assets` 里跨词命中，
   把 AAPL 的 "Total assets" 判成 "Total current assets"）；
3. 期间列要扩展到**列组**（年份表头在 `$` 列上方、数值在右边一列）。

另外守一条**溯源不变量**：候选的值必须与它声称的源格一致（`test_source_cell_matches_value`）。
这条是 957/957 实测过的，也是 `facts.source_cell_id` 之所以可信的前提。
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.facts.calendar import _month_day_of, detect_period_columns
from app.facts.extractor import extract_facts, extract_table, resolve_scopes
from app.facts.metric_dict import all_metrics, match_metric, normalize_label
from app.facts.models import PeriodType, Scope
from app.ingest.models import BlockData, BlockKind, StatementKind, TableData
from app.ingest.parser import parse_html_filing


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


# 一个"标准"美股利润表，形状与 MSFT 实测一致：年份表头在 col 1/5，
# `$` 各占一列（col 2/6），数值在 col 3/7 —— 年份与数值错开一列是 SEC 申报的常态。
_REVENUE_TABLE = [
    ["(In millions, except per share data)", "2025", None, None, None, "2024", None, None],
    ["Total revenue", "", "$", "1,234", "", "", "$", "1,100"],
    ["Cost of revenues", "", "", "567", "", "", "", "500"],
    ["Net income", "", "", "89", "", "", "", "80"],
]


class TestMonthParsing:
    def test_full_month_names(self):
        assert _month_day_of("June 30,") == (6, 30)
        assert _month_day_of("September 30, 2025") == (9, 30)
        assert _month_day_of("March") == (3, 31)

    def test_three_letter_abbreviations(self):
        assert _month_day_of("Dec 31,") == (12, 31)

    def test_word_starting_with_month_name_is_not_a_month(self):
        """`Gross margin` / `Operating margin` 不是三月（实测踩到，见模块 docstring）。"""
        assert _month_day_of("Gross margin") is None
        assert _month_day_of("Operating margin") is None
        assert _month_day_of("Mayonnaise sales") is None  # may + onnaise


class TestMetricMatching:
    def test_exact_label_hits_first(self):
        assert match_metric("Total assets").code == "total_assets"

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


class TestExtractTable:
    def test_period_column_group_expansion(self):
        """年份在 `$` 列上方、数值在右边一列 —— 取值列必须拿到期间。"""
        table = _table(_REVENUE_TABLE, ordinal=0)
        periods = detect_period_columns(table)
        assert periods[1].period_end == date(2025, 12, 31)
        assert periods[2].period_end == date(2025, 12, 31)  # 同一列组
        assert periods[5].period_end == date(2024, 12, 31)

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
        assert result.gaps and "other" in result.gaps[0][1]

    def test_unmatched_label_becomes_gap(self):
        table = _table([["2025", "2024"], ["Vendor non-trade receivables", "1", "2"]], ordinal=0)
        result = extract_table(table)
        assert result.candidates == ()
        assert any("未匹配" in reason for _label, reason in result.gaps)

    def test_missing_unit_lands_in_gap_not_in_facts(self):
        """TODO 5.6 的前提：没跑单位继承的表，口径不全 → 进 gaps 而不是猜。"""
        table = _table(_REVENUE_TABLE, ordinal=0, unit=None, scale=None)
        result = extract_table(table, scope=Scope.CONSOLIDATED)
        assert result.candidates  # 候选仍然产出
        assert all(not c.is_complete() for c in result.candidates)
        assert all("unit" in c.missing() for c in result.candidates)


class TestScopeResolution:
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
                if parse_number(cell) != candidate.value:
                    mismatches += 1
        assert total > 100, f"真实样本候选太少（{total}），测试没有覆盖力"
        assert mismatches == 0, f"{mismatches}/{total} 条候选的值与源格不一致"

    def test_every_candidate_has_complete_caliber(self, samples_html):
        for path in samples_html:
            result = parse_html_filing(path.read_bytes(), filename=path.name)
            candidates, _gaps = extract_facts(result.tables, result.blocks)
            for candidate in candidates:
                assert candidate.is_complete(), (
                    f"{path.stem} {candidate.metric_code} 缺口径 {candidate.missing()}"
                )

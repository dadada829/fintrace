"""用历史实测碎表形态验证事实层防线，不以闸门通过代替完整性。"""

from datetime import date
from decimal import Decimal

import pytest

from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.ingest.models import Extractor, ExtractQuality, StatementKind, TableData


@pytest.mark.parametrize(
    "note,accepted",
    [
        ("五、（三十 八）", True),
        ("五、(三十八)", True),
        ("五、（三十 八", False),
        ("五、（三十八）收入", False),
        ("五、（三十甲）", False),
    ],
)
def test_complete_chinese_note_reference_is_not_a_label_fragment(note, accepted):
    table = TableData(
        grid=[["项目", "附注", "2024年度"], ["营业收入", note, "100"]],
        title="合并利润表",
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.3),
        header_rows=1,
        unit="元",
        scale=1,
        currency="CNY",
    )
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert bool(result.candidates) is accepted
    assert table.grid[1][1] == note


@pytest.mark.parametrize(
    "note",
    [
        "36、",
        "( 五) 44",
        "附注七、61",
        "附注七、1061",
        "注释 4",
        "注释128",
        "八.27",
        "九．12",
        "九（五十七）",
        "十一 (二十)",
    ],
)
@pytest.mark.parametrize("heading,accepted", [("附注 七", True), ("项目说明", False)])
def test_numbered_note_needs_a_proven_note_column(note, heading, accepted):
    table = TableData(
        grid=[["项目", heading, "2024年度"], ["营业收入", note, "100"]],
        title="合并利润表",
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.3),
        header_rows=1,
        unit="元",
        scale=1,
        currency="CNY",
    )
    assert bool(extract_table(table, scope=Scope.CONSOLIDATED).candidates) is accepted


@pytest.mark.parametrize("value", ["附注七、62", "八（五十九）", "注释29"])
def test_numbered_note_in_a_value_column_is_not_ignored(value):
    table = TableData(
        grid=[
            ["项目", "附注", "2024年度", "2023年度"],
            ["营业收入", "附注七、61", value, "90"],
        ],
        title="合并利润表",
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.3),
        header_rows=1,
        unit="元",
        scale=1,
        currency="CNY",
    )
    assert not extract_table(table, scope=Scope.CONSOLIDATED).candidates


def pdf_table(label: str, *, tail: str = "") -> TableData:
    return TableData(
        grid=[["", "June 30, 2025", "June 30, 2024"], [label, "100", tail or "90"]],
        extractor=Extractor.PDF_TEXT,
        statement_kind=StatementKind.BALANCE_SHEET,
        quality=ExtractQuality(numeric_ratio=0.3),
        unit="million",
        scale=1_000_000,
    )


def test_intact_pdf_row_passes_with_source_cell():
    result = extract_table(pdf_table("Total assets"), scope=Scope.CONSOLIDATED)
    assert len(result.candidates) == 2
    assert result.candidates[0].source_cell == (1, 1)


def test_full_width_statement_item_number_keeps_the_original_amount_cell():
    table = TableData(
        grid=[["项目", "2025年度"], ["1．归属于母公司股东的净利润", "100"]],
        title="合并利润表",
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.5),
        header_rows=1,
        unit="元",
        scale=1,
        currency="CNY",
    )
    (fact,) = extract_table(table, scope=Scope.CONSOLIDATED).candidates
    assert fact.metric_code == "net_income_attributable_parent"
    assert fact.source_cell == (1, 1)


@pytest.mark.parametrize("has_span", [True, False])
def test_merged_pdf_label_uses_same_row_anchor_and_keeps_amount_cells(has_span):
    table = TableData(
        grid=[
            ["", "项目", "2024年度", "2023年度"],
            ["经营活动产生的现金流量净额", None, "100", "90"],
        ],
        spans={(1, 0): (1, 2)} if has_span else {},
        label_column=1,
        title="合并现金流量表",
        extractor=Extractor.PDF_LINES,
        statement_kind=StatementKind.CASH_FLOW,
        quality=ExtractQuality(numeric_ratio=0.3),
        header_rows=1,
        unit="千",
        scale=1000,
        currency="CNY",
    )

    result = extract_table(table, scope=Scope.CONSOLIDATED)

    expected = (
        {
            ("cfo_operating", (1, 2)),
            ("cfo_operating", (1, 3)),
            ("annual_current_cfo_operating", (1, 2)),
            ("annual_comparative_cfo_operating", (1, 3)),
        }
        if has_span
        else set()
    )
    assert {(fact.metric_code, fact.source_cell) for fact in result.candidates} == expected


def test_qualified_prefix_match_is_not_proof_of_pdf_label_integrity():
    result = extract_table(pdf_table("Total assets cut fragment"))
    assert not result.candidates
    assert any("PDF 标签" in gap.reason for gap in result.gaps)


def test_horizontal_fragment_is_rejected_even_when_label_matches():
    result = extract_table(pdf_table("Total assets", tail="s:"))
    assert not result.candidates
    assert any("相邻列文字碎片" in gap.reason for gap in result.gaps)


def test_low_quality_pdf_is_not_accepted_by_facts():
    table = pdf_table("Total assets")
    table.quality.numeric_ratio = 0.01
    result = extract_table(table)
    assert not result.candidates
    assert any("质量闸门" in gap.reason for gap in result.gaps)


def test_split_negative_value_is_rejected():
    table = pdf_table("Total assets")
    table.grid[1][1] = "(100"
    result = extract_table(table)
    assert not result.candidates
    assert any("括号跨列" in gap.reason for gap in result.gaps)


def test_html_fallback_matching_is_unchanged():
    table = pdf_table("Total assets cut fragment")
    table.extractor = Extractor.HTML_TABLE
    assert extract_table(table).candidates


def test_pdf_accepts_split_parent_attribution_when_full_label_is_reconstructed():
    table = TableData(
        grid=[
            ["项目", "2024年度", "2023年度"],
            ["归属于母公司股东的", None, None],
            ["净利润", "38,537,237", "33,719,935"],
        ],
        extractor=Extractor.PDF_TEXT,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.3),
        unit="yuan",
        scale=1,
    )

    result = extract_table(table)

    assert [candidate.metric_code for candidate in result.candidates] == [
        "net_income_attributable_parent",
        "net_income_attributable_parent",
    ]
    assert not any("PDF 标签" in gap.reason for gap in result.gaps)


def test_pdf_accepts_horizontally_split_eps_label_and_per_share_unit():
    table = TableData(
        grid=[
            ["项目", "2024年1-3月", "2023年1-3月"],
            ["营", "业收入", "38,770", "45,098"],
            ["（", "一）基本每股收益(元/股)", "0.66", "0.65"],
        ],
        extractor=Extractor.PDF_TEXT,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.3),
        period_labels={2: "2024年1-3月", 3: "2023年1-3月"},
        unit="CNY",
        scale=1,
        label_column=1,
    )

    result = extract_table(table)

    assert [(candidate.metric_code, candidate.value) for candidate in result.candidates] == [
        ("total_revenue", Decimal("38770")),
        ("total_revenue", Decimal("45098")),
        ("basic_eps", Decimal("0.66")),
        ("basic_eps", Decimal("0.65")),
    ]
    assert {candidate.period_end for candidate in result.candidates} == {
        date(2024, 3, 31),
        date(2023, 3, 31),
    }
    assert {candidate.period_start for candidate in result.candidates} == {
        date(2024, 1, 1),
        date(2023, 1, 1),
    }


def test_pdf_ignores_unselected_trailing_period_values_after_q3_columns():
    table = TableData(
        grid=[
            ["项目", "2024年7-9月", "2023年7-9月", "2024/2023年1-9月"],
            ["营", "业收入", "34,450", "39,024", "111,582 127,634"],
            ["（", "（一）基本每股收益(元/股)", "0.71", "0.73", "1.94 1.94"],
        ],
        extractor=Extractor.PDF_TEXT,
        statement_kind=StatementKind.INCOME_STATEMENT,
        quality=ExtractQuality(numeric_ratio=0.3),
        period_labels={2: "2024年7-9月", 3: "2023年7-9月"},
        unit="CNY",
        scale=1,
        label_column=1,
    )

    result = extract_table(table)

    assert [(candidate.metric_code, candidate.value) for candidate in result.candidates] == [
        ("total_revenue", Decimal("34450")),
        ("total_revenue", Decimal("39024")),
        ("basic_eps", Decimal("0.71")),
        ("basic_eps", Decimal("0.73")),
    ]
    assert [candidate.period_start for candidate in result.candidates] == [
        date(2024, 7, 1),
        date(2023, 7, 1),
        date(2024, 7, 1),
        date(2023, 7, 1),
    ]
    assert {candidate.period_end for candidate in result.candidates} == {
        date(2024, 9, 30),
        date(2023, 9, 30),
    }


class TestOutOfRangeCoordinates:
    """坐标越界必须是"这条证据不可用"，不能是 IndexError 崩掉整条流水线。

    坐标来自两处：版面识别（`cell_bboxes`）与**通道 B 的模型建议**
    （`llm_extractor.py`）。后者是模型输出，越界正是要拒收的形态之一。
    """

    def test_pdf_value_error_out_of_range_is_a_reason_not_a_crash(self) -> None:
        from app.facts.pdf_guard import pdf_value_error

        table = pdf_table("Total assets")
        reason = pdf_value_error(table, 99, 1)
        assert reason is not None
        assert "越界" in reason

    def test_pdf_value_error_out_of_range_column_is_a_reason(self) -> None:
        from app.facts.pdf_guard import pdf_value_error

        table = pdf_table("Total assets")
        assert pdf_value_error(table, 1, 99) is not None

    def test_pdf_row_error_out_of_range_row_is_a_reason(self) -> None:
        from app.facts.metric_dict import by_code
        from app.facts.pdf_guard import pdf_row_error

        table = pdf_table("Total assets")
        metric = by_code("total_assets")
        assert metric is not None
        reason = pdf_row_error(table, 99, metric, {1, 2})
        assert reason is not None
        assert "越界" in reason

    def test_in_range_coordinates_still_pass(self) -> None:
        from app.facts.pdf_guard import pdf_value_error

        table = pdf_table("Total assets")
        assert pdf_value_error(table, 1, 1) is None

    def test_negative_row_is_rejected_not_wrapped(self) -> None:
        """负下标在 Python 里合法（grid[-1] = 最后一行），必须显式判越界。

        只写 `row >= len(grid)` 的话，`row=-1` 会静默通过守卫并把最后一行的格
        当成目标行——比 IndexError 更糟，因为它产出的是一个**看起来合理的错误答案**。
        """
        from app.facts.pdf_guard import pdf_value_error

        table = pdf_table("Total assets")
        reason = pdf_value_error(table, -1, 1)
        assert reason is not None
        assert "越界" in reason

    def test_negative_column_is_rejected(self) -> None:
        from app.facts.pdf_guard import pdf_value_error

        table = pdf_table("Total assets")
        assert pdf_value_error(table, 1, -1) is not None

    def test_negative_row_idx_in_row_error_is_rejected(self) -> None:
        from app.facts.metric_dict import by_code
        from app.facts.pdf_guard import pdf_row_error

        table = pdf_table("Total assets")
        metric = by_code("total_assets")
        assert metric is not None
        reason = pdf_row_error(table, -1, metric, {1, 2})
        assert reason is not None
        assert "越界" in reason

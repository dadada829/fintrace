"""Chevron 已曝光原件的报告范围、全年／季度期间回归，不增加金融 Gold。"""

import copy
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.extractor import extract_facts, extract_table, resolve_scopes
from app.facts.models import Scope
from app.facts.source_snapshot import restore_source
from app.ingest.inline_xbrl import annotate_inline_context
from app.ingest.models import BlockData, BlockKind, Extractor, StatementKind, TableData
from app.ingest.periods import detect_period_columns


@pytest.fixture
def original():
    data = json.loads(
        (Path(__file__).parent / "fixtures/p2/cvx-upload-financial-regression.json").read_bytes()
    )
    parsed = restore_source(data["payload"], data["digest"])
    annotate_inline_context(parsed.tables, data["calendar_inline_excerpt"])
    return parsed, data["calendar_inline_excerpt"]


def test_obligor_group_is_not_full_consolidated_entity(original):
    parsed, _ = original
    scopes = resolve_scopes(parsed.tables, parsed.blocks)
    assert 114 not in scopes and 115 not in scopes
    assert scopes[152] == Scope.CONSOLIDATED
    candidates, _ = extract_facts(parsed.tables, blocks=parsed.blocks)
    annual = [
        c
        for c in candidates
        if c.metric_code == "net_income"
        and c.period_start == date(2025, 1, 1)
        and c.period_end == date(2025, 12, 31)
        and c.scope == Scope.CONSOLIDATED
    ]
    assert [(c.value, c.source_table_ordinal) for c in annual] == [(Decimal("12485"), 152)]
    excluded = [c for c in candidates if c.source_table_ordinal == 114]
    assert excluded and all(c.scope is None and not c.is_complete() for c in excluded)


def test_quarterly_table_preserves_all_eight_intervals(original):
    parsed, _ = original
    table = next(t for t in parsed.tables if t.ordinal == 142)
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    revenue = [c for c in result.candidates if c.metric_code == "total_revenue"]
    expected = {
        (2025, 10): "46873",
        (2025, 7): "49726",
        (2025, 4): "44822",
        (2025, 1): "47610",
        (2024, 10): "52226",
        (2024, 7): "50669",
        (2024, 4): "51181",
        (2024, 1): "48716",
    }
    assert {(c.period_start.year, c.period_start.month): str(c.value) for c in revenue} == expected
    assert len(revenue) == 8
    assert all(c.period_precision.value == "exact" for c in revenue)
    assert next(c for c in revenue if c.value == Decimal("46873")).period_end == date(2025, 12, 31)


@pytest.mark.parametrize(
    "invalid", ["missing_calendar", "non_calendar", "multiple_years", "fake_namespace"]
)
def test_quarter_labels_without_unique_calendar_evidence_do_not_guess(original, invalid):
    parsed, html = original
    table = copy.deepcopy(next(t for t in parsed.tables if t.ordinal == 142))
    if invalid == "missing_calendar":
        table.filing_period_end = None
    elif invalid == "non_calendar":
        table.filing_period_end = date(2025, 6, 30)
    elif invalid == "multiple_years":
        table.grid[1][3] = "2025 / 2024"
    else:
        table.filing_period_end = None
        annotate_inline_context(
            [table], html.replace("http://xbrl.sec.gov/dei/2025", "https://invalid.test/dei/2025")
        )
    assert detect_period_columns(table) == {}


def test_exclusion_overrides_own_consolidated_word_but_ends_at_new_topic(original):
    parsed, _ = original
    excluded = copy.deepcopy(next(t for t in parsed.tables if t.ordinal == 114))
    excluded.title = "Consolidated financial information of the obligor group"
    normal = copy.deepcopy(excluded)
    normal.ordinal = 999
    blocks = [
        BlockData(BlockKind.PARA, 0, text="The company and its consolidated subsidiaries."),
        BlockData(
            BlockKind.PARA,
            1,
            text=(
                "The following summary financial information excludes "
                "its consolidated subsidiaries."
            ),
        ),
        BlockData(BlockKind.TABLE, 2, source_table_ordinal=114),
        BlockData(BlockKind.PARA, 3, text="48"),
        BlockData(
            BlockKind.PARA,
            4,
            text=(
                "Common Stock Repurchase Program. The board authorized "
                "the repurchase of common shares during the current year."
            ),
        ),
        BlockData(BlockKind.TABLE, 5, source_table_ordinal=999),
    ]
    assert resolve_scopes([excluded, normal], blocks) == {999: Scope.CONSOLIDATED}


def test_ordinary_subsidiary_mention_does_not_disable_group_scope():
    table = TableData(
        ordinal=0,
        grid=[["2025"], ["Net income", "12485"]],
        statement_kind=StatementKind.INCOME_STATEMENT,
        extractor=Extractor.HTML_TABLE,
        title="Consolidated Statement of Income",
    )
    blocks = [
        BlockData(BlockKind.PARA, 0, text="The company guarantees its subsidiaries' debt."),
        BlockData(BlockKind.TABLE, 1, source_table_ordinal=0),
    ]
    assert resolve_scopes([table], blocks) == {0: Scope.CONSOLIDATED}


@pytest.mark.parametrize("heading_in_table", [False, True])
def test_combined_group_continuation_cannot_release_scope_but_real_main_heading_can(
    original, heading_in_table
):
    parsed, _ = original
    table = copy.deepcopy(next(t for t in parsed.tables if t.ordinal == 114))
    normal = copy.deepcopy(table)
    normal.ordinal = 999
    heading = TableData(ordinal=998, grid=[["Consolidated Statement of Income"]])
    blocks = [
        BlockData(BlockKind.PARA, 0, text="The company and its consolidated subsidiaries."),
        BlockData(
            BlockKind.PARA, 1, text="Summary information excludes its consolidated subsidiaries."
        ),
        BlockData(
            BlockKind.PARA,
            2,
            text=(
                "The summarized financial information of the Obligor Group is presented "
                "on a combined basis with intercompany transactions eliminated."
            ),
        ),
        BlockData(BlockKind.TABLE, 3, source_table_ordinal=114),
        BlockData(
            BlockKind.TABLE if heading_in_table else BlockKind.TITLE,
            4,
            text="Consolidated Statement of Income",
            source_table_ordinal=998 if heading_in_table else None,
        ),
        BlockData(BlockKind.TABLE, 5, source_table_ordinal=999),
    ]
    scopes = resolve_scopes([table, heading, normal], blocks)
    assert 114 not in scopes and scopes[999] == Scope.CONSOLIDATED


@pytest.mark.parametrize(
    "invalid", ["non_calendar_fiscal_end", "missing_report_context", "conflicting_report_context"]
)
def test_dei_calendar_evidence_is_required_and_unique(original, invalid):
    parsed, html = original
    table = copy.deepcopy(next(t for t in parsed.tables if t.ordinal == 142))
    table.filing_period_end = None
    if invalid == "non_calendar_fiscal_end":
        html = html.replace("December 31", "June 30")
    elif invalid == "missing_report_context":
        html = html.replace('name="dei:DocumentPeriodEndDate"', 'name="dei:OtherField"')
    else:
        html = html.replace(
            "</html>",
            '<ix:nonNumeric name="dei:DocumentPeriodEndDate" '
            'contextRef="unknown">2025</ix:nonNumeric></html>',
        )
    annotate_inline_context([table], html)
    assert table.filing_period_end is None
    assert detect_period_columns(table) == {}


@pytest.mark.parametrize(
    "year,month,expected",
    [
        (2025, 10, "423"),
        (2025, 7, "576"),
        (2025, 4, "-89"),
        (2025, 1, "689"),
        (2024, 10, "3204"),
        (2024, 7, "482"),
        (2024, 4, "401"),
        (2024, 1, "695"),
    ],
)
def test_quarterly_other_income_is_its_own_source_row(original, year, month, expected):
    parsed, _ = original
    table = next(t for t in parsed.tables if t.ordinal == 142)
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    candidates = [
        c
        for c in result.candidates
        if c.metric_code == "other_income" and c.period_start == date(year, month, 1)
    ]
    assert [(c.value, c.source_cell[0]) for c in candidates] == [(Decimal(expected), 6)]
    assert not any(c.source_cell[0] in (4, 5) for c in result.candidates)
    assert {g.row for g in result.gaps} >= {4, 5}


@pytest.mark.parametrize(
    "section,label",
    [
        ("Current assets:", "Total (a)"),
        ("流动资产", "合计"),
    ],
)
def test_only_complete_approved_alias_can_use_section_context(section, label):
    table = TableData(
        ordinal=0,
        grid=[["项目", "2025年度"], [section, None], [label, "100"]],
        header_rows=1,
        statement_kind=StatementKind.BALANCE_SHEET,
        extractor=Extractor.HTML_TABLE,
        unit="million",
        scale=1000000,
        currency="USD",
    )
    result = extract_table(table, scope=Scope.CONSOLIDATED)
    assert [(c.metric_code, c.value) for c in result.candidates] == [
        ("total_current_assets", Decimal("100"))
    ]

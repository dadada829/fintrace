"""事实写入与评测共用的权威度排序测试。"""

from decimal import Decimal

from app.facts.authority import candidate_order_key, table_authority
from app.facts.models import FactCandidate
from app.ingest.models import StatementKind, TableData


def _candidate(
    *,
    authority: str,
    table: int,
    cell: tuple[int, int],
) -> FactCandidate:
    return FactCandidate(
        metric_code="total_assets",
        value=Decimal(table),
        source_table_ordinal=table,
        source_cell=cell,
        source_authority=authority,
        source_format="html_table",
    )


def test_higher_authority_precedes_earlier_table_and_input_order() -> None:
    """表序号靠前的 MD&A 不应盖过较晚出现的审计主表。"""
    mda = _candidate(authority="mda", table=1, cell=(2, 1))
    statement = _candidate(authority="statement", table=8, cell=(4, 2))

    assert sorted([mda, statement], key=candidate_order_key) == [statement, mda]
    assert sorted([statement, mda], key=candidate_order_key) == [statement, mda]


def test_same_authority_uses_source_coordinates_as_stable_tiebreaker() -> None:
    """同权威时按表/行/列确定顺序，避免输入顺序导致不稳定。"""
    later = _candidate(authority="statement", table=8, cell=(4, 2))
    earlier = _candidate(authority="statement", table=3, cell=(7, 1))

    assert sorted([later, earlier], key=candidate_order_key) == [earlier, later]


def test_untitled_primary_balance_sheet_uses_top_level_sections() -> None:
    """缺少 table.title 时，用审计主表结构恢复 statement 权威度。"""
    table = TableData(
        grid=[
            ["Assets"],
            ["Current assets:"],
            ["Total current assets", "100"],
            ["Total assets", "100"],
            ["Liabilities, mezzanine equity and shareholders' equity"],
        ],
        statement_kind=StatementKind.BALANCE_SHEET,
    )

    assert table_authority(table) == "statement"


def test_vie_entity_breakdown_is_a_note_not_an_audited_statement() -> None:
    """BABA 的 Parent/VIE/Eliminations 矩阵不压过后面的审计合并报表。"""
    table = TableData(
        grid=[
            ["As of March 31, 2025"],
            ["Parent", "Other Subsidiaries and Consolidated Entities"],
            ["Major VIEs and their Subsidiaries", "Eliminations", "Consolidated Total"],
            ["Total assets", "100", "200", "300"],
        ],
        header_rows=3,
        statement_kind=StatementKind.BALANCE_SHEET,
    )

    assert table_authority(table) == "note"


def test_management_performance_summary_does_not_get_statement_rank() -> None:
    """JPM 的 Financial performance 表虽有 Revenue/Net income，仍属 MD&A。"""
    table = TableData(
        grid=[
            ["Financial performance of JPMorganChase"],
            ["Total net revenue", "182447"],
            ["Net income", "57048"],
            ["Overhead ratio", "52"],
        ],
        header_rows=1,
        statement_kind=StatementKind.INCOME_STATEMENT,
    )

    assert table_authority(table) == "mda"

"""用历史实测碎表形态验证事实层防线，不以闸门通过代替完整性。"""

from app.facts.extractor import extract_table
from app.facts.models import Scope
from app.ingest.models import Extractor, ExtractQuality, StatementKind, TableData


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

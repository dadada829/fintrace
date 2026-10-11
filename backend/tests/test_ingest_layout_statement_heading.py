"""Intel 原始排版标题/主表及正文引用、MD&A 和标题消费边界回归。"""

from pathlib import Path

from app.facts.authority import table_authority
from app.ingest.parser import parse_document

FIXTURE = Path(__file__).parent / "fixtures/p3/original-source-context-v1/intel-layout-heading.html"


def parse(html: str):
    return parse_document(html.encode(), filename="intel-layout-heading.html")


def test_original_intel_layout_heading_binds_next_income_statement() -> None:
    tables = parse(FIXTURE.read_text(encoding="utf-8")).tables
    assert tables[1].title == "Consolidated Statements of Operations"
    assert table_authority(tables[1]) == "statement"
    assert tables[1].grid[18][7] == "(4.38)"


def test_prose_reference_is_not_a_standalone_statement_heading() -> None:
    raw = FIXTURE.read_text(encoding="utf-8")
    raw = raw.replace(
        "Consolidated Statements of Operations", "Refer to Consolidated Statements of Operations"
    )
    assert table_authority(parse(raw).tables[1]) == "unknown"


def test_note_classification_does_not_become_a_primary_statement() -> None:
    raw = FIXTURE.read_text(encoding="utf-8")
    raw = raw.replace("Consolidated Statements of Operations", "Balance Sheet classification")
    assert table_authority(parse(raw).tables[1]) == "unknown"


def test_management_section_still_overrides_layout_heading() -> None:
    raw = FIXTURE.read_text(encoding="utf-8")
    raw = raw.replace("<body>", "<body><p>Management's Discussion and Analysis</p>")
    assert table_authority(parse(raw).tables[1]) == "mda"


def test_table_with_an_additional_value_is_not_a_pure_heading() -> None:
    raw = FIXTURE.read_text(encoding="utf-8")
    raw = raw.replace("</table>", "<tr><td>999</td></tr></table>", 1)
    assert table_authority(parse(raw).tables[1]) == "unknown"


def test_layout_heading_is_consumed_once() -> None:
    raw = FIXTURE.read_text(encoding="utf-8")
    body = raw[raw.index("</table>") + len("</table>") : raw.rindex("</body>")]
    raw = raw.replace("</body>", body + "</body>")
    tables = parse(raw).tables
    assert table_authority(tables[1]) == "statement"
    assert table_authority(tables[2]) == "unknown"

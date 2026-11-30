"""Intel 原始排版标题/主表及正文引用、MD&A 和标题消费边界回归。"""

from pathlib import Path

import pytest

from app.facts.authority import table_authority
from app.ingest.parser import parse_document

FIXTURE = Path(__file__).parent / "fixtures/p3/original-source-context-v1/intel-layout-heading.html"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("3、合并利润表", True),
        ("3 、合并利润表", True),
        ("三、合并利润表", True),
        ("3. 合并利润表", True),
        ("3、请参见合并利润表", False),
        ("3、合并利润表中的收入分析", False),
        ("3、合并利润表（摘要）说明", False),
    ],
)
def test_numbered_titles_still_require_a_complete_standalone_heading(text, expected):
    from app.ingest.statements import is_statement_title_line

    assert is_statement_title_line(text, "合并利润表") is expected


def parse(html: str):
    return parse_document(html.encode(), filename="intel-layout-heading.html")


def test_original_intel_layout_heading_binds_next_income_statement() -> None:
    tables = parse(FIXTURE.read_text(encoding="utf-8")).tables
    assert tables[1].title == "Consolidated Statements of Operations"
    assert table_authority(tables[1]) == "statement"
    assert tables[1].grid[18][7] == "(4.38)"


@pytest.mark.parametrize("tag", ["p", "table"])
@pytest.mark.parametrize(
    "heading", ["Con solidated Statem ents of Operations", "Consolidated Results of Operations"]
)
def test_standalone_heading_variants_bind_the_statement(tag, heading):
    raw = FIXTURE.read_text(encoding="utf-8")
    if tag == "p":
        stop = raw.index("</table>") + len("</table>")
        start = raw.index("<table")
        raw = raw[:start] + f"<p>{heading}</p>" + raw[stop:]
    else:
        raw = raw.replace("Consolidated Statements of Operations", heading)
    statement = parse(raw).tables[-1]
    assert statement.title == "Consolidated Statements of Operations"
    assert table_authority(statement) == "statement"


def test_layout_units_and_navigation_do_not_hide_the_statement_heading() -> None:
    raw = FIXTURE.read_text(encoding="utf-8").replace(
        "</table>",
        "<tr><td>Millions of dollars, except per-share amounts</td></tr>"
        "<tr><td>Financial Table of Contents</td></tr></table>",
        1,
    )
    tables = parse(raw).tables
    assert tables[1].title == "Consolidated Statements of Operations"
    assert table_authority(tables[1]) == "statement"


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


@pytest.mark.parametrize(
    "heading", ["Consolidated Statements of Operations", "Consolidated Results of Operations"]
)
def test_management_section_still_overrides_layout_heading(heading) -> None:
    raw = FIXTURE.read_text(encoding="utf-8")
    raw = raw.replace("Consolidated Statements of Operations", heading)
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


@pytest.mark.parametrize(
    ("registrant", "expected"),
    [
        ("Example Corporation", True),
        ("Example Corp/DE/", True),
        ("Another Example Corp/DE/", False),
    ],
)
def test_layout_title_may_share_a_table_with_the_registered_issuer(registrant, expected):
    raw = FIXTURE.read_text(encoding="utf-8")
    data_table = raw[raw.index("</table>") + len("</table>") :]
    header = (
        "<html><body><ix:nonnumeric name='dei:EntityRegistrantName'>"
        + registrant
        + "</ix:nonnumeric>"
        "<table><tr><td>Example Corporation and Subsidiaries</td></tr>"
        "<tr><td>Consolidated Statements of Operations</td></tr></table>"
    )
    table = parse(header + data_table).tables[-1]
    assert (table.title == "Consolidated Statements of Operations") is expected
    assert (table.source_authority == "statement") is expected

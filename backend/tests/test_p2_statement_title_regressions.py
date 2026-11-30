"""F-01：已消费原文的附注明细不得因正文提及报表名而被提升为主表。"""

import hashlib
import json
from html import escape
from pathlib import Path

import pytest

from app.facts.authority import table_authority
from app.facts.extractor import extract_table
from app.ingest.html_pass import extract_tables_and_blocks
from app.ingest.models import StatementKind
from app.ingest.parser import parse_html_filing
from app.ingest.statements import is_statement_title_line

FIXTURE = Path(__file__).parent / "fixtures/p2/statement-title-regressions-v1.json"
CASES = json.loads(FIXTURE.read_bytes())["cases"]


def html_entry(case, metadata=None):
    if metadata is None:
        metadata = case["metadata"]
    header = "".join(s["text"] for s in metadata)
    return (
        "<html><body><ix:header>" + header + "</ix:header>"
        f"<p>{escape(case['title'])}</p>" + case["table_html"]["text"] + "</body></html>"
    )


@pytest.mark.parametrize(
    "case", CASES, ids=lambda c: f"{c['document_id']}-{c['original_table_ordinal']}"
)
def test_real_title_and_table_do_not_promote_notes(case):
    segments = [*case["metadata"], case["table_html"]]
    for segment in segments:
        assert hashlib.sha256(segment["text"].encode()).hexdigest() == segment["sha256"]
    parsed = parse_html_filing(html_entry(case).encode())
    assert len(parsed.tables) == 1
    table = parsed.tables[0]
    if case["is_statement"]:
        assert table.title == case["title"]
        assert table.statement_kind is StatementKind.INCOME_STATEMENT
        assert table_authority(table) == "statement"
        assert extract_table(table).candidates
    else:
        assert table.title is None
        assert table.statement_kind is StatementKind.OTHER
        assert table_authority(table) != "statement"
        assert not extract_table(table).candidates


@pytest.mark.parametrize("mode", ["missing", "wrong_issuer", "conflicting", "duplicate"])
def test_decorated_title_requires_one_matching_real_registrant(mode):
    case = next(c for c in CASES if c["document_id"] == "jnj-2024")
    other = next(c for c in CASES if c["document_id"] == "jpm-2025")
    own_name = [s for s in case["metadata"] if "dei:EntityRegistrantName" in s["text"]]
    other_name = [s for s in other["metadata"] if "dei:EntityRegistrantName" in s["text"]]
    metadata = [s for s in case["metadata"] if s not in own_name]
    metadata += {
        "missing": [],
        "wrong_issuer": other_name,
        "conflicting": own_name + other_name,
        "duplicate": own_name + own_name,
    }[mode]
    table = parse_html_filing(html_entry(case, metadata).encode()).tables[0]
    assert (table.title == case["title"]) is (mode == "duplicate")
    assert (table.source_authority == "statement") is (mode == "duplicate")


def test_registrant_is_read_with_entities_in_the_same_html_pass(monkeypatch):
    from html.parser import HTMLParser

    case = next(c for c in CASES if c["document_id"] == "jnj-2024")
    calls = []
    original = HTMLParser.feed

    def feed(self, data):
        calls.append(len(data))
        return original(self, data)

    monkeypatch.setattr(HTMLParser, "feed", feed)
    names = set()
    extract_tables_and_blocks(html_entry(case), registrant_names=names)
    assert len(calls) == 1
    assert names == {"johnson & johnson"}


@pytest.mark.parametrize(
    "case", [c for c in CASES if not c["is_statement"]], ids=lambda c: c["document_id"]
)
def test_body_reference_is_rejected_even_with_real_issuer_metadata(case):
    from app.ingest.statements import STATEMENT_TITLE

    names = set()
    extract_tables_and_blocks(html_entry(case), registrant_names=names)
    assert len(names) == 1
    core = STATEMENT_TITLE.search(case["title"])
    assert core
    assert not is_statement_title_line(
        case["title"], core.group(0), registrant_name=next(iter(names))
    )


@pytest.mark.parametrize(
    "heading",
    [
        "Consolidated Income Statements",
        "Condensed Consolidated Statements of Income",
        "Consolidated Statements of Operations and Comprehensive Income (Loss)",
    ],
)
def test_primary_income_title_variants_require_a_standalone_heading(heading):
    case = next(c for c in CASES if c["document_id"] == "jnj-2024")
    for title, expected in ((heading, heading), ("See the " + heading, None)):
        table = parse_html_filing(html_entry({**case, "title": title}).encode()).tables[0]
        assert table.title == expected
        assert (table.source_authority == "statement") is (expected is not None)
    parsed = parse_html_filing(html_entry({**case, "title": heading}).encode())
    assert parsed.tables[0].statement_kind is StatementKind.INCOME_STATEMENT

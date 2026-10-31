"""B1 续修：原失败原件回归，以及未用于调参的应收原件。"""

import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.facts.note_balances import balance_header, balance_topic
from app.facts.note_semantics import qualify_note
from app.ingest.parser import parse_html_filing

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/implementation/2026-10-31-other-b1-followup-evidence"
REFERENCES = [
    ref
    for batch in ("development", "receivables-independent")
    for ref in json.loads((EVIDENCE / batch / "independent-expected.json").read_bytes())[
        "references"
    ]
]


@pytest.fixture(scope="module")
def sources():
    return {
        path: {t.ordinal: t for t in parse_html_filing((ROOT / path).read_bytes()).tables}
        for path in {ref["source"] for ref in REFERENCES}
    }


@pytest.mark.parametrize("ref", REFERENCES)
def test_registered_source_reference(sources, ref):
    value, reason = qualify_note(
        sources[ref["source"]][ref["table_ordinal"]], ref["row"], ref["col"]
    )
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None and value is not None
    assert (
        value.metric_code,
        value.value,
        value.period_end.isoformat(),
        value.period_start,
        value.currency,
        value.unit,
        value.scale,
    ) == (
        ref["metric_code"],
        Decimal(ref["value"]),
        ref["period_end"],
        None,
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )


@pytest.mark.parametrize("change", ["conflicting_year", "wrong_day", "year_only"])
def test_global_header_date_requires_unique_complete_original_date(sources, change):
    table = copy.deepcopy(sources["backend/var/p2-data/core-originals-v4/csco-2025.htm"][75])
    assert qualify_note(table, 8, 19)[0] is not None
    table.grid[1][0] = {
        "conflicting_year": "July 26, 2025 and 2024",
        "wrong_day": "July 27, 2025",
        "year_only": "2025",
    }[change]
    assert qualify_note(table, 8, 19)[1] == "period_conflict"


def test_numbered_section_resets_continuation_topic(sources):
    table = copy.deepcopy(sources["backend/var/p2-data/core-originals-v4/csco-2025.htm"][75])
    assert "intangible" in balance_topic(table).casefold()
    blocks = table.inline_source_evidence.scope_context["blocks"]
    at = next(i for i, block in enumerate(blocks) if block["ordinal"] == table.ordinal)
    blocks.insert(
        at,
        {"kind": "para", "order": 0, "text": "12. Borrowings", "ordinal": None},
    )
    assert balance_topic(table) == "12. Borrowings"


def test_arbitrary_paragraph_does_not_replace_local_topic(sources):
    table = copy.deepcopy(sources["backend/var/p2-data/core-originals-v4/csco-2025.htm"][75])
    original = balance_topic(table)
    blocks = table.inline_source_evidence.scope_context["blocks"]
    at = next(i for i, block in enumerate(blocks) if block["ordinal"] == table.ordinal)
    blocks.insert(
        at,
        {
            "kind": "para",
            "order": 0,
            "text": "Our goodwill assessment is performed annually.",
            "ordinal": None,
        },
    )
    assert balance_topic(table) == original


def test_historical_dated_balance_preserves_its_actual_date(sources):
    table = copy.deepcopy(
        sources["backend/var/p2-data/core-originals-v3-complete/jnj-2024.htm"][105]
    )
    value, _ = qualify_note(table, 2, 21)
    assert value is not None and value.period_end.isoformat() == "2023-01-01"
    table.grid[2][table.label_column] = "Goodwill at January 2, 2023"
    assert qualify_note(table, 2, 21)[1] == "period_conflict"


def test_missing_global_header_date_stays_missing(sources):
    table = copy.deepcopy(sources["backend/var/p2-data/core-originals-v4/csco-2025.htm"][75])
    table.grid[1][0] = ""
    assert "2025" not in balance_header(table, 19)
    assert qualify_note(table, 8, 19)[1] == "period_conflict"

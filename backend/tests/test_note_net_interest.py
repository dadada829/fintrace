"""B5.2 冻结原件与来源口径防线。"""

import copy
import json
from functools import lru_cache
from pathlib import Path

import pytest

from app.facts.extractor import extract_facts
from app.facts.note_net_interest import NET_INTEREST
from app.facts.note_semantics import qualify_note
from app.facts.source_semantics import metric_source_reason
from app.ingest.parser import parse_html_filing

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs/implementation/2026-11-07-other-b5-evidence"
DEVELOPMENT = json.loads((BASE / "b52-development-expected-v1.json").read_bytes())["references"]
for batch in ("b52-independent-a", "b52-independent-b", "b52-independent-c"):
    folder = BASE / batch
    moved = set(json.loads((folder / "role-transition-v1.json").read_bytes())["issuer_ciks"])
    sources = {
        source["path"]
        for source in json.loads((folder / "registration.json").read_bytes())["independent_sources"]
        if source["cik"] in moved
    }
    DEVELOPMENT += [
        ref
        for ref in json.loads((folder / "independent-expected.json").read_bytes())["references"]
        if ref["source"] in sources
    ]


@lru_cache(maxsize=4)
def original(path):
    return parse_html_filing((ROOT / path).read_bytes())


def source_table(ref):
    return next(t for t in original(ref["source"]).tables if t.ordinal == ref["table_ordinal"])


@pytest.mark.parametrize("ref", DEVELOPMENT)
def test_frozen_original_net_interest(ref):
    value, reason = qualify_note(source_table(ref), ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        return
    assert reason is None
    assert (value.metric_code, str(value.value), value.period_start.isoformat()) == (
        "net_interest_income",
        ref["value"],
        ref["period_start"],
    )
    assert (value.period_end.isoformat(), value.currency, value.unit, value.scale) == (
        ref["period_end"],
        ref["currency"],
        ref["unit"],
        ref["scale"],
    )


@pytest.mark.parametrize("change", ["missing_group_header", "wrong_width", "wrong_primary_value"])
def test_continuation_needs_both_group_role_and_original_primary(change):
    ref = next(r for r in DEVELOPMENT if r["expected_qualified"] and r["table_ordinal"] == 160)
    table = copy.deepcopy(source_table(ref))
    row, col = ref["row"], ref["col"]
    assert qualify_note(table, row, col)[0] is not None
    scope = table.inline_source_evidence.scope_context
    if change == "missing_group_header":
        scope.pop("net_interest_group_header")
    elif change == "wrong_width":
        scope["net_interest_group_header"]["n_cols"] += 1
    else:
        for source in scope["annual_sources"]:
            for cell in source["cells"]:
                for binding in cell["bindings"]:
                    if dict(binding["attributes"]).get("name", "").endswith(":" + NET_INTEREST):
                        binding["text"] = "1"
    assert qualify_note(table, row, col)[0] is None


def test_repeated_year_region_cannot_borrow_another_year():
    ref = next(
        r
        for r in DEVELOPMENT
        if r["expected_qualified"] and r["source"].endswith("rnst-2024.htm") and r["row"] == 25
    )
    table = copy.deepcopy(source_table(ref))
    assert qualify_note(table, ref["row"], ref["col"])[0] is not None
    table.grid[22][0] = "2021"
    assert qualify_note(table, ref["row"], ref["col"])[0] is None


def test_original_post_provision_income_does_not_become_a_provision():
    parsed = original("backend/var/samples/other-b5/pfs-2024.htm")
    after = {
        (table.ordinal, cell)
        for table in parsed.tables
        for cell, concept in table.cell_concepts.items()
        if concept == "InterestIncomeExpenseAfterProvisionForLoanLoss"
    }
    assert after
    candidates, _ = extract_facts(parsed.tables, parsed.blocks)
    assert any(c.metric_code == "net_interest_income" for c in candidates)
    assert not any(
        (c.source_table_ordinal, c.source_cell) in after
        and c.metric_code
        in {
            "net_interest_income",
            "interest_income",
            "interest_expense",
            "provision_for_credit_losses",
        }
        for c in candidates
    )
    assert metric_source_reason(
        "provision_for_credit_losses",
        "Provision for credit losses",
        "InterestIncomeExpenseAfterProvisionForLoanLoss",
    )

"""Apple 已曝光失败转开发回归；不计独立泛化样本。"""

import copy
import json
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.facts.note_semantics import qualify_note
from app.facts.source_snapshot import freeze_source, restore_source
from app.ingest.parser import parse_html_filing
from app.ingest.store import build_cell_rows, build_table_row

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def apple():
    return parse_html_filing((ROOT / "backend/var/samples/html/aapl-10k.htm").read_bytes())


@pytest.mark.parametrize("index", range(5))
def test_apple_exposed_failure_is_fixed_with_exact_source(apple, index):
    expected = json.loads(
        (
            ROOT / "docs/implementation/2026-10-30-other-table-repair-evidence/wf2/expected.json"
        ).read_bytes()
    )
    ref = expected["references"][index]
    table = next(t for t in apple.tables if t.ordinal == ref["table_ordinal"])
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value is not None
    assert value.metric_code == ref["metric_code"]
    assert value.value == Decimal(ref["value"])
    assert value.period_end.isoformat() == ref["period_end"]
    assert (value.period_start.isoformat() if value.period_start else None) == ref["period_start"]
    assert (value.unit, value.scale, value.currency) == (ref["unit"], ref["scale"], ref["currency"])


@pytest.mark.parametrize("change", ["missing", "quarter", "entity", "date", "title", "column"])
def test_bare_year_tax_requires_frozen_annual_source(apple, change):
    table = copy.deepcopy(next(t for t in apple.tables if t.ordinal == 35))
    scope = table.inline_source_evidence.scope_context
    scope["annual_sources"] = copy.deepcopy(scope["annual_sources"])
    if change == "missing":
        scope.pop("annual_sources")
    for source in scope.get("annual_sources", []):
        if change == "quarter":
            source["grid"] = [
                [c.replace("Years ended", "Three months ended") if c else c for c in row]
                for row in source["grid"]
            ]
        if change == "title":
            source["title"] = "Parent company statements of operations"
        if change == "column":
            source["grid"] = [
                [c.replace("September 27", "September 26") if c else c for c in row]
                for row in source["grid"]
            ]
        for contexts in source["contexts"].values():
            for context in contexts:

                def mutate(node):
                    local = node["tag"].split(":")[-1]
                    if change == "entity" and local == "identifier":
                        node["text"] = "999999"
                    if change == "date" and local == "startdate":
                        node["text"] = "2025-01-01"
                    for child in node.get("children", []):
                        mutate(child)

                mutate(context)
    assert qualify_note(table, 14, 4)[1] == "period_conflict"


@pytest.mark.parametrize(
    "label",
    [
        "Property, plant and equipment, gross",
        "Property and equipment, net acquired",
        "Accumulated depreciation, net",
    ],
)
def test_standard_concept_does_not_override_incompatible_label(apple, label):
    table = copy.deepcopy(next(t for t in apple.tables if t.ordinal == 32))
    table.grid[7][0] = label
    assert qualify_note(table, 7, 4)[1] == "unsupported_type"


def test_apple_tax_reconciliation_stays_rejected(apple):
    table = next(t for t in apple.tables if t.ordinal == 36)
    assert qualify_note(table, 8, 4)[0] is None


def test_annual_raw_evidence_survives_source_snapshot(apple):
    restored = restore_source(*freeze_source(apple))
    table = next(t for t in restored.tables if t.ordinal == 35)
    assert table.inline_source_evidence.schema_version == "inline-source-v3"
    assert qualify_note(table, 14, 4)[1] is None


async def test_persisted_adapter_keeps_annual_source_evidence(apple):
    from app.facts.committer import _load_note_tables

    table = next(t for t in apple.tables if t.ordinal == 35)
    table_id, doc_id = uuid.uuid4(), uuid.uuid4()
    record = SimpleNamespace(**build_table_row(table, table_id=table_id, doc_id=doc_id))
    cells = [SimpleNamespace(**cell) for cell in build_cell_rows(table, table_id=table_id)]
    session = SimpleNamespace(
        scalars=AsyncMock(
            side_effect=[
                SimpleNamespace(all=lambda: [record]),
                SimpleNamespace(all=lambda: cells),
            ]
        )
    )
    restored = (await _load_note_tables(session, doc_id, {35}))[35]
    value, reason = qualify_note(restored, 14, 4)
    assert reason is None and value is not None and value.value == Decimal("20719")


@pytest.fixture(scope="module")
def later_development():
    files = [
        "backend/var/samples/html/tsla-10k.htm",
        "backend/var/samples/p3-public-source-completion-v1/orcl-2024.htm",
    ]
    return {p: parse_html_filing((ROOT / p).read_bytes()) for p in files}


@pytest.mark.parametrize("index", range(14))
def test_tesla_and_oracle_exposed_positives(later_development, index):
    base = ROOT / "docs/implementation/2026-10-31-other-generalization-evidence"
    refs = [
        ref
        for batch in ("a1", "a2")
        for ref in json.loads((base / batch / "independent-expected.json").read_bytes())[
            "references"
        ]
        if ref["expected_qualified"] and ref["source"] in later_development
    ]
    ref = refs[index]
    table = next(
        t for t in later_development[ref["source"]].tables if t.ordinal == ref["table_ordinal"]
    )
    value, reason = qualify_note(table, ref["row"], ref["col"])
    assert reason is None and value is not None
    assert value.value == Decimal(ref["value"])
    assert value.metric_code == ref["metric_code"]
    assert value.period_end.isoformat() == ref["period_end"]
    assert (value.period_start.isoformat() if value.period_start else None) == ref["period_start"]


@pytest.mark.parametrize("change", ["missing_intro", "other_topic", "subtotal", "unknown_ordinal"])
def test_total_requires_local_topic_and_terminal_amount(later_development, change):
    parsed = later_development["backend/var/samples/html/tsla-10k.htm"]
    table = copy.deepcopy(next(t for t in parsed.tables if t.ordinal == 43))
    scope = table.inline_source_evidence.scope_context
    if change == "missing_intro":
        scope["blocks"] = []
    elif change == "other_topic":
        for block in scope["blocks"]:
            if block["text"]:
                block["text"] = "Debt maturities"
    elif change == "subtotal":
        table.grid.append(["Other", "", "", "", "1"])
    else:
        table.ordinal = -999
    assert qualify_note(table, 6, 4)[0] is None


@pytest.fixture(scope="module")
def a4_cases():
    folder = ROOT / "docs/implementation/2026-10-31-other-generalization-evidence/a4"
    refs = json.loads((folder / "independent-expected.json").read_bytes())["references"]
    parsed = {
        source: parse_html_filing((ROOT / source).read_bytes())
        for source in {r["source"] for r in refs}
    }
    return refs, parsed


@pytest.mark.parametrize("index", range(38))
def test_a3_exposed_cases_and_corrected_presentation_sign(a4_cases, index):
    refs, parsed = a4_cases
    ref = refs[index]
    table = next(t for t in parsed[ref["source"]].tables if t.ordinal == ref["table_ordinal"])
    value, reason = qualify_note(table, ref["row"], ref["col"])
    if not ref["expected_qualified"]:
        assert value is None
        if "correction" in ref:
            assert reason == "value_mismatch"
        return
    assert reason is None and value is not None
    assert value.metric_code == ref["metric_code"]
    assert value.value == Decimal(ref["value"])
    assert value.period_end.isoformat() == ref["period_end"]
    assert (value.period_start.isoformat() if value.period_start else None) == ref["period_start"]
    assert (value.unit, value.scale, value.currency) == (ref["unit"], ref["scale"], ref["currency"])


@pytest.mark.parametrize("change", ["topic", "sum", "missing_deferred", "not_terminal"])
def test_unlabeled_tax_total_requires_topic_components_and_sum(a4_cases, change):
    _, parsed = a4_cases
    table = copy.deepcopy(
        next(t for t in parsed["backend/var/samples/html/baba-20f.htm"].tables if t.ordinal == 42)
    )
    if change == "topic":
        for block in table.inline_source_evidence.scope_context["blocks"]:
            block["text"] = "Debt maturity schedule"
    elif change == "sum":
        table.grid[5][3] = "1"
    elif change == "missing_deferred":
        table.grid[6][0] = "Other"
    else:
        table.grid.append(["Other", "", "", "1"])
    assert qualify_note(table, 7, 3)[0] is None


def test_net_carrying_value_needs_local_property_topic(a4_cases):
    _, parsed = a4_cases
    table = copy.deepcopy(
        next(
            t for t in parsed["backend/var/samples/html-new/jd-20f.htm"].tables if t.ordinal == 507
        )
    )
    for block in table.inline_source_evidence.scope_context["blocks"]:
        block["text"] = "Intangible assets, net"
    assert qualify_note(table, 15, 3)[0] is None

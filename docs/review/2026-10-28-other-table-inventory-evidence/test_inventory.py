"""使用本次已登记原件验证离线盘点及拒收边界。"""

from __future__ import annotations

import copy
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from scripts import other_table_inventory as inventory  # noqa: E402


@pytest.fixture(scope="module")
def plan():
    return inventory.read_json(inventory.DEFAULT_PLAN)


@pytest.fixture(scope="module")
def actual(plan):
    spec = plan["documents"][1]
    data = inventory.checked_bytes(spec["path"], spec["sha256"])
    parsed = inventory.parse_document(data, filename=spec["path"])
    native = inventory.NativeContexts()
    native.feed(inventory._decode_html(data)[0])
    native.close()
    regions = {
        (r.table_ordinal, r.row_idx, r.col_idx): r.quote
        for r in inventory.read_html_regions(data, source_sha256=spec["sha256"])
        if r.table_ordinal is not None
    }
    reference = {**spec["references"][0], "entity_key": spec["entity_key"]}
    table = next(t for t in parsed.tables if t.ordinal == reference["table_ordinal"])
    return reference, table, native, regions


def test_complete_inventory_requires_no_network(monkeypatch):
    def deny_network(*args, **kwargs):
        raise AssertionError("离线盘点不允许联网")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    result = inventory.build_inventory(inventory.DEFAULT_PLAN)
    assert result["summary"]["tables"] == result["summary"]["reviewed_tables"] == 259
    assert result["summary"]["other_tables"] == 243
    assert result["summary"]["reference_cells"] == 17
    assert result["summary"]["references_with_existing_same_value_candidate"] == 17
    assert sum(len(d["baseline_candidates"]) for d in result["documents"]) == 354
    for doc in result["documents"]:
        assert len([t for t in doc["tables"] if t["category"] == "primary_statement"]) == 3
        for ref in doc["references"]:
            assert all(
                c["table_ordinal"] != ref["table_ordinal"]
                for c in ref["existing_same_value_candidate_sources"]
            )


def test_wrong_source_hash_is_rejected(plan):
    spec = plan["documents"][0]
    with pytest.raises(ValueError, match="source_hash_mismatch"):
        inventory.checked_bytes(spec["path"], "0" * 64)


def test_outside_workspace_is_rejected():
    with pytest.raises(ValueError, match="source_outside_workspace"):
        inventory.checked_bytes("../outside.html", "0" * 64)


def test_missing_or_repeated_table_review_is_rejected(plan):
    groups = plan["documents"][1]["review_groups"]
    ordinals = set(range(66))
    with pytest.raises(ValueError, match="table_review_coverage_mismatch"):
        inventory.expand_reviews(groups[:-1], ordinals)
    with pytest.raises(ValueError, match="duplicate_table_review"):
        inventory.expand_reviews([*groups, groups[0]], ordinals)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("value", "999999", "reference_value_mismatch"),
        ("metric_code", "total_assets", "reference_metric_semantics_mismatch"),
        ("period_end", "2024-12-31", "reference_period_mismatch"),
        ("period_start", "2024-01-01", "reference_metric_period_type_mismatch"),
        ("entity_key", "789019", "reference_entity_or_scope_mismatch"),
        ("scale", 1000, "reference_unit_mismatch"),
        ("currency", "CNY", "reference_unit_mismatch"),
    ],
)
def test_reference_identity_or_value_tamper_is_rejected(actual, field, value, message):
    spec, table, native, regions = actual
    with pytest.raises(ValueError, match=message):
        inventory.check_reference({**spec, field: value}, table, native, regions)


def test_native_period_is_checked_independently(actual):
    spec, table, native, regions = actual
    native = copy.deepcopy(native)
    context_ref = table.cell_context_refs[(spec["row"], spec["col"])]
    native.contexts[context_ref]["instant"] = "2024-12-31"
    with pytest.raises(ValueError, match="reference_period_mismatch"):
        inventory.check_reference(spec, table, native, regions)


def test_native_dimension_is_checked_independently(actual):
    spec, table, native, regions = actual
    native = copy.deepcopy(native)
    context_ref = table.cell_context_refs[(spec["row"], spec["col"])]
    native.contexts[context_ref]["dimensions"] = ["SegmentMember"]
    with pytest.raises(ValueError, match="reference_entity_or_scope_mismatch"):
        inventory.check_reference(spec, table, native, regions)


def test_original_cell_is_checked_independently(actual):
    spec, table, native, regions = actual
    regions = {**regions, (table.ordinal, spec["row"], spec["col"]): "999999"}
    with pytest.raises(ValueError, match="reference_original_quote_mismatch"):
        inventory.check_reference(spec, table, native, regions)

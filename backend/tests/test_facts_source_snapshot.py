"""恢复必须保留源格键、覆盖格、期间和原始精度；拒绝篡改输入。"""

import copy
from datetime import date

import pytest

from app.facts.source_snapshot import freeze_source, restore_source, snapshot_digest
from app.ingest.models import BBox, Extractor, PageData, ParseResult, SourceKind, TableData


def actual_shape():
    table = TableData(
        grid=[["Year", "2026"], ["Revenue", "1,234"], [None, ""]],
        spans={(1, 0): (2, 1)},
        cell_bboxes={(1, 1): BBox(1, 2, 3, 4)},
        raw_overrides={(1, 1): "1,234"},
        cell_periods={(1, 1): ("2026-01-31", "2025-02-01")},
        invalid_period_columns={3},
        filing_period_end=date(2026, 1, 31),
        cell_currencies={(1, 1): "USD"},
        cell_dimensions={(1, 1): (("us-gaap:StatementClassOfStockAxis", "issuer:ClassAMember"),)},
    )
    return ParseResult(
        SourceKind.NATIVE_PDF, extractor=Extractor.PDF_TEXT, pages=[PageData(1, tables=[table])]
    )


def test_frozen_parse_round_trip_preserves_financial_source_identity():
    source = actual_shape()
    payload, digest = freeze_source(source)
    restored = restore_source(payload, digest)
    assert restored == source
    assert restored.tables[0].grid[2] == [None, ""]
    assert restored.tables[0].cell_periods[(1, 1)] == ("2026-01-31", "2025-02-01")
    assert isinstance(restored.source_kind, SourceKind)
    assert restored.tables[0].cell_dimensions == source.tables[0].cell_dimensions


def test_v2_requires_dimensions_field_and_v1_allows_only_that_legacy_default():
    payload, _ = freeze_source(actual_shape())
    assert payload["version"] == "facts-source-v3"

    def remove_dimensions(value):
        if isinstance(value, dict):
            if value.get("class") == "TableData":
                value["fields"].pop("cell_dimensions")
                value["fields"].pop("inline_source_evidence")
            for child in value.values():
                remove_dimensions(child)
        elif isinstance(value, list):
            for child in value:
                remove_dimensions(child)

    remove_dimensions(payload)
    with pytest.raises(ValueError, match="数据类版本"):
        restore_source(payload, snapshot_digest(payload))
    payload["version"] = "facts-source-v1"
    restored = restore_source(payload, snapshot_digest(payload))
    assert restored.tables[0].cell_dimensions == {}


def test_deterministic_snapshot_and_tamper_rejection():
    payload, digest = freeze_source(actual_shape())
    assert freeze_source(actual_shape())[1] == digest
    changed = copy.deepcopy(payload)
    changed["parsed"]["fields"]["warnings"].append("changed")
    with pytest.raises(ValueError, match="摘要"):
        restore_source(changed, digest)


def test_even_correct_hash_cannot_instantiate_arbitrary_class():
    payload, _ = freeze_source(actual_shape())
    payload["parsed"]["class"] = "DangerousObject"
    with pytest.raises(ValueError, match="数据类"):
        restore_source(payload, snapshot_digest(payload))

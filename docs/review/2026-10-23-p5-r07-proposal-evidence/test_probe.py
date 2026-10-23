"""以实际完整段落核对证据扫描器的拒绝边界，不测试尚未实施的产品方案。"""
# ruff: noqa: S101

import json
from pathlib import Path

import pytest
from probe import customer_mapping, numeric_inventory


def actual_rows():
    return json.loads((Path(__file__).parent / "table-census.json").read_bytes())


def test_all_actual_paragraph_numbers_covered():
    for row in actual_rows():
        assert numeric_inventory(row["paragraph"]["text"]) == row["numbers"]


def test_unexplained_added_number_rejected():
    text = actual_rows()[0]["paragraph"]["text"]
    with pytest.raises(ValueError, match="未覆盖数字"):
        numeric_inventory(text + " 123")


def test_removed_currency_marker_rejected():
    text = actual_rows()[0]["paragraph"]["text"]
    with pytest.raises(ValueError, match="未覆盖数字"):
        numeric_inventory(text.replace("$", "", 1))


def test_invalid_calendar_day_rejected():
    text = actual_rows()[0]["paragraph"]["text"]
    with pytest.raises(ValueError):
        numeric_inventory(text.replace("December 31", "December 32", 1))


def test_customer_overlap_conflict_rejected():
    rows = actual_rows()
    text = rows[0]["paragraph"]["text"]
    rows[0]["paragraph"]["text"] = text.replace("20.2", "20.3", 1)
    with pytest.raises(ValueError, match="重叠披露"):
        customer_mapping(rows)


def test_customer_qualifier_change_rejected():
    rows = actual_rows()
    rows[0]["paragraph"]["text"] = rows[0]["paragraph"]["text"].replace(
        "customer receivables", "vendor receivables", 1
    )
    with pytest.raises(ValueError, match="没有明确"):
        customer_mapping(rows)

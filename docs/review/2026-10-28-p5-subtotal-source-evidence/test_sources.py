"""真实EUR小计源格与跨版本、跨期间、币种及XBRL精度拒绝路径。"""

# ruff: noqa: S101
import copy
import gzip
import importlib.util
import json
import socket
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("subtotal_sources", BASE / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


@pytest.fixture(scope="module")
def parsed():
    receipt = build.load(BASE / "sap-2025-receipt.json")
    result = build.parsed_tables(gzip.decompress((BASE / "sap-2025.html.gz").read_bytes()))
    table = next(t for t in result[0] if t.ordinal == 187)
    return result, table, receipt


def test_all_source_cases_and_ledger_replay_without_network():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("禁止联网")):
        result = build.build()
    for name, value in result.items():
        actual = (BASE / name).read_text(encoding="utf-8")
        assert (actual if isinstance(value, str) else json.loads(actual)) == value


def test_same_period_different_report_versions_cannot_mix():
    cases = build.load(BASE / "cases.json")
    left = next(
        c for c in cases if c["source_key"] == "sap-2025" and c["period_end"] == "2024-12-31"
    )
    right = next(
        c for c in cases if c["source_key"] == "sap-2024" and c["period_end"] == "2024-12-31"
    )
    cells = copy.deepcopy(left["cells_total_current_noncurrent"])
    cells[1] = right["cells_total_current_noncurrent"][1]
    policy = build.EquationPolicy.model_validate_json(
        (build.ROOT / "docs/evaluation/p5/equation-policy-v1.json").read_bytes()
    )
    with pytest.raises(ValueError, match="原件拼接"):
        build.calculate(cells, policy)


def test_different_periods_cannot_mix():
    cells = copy.deepcopy(build.load(BASE / "cases.json")[0]["cells_total_current_noncurrent"])
    cells[1]["period_end"] = "2000-01-01"
    policy = build.EquationPolicy.model_validate_json(
        (build.ROOT / "docs/evaluation/p5/equation-policy-v1.json").read_bytes()
    )
    with pytest.raises(ValueError, match="时点"):
        build.calculate(cells, policy)


def test_wrong_currency_cell_rejected(parsed):
    data, table, receipt = copy.deepcopy(parsed)
    table.cell_currencies[(17, 4)] = "USD"
    with pytest.raises(ValueError, match="EUR百万"):
        build.cell(data, table, 17, 4, receipt)


def test_wrong_declared_precision_rejected(parsed):
    data, table, receipt = copy.deepcopy(parsed)
    loc = 17, 4
    key = (
        table.cell_context_refs[loc],
        table.cell_concepts[loc],
        build.parse_number(table.grid[17][4]),
    )
    data[2][key][0]["decimals"] = "0"
    with pytest.raises(ValueError, match="精度"):
        build.cell(data, table, 17, 4, receipt)


def test_dimensional_context_rejected(parsed):
    data, table, receipt = copy.deepcopy(parsed)
    context = table.cell_context_refs[(17, 4)]
    data[1][context] += (
        '<xbrldi:explicitMember dimension="BusinessSegmentsAxis">Segment</xbrldi:explicitMember>'
    )
    with pytest.raises(ValueError, match="合并上下文"):
        build.cell(data, table, 17, 4, receipt)


def test_rounding_gap_does_not_become_gold_or_new_tolerance():
    cases = build.load(BASE / "cases.json")
    gaps = [c for c in cases if not c["calculation"]["within_existing_relative_tolerance"]]
    assert len(gaps) == 1
    calc = gaps[0]["calculation"]
    assert abs(Decimal(calc["residual_eur"])) > Decimal(calc["existing_relative_tolerance_eur"])
    assert all(c["review_label"] is None and c["review_receipt"] is None for c in cases)
    assert all(c["runtime_snapshot"] is None for c in cases)
    assert len({c["dependency_group"] for c in cases}) == 1

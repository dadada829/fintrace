"""真实现金流的组成项、符号及期间边界。"""

# ruff: noqa: S101
import copy
import json
from pathlib import Path

import pytest
from scripts.p5_prepare_sap_cash_equations import calculate, main

BASE = Path(__file__).resolve().parent


def test_real_cash_source_replay():
    before = (BASE / "cases.json").read_bytes()
    main()
    assert (BASE / "cases.json").read_bytes() == before
    cases = json.loads(before)
    assert [c["calculation"]["residual_eur"] for c in cases] == [
        "1000000",
        "-1000000",
        "0",
        "0",
        "0",
        "-1000000",
    ]
    assert all(c["calculation"]["composition_receipt"] is None for c in cases)


def test_actual_missing_fx_and_wrong_opening_date_refused():
    case = json.loads((BASE / "cases.json").read_bytes())[0]
    with pytest.raises(ValueError, match="组成项"):
        calculate(case["cells"][:-1], case["period_end_start"])
    cells = copy.deepcopy(case["cells"])
    cells[1]["period_end_start"][0] = case["period_end_start"][1]
    with pytest.raises(ValueError, match="期间"):
        calculate(cells, case["period_end_start"])


def test_same_period_cross_version_refused():
    cases = json.loads((BASE / "cases.json").read_bytes())
    new = next(c for c in cases if c["case_id"] == "candidate:sap-2025:R05:2024-12-31")
    old = next(c for c in cases if c["case_id"] == "candidate:sap-2024:R05:2024-12-31")
    cells = copy.deepcopy(new["cells"])
    cells[2] = old["cells"][2]
    with pytest.raises(ValueError, match="拼接"):
        calculate(cells, new["period_end_start"])

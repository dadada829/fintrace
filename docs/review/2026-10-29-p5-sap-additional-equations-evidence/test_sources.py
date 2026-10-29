"""以真实源格验证符号及跨版本保护，不创建风险标签。"""

# ruff: noqa: S101
import copy
import json
from pathlib import Path

import pytest
from scripts.p5_prepare_sap_additional_equations import calculate, main

BASE = Path(__file__).resolve().parent


def test_frozen_source_replay():
    before = (BASE / "cases.json").read_bytes()
    main()
    assert (BASE / "cases.json").read_bytes() == before


def test_real_signed_cost_and_group_equity():
    cases = json.loads((BASE / "cases.json").read_bytes())
    for case in cases:
        assert case["human_review"] is None
        assert case["calculation"]["review_label"] is None
        if case["rule"] == "R04":
            cost = case["cells"][1]
            assert cost["displayed_value"].startswith("-")
            assert not cost["normalized_value"].startswith("-")
        else:
            assert case["cells"][2]["concept"] == "Equity"
    one = next(c for c in cases if c["case_id"] == "candidate:sap-2025:R01:2025-12-31")
    assert one["calculation"]["residual_eur"] == "1000000"


def test_cross_version_and_period_refused():
    cases = json.loads((BASE / "cases.json").read_bytes())
    one = next(c for c in cases if c["case_id"] == "candidate:sap-2025:R01:2024-12-31")
    other = next(c for c in cases if c["case_id"] == "candidate:sap-2024:R01:2024-12-31")
    mixed = copy.deepcopy(one["cells"])
    mixed[1] = other["cells"][1]
    with pytest.raises(ValueError, match="拼接"):
        calculate("R01", mixed)
    mixed = copy.deepcopy(one["cells"])
    mixed[1]["period_end_start"][0] = "2025-12-31"
    with pytest.raises(ValueError, match="拼接"):
        calculate("R01", mixed)

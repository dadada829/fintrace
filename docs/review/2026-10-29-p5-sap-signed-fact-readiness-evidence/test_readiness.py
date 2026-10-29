"""真实独立签收与抽取缺口不能互相替代。"""

# ruff: noqa: S101
import copy
import json
from pathlib import Path

import pytest
from scripts.p5_probe_sap_signed_fact_readiness import reviewed_cases
from scripts.p5_register_sap_r01_sources import check_value

BASE = Path(__file__).resolve().parent


def test_reviewed_scope_remains_sixteen():
    cases, decision, digest = reviewed_cases()
    assert len(cases) == len(decision["labels"]) == 16
    assert decision["actor"] == "user" and decision["development_only"]
    assert len(digest) == 64
    assert sum(row["cash_complete_components_accepted"] for row in decision["labels"]) == 6


def test_actual_probe_retains_twelve_blocked_views():
    result = json.loads((BASE / "result.json").read_bytes())
    assert result["views"] == 16 and result["views_with_native_candidates"] == 4
    assert result["source_cells"] == 66 and result["cells_with_native_candidates"] == 12
    blocked = [c for c in result["cases"] if not c["all_cells_have_unique_native_candidate"]]
    assert len(blocked) == 12
    assert {c["case_id"].split(":")[2] for c in blocked} == {"R04", "R05"}
    assert all(any(c["gaps"] for c in case["cells"]) for case in blocked)


def test_native_equity_value_and_wrong_metric_refused():
    result = json.loads((BASE / "result.json").read_bytes())
    cases, _, _ = reviewed_cases()
    case = next(c for c in cases if c["case_id"] == "candidate:sap-2025:R01:2025-12-31")
    actual = next(c for c in result["cases"] if c["case_id"] == case["case_id"])
    candidate = actual["cells"][2]["candidates"][0]
    check_value(candidate, case["cells"][2])
    wrong = copy.deepcopy(candidate)
    wrong["metric_code"] = "parent_equity"
    with pytest.raises(ValueError, match="指标"):
        check_value(wrong, case["cells"][2])

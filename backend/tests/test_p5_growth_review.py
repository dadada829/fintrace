"""真实 G 批的期间边界及提醒意见投射约束。"""

import copy
import json
from pathlib import Path

import pytest
from scripts.p5_apply_period_policy import updated_inputs
from scripts.p5_record_growth_review import check_record, disposition, sha

from app.diligence.contracts import AnalysisPeriod
from app.diligence.inputs import DiligenceInputs
from app.rules.engine import InputUnavailableError, Selection

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BASE = ROOT / "docs/review/2026-10-18-p5-development-expansion"
BATCH = PACKET / "batches/r06-growth-v1"
CASES = json.loads((BATCH / "cases.json").read_bytes())
RECORDS = {
    r["case_id"]: r for r in json.loads((PACKET / "reviews/round-007/review.json").read_bytes())
}
CANDIDATES = {
    c["case_id"]: c
    for c in map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines())
}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["display_id"])
def test_complete_annual_period_policy_matches_actual_g_cases(case):
    original = DiligenceInputs.model_validate_json(
        (BASE / "r05-admission-v1" / case["source_id"] / "inputs.json").read_bytes()
    )
    updated = updated_inputs(original)
    selection = Selection(updated, AnalysisPeriod.model_validate(case["period"]), [])
    if case["display_id"] == "G1":
        with pytest.raises(InputUnavailableError, match="天数差"):
            selection.previous()
    else:
        assert selection.previous().model_dump(mode="json") == case["prior_period"]
    assert updated.target == original.target
    assert updated.policy.divergence_threshold is None


def test_all_six_notice_judgments_are_preserved_without_inventing_four_rule_labels():
    assert len(RECORDS) == 6
    assert all(r["notice_judgment"] == "worthy_of_separate_notice" for r in RECORDS.values())
    assert {r["display_id"] for r in RECORDS.values() if r["review_label"] is True} == {"G2", "G4"}
    assert sum(r["review_label"] is None for r in RECORDS.values()) == 4


@pytest.mark.parametrize(
    "case", [c for c in CASES if disposition(c)], ids=lambda c: c["display_id"]
)
def test_period_or_direction_exclusion_cannot_be_promoted_to_rule_gold(case):
    record = copy.deepcopy(RECORDS[case["case_id"]])
    record["review_label"] = True
    with pytest.raises(ValueError, match="适用范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )


@pytest.mark.parametrize("key", ["aapl-2025", "msft-2025", "amzn-2025"])
def test_diagnostic_zero_threshold_never_enters_runtime_input(key):
    inputs = DiligenceInputs.model_validate_json(
        (BASE / "period-policy-v1" / key / "inputs.json").read_bytes()
    )
    assert inputs.policy.max_period_day_difference == 1
    assert inputs.policy.divergence_threshold is None

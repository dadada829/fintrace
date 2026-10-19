"""部分商誉复核的真实记录及范围扩大拒绝路径。"""

import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest
from scripts.p5_record_goodwill_review import check_record, sha

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "docs/evaluation/p5/development-expansion-v3"
BATCH = PACKET / "batches/r09-goodwill-v1"
CASES = json.loads((BATCH / "cases.json").read_bytes())
RECORDS = [
    record
    for name in ("round-008", "round-009", "round-010", "round-011", "round-012")
    for record in json.loads((PACKET / "reviews" / name / "review.json").read_bytes())
]
CANDIDATES = {
    c["case_id"]: c
    for c in map(json.loads, (PACKET / "candidates.jsonl").read_bytes().splitlines())
}


@pytest.mark.parametrize("record", RECORDS, ids=lambda r: r["display_id"])
def test_actual_goodwill_reviews_match_frozen_evidence(record):
    case = next(c for c in CASES if c["case_id"] == record["case_id"])
    assert (
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )
        is None
    )


def test_h3_cannot_reuse_h1_approval():
    case = CASES[2]
    record = copy.deepcopy(RECORDS[0])
    with pytest.raises(ValueError, match="复核范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )


def test_partial_reply_cannot_expand_to_all_ten_cases():
    record = copy.deepcopy(RECORDS[0])
    record["reviewed_batch_case_ids"] = [c["case_id"] for c in CASES]
    case = CASES[0]
    with pytest.raises(ValueError, match="复核范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )


def test_h5_cannot_reuse_h3_approval():
    case = CASES[4]
    record = copy.deepcopy(next(r for r in RECORDS if r["display_id"] == "H3"))
    with pytest.raises(ValueError, match="复核范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )


def test_current_constraints_include_all_ten_reviewed_positives():
    constraints = json.loads(
        (PACKET / "reviews/round-012/calibration-constraints.json").read_bytes()
    )
    reviewed = {r["case_id"] for r in RECORDS}
    assert constraints["reviewed_positive_cases"] == len(reviewed) == 10
    assert constraints["reviewed_negative_cases"] == 0
    assert Decimal(constraints["threshold_maximum_exclusive"]) == min(
        Decimal(c["goodwill_to_equity"]) for c in CASES if c["case_id"] in reviewed
    )
    assert constraints["runtime_threshold"] is None
    assert constraints["threshold_calibrated"] is False


def test_h7_cannot_reuse_h5_approval():
    case = CASES[6]
    record = copy.deepcopy(next(r for r in RECORDS if r["display_id"] == "H5"))
    with pytest.raises(ValueError, match="复核范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )


def test_h9_cannot_reuse_h7_approval():
    case = CASES[8]
    record = copy.deepcopy(next(r for r in RECORDS if r["display_id"] == "H7"))
    with pytest.raises(ValueError, match="复核范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )


def test_h1_cannot_reuse_h9_approval():
    case = CASES[0]
    record = copy.deepcopy(next(r for r in RECORDS if r["display_id"] == "H9"))
    with pytest.raises(ValueError, match="复核范围"):
        check_record(
            record, case, CANDIDATES[case["case_id"]], sha((BATCH / "manifest.json").read_bytes())
        )

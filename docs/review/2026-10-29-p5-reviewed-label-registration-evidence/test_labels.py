"""已签收开发标签的历史保持、来源及重叠约束。"""

# ruff: noqa: S101
import json
from pathlib import Path

from app.diligence.evaluation import RuleGold

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]


def test_old_labels_unchanged_and_new_labels_have_actual_independent_review():
    previous = json.loads(
        (
            ROOT
            / "docs/review/2026-10-25-p5-turnover-review-evidence/combined-development-gold.json"
        ).read_bytes()
    )
    actual = json.loads((BASE / "combined-development-gold.json").read_bytes())
    assert actual[:74] == previous
    assert len(actual) == 83 and len({x["case_id"] for x in actual}) == 83
    for row in actual[74:]:
        value = RuleGold.model_validate(row)
        assert value.review_actor == "user" and value.annotation_actor != value.review_actor
    assert sum(x["triggered"] for x in actual) == 38


def test_overlapping_sap_views_do_not_claim_independent_cases_or_repair_old_lottery():
    summary = json.loads((BASE / "summary.json").read_bytes())
    bindings = json.loads((BASE / "runtime-label-bindings.json").read_bytes())
    sap = [b for b in bindings if b["case_id"].startswith("candidate:sap-")]
    assert len(sap) == 8 and len({b["event_key"] for b in sap}) == 6
    assert len({b["dependency_group"] for b in bindings}) == 2
    assert summary["independent_new_issuers"] == 0
    assert not summary["formal_independent_sample_gate_passed"]
    assert not summary["legacy_dataset_roles_promoted"]
    assert bindings[-1]["old_image_case_replaced"] is False

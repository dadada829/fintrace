"""实际意见逐命题绑定及批准范围拒绝检查。"""
# ruff: noqa: S101

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bind_review import (
    BASE,
    PREP,
    checked_inputs,
    control_detail,
    load,
    receipts,
    successor,
    validate_decision,
)


def test_actual_answer_is_one_event_with_four_specific_propositions():
    checked_inputs()
    decision = load(BASE / "decision.json")
    reviews = receipts(decision)
    assert reviews == load(BASE / "proposition-reviews.json")
    assert decision["decision_events"] == 1
    assert [r["proposition_id"] for r in reviews] == ["O1", "O2", "C1", "C2"]
    assert len({r["shared_decision_sha256"] for r in reviews}) == 1
    assert all(
        r["review_basis"] == "已核对原文" and not r["runtime_review_receipt"] for r in reviews
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("actor", "assistant"),
        ("answer_exact", "可接受 只根据摘要"),
        ("question_reference", "unrelated-question"),
        ("applies_to_proposition_ids", ["O1", "O2", "C1", "C2", "RBRK"]),
        ("economic_groups_approved", True),
        ("new_gold", 1),
    ],
)
def test_forged_or_expanded_decision_is_rejected(field, value):
    decision = copy.deepcopy(load(BASE / "decision.json"))
    decision[field] = value
    with pytest.raises(ValueError):
        validate_decision(decision)


def test_only_reviewed_business_cost_gaps_close_without_promoting_full_profiles():
    old = load(PREP / "profile-dossiers.json")
    new = successor(receipts(load(BASE / "decision.json")))
    assert new == load(BASE / "profile-dossiers.json")
    for before, after in zip(old, new, strict=True):
        assert before["candidate_profile_fields"] == after["candidate_profile_fields"]
        assert before["control_source_claims"] == after["control_source_claims"]
        assert before["size_assignment"] == after["size_assignment"]
        assert after["runtime_profile"] is None and after["profile_receipt"] is None
        assert not after["economic_group_verified"] and not after["business_peer_admitted"]
        assert "ultimate_control_group_not_verified" in after["blocking_reasons"]
        if after["ticker"] in {"S", "RBRK"}:
            assert before["blocking_reasons"] == after["blocking_reasons"]
            assert not after["independent_business_cost_propositions_reviewed"]
        else:
            assert (
                "cross_category_and_service_cost_mapping_not_reviewed"
                not in after["blocking_reasons"]
            )
            assert (
                "independent_business_cost_profile_review_missing" not in after["blocking_reasons"]
            )
            assert after["independent_business_cost_propositions_reviewed"]


@pytest.mark.parametrize("mutation", ["missing", "changed_judgment"])
def test_receipt_set_cannot_be_silently_changed(mutation):
    reviews = receipts(load(BASE / "decision.json"))
    if mutation == "missing":
        reviews.pop()
    else:
        reviews[0]["judgment"] = "不可接受"
    with pytest.raises(ValueError, match="完整命题"):
        successor(reviews)


def test_control_trust_limit_stays_separate_from_human_business_review():
    detail = control_detail()
    assert detail == load(BASE / "control-detail.json")
    assert detail["ownership_table_as_of"] == "2026-04-01"
    assert detail["economic_group"] is None
    assert not detail["human_control_review"] and not detail["ultimate_control_verified"]
    assert "128,247" in detail["finding"]

"""真实用户 P 批答复只能产生六条绑定原件的补充独立标签。"""

import copy
import json
import socket
from unittest.mock import patch

import pytest
from scripts import p5_record_positive_audit_review as review

from app.diligence.evaluation import RuleGold


@pytest.fixture(scope="module")
def payloads():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("unexpected TCP")):
        return review.build_payloads()


def test_actual_user_answer_and_six_independent_gold_labels_replay(payloads):
    assert all((review.OUT / name).read_bytes() == raw for name, raw in payloads.items())
    receipt = json.loads(payloads["review.json"])
    assert receipt["answer_verbatim"] == "一致 需要单独提醒"
    assert receipt["question_call_id"] == "call_53bedb4625cb44a9830d6b33f504d72b"
    assert receipt["reviewer_additional_reason"] is None
    added = json.loads(payloads["development-gold.json"])
    assert len(added) == 6
    for value in added:
        gold = RuleGold.model_validate(value)
        assert gold.review_actor == "user" and gold.annotation_actor != gold.review_actor
        assert gold.triggered and gold.rule_code == "R11"
        assert gold.review_receipt_sha256 == review.sha(payloads["review.json"])
    assert len({g["doc_id"] for g in added}) == 6  # 图片不另计两个案例。


@pytest.mark.parametrize(
    "changed", ["actor", "scope", "answer", "source", "question", "call", "reason", "cards"]
)
def test_user_review_cannot_be_reassigned_expanded_or_detached(changed, payloads):
    receipt = json.loads(payloads["review.json"])
    cases = json.loads((review.preparation.OUT / "cases.json").read_bytes())
    if changed == "actor":
        receipt["review_actor"] = "codex"
    elif changed == "scope":
        receipt["reviewed_display_ids"].append("P7")
    elif changed == "answer":
        receipt["answer_verbatim"] = "尚未核对"
    elif changed == "source":
        receipt["case_bindings"][0]["source_sha256"] = "0" * 64
    elif changed == "question":
        receipt["question_verbatim"] = "确认全部候选"
    elif changed == "call":
        receipt["question_call_id"] = (
            review.preparation.timing.CALL_ID
            if hasattr(review.preparation.timing, "CALL_ID")
            else "different-question"
        )
    elif changed == "reason":
        receipt["reviewer_additional_reason"] = "助手代写的理由"
    else:
        receipt["review_cards_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="用户原答复"):
        review.verify_receipt(receipt, cases, review.frozen_files(review.preparation.OUT))


def test_combined_counts_keep_original_pool_and_supplemental_gold_separate(payloads):
    summary = json.loads(payloads["summary.json"])
    assert (
        summary["independent_gold_cases"],
        summary["positive_gold"],
        summary["negative_gold"],
    ) == (58, 20, 38)
    assert summary["independently_reviewed_cases"] == 62
    assert summary["original_packet"] == {
        "candidate_cases": 192,
        "independently_reviewed_cases": 56,
        "independent_gold_cases": 52,
        "pending_independent_review_cases": 136,
        "pending_independent_rule_labels": 140,
        "any_review_record_cases": 78,
    }
    assert summary["supplemental_independent_gold_cases"] == 6
    assert summary["runtime_disclosures_admitted"] == 0


def test_r11_count_quota_does_not_close_rule_acceptance_or_select_numeric_thresholds(payloads):
    readiness = json.loads(payloads["threshold-readiness.json"])
    r11 = next(r for r in readiness["rules"] if r["rule_code"] == "R11")
    assert (r11["positive"], r11["negative"]) == (6, 5)
    assert r11["label_quota_ready"]
    assert readiness["rules_meeting_label_quota"] == 1
    assert (readiness["positive_quota_gap"], readiness["negative_quota_gap"]) == (46, 34)
    assert readiness["label_quota_ready_is_not_rule_acceptance"]
    assert not readiness["threshold_selected"]
    assert all(
        v is None for p in readiness["current_target_policies"] for v in p["thresholds"].values()
    )


def test_duplicate_source_cannot_increase_quota_by_changing_case_identity(payloads):
    added = json.loads(payloads["development-gold.json"])
    repeated = copy.deepcopy(added[0])
    repeated["case_id"] += ":second-label"
    base = review.preparation.timing.negatives.events.label_readiness()
    original = json.loads(payloads["combined-development-gold.json"])[:-6]
    with pytest.raises(ValueError, match="同一来源"):
        review.current_readiness(base, [added[0], repeated], original)


def test_image_visual_transcription_retains_actual_annotation_actor(payloads):
    receipt = json.loads(payloads["review.json"])
    image_binding = receipt["case_bindings"][5]
    assert len(image_binding["image_sha256"]) == 2
    transcript = json.loads(
        (review.preparation.OUT / "lottery-visual-transcription.json").read_bytes()
    )
    assert transcript["actor"] == "codex" and not transcript["independent_verification"]
    assert receipt["review_actor"] == "user"

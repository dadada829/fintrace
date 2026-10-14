"""真实 37 条批准收据、旧五条合并和当前语料前提的拒绝回归。"""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts import p3_public_negative_reviews as reviews
from scripts.p3_public_negatives import PROPOSALS, ROOT, load_semantic_review

PREVIOUS = ROOT / "docs/review/2026-10-11-p3-five-negative-semantic-evidence"


def proposals():
    return json.loads(PROPOSALS.read_bytes())["proposals"]


def remaining():
    return reviews.load_remaining_review(reviews.REMAINING_REVIEW, proposals())


def test_actual_37_owner_approvals_complete_all_42_without_relabeling():
    rows = proposals()
    previous = load_semantic_review(PREVIOUS, rows)
    current = remaining()
    merged = reviews.combine_reviews(previous, current, rows)
    assert len(current) == 37
    assert len(merged) == 42
    assert not previous.keys() & current.keys()
    for row in rows:
        key = row["control"]["control_id"]
        if key in current:
            assert (
                current[key]["review_expected_sufficiency"]
                == row["control"]["expected_sufficiency"]
            )
    assert reviews.load_remaining_review(None, rows) == {}
    assert reviews.combine_reviews(previous, {}, rows) == previous


@pytest.mark.parametrize(
    "field", ["reviewer_role", "actual_user_response", "package_sha256", "controls"]
)
def test_rehashed_receipt_copy_cannot_forge_owner_approval(tmp_path, field):
    packet = tmp_path / "copy"
    shutil.copytree(reviews.REMAINING_REVIEW, packet)
    path = packet / "owner-approval.json"
    data = json.loads(path.read_bytes())
    if field == "controls":
        data[field].pop(next(iter(data[field])))
    else:
        data[field] = "unauthorized"
    path.write_text(json.dumps(data), encoding="utf-8")
    index_path = packet / "combined-review-index.json"
    index = json.loads(index_path.read_bytes())
    index["new_owner_approval_sha256"] = reviews.content_sha256(path.read_bytes())
    index_path.write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ValueError, match="owner_receipt_drift"):
        reviews.load_remaining_review(packet, proposals())


@pytest.mark.parametrize("field", ["query", "expected_sufficiency", "source_sha256", "seeds"])
def test_changed_question_label_source_or_seeds_cannot_reuse_approval(field):
    rows = proposals()
    key = next(iter(remaining()))
    row = next(p for p in rows if p["control"]["control_id"] == key)
    if field == "source_sha256":
        row["precondition"][field] = "0" * 64
    elif field == "seeds":
        row["precondition"]["seed_case_ids"] = list(reversed(row["precondition"]["seed_case_ids"]))
    else:
        row["control"][field] = "changed"
    with pytest.raises(ValueError, match="control_or_source_drift"):
        reviews.load_remaining_review(reviews.REMAINING_REVIEW, rows)


def test_duplicate_proposal_cannot_hide_a_reviewed_control():
    rows = proposals()
    rows.append(copy.deepcopy(rows[0]))
    with pytest.raises(ValueError, match="controls_incomplete"):
        reviews.load_remaining_review(reviews.REMAINING_REVIEW, rows)


@pytest.mark.parametrize("filename", ["review-request.json", "controls-and-preconditions.json"])
def test_changed_frozen_review_packet_is_rejected(tmp_path, monkeypatch, filename):
    packet = tmp_path / "draft"
    shutil.copytree(reviews.REVIEW_PACKET, packet)
    path = packet / filename
    path.write_bytes(path.read_bytes() + b" ")
    monkeypatch.setattr(reviews, "REVIEW_PACKET", packet)
    with pytest.raises(ValueError, match=r"review_(request|package)_drift"):
        remaining()


@pytest.mark.parametrize("fault", ["missing_previous", "overlap", "receipt"])
def test_combination_rejects_missing_overlapping_or_changed_old_receipt(fault):
    rows = proposals()
    previous = load_semantic_review(PREVIOUS, rows)
    current = remaining()
    if fault == "missing_previous":
        previous = {}
    elif fault == "overlap":
        previous[next(iter(current))] = previous.pop(next(iter(previous)))
    else:
        previous[next(iter(previous))]["review_receipt_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="combined_review_incomplete_or_drifted"):
        reviews.combine_reviews(previous, current, rows)


@pytest.mark.parametrize(
    "category",
    [
        "ambiguous",
        "incomparable_period",
        "missing_fact",
        "no_evidence",
        "unknown_metric",
        "unknown_unit",
        "zero_denominator",
    ],
)
def test_current_corpus_must_match_real_reviewed_precondition(category):
    rows = proposals()
    approved = remaining()
    key = next(
        p["control"]["control_id"]
        for p in rows
        if p["control"]["category"] == category and p["control"]["control_id"] in approved
    )
    review = approved[key]
    args = {
        "source_sha": review["source_sha256"],
        "corpus_sha": review["approved_corpus_sha256"],
        "passed": True,
        "details": copy.deepcopy(review["approved_predicate"]),
    }
    reviews.verify_current_review(review, **args)
    for field, value in (
        ("source_sha", "0" * 64),
        ("corpus_sha", "0" * 64),
        ("passed", False),
        ("details", {}),
    ):
        changed = {**args, field: value}
        with pytest.raises(ValueError, match="current_corpus_or_predicate_drift"):
            reviews.verify_current_review(review, **changed)

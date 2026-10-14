"""真实补充批准、评分出口选择、交付分值及原件范围拒绝回归。"""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.p3_calibration_inputs import (
    APPROVAL,
    ELIGIBILITY_APPROVAL,
    ELIGIBILITY_PACKET,
    PACKET,
    load_eligibility_supplement,
    load_supplement,
)
from scripts.p3_public_calibration_probe import (
    calibration_score,
    delivered_score,
    injected_lexical_outage,
    scoring_profile,
)

from app.api.routers.retrieve import RetrievalDeps


def test_actual_12_controls_bind_the_current_owner_response_and_frozen_packet():
    rows = load_supplement()
    assert len(rows) == 12
    assert sum(r["control"]["split"] == "train" for r in rows) == 11
    assert sum(r["control"]["split"] == "dev" for r in rows) == 1
    assert all(r["control"]["expected_sufficiency"] == "insufficient" for r in rows)


def test_actual_new_six_approvals_are_distinct_and_have_fixed_public_splits():
    rows = load_eligibility_supplement()
    assert len(rows) == 6
    assert sum(r["control"]["split"] == "train" for r in rows) == 3
    assert sum(r["control"]["split"] == "dev" for r in rows) == 3
    assert all(r["control"]["expected_sufficiency"] == "insufficient" for r in rows)
    previous = {r["control"]["control_id"] for r in load_supplement()}
    assert not previous & {r["control"]["control_id"] for r in rows}


@pytest.mark.parametrize("target", ["receipt", "original", "request"])
def test_changed_new_six_approvals_or_frozen_packet_is_rejected(tmp_path, target):
    shutil.copytree(ELIGIBILITY_PACKET, tmp_path / "packet")
    shutil.copytree(ELIGIBILITY_APPROVAL, tmp_path / "approval")
    paths = {
        "receipt": tmp_path / "approval/owner-approval.json",
        "original": tmp_path / "packet/controls-and-original-contexts.json",
        "request": tmp_path / "packet/review-request.json",
    }
    path = paths[target]
    data = json.loads(path.read_bytes())
    if target == "receipt":
        data["actual_user_response"] = "not_approved"
    elif target == "original":
        data[0]["control"]["query"] = "changed"
    else:
        data["package_sha256"] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=r"review_drift|original_packet_drift"):
        load_eligibility_supplement(tmp_path / "packet", tmp_path / "approval")


def test_previous_twelve_approvals_cannot_authorize_new_six_questions():
    with pytest.raises(ValueError, match="review_drift"):
        load_eligibility_supplement(ELIGIBILITY_PACKET, APPROVAL)


@pytest.mark.parametrize("target", ["receipt", "original", "request"])
def test_changed_new_approval_or_original_packet_is_rejected(tmp_path, target):
    shutil.copytree(PACKET, tmp_path / "packet")
    shutil.copytree(APPROVAL, tmp_path / "approval")
    paths = {
        "receipt": tmp_path / "approval/owner-approval.json",
        "original": tmp_path / "packet/controls-and-original-contexts.json",
        "request": tmp_path / "packet/review-request.json",
    }
    path = paths[target]
    data = json.loads(path.read_bytes())
    if target == "receipt":
        data["actual_user_response"] = "not_approved"
    elif target == "original":
        data[0]["control"]["query"] = "changed"
    else:
        data["package_sha256"] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=r"review_drift|original_packet_drift"):
        load_supplement(tmp_path / "packet", tmp_path / "approval")


def test_profile_settings_are_local_and_lexical_outage_is_restored():
    from app.rag import fanout

    base = RetrievalDeps(object(), object(), object(), object())
    original = fanout.retrieve_lexical_channel
    with scoring_profile(base, "rrf") as actual:
        assert actual.rerank is None and actual.embedding is base.embedding
    with scoring_profile(base, "lexical") as actual:
        assert actual.rerank is actual.embedding is None
    with scoring_profile(base, "vector") as actual:
        assert actual.embedding is base.embedding
        assert fanout.retrieve_lexical_channel is injected_lexical_outage
    assert fanout.retrieve_lexical_channel is original
    assert base.rerank is not None and base.embedding is not None


def test_delivered_score_matches_vector_distance_and_lexical_score_directions():
    bundle = {
        "items": [
            {
                "source_type": "narrative",
                "rerank_score": 0.8,
                "rrf_score": 0.03,
                "channel_scores": {
                    "narrative_lexical": 0.2,
                    "table_lexical": 0.4,
                    "narrative_vector": 0.1,
                    "table_vector": 0.3,
                },
            }
        ]
    }
    assert delivered_score(bundle, "rerank") == 0.8
    assert delivered_score(bundle, "rrf") == 0.03
    assert delivered_score(bundle, "lexical") == 0.4
    assert delivered_score(bundle, "vector") == 0.1
    empty = copy.deepcopy(bundle)
    empty["items"][0]["source_type"] = "fact"
    assert delivered_score(empty, "vector") is None


def test_high_relevance_of_ambiguous_numeric_cell_is_not_a_calibration_score():
    bundle = {
        "intent": "fact_query",
        "route": "table_fallback",
        "requirements": [{"kind": "numeric_value", "satisfied": False}],
        "items": [
            {
                "source_type": "table",
                "table_kind": "row",
                "value_source_tier": None,
                "rerank_score": 0.9906291365623474,
            }
        ],
    }
    # 来自本次 Dev missing_fact-2 的分值与生产唯一答案格拒绝分支。
    assert delivered_score(bundle, "rerank") == 0.9906291365623474
    assert calibration_score(bundle, "rerank") is None


def test_numeric_requirement_uses_only_eligible_table_values():
    bundle = {
        "intent": "fact_query",
        "route": "table_fallback",
        "requirements": [{"kind": "numeric_value", "satisfied": False}],
        "items": [
            {"source_type": "narrative", "rerank_score": 0.99},
            {
                "source_type": "table",
                "table_kind": "row",
                "value_source_tier": "probabilistic_table",
                "rerank_score": 0.7,
            },
        ],
    }
    assert calibration_score(bundle, "rerank") == 0.7
    bundle["intent"] = "compute"
    assert calibration_score(bundle, "rerank") is None


def test_text_support_keeps_real_score_and_deterministic_fact_has_no_probability_score():
    bundle = {
        "intent": "text_query",
        "route": "text_retrieval",
        "requirements": [{"kind": "text_support", "satisfied": False}],
        "items": [{"source_type": "narrative", "rerank_score": 0.8}],
    }
    assert calibration_score(bundle, "rerank") == 0.8
    bundle.update(route="facts", requirements=[{"kind": "numeric_value", "satisfied": True}])
    assert calibration_score(bundle, "rerank") is None

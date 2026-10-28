"""真实签收输入上的资格撤销与篡改；变体不作新金融判断。"""

# ruff: noqa: S101 -- 独立pytest证据检查。
import json
from pathlib import Path

import pytest

from app.diligence.inputs import DiligenceInputs
from app.diligence.peers import compare_peers

BASE = Path(__file__).resolve().parent


def data():
    return json.loads((BASE / "inputs.json").read_bytes())


def test_exact_actual_user_decision_and_full_proposition():
    value = DiligenceInputs.model_validate(data())
    decision = json.loads((BASE / "user-decision.json").read_bytes())
    profile = value.target_profile
    assert decision["exact_answer"] == "签收CRWD完整候选，仅开发"
    assert profile.receipt.actor == "user" and profile.receipt.mode == "human_verified"
    assert (
        profile.proposition_sha256
        == decision["profile_proposition_sha256"]
        == profile.receipt.proposition_sha256
    )
    assert profile.evidence_bundle.sha256 in value.policy.qualification_hashes
    assert profile.receipt.sha256 in value.policy.qualification_hashes
    assert not any(str(value.target.snapshot.analysis.entity_id) in g for g in value.profile_gaps())


@pytest.mark.parametrize("kind", ["technical", "review"])
def test_either_qualification_revoked_rejects_target(kind):
    raw = data()
    original = DiligenceInputs.model_validate(raw)
    digest = (
        original.target_profile.evidence_bundle.sha256
        if kind == "technical"
        else original.target_profile.receipt.sha256
    )
    raw["policy"]["qualification_hashes"].remove(digest)
    value = DiligenceInputs.model_validate(raw)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert not result.values
    assert {x.reason for x in result.exclusions} == {"unqualified_target_profile"}


def test_changed_group_cannot_inherit_actual_human_review():
    raw = data()
    raw["target_profile"]["economic_group"] = "fault-injection-another-group"
    value = DiligenceInputs.model_validate(raw)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert {x.reason for x in result.exclusions} == {"unqualified_target_profile"}


def test_changed_source_date_cannot_inherit_actual_human_review():
    raw = data()
    raw["target_profile"]["evidence_bundle"]["sources"][0]["published_on"] = "2026-06-21"
    value = DiligenceInputs.model_validate(raw)
    assert (
        value.target_profile.proposition_sha256 != value.target_profile.receipt.proposition_sha256
    )
    assert value.target_profile.evidence_bundle.sha256 not in value.policy.qualification_hashes


def test_other_three_profiles_and_statistics_remain_unapproved():
    value = DiligenceInputs.model_validate(data())
    assert value.policy.peer_minimum is None and value.policy.peer_iqr_multiplier is None
    assert all(p.profile.receipt is None for p in value.peers)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert len(result.exclusions) == 3 and not result.values
    assert {x.reason for x in result.exclusions} == {"unqualified_peer_profile"}

"""双真实签收与真实财务来源的开发比较；不选统计参数或新增Gold。"""

# ruff: noqa: S101 -- 独立pytest证据检查。
import json
from pathlib import Path

from app.diligence.inputs import DiligenceInputs
from app.diligence.peers import compare_peers

BASE = Path(__file__).resolve().parent


def data():
    return json.loads((BASE / "inputs.json").read_bytes())


def test_two_actual_complete_human_reviews_and_one_native_peer_value():
    value = DiligenceInputs.model_validate(data())
    peer = next(p for p in value.peers if p.profile.evidence_bundle.issuer_key == "1660134")
    for profile in (value.target_profile, peer.profile):
        assert profile.receipt.mode == "human_verified" and profile.receipt.actor == "user"
        assert profile.receipt.proposition_sha256 == profile.proposition_sha256
        assert profile.receipt.sha256 in value.policy.qualification_hashes
        assert profile.evidence_bundle.sha256 in value.policy.qualification_hashes
    facts = {f.metric_code: f for f in peer.snapshot.snapshot.facts}
    expected = (
        facts["gross_profit"].value
        * facts["gross_profit"].scale
        / (facts["total_revenue"].value * facts["total_revenue"].scale)
    )
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert len(result.values) == 1 and result.values[0].value == expected
    assert result.reason == "policy_unconfigured" and result.q1 is None and result.q3 is None


def test_okta_review_does_not_replace_or_mutate_crwd_review():
    value = DiligenceInputs.model_validate(data())
    raw = (
        BASE.parent / "2026-10-29-p5-r10-crwd-profile-admission-evidence/review-receipt.json"
    ).read_bytes()
    assert value.target_profile.receipt.model_dump(mode="json") == json.loads(raw)
    answer = json.loads((BASE / "user-decision.json").read_bytes())
    assert answer["exact_answer"] == "签收Okta完整候选，仅开发"


def test_revoking_okta_review_removes_its_native_value():
    raw = data()
    before = DiligenceInputs.model_validate(raw)
    peer = next(p for p in before.peers if p.profile.evidence_bundle.issuer_key == "1660134")
    raw["policy"]["qualification_hashes"].remove(peer.profile.receipt.sha256)
    value = DiligenceInputs.model_validate(raw)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert not result.values and len(result.exclusions) == 3


def test_revoking_target_review_cannot_keep_qualified_peer_result():
    raw = data()
    before = DiligenceInputs.model_validate(raw)
    raw["policy"]["qualification_hashes"].remove(before.target_profile.receipt.sha256)
    value = DiligenceInputs.model_validate(raw)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert not result.values
    assert {r.reason for r in result.exclusions} == {"unqualified_target_profile"}


def test_wrong_fixture_revenue_role_is_still_detectable():
    raw = data()
    raw["policy"]["revenue_metric"] = "net_sales"
    value = DiligenceInputs.model_validate(raw)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert not result.values
    assert any(r.reason == "missing_or_ambiguous_metric" for r in result.exclusions)


def test_other_two_profiles_and_statistics_remain_unapproved():
    value = DiligenceInputs.model_validate(data())
    assert len(value.profile_gaps()) == 6
    assert value.policy.peer_minimum is None and value.policy.peer_iqr_multiplier is None
    assert all(
        p.profile.receipt is None
        for p in value.peers
        if p.profile.evidence_bundle.issuer_key != "1660134"
    )


def test_reverse_development_view_keeps_one_peer_without_new_independent_sample():
    raw = data()
    selected = next(
        p for p in raw["peers"] if p["profile"]["evidence_bundle"]["issuer_key"] == "1660134"
    )
    old = {"snapshot": raw["target"], "profile": raw["target_profile"]}
    raw.update(
        target=selected["snapshot"],
        target_profile=selected["profile"],
        peers=[old, *[p for p in raw["peers"] if p is not selected]],
    )
    value = DiligenceInputs.model_validate(raw)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert len(result.values) == 1 and result.reason == "policy_unconfigured"

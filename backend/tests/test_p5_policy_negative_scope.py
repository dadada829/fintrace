"""负例需要完整范围；真实反证、未来重大披露及不确定事项不能被静默排除。"""

import copy
import json
import socket
from unittest.mock import patch

import pytest
from scripts import p5_prepare_policy_negatives as negatives


@pytest.fixture(scope="module")
def payloads():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("unexpected TCP")):
        return negatives.build_payloads()


def test_predecision_scope_packet_replays_with_no_network_or_new_gold(payloads, monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **k: pytest.fail("unexpected TCP"))
    assert all((negatives.OUT / name).read_bytes() == raw for name, raw in payloads.items())
    summary = json.loads(payloads["summary.json"])
    assert (summary["negative_proposals"], summary["withheld"], summary["rejected_negative"]) == (
        2,
        3,
        1,
    )
    assert (summary["source_blocks_in_review_sections"], summary["document_blocks_scanned"]) == (
        780,
        8035,
    )
    assert summary["independent_gold_cases"] == 52 and summary["independent_gold_added"] == 0
    assert summary["new_sources"] == 0 and summary["supplemental_candidate_cases"] == 9


def test_scoped_overview_cannot_override_real_oracle_positive(payloads):
    caveats = json.loads(payloads["caveats.json"])
    oracle = caveats["oracle_positive_counterexample"]
    assert "no significant changes" in oracle["overview"]["text"]
    assert "$ 434 million" in oracle["actual_change"]["text"]
    assert not oracle["current_period_negative_allowed"]
    cases = json.loads(payloads["cases.json"])
    assert cases[5]["proposed_rule_label"] is None
    assert all(c["rule_gold_label"] is None and c["review_actor"] is None for c in cases)


def test_full_note_one_keeps_contiguous_blocks_and_next_section_boundary(payloads):
    for case in json.loads(payloads["cases.json"]):
        note = next(s for s in case["sections"] if s["kind"] == "note_1")
        assert [b["block_ordinal"] for b in note["blocks"]] == list(
            range(note["start"], note["end_exclusive"])
        )
        assert note["following_block"]["block_ordinal"] == note["end_exclusive"]
        assert not case["document_signal_scan"]["exhaustive_semantic_review"]


@pytest.mark.parametrize("current,unknown", [(True, False), (False, True), (True, True)])
def test_material_counterexample_or_unknown_scope_blocks_negative(current, unknown):
    with pytest.raises(ValueError, match="禁止提出负例"):
        negatives.proposed_label("negative_proposal", current_material=current, unresolved=unknown)


def test_adobe_changed_wording_and_future_unknowns_remain_withheld(payloads):
    rows = json.loads(payloads["cases.json"])
    assert [r["disposition"] for r in rows[2:5]] == ["withheld"] * 3
    caveats = json.loads(payloads["caveats.json"])
    adobe = caveats["adobe_useful_life_wording"]
    assert adobe["prior"]["text"] != adobe["current"]["text"]
    assert not adobe["actual_change_and_materiality_established"]
    assert not caveats["future_material_change_scope"]["whole_period_negative_allowed"]


def test_cannot_promote_each_blocked_source_by_changing_its_disposition(monkeypatch):
    profiles = copy.deepcopy(negatives.PROFILES)
    for profile in profiles[2:]:
        profile["disposition"] = "negative_proposal"
    monkeypatch.setattr(negatives, "PROFILES", profiles)
    with pytest.raises(ValueError, match="禁止提出负例"):
        negatives.build_payloads()

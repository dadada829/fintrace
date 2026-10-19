"""业务口径选择不能冒充逐案独立复核，宣布和生效来源共用事件依赖。"""

import json
import socket
from unittest.mock import patch

from scripts import p5_apply_policy_timing as timing


def test_policy_successor_replays_and_preserves_exact_user_answer():
    with patch.object(socket.socket, "connect", side_effect=AssertionError("unexpected TCP")):
        payloads = timing.build_payloads()
    assert all((timing.OUT / name).read_bytes() == raw for name, raw in payloads.items())
    decision = json.loads(payloads["decision.json"])
    assert decision["answer_verbatim"] == timing.ANSWER
    assert decision["actor"] == "user" and not decision["independent_case_review"]
    assert decision["individual_gold_labels_added"] == 0
    cases = json.loads(payloads["dispositions.json"])
    assert cases[4]["current_disposition"] == "future_positive_proposal"
    assert cases[4]["proposed_rule_label"] is True
    assert all(c["rule_gold_label"] is None and not c["runtime_input_admitted"] for c in cases)
    assert all(c["independent_review_actor"] is None for c in cases)
    summary = json.loads(payloads["summary.json"])
    assert (
        summary["negative_proposals"],
        summary["withheld"],
        summary["future_positive_proposals"],
    ) == (2, 2, 1)
    assert summary["independent_gold_cases"] == 52
    dependency = json.loads(payloads["event-dependencies.json"])[0]
    assert dependency["event_dependency_key"] == timing.EVENT
    assert dependency["additional_independent_event_count"] == 0
    assert dependency["announcement_view"]["measurement"] == "forecast"
    assert dependency["realized_view"]["measurement"] == "realized"
    readiness = json.loads(payloads["threshold-readiness.json"])
    assert readiness["rules_meeting_label_quota"] == 0 and not readiness["threshold_selected"]

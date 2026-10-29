"""核对真实发布产物、同业依据与独立统计缺口。"""

# ruff: noqa: S101 -- 独立pytest证据检查。
import json
from pathlib import Path

from app.diligence.analysis import analyze_diligence, render_diligence, verify_diligence
from app.diligence.inputs import DiligenceInputs
from app.diligence.peers import compare_peers

BASE = Path(__file__).resolve().parent


def read(name):
    return json.loads((BASE / name).read_bytes())


def test_actual_published_report_and_rendering_replay_same_signed_input():
    value = DiligenceInputs.model_validate(read("inputs.json"))
    result = read("workflow-result.json")
    actual = read("published-report.json")
    report = analyze_diligence(value)
    verify_diligence(report, value)
    assert value.sha256 == result["input_sha256"]
    assert actual["report"] == report.model_dump(mode="json")
    assert actual["markdown"] == render_diligence(report).markdown
    assert len(report.source_validation) == 12 and report.status == "degraded"


def test_persisted_peer_fact_references_match_native_comparison_without_statistics():
    value = DiligenceInputs.model_validate(read("inputs.json"))
    expected = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert read("persisted-peers.json")["comparisons"] == [expected.model_dump(mode="json")]
    assert len(expected.values) == 1 and len(expected.exclusions) == 2
    assert expected.reason == "policy_unconfigured" and expected.q1 is None and expected.q3 is None
    assert value.policy.peer_minimum is None and value.policy.peer_iqr_multiplier is None
    assert len(value.profile_gaps()) == 6


def test_all_eight_states_and_single_publication_have_no_supplier_cost():
    result = read("workflow-result.json")
    progress = read("progress.json")
    assert len(progress["states"]) == 8
    assert all(state["status"] == "passed" for state in progress["states"])
    assert result["publications"] == result["bindings"] == 1
    assert result["budget_ledger"] == result["supplier_receipts"] == result["model_calls"] == 0
    assert result["new_gold"] == 0

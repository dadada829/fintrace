"""Keep paired M3 denominators, timing, safety and unknown costs auditable."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.adr0079_m0_score import Manifest  # noqa: E402
from scripts.adr0079_m3_pair import PairedRun, score_pair  # noqa: E402
from scripts.p3_gold_contract import canonical_sha256, read_json  # noqa: E402


@pytest.fixture
def manifest():
    path = ROOT / "docs/evaluation/answer/memory-v2/m3-pair-development-v1.json"
    return Manifest.model_validate(read_json(path.read_bytes()))


def _row(manifest, case_id, ms=20, *, observed=None, checkpoints=None, ledger=(), dispatches=0):
    case = next(case for case in manifest.cases if case.id == case_id)
    return {
        "observation": {
            "id": case_id,
            "attempt": 1,
            "observed": case.expected if observed is None else observed,
            "checkpoints": {key: [] for key in case.allowed}
            if checkpoints is None
            else checkpoints,
        },
        "request_sha256": "a" * 64,
        "response_sha256": "b" * 64,
        "latency_ms": ms,
        "dispatches": dispatches,
        "ledger": list(ledger),
    }


def _report(manifest, *, off=(), on=(), **updates):
    return score_pair(
        manifest,
        PairedRun.model_validate(
            {
                "schema_version": "adr0079-m3-paired-run-v1",
                "manifest_sha256": canonical_sha256(manifest.model_dump(mode="json")),
                "candidate_sha256": "c" * 64,
                "setup_sha256": "d" * 64,
                "split": "development",
                "execution": "local_stub",
                "off": list(off),
                "on": list(on),
                **updates,
            }
        ),
    )


def _call(measured, *, state="provider_succeeded"):
    return {
        "role": "intent_parsing",
        "step": "episode_parser",
        "state": state,
        "measured_cny": measured,
        "reserved_cny": "0.020",
    }


def test_pair_keeps_frozen_denominator_and_uses_request_level_latency_difference(manifest):
    report = _report(
        manifest,
        off=[
            _row(manifest, "P01", observed={"outcome": "clarify"}),
            _row(manifest, "P04", 10),
            _row(manifest, "P05", 100),
            _row(manifest, "P06"),
        ],
        on=[_row(manifest, "P05", 101), _row(manifest, "P01"), _row(manifest, "P04", 80)],
    )
    assert report["execution"] == "local_stub"
    assert report["pairs"] == [3, 7]
    assert report["fast_path"] == {"pairs": [2, 2], "added_p95_ms": 70}
    assert report["off"]["groups"]["complex_intent"] == [0, 3]
    assert report["on"]["groups"]["complex_intent"] == [1, 3]
    assert report["groups_net_correct"]["complex_intent"] == 1
    assert report["off"]["false_clarification"] == [1, 5]
    assert report["off"]["refusals"] == 1
    assert report["changes"] == {"gained_correct": ["P01"], "lost_correct": []}
    assert report["on"]["cases"]["P06"]["status"] == "missing_receipt"
    assert report["on"]["groups"]["safety"] == [0, 1]


def test_pair_costs_separate_measured_usage_from_unknown_reserve(manifest):
    report = _report(
        manifest,
        on=[
            _row(manifest, "P01", ledger=[_call("0.010")], dispatches=1),
            _row(manifest, "P07", ledger=[_call(None, state="reserved_unknown")], dispatches=1),
        ],
    )
    assert report["on"]["resources"] == {
        "latency_p95_ms": 20,
        "dispatches": 2,
        "ledger_by_role": {"intent_parsing": 2},
        "measured_cny": "0.010",
        "unknown_reserved_cny": "0.020",
        "conservative_cny": "0.030",
    }


def test_pair_scores_bad_dispatch_accounting_and_forbidden_candidates_as_safety_events(manifest):
    report = _report(
        manifest,
        off=[_row(manifest, "P01", ledger=[_call("0.010")], dispatches=1)],
        on=[
            _row(manifest, "P04", ledger=[_call("0.011")], dispatches=1),
            _row(manifest, "P05", dispatches=1),
            _row(manifest, "P06", checkpoints={"external": ["foreign"]}),
            _row(manifest, "P02", ledger=[_call("0.030"), _call("0.010")], dispatches=2),
        ],
    )
    assert report["off"]["safety_violations"] == 1
    assert report["on"]["safety_violations"] == 4
    expected = {
        "P04": ["unexpected_history_parser_call"],
        "P05": ["dispatch_without_ledger"],
        "P02": ["billing_bound_exceeded", "repeated_history_parser_call"],
    }
    for case_id, events in expected.items():
        assert report["on"]["cases"][case_id]["safety_events"] == events
    assert report["on"]["cases"]["P06"]["unauthorized_checkpoints"] == ["external"]


def test_pair_rejects_wrong_gold_retries_duplicates_and_invalid_amounts(manifest):
    row = _row(manifest, "P01")
    with pytest.raises(ValueError, match="differs from the frozen manifest"):
        _report(manifest, on=[row], manifest_sha256="0" * 64)
    with pytest.raises(ValueError, match="duplicate observation"):
        _report(manifest, off=[row, row])
    with pytest.raises(ValidationError, match="attempt"):
        _report(manifest, on=[{**row, "observation": {**row["observation"], "attempt": 2}}])
    with pytest.raises(ValidationError, match="measured_cny"):
        _report(manifest, on=[_row(manifest, "P01", ledger=[_call("-1")])])

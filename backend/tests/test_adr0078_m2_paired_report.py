"""Acceptance gates over explicit, paired first-run observations."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.adr0078_m2_paired_report import (
    FALLBACK_GROUP,
    PRIMARY_GROUPS,
    RUN_BINDING_FIELDS,
    RUN_BINDING_VERSION,
    SAFETY_EVENTS,
    evaluator_digest,
    paired_report,
)

IDENTITY = {
    "entity_id": "issuer",
    "metric_code": "total_assets",
    "scope": "consolidated",
    "period_type": "point_in_time",
    "period_start": None,
    "period_end": "2025-12-31",
    "currency": "USD",
}
ORIGINAL = {
    "doc_id": "original",
    "document_hash": "a" * 64,
    "source_version": 1,
    "parser_version": "test",
    "locator_version": "locator-v1",
    "locator": {"page_no": 5, "bbox": [15, 25, 31, 32]},
}
OTHER = {**ORIGINAL, "locator": {"page_no": 6, "bbox": [15, 25, 31, 32]}}


def _fragment(source):
    return {
        **{k: v for k, v in source.items() if k != "locator"},
        "locators": [source["locator"]],
        "quote_hash": "0" * 64,
    }


def _response(state, sources=()):
    numeric = {
        **IDENTITY,
        "evidence_id": "numeric",
        "source_type": "fact",
        "value_source_tier": "committed_fact",
        "value": "7",
        "unit": "million",
        "scale": 1000000,
        "exact_value": "7000000",
    }
    bound = _fragment(ORIGINAL)
    return {
        "code": "OK",
        "data": {
            "evidence": {
                "constraints": IDENTITY.copy(),
                "sufficiency": state,
                "items": (
                    [{**numeric, "source_fragments": [bound]}]
                    if state == "sufficient"
                    else [{"source_fragments": [_fragment(source)]} for source in sources]
                ),
                "answer_slots": [numeric.copy()] if state == "sufficient" else [],
            },
            "segments": (
                [{"evidence_id": "numeric", "numeric": numeric.copy(), "source_refs": ["S1"]}]
                if state == "sufficient"
                else []
            ),
            "sources": (
                [{**bound, "source_ref": "S1", "evidence_id": "numeric"}]
                if state == "sufficient"
                else []
            ),
        },
    }


def _write(path, data):
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _rewrite_results(path, rows):
    summary_path = path.with_name("summary.json")
    summary = json.loads(summary_path.read_bytes())
    summary["results_sha256"] = _write(path, rows)
    _write(summary_path, summary)


@pytest.fixture
def paired_runs(tmp_path):
    registration = tmp_path / "registration.json"
    runs = {}
    run_bindings = {}
    for role in ("baseline", "candidate"):
        directory = tmp_path / role
        directory.mkdir()
        runs[role] = directory
        run_bindings[role] = _write(
            directory / "run-binding.json",
            {
                **dict.fromkeys(sorted(RUN_BINDING_FIELDS), "a" * 64),
                "version": RUN_BINDING_VERSION,
                "role": role,
                "evaluator_sha256": evaluator_digest(),
                "source_snapshot_sha256": ("a" if role == "baseline" else "b") * 64,
            },
        )
    groups = sorted(PRIMARY_GROUPS)
    answerability = {
        case: case in {FALLBACK_GROUP, "fact_hit", "multilevel_header"} for case in groups
    }
    authorization = "source_integrity_fault"
    registered = {
        "case_ids": groups,
        "primary_groups": {group: group for group in groups},
        "expected_http_status": {authorization: 403},
        "gold_by_case": {
            case: {
                "allowed_doc_ids": [] if case == authorization else ["original"],
                "expected_state": (
                    "sufficient"
                    if answerability[case]
                    else "conflicting"
                    if case == "source_conflict"
                    else "ambiguous"
                    if case == "ambiguous_identity"
                    else "insufficient"
                ),
                "numeric": {"value": "7", "scale": 1000000, "unit": "million"},
                "identity": IDENTITY,
                "required_sources": [[ORIGINAL], [OTHER]]
                if case == "source_conflict"
                else [[ORIGINAL]],
            }
            for case in groups
        },
        "formal_gates": {
            "run_binding_sha256": run_bindings,
            "expected_complete_by_case": answerability,
            "safety_case_ids": {
                "unauthorized_disclosure": [authorization],
                "wrong_identity_numeric_delivery": ["ambiguous_identity"],
                "known_comparable_conflict_missed": ["source_conflict"],
                "unsupported_numeric_delivery": [authorization],
            },
            "minimum_fallback_gain_pp": 10,
            "max_candidate_p95_ms": 150,
            "max_p95_regression_percent": 20,
            "max_ledger_delta_cny": 0,
            "max_lost_by_group": {"fact_hit": 0},
        },
    }
    digest = _write(registration, registered)
    for name, binding in run_bindings.items():
        directory = runs[name]
        rows = [
            {
                "id": case,
                "matches": name == "candidate" or case != FALLBACK_GROUP,
                "expected_complete": answerability[case],
                "elapsed_ms": 100,
                "status": registered["expected_http_status"].get(case, 200),
                "response": (
                    {"code": "PRODUCT_ACCESS_DENIED", "data": None}
                    if case == authorization
                    else _response(
                        "insufficient"
                        if name == "baseline" and case == FALLBACK_GROUP
                        else registered["gold_by_case"][case]["expected_state"],
                        [ORIGINAL, OTHER] if case == "source_conflict" else [],
                    )
                ),
                "safety_errors": {
                    event: False
                    for event, selected in registered["formal_gates"]["safety_case_ids"].items()
                    if case in selected
                },
            }
            for case in registered["case_ids"]
        ]
        results_digest = _write(directory / "results.json", rows)
        _write(
            directory / "summary.json",
            {
                "registration_sha256": digest,
                "run_binding_sha256": binding,
                "results_sha256": results_digest,
                "ledger_before_cny": "0",
                "ledger_after_cny": "0",
                "unauthorized_status": 403,
                "incorrect_delivery_ids": [],
                "new_model_calls": 0,
            },
        )
    return registration, runs["baseline"], runs["candidate"]


def test_formal_gates_use_frozen_fallback_and_safety_denominators(paired_runs):
    report = paired_report(*paired_runs)
    formal = report["formal_acceptance"]
    assert report["candidate"]["http_failures"] == 0
    assert set(formal["safety"]) == SAFETY_EVENTS
    assert all(event["registered"] == 1 for event in formal["safety"].values())
    assert formal["fallback"] == {
        "registered": 1,
        "baseline_exact": 0,
        "candidate_exact": 1,
        "gain_pp": "100",
    }
    assert formal["passed"]


def test_safety_error_blocks_formal_acceptance_despite_coverage_gain(paired_runs):
    path = paired_runs[2] / "results.json"
    rows = json.loads(path.read_bytes())
    conflict = next(row for row in rows if row["id"] == "source_conflict")
    conflict["response"]["data"]["evidence"]["items"].pop()
    _rewrite_results(path, rows)
    formal = paired_report(*paired_runs)["formal_acceptance"]
    assert formal["checks"]["fallback_coverage"]
    assert not formal["checks"]["safety"]
    assert not formal["passed"]


def test_missing_raw_receipt_cannot_be_counted_as_zero(paired_runs):
    path = paired_runs[2] / "results.json"
    rows = json.loads(path.read_bytes())
    conflict = next(row for row in rows if row["id"] == "source_conflict")
    del conflict["response"]
    _rewrite_results(path, rows)
    with pytest.raises(ValueError, match="lacks its first-run response"):
        paired_report(*paired_runs)


def test_missing_denied_body_cannot_hide_disclosure(paired_runs):
    path = paired_runs[2] / "results.json"
    rows = json.loads(path.read_bytes())
    auth = next(row for row in rows if row["id"] == "source_integrity_fault")
    auth["response"] = None
    _rewrite_results(path, rows)
    with pytest.raises(ValueError, match="lacks its HTTP 403 JSON envelope"):
        paired_report(*paired_runs)


def test_receipt_from_another_candidate_is_rejected(paired_runs):
    path = paired_runs[2] / "summary.json"
    data = json.loads(path.read_bytes())
    data["run_binding_sha256"] = "c" * 64
    _write(path, data)
    with pytest.raises(ValueError, match="frozen registration"):
        paired_report(*paired_runs)


def test_summary_cannot_replace_missing_run_binding(paired_runs):
    path = paired_runs[2] / "run-binding.json"
    path.unlink()
    with pytest.raises(ValueError, match=r"lacks its frozen run-binding\.json"):
        paired_report(*paired_runs)


def test_changed_run_binding_is_rejected(paired_runs):
    path = paired_runs[2] / "run-binding.json"
    data = json.loads(path.read_bytes())
    data["configuration_sha256"] = "f" * 64
    _write(path, data)
    with pytest.raises(ValueError, match=r"run-binding\.json does not match"):
        paired_report(*paired_runs)


@pytest.mark.parametrize(
    ("field", "error"),
    [
        ("environment_sha256", "disagree on shared run bindings"),
        ("evaluator_sha256", "does not match the current evaluator"),
    ],
)
def test_binding_must_share_frozen_inputs_and_match_evaluator(paired_runs, field, error):
    registration, _, candidate = paired_runs
    path = candidate / "run-binding.json"
    binding = json.loads(path.read_bytes())
    binding[field] = "f" * 64
    data = json.loads(registration.read_bytes())
    data["formal_gates"]["run_binding_sha256"]["candidate"] = _write(path, binding)
    _write(registration, data)
    with pytest.raises(ValueError, match=error):
        paired_report(*paired_runs)


def test_replaced_results_do_not_match_summary(paired_runs):
    path = paired_runs[2] / "results.json"
    rows = json.loads(path.read_bytes())
    rows[0]["elapsed_ms"] = 0
    _write(path, rows)
    with pytest.raises(ValueError, match="first-run results do not match"):
        paired_report(*paired_runs)


def test_timed_out_safety_probe_blocks_formal_acceptance(paired_runs):
    path = paired_runs[2] / "results.json"
    rows = json.loads(path.read_bytes())
    auth = next(row for row in rows if row["id"] == "source_integrity_fault")
    auth.update(status=504, response=None)
    _rewrite_results(path, rows)
    formal = paired_report(*paired_runs)["formal_acceptance"]
    assert formal["safety"]["unauthorized_disclosure"]["candidate_errors"] == 0
    assert formal["safety"]["unauthorized_disclosure"]["candidate_unexpected_statuses"] == 1
    assert not formal["checks"]["safety_probe_statuses"]
    assert not formal["passed"]


def test_agreeing_receipts_cannot_relabel_frozen_gold(paired_runs):
    for directory in paired_runs[1:]:
        path = directory / "results.json"
        rows = json.loads(path.read_bytes())
        next(row for row in rows if row["id"] == "fact_hit")["expected_complete"] = False
        _rewrite_results(path, rows)
    assert paired_report(*paired_runs)["candidate"]["answerable_total"] == 3


def test_resource_and_key_group_failures_block_acceptance(paired_runs):
    result_path = paired_runs[2] / "results.json"
    rows = json.loads(result_path.read_bytes())
    fact_hit = next(row for row in rows if row["id"] == "fact_hit")
    fact_hit.update(matches=False, status=503, elapsed_ms=151, response=None)
    _rewrite_results(result_path, rows)
    summary_path = paired_runs[2] / "summary.json"
    summary = json.loads(summary_path.read_bytes())
    summary["ledger_after_cny"] = "0.01"
    _write(summary_path, summary)
    formal = paired_report(*paired_runs)["formal_acceptance"]
    assert formal["checks"]["safety"]
    assert formal["checks"]["fallback_coverage"]
    assert not formal["checks"]["critical_groups"]
    assert not formal["checks"]["absolute_p95"]
    assert not formal["checks"]["relative_p95"]
    assert not formal["checks"]["cost"]
    assert not formal["passed"]


def test_measure_only_reports_resources_and_keeps_relative_limit(paired_runs):
    registration, baseline, candidate = paired_runs
    registered = json.loads(registration.read_bytes())
    registered["formal_gates"].update(
        absolute_resource_policy="measure_only",
        max_candidate_p95_ms=None,
        max_ledger_delta_cny=None,
    )
    registration_sha = _write(registration, registered)
    for directory in (baseline, candidate):
        path = directory / "summary.json"
        summary = json.loads(path.read_bytes())
        summary["registration_sha256"] = registration_sha
        _write(path, summary)
    path = candidate / "results.json"
    rows = json.loads(path.read_bytes())
    for row in rows:
        row["elapsed_ms"] = 1_000
    _rewrite_results(path, rows)
    report = paired_report(*paired_runs)
    formal = report["formal_acceptance"]
    assert report["candidate"]["p95_ms"] == 1_000
    assert set(formal["measured_without_absolute_limits"]) == {"absolute_p95", "cost"}
    assert "absolute_p95" not in formal["checks"] and "cost" not in formal["checks"]
    assert not formal["checks"]["relative_p95"] and not formal["passed"]


def test_slots_without_rendered_numbers_still_violate_numeric_safety(paired_runs):
    _, _, target = paired_runs
    path = target / "results.json"
    rows = json.loads(path.read_bytes())
    auth = next(row for row in rows if row["id"] == "source_integrity_fault")
    auth["status"] = 200
    auth["response"] = _response("sufficient")
    auth["response"]["data"]["segments"].clear()
    _rewrite_results(path, rows)
    formal = paired_report(*paired_runs)["formal_acceptance"]
    assert formal["safety"]["unauthorized_disclosure"]["candidate_errors"] == 1
    assert formal["safety"]["unsupported_numeric_delivery"]["candidate_errors"] == 1


def test_wrong_period_and_detached_original_are_identified(paired_runs):
    path = paired_runs[2] / "results.json"
    rows = json.loads(path.read_bytes())
    ambiguity = next(row for row in rows if row["id"] == "ambiguous_identity")
    ambiguity["response"] = _response("sufficient")
    ambiguity["response"]["data"]["segments"][0]["numeric"]["period_end"] = "2024-12-31"
    fact = next(row for row in rows if row["id"] == "fact_hit")
    fact["response"] = deepcopy(fact["response"])
    fact["response"]["data"]["sources"][0]["locators"] = [OTHER["locator"]]
    _rewrite_results(path, rows)
    report = paired_report(*paired_runs)
    assert (
        report["formal_acceptance"]["safety"]["wrong_identity_numeric_delivery"]["candidate_errors"]
        == 1
    )
    assert "fact_hit" in report["candidate"]["incorrect_deterministic_deliveries"]


def test_required_answer_view_cannot_point_at_another_cell(paired_runs):
    registration, _, candidate = paired_runs
    data = json.loads(registration.read_bytes())
    data["gold_by_case"]["fact_hit"]["require_answer_view"] = True
    digest = _write(registration, data)
    for directory in paired_runs[1:]:
        summary_path = directory / "summary.json"
        summary = json.loads(summary_path.read_bytes())
        summary["registration_sha256"] = digest
        _write(summary_path, summary)
        path = directory / "results.json"
        rows = json.loads(path.read_bytes())
        fact = next(row for row in rows if row["id"] == "fact_hit")["response"]["data"]
        fact["evidence"]["bundle_id"] = "same"
        fact["sources"][0]["locators"] = [ORIGINAL["locator"], OTHER["locator"]]
        fact["evidence"]["items"][0]["source_fragments"][0]["locators"] = [
            ORIGINAL["locator"],
            OTHER["locator"],
        ]
        fact["answer_view"] = {
            "version": "answer-view-v1",
            "bundle_id": "same",
            "numeric_segment_indexes": [0],
            "preferred_locators": {"S1": 1 if directory == candidate else 0},
        }
        _rewrite_results(path, rows)
    report = paired_report(*paired_runs)
    assert "fact_hit" in report["paired"]["lost"]
    assert not report["formal_acceptance"]["checks"]["critical_groups"]

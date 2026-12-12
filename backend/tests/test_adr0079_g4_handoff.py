"""Verify the handoff contract with synthetic reviewer data and no real Gold."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.adr0079_g4_handoff import (
    ReviewReceipt,
    prepare_forms,
    verify_private_payload,
    verify_return,
)
from scripts.p3_gold_contract import content_sha256


@pytest.fixture
def handoff():
    binding = {"worksheet_sha256": "a" * 64, "source_roster_sha256": "b" * 64}
    reports = {"A24": {"issuer_code": "123456", "year": 2024, "sha256": "c" * 64}}
    cases = {
        "E01": {
            "group": "exact_entity",
            "script_family": "test-family",
            "score_step": "T1",
            "initial_authorized_reports": ["A24"],
            "steps": [{"step": "T1", "label_hint": {"value": "draft example"}}],
            "fast_path_pair_candidate": False,
        }
    }
    return binding, cases, reports


def confirmed_receipt(template):
    return {
        **template,
        "custodian": {
            **template["custodian"],
            "person_id": "fixture-custodian",
            "signed_on": "2026-12-07",
            "exposure_checked_scope": "fixture declared sources",
        },
        "annotator": {
            "person_id": "fixture-A",
            "signed_on": "2026-12-07",
            "independent_of_candidate_changes": True,
        },
        "reviewer": {
            "person_id": "fixture-B",
            "signed_on": "2026-12-07",
            "independent_of_candidate_changes": True,
        },
        "gold_location": "fixture-location",
        "gold_sha256": "d" * 64,
        "scoring_manifest_sha256": "e" * 64,
        "approved_case_ids": ["E01"],
        "disagreements": "none in fixture",
    }


def test_templates_leave_gold_and_attestations_blank(handoff):
    gold, manifest, receipt = prepare_forms(*handoff)
    (case,) = gold["cases"]
    assert case["report_ids"] == ["A24"]
    assert case["steps"] == [{"step": "T1", "expected": None, "source_cells": [], "notes": None}]
    (entry,) = manifest["cases"]
    assert entry["material_families"] == ["123456-2024"]
    assert entry["expected"] is None and entry["exposure"] is None
    assert receipt["gold_sha256"] is None and receipt["approved_case_ids"] == []


def test_metadata_only_check_keeps_private_payload_unverified(handoff):
    _, _, blank = prepare_forms(*handoff)
    result = verify_return(*handoff, ReviewReceipt.model_validate(confirmed_receipt(blank)))
    assert result["return_metadata_verified"]
    assert not result["private_payload_verified"]
    assert result["approved_script_families"]["exact_entity"] == 1
    assert result["missing_families"]["exact_entity"] == 11


@pytest.mark.parametrize(
    "problem", ["same_person", "missing_case", "unrelated_report", "wrong_binding"]
)
def test_invalid_return_metadata_is_rejected(handoff, problem):
    _, _, blank = prepare_forms(*handoff)
    payload = confirmed_receipt(blank)
    if problem == "same_person":
        payload["reviewer"]["person_id"] = "  FIXTURE-a "
    elif problem == "missing_case":
        payload["approved_case_ids"] = ["other"]
    elif problem == "unrelated_report":
        payload["custodian"]["eligible_report_ids"] = ["B24"]
    else:
        payload["source_roster_sha256"] = "f" * 64
    with pytest.raises(ValueError):
        verify_return(*handoff, ReviewReceipt.model_validate(payload))


@pytest.mark.parametrize("change", [None, "manifest_expected", "material_family", "gold_digest"])
def test_private_payload_has_to_match_signed_gold_and_source_families(handoff, tmp_path, change):
    gold, manifest, blank = prepare_forms(*handoff)
    labels = gold["cases"][0]
    labels["steps"][0]["expected"] = {"outcome": "resolved", "value": "synthetic-claim"}
    labels["allowed"] = {}
    entry = manifest["cases"][0]
    entry.update(expected=dict(labels["steps"][0]["expected"]), exposure="unseen", allowed={})
    if change == "manifest_expected":
        entry["expected"]["value"] = "other-claim"
    if change == "material_family":
        entry["material_families"] = ["unrelated"]
    gold_bytes = json.dumps(gold).encode()
    manifest_bytes = json.dumps(manifest).encode()
    gold_path, manifest_path = tmp_path / "gold.json", tmp_path / "manifest.json"
    gold_path.write_bytes(gold_bytes)
    manifest_path.write_bytes(manifest_bytes)
    payload = confirmed_receipt(blank)
    payload.update(
        gold_sha256=content_sha256(gold_bytes) if change != "gold_digest" else "f" * 64,
        scoring_manifest_sha256=content_sha256(manifest_bytes),
    )
    receipt = ReviewReceipt.model_validate(payload)
    _, cases, reports = handoff
    if change is not None:
        with pytest.raises(ValueError):
            verify_private_payload(cases, reports, receipt, gold_path, manifest_path)
    else:
        result = verify_private_payload(cases, reports, receipt, gold_path, manifest_path)
        assert result["private_payload_verified"]
        assert not result["holdout_preflight"]["group_coverage_complete"]

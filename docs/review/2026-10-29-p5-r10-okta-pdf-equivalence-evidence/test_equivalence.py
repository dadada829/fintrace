"""真实完整PDF比对和收入角色回归；同业正向为明确工程夹具。"""

# ruff: noqa: S101 -- 独立pytest证据检查。
import copy
import json
from pathlib import Path

import pytest
from scripts.p5_bind_okta_equivalent_publication import validate_comparison

from app.diligence.inputs import DiligenceInputs, ReportingProfile, ReviewReceipt
from app.diligence.peers import compare_peers

BASE = Path(__file__).resolve().parent


def comparison():
    return json.loads((BASE / "high-resolution-summary.json").read_bytes()), json.loads(
        (BASE / "comparison-144dpi.json").read_bytes()
    )


def test_real_complete_document_equality_and_explicit_binary_difference():
    summary, pages = comparison()
    validate_comparison(summary, pages)
    assert summary["pages"] == 191
    assert summary["primary_sha256"] != summary["official_ars_sha256"]
    assert summary["exact_text_different_pages"] == [1, 191]
    proof = json.loads((BASE / "publication-proof.json").read_bytes())
    assert proof["same_binary"] is False and proof["published_on"] == "2026-05-07"


@pytest.mark.parametrize("fault", ["missing_page", "text", "pixels", "pixel_hash"])
def test_partial_or_changed_document_cannot_inherit_date(fault):
    summary, pages = comparison()
    if fault == "missing_page":
        pages.pop()
    elif fault == "text":
        pages[0]["whitespace_only_text_equal"] = False
    elif fault == "pixels":
        pages[0]["pixels_equal_144dpi"] = False
    else:
        pages[0]["pixel_sha256_sec"] = "0" * 64
    with pytest.raises(ValueError):
        validate_comparison(summary, pages)


def test_native_total_revenue_role_restores_real_peer_values_engineering_only():
    raw = json.loads((BASE / "registered-candidate/inputs.json").read_bytes())
    target = raw["target_profile"]
    case = next(
        p for p in raw["peers"] if p["profile"]["evidence_bundle"]["issuer_key"] == "1660134"
    )
    profile = case["profile"]
    for key in (
        "industry",
        "industry_version",
        "accounting_standard",
        "business_model",
        "size_band",
    ):
        profile[key] = target[key]
    profile["economic_group"] = "engineering-only-not-approved"
    profile["evidence_bundle"]["applicability_evidence_sha256"] = "0" * 64
    candidate = ReportingProfile.model_validate(profile)
    receipt = ReviewReceipt(
        source_sha256=candidate.evidence_bundle.primary.requirement.file_sha256,
        proposition_sha256=candidate.proposition_sha256,
        actor="engineering-test-not-human",
        version="engineering-only",
        mode="qualified_automatic",
        reason="工程夹具，不生成业务资格或Gold",
    )
    profile["receipt"] = receipt.model_dump(mode="json")
    raw["policy"]["qualification_hashes"].extend((candidate.evidence_bundle.sha256, receipt.sha256))
    corrected = DiligenceInputs.model_validate(raw)
    period = corrected.target.snapshot.analysis.periods[0]
    result = compare_peers(corrected, period)
    assert len(result.values) == 1 and result.reason == "policy_unconfigured"
    original = copy.deepcopy(raw)
    original["policy"]["revenue_metric"] = "net_sales"
    failed = compare_peers(DiligenceInputs.model_validate(original), period)
    assert not failed.values
    assert any(e.reason == "missing_or_ambiguous_metric" for e in failed.exclusions)

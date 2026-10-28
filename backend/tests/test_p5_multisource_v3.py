"""v3冻结登记和报告边界；工程画像不计业务资格。"""

from unittest.mock import AsyncMock

import pytest

from app.diligence.analysis import analyze_diligence
from app.diligence.inputs import DiligenceInputs, ReportingProfile
from app.diligence.profile_sources import ProfileSourceContext, verify_profile_sources
from app.diligence.store import register_inputs
from tests.test_p5_business import inputs


def modern():
    data = inputs().model_dump(mode="json")
    data["schema_version"] = "p5-diligence-inputs-v3"
    return DiligenceInputs.model_validate(data)


def test_new_input_keeps_source_validation_report():
    value = modern()
    report = analyze_diligence(value)
    assert report.schema_version == "p5-diligence-report-v3"
    assert len(report.source_validation) == len(value.target.snapshot.facts)
    assert report.input_sha256 == value.sha256


@pytest.mark.asyncio
async def test_registration_requires_server_context_before_any_write():
    session = AsyncMock()
    with pytest.raises(ValueError, match="上下文"):
        await register_inputs(session, modern(), prepared_by="engineering-only")
    session.execute.assert_not_called()


@pytest.mark.asyncio
async def test_no_profile_remains_missing_without_source_connections():
    value = modern()
    await verify_profile_sources(value, ProfileSourceContext({}, frozenset(), frozenset(), {}))
    assert value.report_available_on is None
    report = analyze_diligence(value)
    assert any(r.code == "R12" and "missing_publication" in str(r.reason) for r in report.rules)


def test_legacy_rejects_new_field_even_explicit_null():
    data = inputs().model_dump(mode="json")
    data["target_profile"] = ReportingProfile(
        economic_group="engineering-only",
        industry="engineering-only",
        industry_version="engineering-only",
        accounting_standard="engineering-only",
        business_model="engineering-only",
        available_on="2025-10-31",
    ).model_dump(mode="json")
    data["target_profile"]["evidence_bundle"] = None
    with pytest.raises(ValueError, match="旧输入"):
        DiligenceInputs.model_validate(data)


def test_empty_field_does_not_change_legacy_profile_identity():
    profile = ReportingProfile(
        economic_group="engineering-only",
        industry="engineering-only",
        industry_version="engineering-only",
        accounting_standard="engineering-only",
        business_model="engineering-only",
        available_on="2025-10-31",
    )
    assert "evidence_bundle" not in profile.model_dump(mode="json")


def test_old_approved_profiles_cannot_bypass_new_bundle_gate():
    from app.diligence.peers import compare_peers
    from tests.test_p5_peers import peer_bundle

    data = peer_bundle().model_dump(mode="json")
    data["schema_version"] = "p5-diligence-inputs-v3"
    value = DiligenceInputs.model_validate(data)
    result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    assert not result.values
    assert {r.reason for r in result.exclusions} == {"unqualified_target_profile"}


def test_complete_engineering_bundles_and_revocation_through_native_consumer():
    from uuid import uuid4

    from app.diligence.inputs import ReviewReceipt
    from app.diligence.peers import compare_peers
    from app.diligence.profile_evidence import (
        ProfileEvidenceBundle,
        ProfileSource,
        ProfileSourceRequirement,
    )
    from tests.test_p5_peers import peer_bundle

    data = peer_bundle().model_dump(mode="json")
    data["schema_version"] = "p5-diligence-inputs-v3"
    hashes = []
    for snapshot, raw_profile in [
        (data["target"], data["target_profile"]),
        *[(p["snapshot"], p["profile"]) for p in data["peers"]],
    ]:
        scope = snapshot["snapshot"]["analysis"]
        doc = scope["documents"][0]
        requirement = ProfileSourceRequirement(
            key="financial", file_sha256=doc["file_sha256"], roles=("primary",)
        )
        bundle = ProfileEvidenceBundle(
            business_policy_version="engineering-only",
            entity_id=scope["entity_id"],
            issuer_key="engineering-only",
            identity_evidence_sha256="0" * 64,
            applicable_on="2025-10-01",
            applicability_evidence_sha256="0" * 64,
            required_sources=(requirement,),
            primary_source_key="financial",
            sources=(
                ProfileSource(
                    requirement=requirement,
                    environment=snapshot["snapshot"]["environment"],
                    doc_id=doc["doc_id"],
                    job_id=uuid4(),
                    original_bytes=doc["original_bytes"],
                    source_kind=doc["source_kind"],
                    parser_version=doc["parser_version"],
                    reader_receipt_sha256="0" * 64,
                    evidence_text="engineering-only",
                    evidence_anchor="engineering-only",
                    published_on="2025-10-01",
                    publication_evidence_sha256="0" * 64,
                ),
            ),
        )
        raw_profile["evidence_bundle"] = bundle.model_dump(mode="json")
        raw_profile["receipt"] = None
        profile = ReportingProfile.model_validate(raw_profile)
        receipt = ReviewReceipt(
            source_sha256=doc["file_sha256"],
            proposition_sha256=profile.proposition_sha256,
            actor="engineering-only",
            version="engineering-only",
            mode="qualified_automatic",
            reason="工程夹具不计Gold",
        )
        raw_profile["receipt"] = receipt.model_dump(mode="json")
        hashes.extend((bundle.sha256, receipt.sha256))
    data["policy"]["qualification_hashes"] = hashes
    value = DiligenceInputs.model_validate(data)
    period = value.target.snapshot.analysis.periods[0]
    assert len(compare_peers(value, period).values) == 3
    data["policy"]["qualification_hashes"].remove(hashes[0])
    changed = DiligenceInputs.model_validate(data)
    assert not compare_peers(changed, period).values


def test_later_profile_date_does_not_move_actual_r12_publication_boundary():
    import json
    from pathlib import Path
    from uuid import uuid4

    from app.diligence.profile_evidence import (
        ProfileEvidenceBundle,
        ProfileSource,
        ProfileSourceRequirement,
    )
    from app.rules.engine import evaluate_rules

    root = Path(__file__).resolve().parents[2]
    data = json.loads(
        (
            root
            / "docs/review/2026-10-18-p5-development-expansion"
            / "r12-timing-policy-v1/engineering/forecast-inputs.json"
        ).read_bytes()
    )
    doc = data["target"]["snapshot"]["analysis"]["documents"][0]
    requirement = ProfileSourceRequirement(
        key="primary", file_sha256=doc["file_sha256"], roles=("primary",)
    )
    bundle = ProfileEvidenceBundle(
        business_policy_version="engineering-only",
        entity_id=data["target"]["snapshot"]["analysis"]["entity_id"],
        issuer_key="engineering-only",
        identity_evidence_sha256="0" * 64,
        applicable_on="2022-07-30",
        required_sources=(requirement,),
        primary_source_key="primary",
        sources=(
            ProfileSource(
                requirement=requirement,
                environment=data["target"]["snapshot"]["environment"],
                doc_id=doc["doc_id"],
                job_id=uuid4(),
                original_bytes=doc["original_bytes"],
                source_kind=doc["source_kind"],
                parser_version=doc["parser_version"],
                reader_receipt_sha256="0" * 64,
                evidence_text="engineering-only",
                evidence_anchor="engineering-only",
                published_on="2022-07-28",
                publication_evidence_sha256="0" * 64,
            ),
        ),
    )
    profile = ReportingProfile(
        economic_group="engineering-only",
        industry="engineering-only",
        industry_version="engineering-only",
        accounting_standard="engineering-only",
        business_model="engineering-only",
        available_on="2022-07-30",
        evidence_bundle=bundle,
    )
    data.update(
        schema_version="p5-diligence-inputs-v3", target_profile=profile.model_dump(mode="json")
    )
    data["policy"]["information_cutoff"] = "2022-08-01"
    value = DiligenceInputs.model_validate(data)
    assert str(value.report_available_on) == "2022-07-28"
    assert any(r.outcome == "triggered" for r in evaluate_rules(value, codes=("R12",)))

"""真实登记身份上的证据契约；来源环境／日期为工程夹具，不授予金融资格。"""

import json
from datetime import date
from pathlib import Path

import pytest

from app.diligence.contracts import SnapshotArtifact
from app.diligence.profile_evidence import (
    ProfileEvidenceBundle,
    ProfileSource,
    ProfileSourceRequirement,
)

ROOT = Path(__file__).resolve().parents[2]


def bundle():
    artifact = SnapshotArtifact.model_validate_json(
        (
            ROOT
            / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/CRWD/snapshot.json"
        ).read_bytes()
    )
    rows = json.loads(
        (
            ROOT
            / "docs/review/2026-10-28-p5-r10-profile-runtime-v2-evidence/reader-verification.json"
        ).read_bytes()
    )["sources"]
    sources = tuple(
        ProfileSource(
            requirement=ProfileSourceRequirement(
                key=r["key"], file_sha256=r["sha256"], roles=("control",)
            ),
            environment=artifact.snapshot.environment,
            doc_id=r["doc_id"],
            job_id=r["job_id"],
            original_bytes=r["original_bytes"],
            source_kind=r["source_kind"],
            parser_version="engineering-fixture",
            reader_receipt_sha256="0" * 64,
            evidence_text="工程夹具，仅验证真实身份形态，不代表实际来源核验",
            evidence_anchor="engineering-only",
        )
        for r in rows
    )
    return ProfileEvidenceBundle(
        business_policy_version="adr0063-a-v1",
        entity_id=artifact.snapshot.analysis.entity_id,
        issuer_key="engineering-fixture",
        identity_evidence_sha256="0" * 64,
        applicable_on=date(2026, 10, 18),
        required_sources=tuple(s.requirement for s in sources),
        primary_source_key=sources[0].requirement.key,
        sources=sources,
    )


def test_all_real_source_identities_and_unknown_xml_roundtrip():
    value = bundle()
    assert len(value.sources) == 32
    assert sum(s.source_kind == "unknown" for s in value.sources) == 14
    assert ProfileEvidenceBundle.model_validate_json(value.model_dump_json()) == value


def test_order_does_not_change_canonical_identity():
    value = bundle()
    data = value.model_dump(mode="json")
    data["sources"].reverse()
    data["required_sources"].reverse()
    assert ProfileEvidenceBundle.model_validate(data).sha256 == value.sha256


def test_deleted_xml_is_a_gap_and_changes_digest():
    value = bundle()
    data = value.model_dump(mode="json")
    deleted = next(s for s in data["sources"] if s["source_kind"] == "unknown")
    data["sources"].remove(deleted)
    changed = ProfileEvidenceBundle.model_validate(data)
    assert changed.sha256 != value.sha256
    assert f"missing_source:{deleted['requirement']['key']}" in changed.gaps(
        date(2026, 10, 18), date(2026, 10, 18)
    )


@pytest.mark.parametrize("field", ["sources", "required_sources"])
def test_duplicate_identity_rejected(field):
    data = bundle().model_dump(mode="json")
    data[field].append(data[field][0])
    with pytest.raises(ValueError, match=r"重复|合并"):
        ProfileEvidenceBundle.model_validate(data)


def test_event_date_does_not_supply_publication():
    value = bundle()
    data = value.model_dump(mode="json")
    data["sources"][0]["event_on"] = "2026-01-01"
    changed = ProfileEvidenceBundle.model_validate(data)
    assert any(
        g.startswith("missing_publication:")
        for g in changed.gaps(date(2026, 10, 18), date(2026, 10, 18))
    )
    data["sources"][0]["published_on"] = "2026-01-01"
    with pytest.raises(ValueError, match="成对"):
        ProfileEvidenceBundle.model_validate(data)


def test_wrong_source_identity_or_scope_rejected():
    data = bundle().model_dump(mode="json")
    data["sources"][0]["requirement"]["roles"] = ["unapproved-role"]
    with pytest.raises(ValueError, match="冻结必需范围"):
        ProfileEvidenceBundle.model_validate(data)


def test_wrong_issuer_cannot_bind_financial_snapshot():
    from uuid import uuid4

    artifact = SnapshotArtifact.model_validate_json(
        (
            ROOT
            / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/artifacts/CRWD/snapshot.json"
        ).read_bytes()
    )
    data = bundle().model_dump(mode="json")
    data["entity_id"] = str(uuid4())
    with pytest.raises(ValueError, match="主体"):
        ProfileEvidenceBundle.model_validate(data).validate_snapshot(artifact)


def test_original_financial_document_type_still_rejects_xml():
    from app.diligence.contracts import DocumentRef

    assert "unknown" not in DocumentRef.model_json_schema()["properties"]["source_kind"]["enum"]

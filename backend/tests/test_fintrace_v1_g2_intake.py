"""Verify custody metadata without asking the intake process to read Gold."""

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.fintrace_v1_g2_intake import verify_intake


@pytest.fixture
def handoff_and_signoff(tmp_path):
    issuers = []
    accepted = []
    for n in range(8):
        code = f"{300000 + n}"
        reports = []
        for year in (2024, 2025):
            key = f"{code}-{year}"
            announcement = f"{code}{year}"
            raw = f"%PDF-1.7\n{key}".encode()
            path = tmp_path / f"{key}.pdf"
            path.write_bytes(raw)
            digest = sha256(raw).hexdigest()
            reports.append(
                {
                    "id": key,
                    "year": year,
                    "file": path.name,
                    "sha256": digest,
                    "status": "source_prechecked",
                    "bytes": len(raw),
                    "announcement_id": announcement,
                    "url": (
                        "https://static.cninfo.com.cn/finalpage/"
                        f"{year + 1}-04-01/{announcement}.PDF"
                    ),
                }
            )
            accepted.append(
                {
                    "id": key,
                    "sha256": digest,
                    "private_exposure_cleared": True,
                    "industry_section": "CFG"[n % 3],
                }
            )
        issuers.append({"code": code, "reports": reports})
    handoff = tmp_path / "source-handoff.json"
    handoff.write_text(
        json.dumps(
            {
                "issuers": issuers,
                "candidate_engineering_manifest_sha256": "e" * 64,
            }
        ),
        encoding="utf-8",
    )
    signoff = {
        "handoff_sha256": sha256(handoff.read_bytes()).hexdigest(),
        "custodian": {
            "reviewer_ref": "custody",
            "signed_at": "2026-12-07",
            "accepted_reports": accepted,
        },
        "gold": {
            "sha256": "b" * 64,
            "report_ids": [row["id"] for row in accepted],
            "sealed_ref": "independent file not mounted here",
            "calculation_policy": "existing-v1",
            "disagreement_record_ref": "review-record",
            "annotation": {
                "reviewer_ref": "analyst-A",
                "signed_at": "2026-12-07",
                "independent_of_tuning": True,
            },
            "review": {
                "reviewer_ref": "reviewer-B",
                "signed_at": "2026-12-07",
                "independent_of_tuning": True,
            },
        },
    }
    return handoff, signoff


def test_originals_can_be_verified_before_signoff(handoff_and_signoff):
    handoff, _ = handoff_and_signoff
    result = verify_intake(handoff)
    assert result["verified_originals"] == 16
    assert result["status"] == "pending_source_and_gold_signoff"


@pytest.mark.parametrize("defect", [None, "same_reviewer", "exposed", "broken_original"])
def test_signoff_must_bind_intact_sources_and_two_independent_reviewers(
    handoff_and_signoff, defect
):
    handoff, receipt = handoff_and_signoff
    if defect == "same_reviewer":
        receipt["gold"]["review"] = receipt["gold"]["annotation"]
    elif defect == "exposed":
        receipt["custodian"]["accepted_reports"][0]["private_exposure_cleared"] = False
    elif defect == "broken_original":
        (handoff.parent / "300000-2024.pdf").write_bytes(b"other version")
    signed = handoff.parent / "signoff.json"
    signed.write_text(json.dumps(receipt), encoding="utf-8")
    if defect is None:
        assert verify_intake(handoff, signed)["status"] == "source_and_gold_metadata_verified"
    else:
        with pytest.raises(ValueError):
            verify_intake(handoff, signed)

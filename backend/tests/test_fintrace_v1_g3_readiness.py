"""Exercise the read-only G3 admission checks with signed metadata fixtures."""

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

from tests.test_fintrace_v1_g2_intake import handoff_and_signoff as handoff_and_signoff

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.fintrace_v1_g3_readiness import check_readiness, recheck_readiness, write_readiness
from scripts.fintrace_v1_rag_ablation import canonical_digest


def _write(path, value):
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


@pytest.fixture
def frozen_pair(handoff_and_signoff, tmp_path):
    handoff, signoff = handoff_and_signoff
    limits = {
        "min_positives": 10,
        "min_gain_bp": 1000,
        "min_correct_bp": 8000,
        "max_p95_ms": 60000,
        "max_supplements": 1,
        "max_case_cny": "0.20",
        "max_arm_cny": "2.00",
    }
    cases = [
        {
            "id": f"case-{i}",
            "benefit_group": i < 10,
            "expected_complete": i < 12,
            "request_sha256": sha256(f"request-{i}".encode()).hexdigest(),
        }
        for i in range(13)
    ]
    plan = tmp_path / "resources.json"
    plan_hash = _write(
        plan,
        {
            "provider_ref": "fixture",
            "endpoint_ref": "fixture-endpoint",
            "model_ref": "fixture-model",
            "limits": limits,
        },
    )
    identity = {
        "candidate_sha256": "a" * 64,
        "corpus_sha256": "c" * 64,
        "authorization_sha256": "e" * 64,
        "gold_sha256": signoff["gold"]["sha256"],
        "resource_plan_sha256": plan_hash,
    }
    manifest = tmp_path / "manifest.json"
    manifest_hash = _write(
        manifest,
        {
            "schema": "fintrace-v1-ablation-manifest-v1",
            "feature": "gap_retrieval_enabled",
            "identity": identity,
            "cases": cases,
            "limits": limits,
        },
    )
    upstream = {
        "mode": "independent",
        "status": "passed",
        "candidate_sha256": identity["candidate_sha256"],
        "corpus_sha256": identity["corpus_sha256"],
        "handoff_sha256": signoff["handoff_sha256"],
        "signed_reports_sha256": canonical_digest(
            {row["id"]: row["sha256"] for row in signoff["custodian"]["accepted_reports"]}
        ),
        "blockers": [],
    }
    g1, g2 = (tmp_path / f"{gate}.json" for gate in ("G1", "G2"))
    qualification = tmp_path / "qualification.json"
    signoff["run_manifest_sha256"] = manifest_hash
    signoff["g3"] = {
        "g1_sha256": _write(g1, dict(upstream, gate="G1")),
        "g2_sha256": _write(g2, dict(upstream, gate="G2")),
        "qualification_sha256": _write(
            qualification,
            {
                "manifest_sha256": manifest_hash,
                "baseline_index_sha256": "d" * 64,
                "blockers": [],
                "registered_benefit_cases": 10,
                "qualified_benefit_cases": 10,
                "cases": [{"id": row["id"], "reason": "qualified"} for row in cases[:10]],
            },
        ),
        "resource_authorization": {
            "resource_plan_sha256": plan_hash,
            "approved_by": "fixture-approver",
            "approved_at": "2026-12-07",
        },
    }
    signed = tmp_path / "signoff.json"
    _write(signed, signoff)
    return {
        "manifest_path": manifest,
        "handoff": handoff,
        "signoff": signed,
        "g1": g1,
        "g2": g2,
        "qualification": qualification,
        "resource_plan": plan,
    }


def test_readiness_requires_all_signed_prerequisites(frozen_pair):
    result = check_readiness(**frozen_pair)
    assert result["status"] == "ready_for_formal_pairing"
    assert result["blockers"] == []

    result = check_readiness(frozen_pair["manifest_path"], frozen_pair["handoff"])
    assert result["status"] == "blocked"
    assert result["blockers"] == [
        "independent_source_and_gold_signoff_missing",
        "g1_acceptance_missing",
        "g2_acceptance_missing",
        "benefit_qualification_missing",
        "resource_plan_missing",
    ]


@pytest.mark.parametrize(
    ("key", "override", "blocker"),
    [
        ("g1", {"mode": "engineering"}, "g1_acceptance_unverified"),
        ("g2", {"corpus_sha256": "0" * 64}, "g2_acceptance_unverified"),
        ("g2", {"signed_reports_sha256": "0" * 64}, "g2_acceptance_unverified"),
        ("qualification", {"baseline_index_sha256": ""}, "benefit_qualification_unverified"),
    ],
)
def test_signed_but_ineligible_inputs_are_rejected(frozen_pair, key, override, blocker):
    path = frozen_pair[key]
    data = json.loads(path.read_bytes())
    data.update(override)
    digest = _write(path, data)
    signed = frozen_pair["signoff"]
    signoff = json.loads(signed.read_bytes())
    signoff["g3"][f"{key}_sha256"] = digest
    _write(signed, signoff)
    result = check_readiness(**frozen_pair)
    assert result["blockers"] == [blocker]


def test_changed_receipt_and_absent_cost_authorization_are_reported(frozen_pair):
    path = frozen_pair["g2"]
    path.write_bytes(path.read_bytes() + b"\n")
    signed = frozen_pair["signoff"]
    signoff = json.loads(signed.read_bytes())
    signoff["g3"].pop("resource_authorization")
    _write(signed, signoff)
    result = check_readiness(**frozen_pair)
    assert result["blockers"] == [
        "g2_acceptance_unverified",
        "separate_cost_authorization_unverified",
    ]


@pytest.mark.parametrize("mutate", [None, "g2", "declared_status"])
def test_readiness_replays_original_input_files_before_formal_scoring(
    frozen_pair, tmp_path, mutate
):
    inputs = frozen_pair.copy()
    manifest = inputs.pop("manifest_path")
    archive = tmp_path / "archive"
    archive.mkdir()
    output = archive / "readiness.json"
    manifest_sha = sha256(manifest.read_bytes()).hexdigest()
    if mutate == "declared_status":
        inputs.pop("g2")
    first = write_readiness(output, manifest, **inputs)

    if mutate == "declared_status":
        record = json.loads(output.read_bytes())
        record.update(status="ready_for_formal_pairing", blockers=[])
        _write(output, record)
        with pytest.raises(ValueError, match="missing its admission inputs"):
            recheck_readiness(output, manifest, manifest_sha256=manifest_sha)
    elif mutate == "g2":
        path = inputs["g2"]
        path.write_bytes(path.read_bytes() + b"\n")
        with pytest.raises(ValueError, match="admission inputs changed"):
            recheck_readiness(output, manifest, manifest_sha256=manifest_sha)
    else:
        binding = recheck_readiness(output, manifest, manifest_sha256=manifest_sha)
        assert binding["readiness_sha256"] == sha256(output.read_bytes()).hexdigest()
        assert binding["baseline_index_sha256"] == "d" * 64
        assert (
            binding["qualification_payload_sha256"]
            == first["qualification_binding"]["qualification_payload_sha256"]
        )
        with pytest.raises(ValueError, match="does not admit this frozen manifest"):
            recheck_readiness(output, manifest, manifest_sha256="0" * 64)

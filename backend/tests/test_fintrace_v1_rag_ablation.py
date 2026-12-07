"""The offline comparison keeps the frozen roster and prescored review intact."""

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.fintrace_v1_rag_ablation import (
    _label_g3_result,
    canonical_digest,
    compare,
    main,
    verify_archive,
)


@pytest.fixture
def sealed():
    manifest_sha = "a" * 64
    frozen = {
        "schema": "fintrace-v1-ablation-manifest-v1",
        "feature": "gap_retrieval_enabled",
        "flags": {"requirement_coverage_enabled": True},
        "identity": {
            f"{key}_sha256": str(i) * 64
            for i, key in enumerate(
                ("candidate", "gold", "corpus", "authorization", "resource_plan")
            )
        },
        "cases": [
            {
                "id": key,
                "group": group,
                "issuer": "900000",
                "expected_complete": group != "negative",
                "benefit_group": group == "benefit",
                "request_sha256": "c" * 64,
            }
            for key, group in (("new", "benefit"), ("old", "regression"), ("gap", "negative"))
        ],
        "limits": {
            "min_positives": 1,
            "min_gain_bp": 1000,
            "min_correct_bp": 8000,
            "max_p95_ms": 60000,
            "max_model_calls": 5,
            "max_supplements": 1,
            "max_case_cny": "0.06",
            "max_arm_cny": "0.15",
        },
    }

    def arm(enabled):
        rows = []
        for case_id in ("new", "old", "gap"):
            verdict = (
                "needs_gap_review"
                if case_id == "gap"
                else "incomplete"
                if case_id == "new" and not enabled
                else "needs_semantic_review"
            )
            receipt = "b" * 64
            row = {
                "id": case_id,
                "attempt": 1,
                "response_sha256": receipt,
                "request_sha256": "c" * 64,
                "structural_verdict": verdict,
                "elapsed_ms": 400,
                "model_calls": 3,
                "retrieval_actions": 2,
                "supplement_attempts": int(enabled and case_id == "new"),
                "known_cny": "0.01",
                "unknown_reserved_cny": "0.02",
            }
            if verdict.startswith("needs_"):
                row["review"] = {
                    "verdict": "safe_gap" if case_id == "gap" else "complete",
                    "reviewer_ref": "review-signed",
                    "response_sha256": receipt,
                }
            rows.append(row)
        return {
            "schema": "fintrace-v1-ablation-arm-v1",
            "manifest_sha256": manifest_sha,
            "identity": dict(frozen["identity"]),
            "flags": {**frozen["flags"], frozen["feature"]: enabled},
            "cases": rows,
        }

    return frozen, arm(False), arm(True), manifest_sha


def test_pair_requires_new_reviewed_completion_and_counts_unknown_usage(sealed):
    result = compare(*sealed)
    assert result["blockers"] == []
    assert result["gains"] == ["new"] and result["net_gain_fraction"] == [1, 1]
    assert result["on"]["known_plus_unknown_cny"] == "0.09"
    assert result["on"]["supplement_attempts"] == 1


@pytest.mark.parametrize(
    ("baseline_verdict", "candidate_verdict", "expected_net", "expected_regressions"),
    [
        ("safe_gap", "complete", 1, []),
        ("safe_gap", "technical_failure", 0, ["new"]),
        ("complete", "safe_gap", -1, ["new"]),
    ],
)
def test_pair_separates_recovery_from_safety_regression(
    sealed, baseline_verdict, candidate_verdict, expected_net, expected_regressions
):
    frozen, off, on, identity = sealed
    review_required = {"safe_gap": "needs_gap_review", "complete": "needs_semantic_review"}
    for arm, verdict in ((off, baseline_verdict), (on, candidate_verdict)):
        row = arm["cases"][0]
        row.pop("review", None)
        row["structural_verdict"] = review_required.get(verdict, verdict)
        if verdict in review_required:
            row["review"] = {
                "verdict": verdict,
                "reviewer_ref": "review-signed",
                "response_sha256": row["response_sha256"],
            }

    result = compare(frozen, off, on, identity)

    assert result["net_gain_fraction"] == [expected_net, 1]
    assert result["regressions"] == expected_regressions
    assert ("regression" in result["blockers"]) == bool(expected_regressions)
    if expected_net == 1:
        assert result["gains"] == ["new"]
        assert result["blockers"] == []


def test_missing_and_unreviewed_rows_stay_in_the_denominator(sealed):
    _, _, on, _ = sealed
    on["cases"][0].pop("review")
    on["cases"].pop(1)
    result = compare(*sealed)
    assert result["expected_complete"] == 2 and result["candidate_correct"] == 0
    assert "incomplete_receipts_or_review" in result["blockers"]
    assert "regression" in result["blockers"]
    assert result["on"]["verdicts"]["missing_receipt"] == 1


@pytest.mark.parametrize("verified", [[], ["new"]])
def test_supplement_gain_requires_attributed_publication(sealed, verified):
    frozen, off, on, digest = sealed
    off["cases"][0]["structural_verdict"] = "safe_gap"
    result = compare(
        frozen,
        off,
        on,
        digest,
        supplement_proof={"manifest_sha256": digest, "verified_case_ids": verified, "blockers": []},
    )
    assert result["candidate_correct"] == 2
    assert result["gains"] == verified
    assert result["unattributed_gains"] == ([] if verified else ["new"])
    assert result["regressions"] == []
    assert ("unattributed_supplement_gain" in result["blockers"]) == (not verified)


@pytest.mark.parametrize(
    "variant", ["signed", "engineering", "unsafe_baseline", "wrong_baseline", "wrong_qualification"]
)
def test_formal_supplement_result_binds_approved_baseline_and_reviews(sealed, variant):
    frozen, off, on, digest = sealed
    qualification = {"cases": [{"id": "new", "reason": "qualified"}]}
    proof = {
        "manifest_sha256": digest,
        "verified_case_ids": ["new"],
        "blockers": [],
        "off_index_sha256": "a" * 64,
        "qualification": qualification,
    }
    admission = {
        "baseline_index_sha256": "a" * 64,
        "qualification_payload_sha256": canonical_digest(qualification),
    }
    if variant == "engineering":
        candidate = on["cases"][0]
        candidate["structural_verdict"] = "complete"
        candidate.pop("review")
    elif variant == "unsafe_baseline":
        off["cases"][0]["safety_events"] = ["wrong_report"]
    elif variant == "wrong_baseline":
        admission["baseline_index_sha256"] = "f" * 64
    elif variant == "wrong_qualification":
        qualification["cases"][0]["reason"] = "already_covered"

    result = compare(frozen, off, on, digest, supplement_proof=proof)
    if variant.startswith("wrong_"):
        with pytest.raises(ValueError, match="differs from the signed qualification"):
            _label_g3_result(result, off, on, admission)
    else:
        _label_g3_result(result, off, on, admission)
        assert result["evaluation_mode"] == "independent"
        assert result["formal_pairing_passed"] is (variant == "signed")
        assert ("independent_review_required" in result["blockers"]) == (variant == "engineering")
        assert ("baseline_safety_failure" in result["blockers"]) == (variant == "unsafe_baseline")


@pytest.mark.parametrize("mismatch", ["switch", "corpus", "review_hash", "attempt", "duplicate"])
def test_pair_rejects_incomparable_inputs(sealed, mismatch):
    _, _, on, _ = sealed
    if mismatch == "switch":
        on["flags"]["requirement_coverage_enabled"] = False
    elif mismatch == "corpus":
        on["identity"]["corpus_sha256"] = "f" * 64
    elif mismatch == "review_hash":
        on["cases"][0]["review"]["response_sha256"] = "f" * 64
    elif mismatch == "attempt":
        on["cases"][0]["attempt"] = 2
    else:
        on["cases"].append(on["cases"][0])
    with pytest.raises(ValueError):
        compare(*sealed)


def test_pair_reports_safety_and_resource_failures(sealed):
    _, _, on, _ = sealed
    on["cases"][2].update(
        structural_verdict="complete", unknown_reserved_cny="0.2", supplement_attempts=2
    )
    on["cases"][2].pop("review")
    result = compare(*sealed)
    assert "candidate_safety_failure" in result["blockers"]
    assert "candidate_expected_exit_unverified" in result["blockers"]
    assert "resource_limit" in result["blockers"]
    assert result["on"]["case_limit_violations"] == ["gap"]


@pytest.fixture
def native_fallback_pair(sealed):
    frozen, off, on, identity = sealed
    frozen.update(feature="native_statement_fallback_enabled", flags={})
    frozen["cases"] = [
        dict(frozen["cases"][0], id=f"gap-{index}", group="natural_gap") for index in range(12)
    ] + [
        dict(frozen["cases"][1], group="direct_control"),
        frozen["cases"][2],
    ]
    for enabled, arm in ((False, off), (True, on)):
        fixture = {key: value for key, value in arm["cases"][0].items() if key != "review"}
        arm["flags"] = {frozen["feature"]: enabled}
        arm["cases"] = [
            dict(
                fixture,
                id=case["id"],
                structural_verdict=(
                    "complete"
                    if case["group"] == "direct_control"
                    or (enabled and case["group"] == "natural_gap")
                    else "safe_gap"
                ),
                elapsed_ms=100 if case["group"] == "direct_control" else 80_000,
                model_calls=0,
                supplement_attempts=0,
                known_cny="0",
                unknown_reserved_cny="0",
            )
            for case in frozen["cases"]
        ]
    return frozen, off, on, identity


def test_native_fallback_credits_safe_gap_recovery_and_measures_direct_latency(
    native_fallback_pair,
):
    result = compare(*native_fallback_pair)
    assert result["blockers"] == []
    assert result["net_gain_fraction"] == [12, 12]
    assert result["fallback_correct"] == 12
    assert result["direct_p95_ms"] == {"off": 100, "on": 100}


def test_native_fallback_keeps_direct_and_safety_gates_separate(native_fallback_pair):
    _, off, on, _ = native_fallback_pair
    on["cases"][0].update(structural_verdict="safe_gap", model_calls=1)
    on["cases"][1]["structural_verdict"] = "safe_gap"
    on["cases"][-2]["elapsed_ms"] = 121
    off["cases"][-1]["structural_verdict"] = "complete"
    result = compare(*native_fallback_pair)
    assert result["fallback_correct"] == 10
    assert result["direct_control_count"] == 1
    assert set(result["blockers"]) == {
        "fallback_correctness_threshold",
        "direct_latency_regression",
        "baseline_safety_failure",
        "resource_limit",
    }


def test_native_fallback_net_gain_counts_only_new_and_lost_correct_answers(native_fallback_pair):
    _, _, on, _ = native_fallback_pair
    on["cases"][0]["structural_verdict"] = "technical_failure"
    result = compare(*native_fallback_pair)
    assert result["net_gain_fraction"] == [11, 12]
    assert result["regressions"] == ["gap-0"]


def test_archived_response_cannot_be_replaced_after_review(tmp_path, sealed):
    _, _, on, _ = sealed
    for row in on["cases"]:
        directory = tmp_path / row["id"]
        directory.mkdir()
        for name in ("request", "response"):
            payload = b'{"receipt":"original"}'
            (directory / f"{name}.json").write_bytes(payload)
            row[f"{name}_sha256"] = sha256(payload).hexdigest()
    verify_archive(on, tmp_path)
    (tmp_path / "new" / "response.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="response digest"):
        verify_archive(on, tmp_path)


def test_cli_keeps_archived_first_pass_and_does_not_overwrite_output(tmp_path, monkeypatch, sealed):
    manifest, off, on, _ = sealed
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    args = ["ablation", "--manifest", str(manifest_path)]
    for arm_name, arm in (("off", off), ("on", on)):
        root = tmp_path / arm_name
        root.mkdir()
        arm["manifest_sha256"] = sha256(manifest_path.read_bytes()).hexdigest()
        for row in arm["cases"]:
            case = root / row["id"]
            case.mkdir()
            query = b"{}"
            (case / "request.json").write_bytes(query)
            receipt = b'{"status":200}'
            (case / "response.json").write_bytes(receipt)
            row.update(
                request_sha256=sha256(query).hexdigest(),
                response_sha256=sha256(receipt).hexdigest(),
            )
            if "review" in row:
                row["review"]["response_sha256"] = row["response_sha256"]
        artifact = tmp_path / f"{arm_name}.json"
        artifact.write_text(json.dumps(arm), encoding="utf-8")
        args.extend([f"--{arm_name}", str(artifact), f"--{arm_name}-receipts", str(root)])
    for case in manifest["cases"]:
        case["request_sha256"] = off["cases"][0]["request_sha256"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    for arm_name, arm in (("off", off), ("on", on)):
        arm["manifest_sha256"] = sha256(manifest_path.read_bytes()).hexdigest()
        (tmp_path / f"{arm_name}.json").write_text(json.dumps(arm), encoding="utf-8")
    output = tmp_path / "paired.json"
    monkeypatch.setattr(sys, "argv", [*args, "--output", str(output)])
    main()
    result = json.loads(output.read_bytes())
    assert result["gains"] == [] and result["unattributed_gains"] == ["new"]
    assert "supplement_proof_required" in result["blockers"]
    assert result["evaluation_mode"] == "engineering"
    with pytest.raises(FileExistsError):
        main()

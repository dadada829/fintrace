"""The offline comparison keeps the frozen roster and prescored review intact."""

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.fintrace_v1_rag_ablation import compare, main, verify_archive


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


def test_missing_and_unreviewed_rows_stay_in_the_denominator(sealed):
    _, _, on, _ = sealed
    on["cases"][0].pop("review")
    on["cases"].pop(1)
    result = compare(*sealed)
    assert result["expected_complete"] == 2 and result["candidate_correct"] == 0
    assert "incomplete_receipts_or_review" in result["blockers"]
    assert "regression" in result["blockers"]
    assert result["on"]["verdicts"]["missing_receipt"] == 1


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
    assert json.loads(output.read_bytes())["gains"] == ["new"]
    with pytest.raises(FileExistsError):
        main()

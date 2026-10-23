"""新候选报告证据完整性；历史 JSON 仅作固定契约夹具。"""

import copy
import json
import shutil
from pathlib import Path

import pytest
from scripts import p6_report_evidence as proof
from scripts import p6_unified_acceptance as acceptance

GOLDEN = Path(__file__).resolve().parents[2] / "docs/review/2026-10-22-p6-report-export-evidence"
FINGERPRINT = "a" * 64
NONCE = "b" * 64


@pytest.fixture
def bundle(tmp_path):
    evidence = tmp_path / "evidence"
    mapping = {
        "dispatch-races-evidence-003": "authorization",
        "integration-agent-006-evidence": "body-boundary",
        "browser-agent-002": "browser",
    }
    for source, target in mapping.items():
        for path in (GOLDEN / source).glob("*.json"):
            destination = evidence / target / path.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            row = json.loads(path.read_text(encoding="utf-8"))
            row.update(candidate_sha256=FINGERPRINT, candidate_nonce=NONCE)
            acceptance.write_json(destination, row)
    recovery = evidence / "recovery"
    recovery.mkdir()
    for name in proof.RECOVERY_NAMES:
        row = {"scenario": name, "candidate_sha256": FINGERPRINT, "candidate_nonce": NONCE}
        if name.startswith("restore-"):
            row.update(startup_ready=name.endswith("-current"), known_receipts=1)
        elif name == "unconfirmed-rollback-repair":
            row.update(
                startup_blocked=True,
                repaired_ready=True,
                pin_preserved=True,
                original_status="unknown",
            )
        else:
            row.update(ready=True, checked_receipts=0)
        acceptance.write_json(recovery / f"{name}.json", row)
    return tmp_path, {"external_nonce": NONCE}


def test_complete_report_bundle_has_nineteen_bound_metadata_files(bundle):
    attempt, candidate = bundle
    assert len(proof.validate(attempt, candidate, FINGERPRINT)) == 19


@pytest.mark.parametrize(
    "mutation",
    [
        "foreign",
        "nonce",
        "missing",
        "duplicate_body",
        "render",
        "download",
        "body",
        "no_lock",
        "restore",
        "unknown_pin",
        "recovery_identity",
    ],
)
def test_report_bundle_rejects_missing_or_semantically_invalid_proof(bundle, mutation):
    attempt, candidate = bundle
    path = attempt / "evidence/browser/report-signoff-export-browser.json"
    row = json.loads(path.read_text(encoding="utf-8"))
    if mutation == "foreign":
        row["candidate_sha256"] = "c" * 64
    elif mutation == "nonce":
        row["candidate_nonce"] = "c" * 64
    elif mutation == "missing":
        path.unlink()
        with pytest.raises(OSError):
            proof.validate(attempt, candidate, FINGERPRINT)
        return
    elif mutation == "duplicate_body":
        original = next((attempt / "evidence/body-boundary").glob("*.json"))
        (original.parent / "body-boundary-duplicate.json").write_bytes(original.read_bytes())
    elif mutation == "render":
        row["full_report_rendered"] = False
    elif mutation == "download":
        row["download"]["sha256"] = "0" * 64
    elif mutation == "body":
        path = next((attempt / "evidence/body-boundary").glob("*.json"))
        row = json.loads(path.read_text(encoding="utf-8"))
        row["body_base64_absent"] = False
    elif mutation == "no_lock":
        path = attempt / "evidence/authorization/withdraw-before-dispatch.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        row["wait"]["blockers"] = []
    elif mutation == "restore":
        path = attempt / "evidence/recovery/restore-created-old.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        row["startup_ready"] = True
    elif mutation == "unknown_pin":
        path = attempt / "evidence/recovery/unconfirmed-rollback-repair.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        row["pin_preserved"] = False
    else:
        path = attempt / "evidence/recovery/approved-unsent.json"
        row = json.loads(path.read_text(encoding="utf-8"))
        row["scenario"] = "foreign-deployment"
    acceptance.write_json(path, row)
    with pytest.raises(ValueError):
        proof.validate(attempt, candidate, FINGERPRINT)


def test_report_group_status_rechecks_json_even_if_junit_is_unchanged(bundle, monkeypatch):
    folder, candidate = bundle
    attempt = folder / "report_export/attempt-000001"
    attempt.mkdir(parents=True)
    shutil.copytree(folder / "evidence", attempt / "evidence")
    expected = [{"classname": "tests.test_report", "name": "test_valid"}]
    candidate.update(groups={"report_export": {"expected": expected}}, external_gates=[])
    monkeypatch.setattr(acceptance, "load_candidate", lambda _: (candidate, FINGERPRINT))
    (attempt / "junit.xml").write_text(
        '<testsuites><testsuite><testcase classname="tests.test_report" name="test_valid"/>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    (attempt / "pytest.log").write_text("passed", encoding="utf-8")
    receipt = {
        "candidate_sha256": FINGERPRINT,
        "returncode": 0,
        "junit_sha256": acceptance.digest(attempt / "junit.xml"),
        "log_sha256": acceptance.digest(attempt / "pytest.log"),
        "evidence_hashes": proof.validate(attempt, candidate, FINGERPRINT),
    }
    acceptance.write_json(attempt / "receipt.json", receipt)
    assert acceptance.status(folder)["status"] == "passed"
    path = attempt / "evidence/browser/report-signoff-export-browser.json"
    row = copy.deepcopy(json.loads(path.read_text(encoding="utf-8")))
    row["browser"] = "HeadlessChrome/changed-but-still-semantic-valid"
    acceptance.write_json(path, row)
    # JSON 仍能通过语义核验，但摘要已变：不得继承原通过回执。
    assert acceptance.status(folder)["status"] == "incomplete"


def test_real_report_files_are_in_one_explicit_group():
    groups = acceptance.groups()
    reports = groups["report_export"]
    assert len(reports) == 6
    assert all("report_" in name for name in reports)
    assert not set(reports).intersection(groups["governance"])

"""公开证据契约单元：历史签名仅作固定夹具，不作本轮 Windows 实测。"""

import copy
import uuid
from pathlib import Path, PureWindowsPath

import pytest
from scripts import p6_unified_acceptance as acceptance
from scripts import p6_windows_evidence as proof

GOLDEN = (
    Path(__file__).resolve().parents[2] / "docs/review/2026-10-21-p6-windows-isolation-evidence"
)
FINGERPRINT = "a" * 64
NONCE = "b" * 64


@pytest.fixture
def bundle(tmp_path):
    for name in proof.FILES:
        src = GOLDEN / name.replace("inbox/", "")
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
    manifest = proof.read(tmp_path, "manifest.json")
    candidate = {
        "external_nonce": NONCE,
        "sources": [{"path": p, "sha256": h} for p, h in manifest["source_hashes"].items()],
    }
    for name in ("manifest.json", "inbox/application-before.json", "inbox/application-after.json"):
        row = proof.read(tmp_path, name)
        row.update(candidate_sha256=FINGERPRINT, candidate_nonce=NONCE)
        acceptance.write_json(tmp_path / name, row)
    return tmp_path, candidate


def test_signed_complete_public_bundle_matches_contract(bundle):
    folder, candidate = bundle
    assert proof.validate(folder, candidate, FINGERPRINT)["passed"]


@pytest.fixture
def storage_bundle(bundle):
    """历史签名只作契约夹具；添加的字段不冒充实际账户运行。"""
    folder, candidate = bundle
    candidate["report_export_qualification"] = True
    prep = proof.read(folder, "preparation.json")
    manifest = proof.read(folder, "manifest.json")
    before = proof.read(folder, "inbox/application-before.json")
    app, anchor = prep["application_sid"], prep["anchor_sid"]
    sddl = f"O:{anchor}G:SYD:PAI(A;OICI;FA;;;{anchor})(A;OICI;FA;;;SY)(A;OICI;0x1301bf;;;{app})"
    manifest["report_export"] = {
        "database_file": str(PureWindowsPath(prep["root"]) / "exports/report.sqlite3"),
        "deployment_id": "a" * 32,
        "storage_id": "b" * 32,
        "max_storage_bytes": 2_097_152,
        "max_receipt_rows": 8,
        "call_timeout_s": 15.0,
    }
    manifest["report_payload_sha256"] = "1" * 64
    file_acl = {"owner_sid": app, "protected": False, "sddl": sddl}
    before["report_export"] = {
        "schema": "p6-windows-report-storage-v1",
        "input_scope": "storage_only_not_p5",
        "mcp_process": {"sid": app, "pid": 888001, "creation_time_100ns": 1},
        "restarted_process": {"sid": app, "pid": 888002, "creation_time_100ns": 2},
        "bytes": 135_000,
        "sha256": "1" * 64,
        "call_ids": [str(uuid.UUID(int=1)), str(uuid.UUID(int=2))],
        "outcomes": ["created", "reused"],
        "artifact_rows": 1,
        "receipt_rows": 2,
        "read_only_write_denied": True,
        "read_only_error_code": 8,
        "journal_mode": "wal",
        "connection_probe_synchronous": 2,
        "restart_current_receipt_verified": True,
        "stderr_body_absent": True,
        "directory_acl": {"owner_sid": anchor, "protected": True, "sddl": sddl},
        "file_acls": {
            name: copy.deepcopy(file_acl)
            for name in ("report.sqlite3", "report.sqlite3-wal", "report.sqlite3-shm")
        },
    }
    acceptance.write_json(folder / "manifest.json", manifest)
    acceptance.write_json(folder / "inbox/application-before.json", before)
    return folder, candidate


def test_new_candidate_requires_storage_even_when_old_anchor_proof_passes(bundle):
    folder, candidate = bundle
    candidate["report_export_qualification"] = True
    with pytest.raises(ValueError, match="存储资格"):
        proof.validate(folder, candidate, FINGERPRINT)


def test_new_storage_contract_keeps_anchor_and_storage_scopes_distinct(storage_bundle):
    folder, candidate = storage_bundle
    result = proof.validate(folder, candidate, FINGERPRINT)
    assert result["report_storage_passed"] is True and result["denials"] == 20
    assert result["report_storage_bytes"] == 135_000


@pytest.mark.parametrize(
    "mutation",
    [
        "sha",
        "foreign_process",
        "same_process",
        "parent_process",
        "readonly",
        "journal",
        "receipt_rows",
        "ambiguous_count",
        "bytes",
        "missing_wal",
        "file_owner",
        "directory_acl",
        "broad_grant",
        "same_calls",
        "restart",
        "body",
        "outside_path",
    ],
)
def test_report_storage_incomplete_or_tampered_proof_fails(storage_bundle, mutation):
    folder, candidate = storage_bundle
    name = "inbox/application-before.json"
    before = proof.read(folder, name)
    row = before["report_export"]
    if mutation == "sha":
        row["sha256"] = "0" * 64
    elif mutation == "foreign_process":
        row["mcp_process"]["sid"] = "S-1-5-18"
    elif mutation == "same_process":
        row["restarted_process"] = copy.deepcopy(row["mcp_process"])
    elif mutation == "parent_process":
        row["mcp_process"]["pid"] = before["identity"]["pid"]
    elif mutation == "readonly":
        row["read_only_write_denied"] = False
    elif mutation == "journal":
        row["journal_mode"] = "delete"
    elif mutation == "receipt_rows":
        row["receipt_rows"] = 1
    elif mutation == "ambiguous_count":
        row["artifact_rows"] = True
    elif mutation == "bytes":
        row["bytes"] = 1_048_577
    elif mutation == "missing_wal":
        row["file_acls"].pop("report.sqlite3-wal")
    elif mutation == "file_owner":
        row["file_acls"]["report.sqlite3"]["owner_sid"] = "S-1-5-18"
    elif mutation == "directory_acl":
        row["directory_acl"]["protected"] = False
    elif mutation == "broad_grant":
        row["file_acls"]["report.sqlite3"]["sddl"] += "(A;OICI;FA;;;WD)"
    elif mutation == "same_calls":
        row["call_ids"][1] = row["call_ids"][0]
    elif mutation == "restart":
        row["restart_current_receipt_verified"] = False
    elif mutation == "body":
        row["stderr_body_absent"] = False
    else:
        manifest = proof.read(folder, "manifest.json")
        manifest["report_export"]["database_file"] = "D:\\outside.sqlite3"
        acceptance.write_json(folder / "manifest.json", manifest)
    acceptance.write_json(folder / name, before)
    with pytest.raises(ValueError):
        proof.validate(folder, candidate, FINGERPRINT)


@pytest.mark.parametrize(
    "mutation",
    [
        "candidate",
        "nonce",
        "same_sid",
        "child_sid",
        "same_pid",
        "denial",
        "duplicate",
        "source",
        "signature",
        "latest",
        "missing",
        "subset_sources",
    ],
)
def test_foreign_incomplete_or_tampered_windows_proof_fails(bundle, mutation):
    folder, candidate = bundle
    name = "inbox/application-before.json"
    row = proof.read(folder, name)
    if mutation == "candidate":
        row["candidate_sha256"] = "c" * 64
    elif mutation == "nonce":
        row["candidate_nonce"] = "c" * 64
    elif mutation == "same_sid":
        name = "preparation.json"
        row = proof.read(folder, name)
        row["anchor_sid"] = row["application_sid"]
    elif mutation == "child_sid":
        row["child"]["identity"]["sid"] = "S-1-5-18"
    elif mutation == "same_pid":
        row["child"]["identity"]["pid"] = row["identity"]["pid"]
    elif mutation == "denial":
        row["denials"][0]["winerror"] = 2
    elif mutation == "duplicate":
        row["denials"][0] = copy.deepcopy(row["denials"][1])
    elif mutation == "source":
        name = "manifest.json"
        row = proof.read(folder, name)
        row["source_hashes"][next(iter(row["source_hashes"]))] = "0" * 64
    elif mutation == "signature":
        name = "public/receipts/00000000000000000001.json"
        row = proof.read(folder, name)
        row["signature_b64"] = "AAAA"
    elif mutation == "latest":
        name = "public/latest.json"
        row = proof.read(folder, name)
        row["chain_seq"] = 100
    elif mutation == "missing":
        (folder / "public/genesis.json").unlink()
    elif mutation == "subset_sources":
        candidate["sources"].pop()
    acceptance.write_json(folder / name, row)
    with pytest.raises((ValueError, OSError)):
        proof.validate(folder, candidate, FINGERPRINT)


@pytest.mark.parametrize("mutation", ["foreign", "artifact", "latest", "missing_hash"])
def test_external_status_rechecks_candidate_artifacts_and_latest_attempt(bundle, mutation):
    folder, candidate = bundle
    candidate["external_gates"] = ["windows_two_identities", "isolated_latency"]
    run = folder / "candidate"
    attempt = run / "external/windows_two_identities/attempt-001"
    target = attempt / "evidence"
    for name in proof.FILES:
        p = target / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((folder / name).read_bytes())
    receipt = {
        "candidate_sha256": FINGERPRINT,
        "candidate_nonce": NONCE,
        "artifact_hashes": {name: acceptance.digest(target / name) for name in proof.FILES},
    }
    acceptance.write_json(attempt / "receipt.json", receipt)
    assert acceptance.external_status(run, candidate, FINGERPRINT)["windows_two_identities"][
        "passed"
    ]
    if mutation == "foreign":
        receipt["candidate_sha256"] = "c" * 64
    elif mutation == "artifact":
        (target / "manifest.json").write_text("{}", encoding="utf-8")
    elif mutation == "latest":
        (attempt.parent / "attempt-002").mkdir()
    else:
        receipt["artifact_hashes"].pop(next(iter(receipt["artifact_hashes"])))
    acceptance.write_json(attempt / "receipt.json", receipt)
    result = acceptance.external_status(run, candidate, FINGERPRINT)
    assert not result["windows_two_identities"]["passed"]
    assert not result["isolated_latency"]["passed"]

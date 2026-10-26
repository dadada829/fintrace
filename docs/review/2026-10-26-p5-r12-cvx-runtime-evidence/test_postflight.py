"""实际登记、原生规则、独立读回及权限证据的完整性验收。"""

# 固定目录须先进入路径；assert 仅用于本测试模块。
# ruff: noqa: E402, S101

import socket
import sys
from pathlib import Path

import pytest

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[3] / "backend"),
]
from common import BASE, ENGINEERING_SID, OWNER_SID, ROOT, database_network_only, load, sha
from run import checked_result

from app.diligence.inputs import DiligenceInputs


def test_persistent_input_matches_prepared_candidate_and_native_rule():
    actual = DiligenceInputs.model_validate(load(BASE / "artifacts/inputs.json"))
    assert actual == DiligenceInputs.model_validate(load(BASE / "prepared-inputs.json"))
    result = checked_result(actual)
    assert result.model_dump(mode="json") == load(BASE / "artifacts/r12-result.json")
    assert load(BASE / "artifacts/registration.json")["input_sha256"] == actual.sha256


def test_engineering_writer_and_two_actual_readers_agree():
    writer = load(BASE / "artifacts/registration.json")
    engineering = load(BASE / "artifacts/engineering-reader.json")
    owner = load(BASE / "artifacts/owner-reader.json")
    assert writer["actor"]["sid"] == engineering["actor"]["sid"] == ENGINEERING_SID
    assert owner["actor"]["sid"] == OWNER_SID
    for record in (engineering, owner):
        assert record["input_sha256"] == writer["input_sha256"]
        assert record["rule_result_sha256"] == writer["rule_result_sha256"]
        assert record["source_and_bundle_rebuilt"] and record["business_read_only"]
    assert load(BASE / "execution-status.json")["status"] == "completed"


def test_seven_actual_qualifications_keep_original_user_receipt():
    actual = DiligenceInputs.model_validate(load(BASE / "artifacts/inputs.json"))
    prior = ROOT / "docs/review/2026-10-26-p5-r12-cvx-binding-evidence/disclosure.json"
    assert actual.disclosures[0].model_dump(mode="json") == load(prior)
    assert len(actual.policy.qualification_hashes) == 7
    assert (
        list(actual.policy.qualification_hashes)
        == load(BASE / "artifacts/registration.json")["qualification_hashes"]
    )


def test_real_effective_privileges_are_limited_to_one_input_table():
    audit = load(BASE / "privilege-audit.json")
    assert audit["actor"]["sid"] == OWNER_SID and audit["read_only"]
    for kind, record in audit["roles"].items():
        assert not any(record["management_privileges"])
        assert not any(record["prohibited_effective_privileges"])
        assert record["registered_input_count"] == 1
        assert record["prepared_by"] == "wyh\\fintrace-engineering;" + ENGINEERING_SID
        assert record["table_privileges"] == (
            [["diligence_inputs", "INSERT"], ["diligence_inputs", "SELECT"]]
            if kind == "writer"
            else [["diligence_inputs", "SELECT"]]
        )


def test_execution_package_and_product_bytes_are_still_frozen():
    manifest = load(BASE / "runtime-manifest.json")
    for relative, digest in manifest["files"].items():
        assert sha((ROOT / relative).read_bytes()) == digest, relative
    deployed = load(BASE / "deployment-receipt.json")
    assert deployed["all_hashes_verified"] and not deployed["maintenance_credentials_copied"]
    assert deployed["engineering_root_owner"] == ENGINEERING_SID


def test_model_and_other_network_attempts_are_blocked_before_connect():
    with (
        database_network_only(),
        socket.socket() as connection,
        pytest.raises(ValueError, match="禁止模型"),
    ):
        connection.connect(("127.0.0.1", 443))


def test_actual_run_does_not_add_gold_or_source_writes():
    registration = load(BASE / "artifacts/registration.json")
    assert registration["registered_input_count"] == 1
    assert (
        registration["new_gold"]
        == registration["source_database_writes"]
        == registration["model_send_attempts"]
        == 0
    )
    assert load(BASE / "database-ready.json")["source_database_preserved"]

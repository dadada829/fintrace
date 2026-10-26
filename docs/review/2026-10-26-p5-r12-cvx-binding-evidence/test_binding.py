"""真实 C4 回查和回执绑定的防错检查；不连接业务库、不制造新判断。"""

from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from app.diligence.inputs import Disclosure
from bind import TIMING, bind, load, validate_readbacks


def test_actual_complete_source_and_prior_judgment_are_bound():
    actual = Disclosure.model_validate(load(BASE / "disclosure.json"))
    assert actual == bind()
    assert (
        actual.source.start == 0
        and actual.source.end == len(actual.source.raw_text) == 591
    )
    assert actual.material is True and actual.classification == "policy_changed"
    assert actual.receipt.actor == "user" and actual.receipt.mode == "human_verified"
    assert actual.change_context.annotation_actor == "codex-source-timing-verification"
    assert actual.receipt.proposition_sha256 == actual.proposition_sha256
    assert actual.receipt.source_sha256 == actual.source.raw_sha256


@pytest.mark.parametrize(
    "field,value",
    [
        ("material", False),
        ("classification", "policy_unchanged"),
        ("entity_id", "00000000-0000-0000-0000-000000000001"),
    ],
)
def test_changed_judgment_or_entity_cannot_reuse_receipt(field, value):
    value_dict = load(BASE / "disclosure.json")
    value_dict[field] = value
    with pytest.raises(ValueError, match="命题不一致"):
        Disclosure.model_validate(value_dict)


@pytest.mark.parametrize("field", ["doc_id", "chunk_id"])
def test_changed_source_identity_cannot_reuse_receipt(field):
    value = load(BASE / "disclosure.json")
    value["source"][field] = "00000000-0000-0000-0000-000000000001"
    with pytest.raises(ValueError, match="命题不一致"):
        Disclosure.model_validate(value)


def test_changed_technical_date_cannot_reuse_human_receipt():
    value = load(BASE / "disclosure.json")
    value["change_context"]["disclosed_on"] = "2026-02-25"
    with pytest.raises(ValueError, match="命题不一致"):
        Disclosure.model_validate(value)


@pytest.mark.parametrize(
    "field,value,error",
    [
        ("raw_text", "omitted", "完整原文"),
        ("source_anchor", "wrong-anchor", "完整原文"),
        ("chunk_min_block_order", 898, "覆盖切片"),
        ("doc_id", "00000000-0000-0000-0000-000000000001", "同一文档"),
    ],
)
def test_two_matching_but_invalid_readbacks_are_rejected(field, value, error):
    owner = load(BASE / "owner-readback.json")
    engineering = load(BASE / "engineering-readback.json")
    for record in (owner, engineering):
        record["source_records"][0][field] = value
    with pytest.raises(ValueError, match=error):
        validate_readbacks(owner, engineering, load(TIMING / "event-proposal.json"))


def test_same_windows_actor_cannot_claim_independent_readback():
    owner = load(BASE / "owner-readback.json")
    engineering = copy.deepcopy(owner)
    with pytest.raises(ValueError, match="独立 Windows 身份"):
        validate_readbacks(owner, engineering, load(TIMING / "event-proposal.json"))


def test_readback_source_version_change_is_rejected():
    owner = load(BASE / "owner-readback.json")
    engineering = load(BASE / "engineering-readback.json")
    for record in (owner, engineering):
        record["probe_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="脚本版本"):
        validate_readbacks(owner, engineering, load(TIMING / "event-proposal.json"))


def test_both_full_environment_checks_passed_under_original_readonly_binding():
    owner = load(BASE / "owner-readback.json")
    engineering = load(BASE / "engineering-readback.json")
    records = validate_readbacks(
        owner, engineering, load(TIMING / "event-proposal.json")
    )
    assert [r["order_index"] for r in records] == [897, 1042, 1045]
    assert [r["covering_chunk_count"] for r in records] == [1, 1, 1]
    assert owner["database_writes"] == engineering["model_send_attempts"] == 0
    assert owner["role"] == "p5_r09c_ro_c3a9a1371a774af5"
    assert load(BASE / "engineering-status.json")["exit_code"] == 0


def test_sorted_imports_start_in_frozen_runtime_without_database_access():
    result = subprocess.run(
        [
            "D:/fintrace-engineering/backend/.venv/Scripts/python.exe",
            "-B",
            (
                "D:/fintrace-engineering/p5-r09-chevron-admission-20261025/execution/docs/review/"
                "2026-10-26-p5-r12-cvx-binding-evidence/read_source.py"
            ),
            "--help",
        ],
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert b"--output" in result.stdout


def test_provenance_preserves_scope_without_service_registration_or_new_gold():
    provenance = load(BASE / "receipt-provenance.json")
    actual = bind()
    assert provenance["disclosure_sha256"] == actual.sha256
    assert provenance["receipt_sha256"] == actual.receipt.sha256
    assert (
        provenance["human_judgment_origin"]["response_exact"] == "已核对原文 值得提醒"
    )
    assert provenance["new_metadata_human_verified"] is False
    assert provenance["service_qualification_registered"] is False
    assert provenance["runtime_admitted"] is False
    assert provenance["new_gold"] == provenance["new_independent_judgments"] == 0

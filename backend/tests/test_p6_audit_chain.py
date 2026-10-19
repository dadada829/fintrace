"""P6 审计 hash 链与外部锚点校验单元测试（ADR-0057 D8）。"""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import Any

import pytest

from app.gating.audit import (
    AnchorReceipt,
    AnchorUnavailableError,
    AuditRow,
    audit_material_text,
    generate_keypair,
    load_anchor_receipt,
    sign_anchor,
    verify_rows,
)
from app.gating.sql import AUDIT_CANONICALIZATION_VERSION, GENESIS_PREV_HASH

pytest.importorskip("cryptography")

CHAIN = "governance"
GENESIS_PAYLOAD_TEXT = '{"chain_id": "governance", "domain": "fintrace-audit-v1"}'


def _row(
    *,
    seq: int,
    prev_hash: str,
    event_type: str,
    payload_text: str,
    chain_id: str = CHAIN,
) -> AuditRow:
    if seq > 0:
        payload = json.loads(payload_text)
        payload["_audit_context"] = {
            "principal_id": "local",
            "run_id": None,
            "call_id": None,
            "approval_id": None,
        }
        payload_text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    digest = audit_material_text(
        chain_id=chain_id,
        canonicalization_version=AUDIT_CANONICALIZATION_VERSION,
        seq=seq,
        prev_hash=prev_hash,
        event_type=event_type,
        payload_text=payload_text,
    )
    return AuditRow(
        chain_id=chain_id,
        seq=seq,
        event_type=event_type,
        principal_id="local",
        run_id=None,
        call_id=None,
        approval_id=None,
        payload=json.loads(payload_text),
        payload_text=payload_text,
        prev_hash=prev_hash,
        hash=digest,
        canonicalization_version=AUDIT_CANONICALIZATION_VERSION,
    )


def build_chain(count: int = 1000) -> list[AuditRow]:
    genesis = _row(
        seq=0,
        prev_hash=GENESIS_PREV_HASH,
        event_type="genesis",
        payload_text=GENESIS_PAYLOAD_TEXT,
    )
    rows = [genesis]
    for seq in range(1, count + 1):
        payload = json.dumps(
            {"event": seq, "nested": {"a": [seq, 1]}},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        rows.append(
            _row(
                seq=seq,
                prev_hash=rows[-1].hash,
                event_type="governance.probe",
                payload_text=payload,
            )
        )
    return rows


def anchor_at(
    rows: list[AuditRow], seq: int, private_key: str, key_id: str = "k1"
) -> AnchorReceipt:
    previous = next(row for row in rows if row.seq == seq)
    previous_chain = GENESIS_PREV_HASH if seq == 0 else rows[0].hash
    return sign_anchor(
        chain_id=CHAIN,
        chain_seq=seq,
        chain_hash=previous.hash,
        prev_chain_hash=previous_chain,
        prev_receipt_hash=None,
        key_id=key_id,
        private_key_b64=private_key,
        signed_at="2026-10-19T00:00:00+00:00",
    )


def test_clean_chain_1000_with_anchor_complete() -> None:
    private, public = generate_keypair()
    rows = build_chain(1000)
    receipt = anchor_at(rows, 1000, private)
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=receipt,
        public_key_b64=public,
    )
    assert result.status == "complete"
    assert result.verified_events == 1001
    assert result.unanchored_tail == 0
    assert result.errors == []


@pytest.mark.parametrize("field", ["principal_id", "run_id", "call_id", "approval_id"])
def test_signed_chain_detects_modified_event_identity(field) -> None:
    private, public = generate_keypair()
    rows = build_chain(2)
    receipt = anchor_at(rows, 2, private)
    changes: dict[str, Any] = {field: "00000000-0000-0000-0000-000000000001"}
    rows[1] = replace(rows[1], **changes)
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=receipt,
        public_key_b64=public,
    )
    assert result.status == "failed", result.as_dict()


def test_legacy_unbound_identity_cannot_claim_complete() -> None:
    private, public = generate_keypair()
    rows = build_chain(1)
    payload_text = '{"legacy": true}'
    legacy = replace(rows[1], payload_text=payload_text, payload={"legacy": True})
    rows[1] = replace(legacy, hash=legacy.expected_hash)
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=anchor_at(rows, 1, private),
        public_key_b64=public,
    )
    assert result.status == "incomplete"
    assert any("未绑定归属" in warning for warning in result.warnings)


def test_unanchored_tail_is_reported_as_internal_only() -> None:
    private, public = generate_keypair()
    rows = build_chain(100)
    receipt = anchor_at(rows, 60, private)
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=receipt,
        public_key_b64=public,
    )
    assert result.status == "internal_only"
    assert result.unanchored_tail == 40
    assert any("未签名" in warning for warning in result.warnings)


def test_missing_anchor_cannot_claim_complete() -> None:
    rows = build_chain(20)
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=None,
        public_key_b64=None,
    )
    assert result.status == "internal_only"
    assert any("外部锚点" in warning for warning in result.warnings)


def test_modified_payload_detected_30_variants() -> None:
    private, public = generate_keypair()
    rows = build_chain(80)
    receipt = anchor_at(rows, 80, private)
    for seq in range(1, 31):
        tampered = copy.deepcopy(rows)
        tampered[seq] = replace(tampered[seq], payload_text='{"event": "tampered"}')
        result = verify_rows(
            tampered,
            expected_chain_id=CHAIN,
            expected_genesis_hash=rows[0].hash,
            anchor=receipt,
            public_key_b64=public,
        )
        assert result.status == "failed"
        assert any("hash 不匹配" in error or "内容被修改" in error for error in result.errors)


def test_modified_hash_detected_30_variants() -> None:
    private, public = generate_keypair()
    rows = build_chain(80)
    receipt = anchor_at(rows, 80, private)
    for seq in range(1, 31):
        tampered = copy.deepcopy(rows)
        tampered[seq] = replace(tampered[seq], hash="0" * 64)
        result = verify_rows(
            tampered,
            expected_chain_id=CHAIN,
            expected_genesis_hash=rows[0].hash,
            anchor=receipt,
            public_key_b64=public,
        )
        assert result.status == "failed"


def test_anchored_truncation_detected_30_variants() -> None:
    private, public = generate_keypair()
    rows = build_chain(80)
    receipt = anchor_at(rows, 80, private)
    for cut in range(1, 31):
        truncated = rows[:-cut]
        result = verify_rows(
            truncated,
            expected_chain_id=CHAIN,
            expected_genesis_hash=rows[0].hash,
            anchor=receipt,
            public_key_b64=public,
        )
        assert result.status == "failed"
        assert any("截断" in error for error in result.errors)


def test_whole_chain_replacement_detected_30_variants() -> None:
    private, public = generate_keypair()
    rows = build_chain(40)
    receipt = anchor_at(rows, 40, private)
    for offset in range(1, 31):
        replaced = build_chain(40)
        replaced[1] = replace(
            replaced[1],
            payload_text=json.dumps({"offset": offset}, sort_keys=True),
        )
        # 重算整条替代链，使其链内自洽；外部 genesis/锚点仍应识别替换。
        rebuilt = [replaced[0]]
        for seq in range(1, len(replaced)):
            rebuilt.append(
                _row(
                    seq=seq,
                    prev_hash=rebuilt[-1].hash,
                    event_type=replaced[seq].event_type,
                    payload_text=replaced[seq].payload_text,
                )
            )
        result = verify_rows(
            rebuilt,
            expected_chain_id=CHAIN,
            expected_genesis_hash=rows[0].hash,
            anchor=receipt,
            public_key_b64=public,
        )
        assert result.status == "failed"


def test_rewritten_history_with_larger_seq_cannot_pass_anchor() -> None:
    private, public = generate_keypair()
    rows = build_chain(40)
    receipt = anchor_at(rows, 40, private)
    forged = build_chain(41)
    # 从 seq 1 起改写并重算，得到“序号更大”的自洽历史。
    rebuilt = [forged[0]]
    for seq in range(1, 42):
        rebuilt.append(
            _row(
                seq=seq,
                prev_hash=rebuilt[-1].hash,
                event_type="governance.probe",
                payload_text=json.dumps({"forged": seq}, sort_keys=True),
            )
        )
    result = verify_rows(
        rebuilt,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=receipt,
        public_key_b64=public,
    )
    assert result.status == "failed"
    assert any("锚点" in error for error in result.errors)


def test_forged_anchor_signature_detected() -> None:
    private, public = generate_keypair()
    rows = build_chain(20)
    receipt = anchor_at(rows, 20, private)
    broken = replace(receipt, signature_b64="AAAA")
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash=rows[0].hash,
        anchor=broken,
        public_key_b64=public,
    )
    assert result.status == "failed"
    assert any("签名" in error for error in result.errors)


def test_anchor_schema_must_be_trusted(tmp_path) -> None:
    (tmp_path / "latest.json").write_text(
        json.dumps(
            {
                "schema": "attacker-receipt",
                "chain_id": CHAIN,
                "chain_seq": 1,
                "chain_hash": "a" * 64,
                "prev_chain_hash": "b" * 64,
                "prev_receipt_hash": None,
                "key_id": "k",
                "signed_at": "2026-10-19T00:00:00+00:00",
                "signature_b64": "AAAA",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AnchorUnavailableError, match="schema"):
        load_anchor_receipt(tmp_path)


def test_genesis_mismatch_detected() -> None:
    rows = build_chain(10)
    result = verify_rows(
        rows,
        expected_chain_id=CHAIN,
        expected_genesis_hash="0" * 64,
        anchor=None,
        public_key_b64=None,
    )
    assert result.status == "failed"
    assert any("genesis" in error for error in result.errors)

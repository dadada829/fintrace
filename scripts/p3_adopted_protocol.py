"""加载真实采纳收据；策略采纳与正式产物就绪分开。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_protocol_contract import ProtocolGates

ROOT = Path(__file__).resolve().parents[1]


def policy(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        k: v
        for k, v in payload.items()
        if k not in {"status", "date", "draft_version", "adoption", "bindings"}
    }


def load_adopted(path: Path) -> ProtocolGates:
    data = json.loads(path.read_bytes())
    receipt_path = path.parent / "adoption.json"
    receipt = json.loads(receipt_path.read_bytes())
    proposal = ROOT / "docs/evaluation/p3/lexical-ab-gates-v1.json"
    text = ROOT / "docs/evaluation/p3/lexical-ab-protocol-v2.md"
    files = json.loads((path.parent / "files.sha256.json").read_bytes())
    if set(files) != {"adoption.json", "gates.json"} or any(
        content_sha256((path.parent / n).read_bytes()) != h for n, h in files.items()
    ):
        raise ValueError("protocol_adoption_artifact_drift")
    original = json.loads(proposal.read_bytes())
    if (
        data["adoption"]["record_sha256"] != content_sha256(receipt_path.read_bytes())
        or receipt["adopted_by"] != "project_owner"
        or receipt["authorization_source"] != "current_user_instruction"
        or receipt["thresholds_or_experiment_policy_changed"] is not False
        or receipt["proposal_sha256"] != content_sha256(proposal.read_bytes())
        or receipt["proposal_protocol_text_sha256"] != content_sha256(text.read_bytes())
        or receipt["policy_sha256"] != canonical_sha256(policy(original))
        or policy(data) != policy(original)
    ):
        raise ValueError("protocol_adoption_receipt_or_policy_mismatch")
    gates = ProtocolGates.model_validate(data)
    if gates.readiness():
        raise ValueError("protocol_policy_incomplete")
    return gates

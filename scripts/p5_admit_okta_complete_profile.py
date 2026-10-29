"""冻结Okta本轮真实完整签收，与CRWD签收分别绑定后登记。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.inputs import DiligenceInputs, ReportingProfile, ReviewReceipt
from app.diligence.peers import compare_peers
from scripts.p5_register_publication_candidate import run

PROPOSAL = ROOT / "docs/review/2026-10-29-p5-r10-okta-profile-review-evidence"
BASE = ROOT / "docs/review/2026-10-29-p5-r10-okta-profile-admission-evidence"
PROPOSITION = "b5b517e30d06464995663c02c99695bd9b9d0f2ae5587a571d975e3fda8f046f"


def prepare():
    proposed = ReportingProfile.model_validate_json(
        (PROPOSAL / "profile-proposal.json").read_bytes()
    )
    if proposed.proposition_sha256 != PROPOSITION or proposed.receipt is not None:
        raise ValueError("签收对象与冻结完整画像不符")
    decision = {
        "actor": "user",
        "question_reference": "request_user_input_async:call_02dc905f7d7b4902a438f7d63c2ed7ad:0",
        "exact_answer": "签收Okta完整候选，仅开发",
        "profile_proposition_sha256": PROPOSITION,
        "scope": (
            "OKTA_complete_profile_group_applicability_"
            + "publication_equivalence_development_only"
        ),
        "economic_group": "OKTA-consolidated-issuer-group",
        "applicable_on": "2026-10-18",
        "statistics_approved": False,
        "production_approved": False,
        "other_profiles_approved": False,
    }
    decision_raw = (json.dumps(decision, ensure_ascii=False, indent=2) + "\n").encode()
    decision_sha = hashlib.sha256(decision_raw).hexdigest()
    receipt = ReviewReceipt(
        source_sha256=proposed.evidence_bundle.primary.requirement.file_sha256,
        proposition_sha256=PROPOSITION,
        actor="user",
        version="adr0065-okta-complete-profile-v1",
        mode="human_verified",
        reason="签收Okta完整候选，仅开发；真实答复凭据SHA=" + decision_sha,
    )
    profile = proposed.model_copy(update={"receipt": receipt})
    previous = (
        ROOT / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence/registered-candidate"
    )
    data = json.loads((previous / "inputs.json").read_bytes())
    case = next(
        p for p in data["peers"] if p["profile"]["evidence_bundle"]["issuer_key"] == "1660134"
    )
    case["profile"] = profile.model_dump(mode="json")
    data["policy"]["qualification_hashes"].extend((profile.evidence_bundle.sha256, receipt.sha256))
    value = DiligenceInputs.model_validate(data)
    crwd = value.target_profile.receipt
    old = ReviewReceipt.model_validate_json(
        (
            ROOT
            / "docs/review/2026-10-29-p5-r10-crwd-profile-admission-evidence/review-receipt.json"
        ).read_bytes()
    )
    if crwd != old:
        raise ValueError("原CRWD签收不能改写")
    evidence = json.loads((previous / "evidence-content.json").read_bytes())
    note = (PROPOSAL / "applicability-proposal.json").read_bytes()
    if hashlib.sha256(note).hexdigest() != profile.evidence_bundle.applicability_evidence_sha256:
        raise ValueError("本次适用性命题字节变化")
    evidence[profile.evidence_bundle.applicability_evidence_sha256] = note.decode()
    evidence[decision_sha] = decision_raw.decode()
    peer_result = compare_peers(value, value.target.snapshot.analysis.periods[0])
    if (
        len(peer_result.values) != 1
        or peer_result.values[0].entity_id != profile.evidence_bundle.entity_id
    ):
        raise ValueError("真实已签收Okta未能通过来源角色及画像门")
    summary = {
        "input_sha256": value.sha256,
        "complete_profiles_reviewed": 2,
        "runtime_profile_gaps": len(value.profile_gaps()),
        "profile_proposition_sha256": PROPOSITION,
        "review_receipt_sha256": receipt.sha256,
        "native_retained_peer_values": len(peer_result.values),
        "native_peer_reason": peer_result.reason,
        "other_two_profiles_approved": False,
        "registered": False,
        "new_gold": 0,
        "model_calls": 0,
    }
    BASE.mkdir(exist_ok=True)
    for name, raw in {
        "user-decision.json": decision_raw,
        "review-receipt.json": (
            json.dumps(receipt.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode(),
        "inputs.json": (
            json.dumps(value.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode(),
        "evidence-content.json": (
            json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
        ).encode(),
        "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode(),
        "native-peer-comparison.json": (
            json.dumps(peer_result.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode(),
    }.items():
        path = BASE / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("不能覆盖本次签收后继")
        path.write_bytes(raw)
    print(json.dumps(summary))
    return frozenset((receipt.sha256, crwd.sha256))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", action="store_true")
    options = parser.parse_args()
    approved = prepare()
    if options.register:
        asyncio.run(run(base=BASE, approved_review_hashes=approved))

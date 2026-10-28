"""绑定本次真实完整画像签收；不迁移旧意见，不放行其他候选或统计。"""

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
from scripts.p5_register_publication_candidate import run

PROPOSAL = ROOT / "docs/review/2026-10-29-p5-r10-crwd-profile-review-evidence"
BASE = ROOT / "docs/review/2026-10-29-p5-r10-crwd-profile-admission-evidence"
PROPOSITION = "f7c93e0cc1de293f6acb29e241f762e4e0de4af0a217dfd432653e79a1397531"


def prepare():
    profile = ReportingProfile.model_validate_json(
        (PROPOSAL / "profile-proposal.json").read_bytes()
    )
    if profile.proposition_sha256 != PROPOSITION or profile.receipt is not None:
        raise ValueError("负责人签收的冻结命题不匹配")
    decision = {
        "actor": "user",
        "question_reference": "request_user_input_async:call_694607e0350a418daea11415e5d8aca6:0",
        "exact_answer": "签收CRWD完整候选，仅开发",
        "profile_proposition_sha256": PROPOSITION,
        "review_packet": "docs/review/2026-10-29-p5-r10-crwd-profile-review-evidence/review.md",
        "scope": "CRWD_complete_profile_group_boundary_applicability_and_fields_development_only",
        "economic_group": "CRWD-consolidated-issuer-group",
        "applicable_on": "2026-10-18",
        "statistics_approved": False,
        "production_approved": False,
        "other_profiles_approved": False,
    }
    decision_raw = (json.dumps(decision, ensure_ascii=False, indent=2) + "\n").encode()
    decision_sha = hashlib.sha256(decision_raw).hexdigest()
    receipt = ReviewReceipt(
        source_sha256=profile.evidence_bundle.primary.requirement.file_sha256,
        proposition_sha256=PROPOSITION,
        actor="user",
        version="adr0065-crwd-complete-profile-v1",
        mode="human_verified",
        reason="签收CRWD完整候选，仅开发；真实答复凭据SHA=" + decision_sha,
    )
    reviewed = profile.model_copy(update={"receipt": receipt})
    previous = ROOT / "docs/review/2026-10-29-p5-r10-primary-publication-evidence"
    data = json.loads((previous / "inputs.json").read_bytes())
    cases = [{"snapshot": data["target"], "profile": data["target_profile"]}, *data["peers"]]
    target = next(c for c in cases if c["profile"]["evidence_bundle"]["issuer_key"] == "1535527")
    data.update(
        target=target["snapshot"],
        target_profile=reviewed.model_dump(mode="json"),
        peers=[c for c in cases if c is not target],
    )
    data["policy"]["qualification_hashes"] = [profile.evidence_bundle.sha256, receipt.sha256]
    value = DiligenceInputs.model_validate(data)
    prefix = "profile:" + str(profile.evidence_bundle.entity_id) + ":"
    if any(g.startswith(prefix) for g in value.profile_gaps()):
        raise ValueError("CRWD画像仍有资格缺口")
    evidence = json.loads((previous / "evidence-content.json").read_bytes())
    note = (PROPOSAL / "applicability-proposal.json").read_bytes()
    if hashlib.sha256(note).hexdigest() != profile.evidence_bundle.applicability_evidence_sha256:
        raise ValueError("适用性命题字节不匹配")
    evidence[profile.evidence_bundle.applicability_evidence_sha256] = note.decode()
    evidence[decision_sha] = decision_raw.decode()
    summary = {
        "input_sha256": value.sha256,
        "complete_profiles_reviewed": 1,
        "target": "CRWD",
        "profile_proposition_sha256": PROPOSITION,
        "review_receipt_sha256": receipt.sha256,
        "evidence_bundle_sha256": profile.evidence_bundle.sha256,
        "runtime_profile_gaps": len(value.profile_gaps()),
        "other_profiles_approved": False,
        "registered": False,
        "new_gold": 0,
        "model_calls": 0,
    }
    BASE.mkdir(exist_ok=True)
    outputs = {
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
    }
    for name, raw in outputs.items():
        path = BASE / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("不得覆盖已签收后继输入")
        path.write_bytes(raw)
    print(json.dumps(summary, ensure_ascii=False))
    return receipt.sha256


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", action="store_true")
    options = parser.parse_args()
    digest = prepare()
    if options.register:
        asyncio.run(run(base=BASE, approved_review_hashes=frozenset((digest,))))

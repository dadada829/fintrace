"""利用明确等价日期证据冻结Okta完整待复核画像，不迁移CRWD签收。"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
from app.diligence.inputs import ReportingProfile

BASE = ROOT / "docs/review/2026-10-29-p5-r10-okta-profile-review-evidence"


def build():
    source = (
        ROOT
        / "docs/review/2026-10-29-p5-r10-okta-pdf-equivalence-evidence"
        / "registered-candidate/inputs.json"
    )
    inputs = json.loads(source.read_bytes())
    case = next(
        c for c in inputs["peers"] if c["profile"]["evidence_bundle"]["issuer_key"] == "1660134"
    )
    template = inputs["target_profile"]
    bundle = case["profile"]["evidence_bundle"]
    dossier_path = (
        ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence/profile-review-dossiers.json"
    )
    dossier = next(d for d in json.loads(dossier_path.read_bytes()) if d["ticker"] == "OKTA")
    if len(bundle["sources"]) != 10 or any(s["published_on"] is None for s in bundle["sources"]):
        raise ValueError("Okta十来源及日期不完整")
    note = {
        "status": "proposal_for_independent_review_not_human_verified",
        "entity_id": bundle["entity_id"],
        "policy_version": "adr0063-a-v1",
        "profile_applicable_on": "2026-10-18",
        "financial_period": case["snapshot"]["snapshot"]["analysis"]["periods"],
        "group_proposition": (
            "Okta, Inc.及其合并子公司作为一个经济集团；该边界及适用时点须独立复核，"
            "不以CIK不同证明独立。"
        ),
        "source_dossier_sha256": hashlib.sha256(dossier_path.read_bytes()).hexdigest(),
        "existing_business_reviews": dossier["existing_business_cost_reviews"],
        "publication_basis": (
            "主PDF与官方ARS的191页完整文字及144dpi像素一致；只封面/封底多一空格，"
            "按ADR-0065跨格式证据绑定2026-05-07，不声称同字节。"
        ),
        "sources": [
            {
                "key": s["requirement"]["key"],
                "file_sha256": s["requirement"]["file_sha256"],
                "doc_id": s["doc_id"],
                "job_id": s["job_id"],
                "published_on": s["published_on"],
            }
            for s in bundle["sources"]
        ],
        "scope": (
            "本说明为完整命题提案，不是适用性批准；"
            + "CRWD签收与旧控制包通过不传播为Okta完整画像批准。"
        ),
    }
    note_raw = (json.dumps(note, ensure_ascii=False, indent=2) + "\n").encode()
    bundle["applicability_evidence_sha256"] = hashlib.sha256(note_raw).hexdigest()
    profile = ReportingProfile(
        economic_group="OKTA-consolidated-issuer-group",
        industry=template["industry"],
        industry_version=template["industry_version"],
        accounting_standard="US_GAAP",
        business_model=template["business_model"],
        available_on=max(date.fromisoformat(s["published_on"]) for s in bundle["sources"]),
        size_band=case["profile"]["size_band"],
        evidence_bundle=bundle,
    )
    summary = {
        "ticker": "OKTA",
        "status": "awaiting_independent_complete_profile_review",
        "profile_proposition_sha256": profile.proposition_sha256,
        "evidence_bundle_sha256": profile.evidence_bundle.sha256,
        "source_count": len(bundle["sources"]),
        "available_on": str(profile.available_on),
        "applicable_on": "2026-10-18",
        "receipt": None,
        "technical_qualification_issued": False,
        "financial_peer_admitted": False,
        "new_gold": 0,
        "model_calls": 0,
        "database_writes": 0,
    }
    BASE.mkdir(exist_ok=True)
    outputs = {
        "applicability-proposal.json": note_raw,
        "profile-proposal.json": (
            json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode(),
        "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode(),
    }
    for name, raw in outputs.items():
        path = BASE / name
        if path.exists() and path.read_bytes() != raw:
            raise ValueError("不得覆盖Okta完整命题")
        path.write_bytes(raw)
    print(json.dumps(summary))


if __name__ == "__main__":
    build()

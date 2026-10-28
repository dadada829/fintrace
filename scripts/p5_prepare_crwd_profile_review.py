"""冻结CRWD完整画像的待复核命题；不创建签收或资格白名单。"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.diligence.inputs import ReportingProfile

BASE = ROOT / "docs/review/2026-10-29-p5-r10-crwd-profile-review-evidence"


def build():
    prior = ROOT / "docs/review/2026-10-29-p5-r10-primary-publication-evidence/inputs.json"
    inputs = json.loads(prior.read_bytes())
    case = next(
        p for p in inputs["peers"] if p["profile"]["evidence_bundle"]["issuer_key"] == "1535527"
    )
    dossier_file = (
        ROOT / "docs/review/2026-10-28-p5-r10-control-review-evidence/profile-review-dossiers.json"
    )
    dossier = next(d for d in json.loads(dossier_file.read_bytes()) if d["ticker"] == "CRWD")
    bundle = case["profile"]["evidence_bundle"]
    if len(bundle["sources"]) != 5 or any(s["published_on"] is None for s in bundle["sources"]):
        raise ValueError("CRWD五来源及日期尚不完整")
    note = {
        "status": "proposal_for_independent_review_not_human_verified",
        "entity_id": bundle["entity_id"],
        "policy_version": "adr0063-a-v1",
        "financial_period": case["snapshot"]["snapshot"]["analysis"]["periods"],
        "profile_applicable_on": bundle["applicable_on"],
        "information_cutoff": inputs["policy"]["information_cutoff"],
        "group_proposition": (
            "CrowdStrike Holdings, Inc.及其合并子公司作为一个经济集团；"
            "不以共享少数机构投资人合并其他发行人。该边界及适用时点须由负责人独立判断。"
        ),
        "time_proposition": (
            "按2026-10-18研究截止及已选择控制来源复核集团；"
            "不由最新来源公开日反推整个报告期控制关系。"
        ),
        "existing_business_reviews": dossier["existing_business_cost_reviews"],
        "source_dossier_sha256": hashlib.sha256(dossier_file.read_bytes()).hexdigest(),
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
        "review_boundary": (
            "原控制包通过只覆盖原件事实与限定条件，不能自动成为本集团及完整画像批准；"
            "本说明本身亦不是批准。"
        ),
    }
    raw = (json.dumps(note, ensure_ascii=False, indent=2) + "\n").encode()
    bundle["applicability_evidence_sha256"] = hashlib.sha256(raw).hexdigest()
    proposed = ReportingProfile(
        economic_group="CRWD-consolidated-issuer-group",
        industry="企业安全SaaS平台订阅",
        industry_version="adr0063-a-v1:security-platform-subscription-map-v1",
        accounting_standard="US_GAAP",
        business_model="平台订阅为主，保留专业服务及原合并GAAP成本边界",
        available_on=max(date.fromisoformat(s["published_on"]) for s in bundle["sources"]),
        size_band=case["profile"]["size_band"],
        evidence_bundle=bundle,
    )
    summary = {
        "ticker": "CRWD",
        "status": "awaiting_independent_complete_profile_review",
        "profile_proposition_sha256": proposed.proposition_sha256,
        "evidence_bundle_sha256": proposed.evidence_bundle.sha256,
        "source_count": len(bundle["sources"]),
        "available_on": str(proposed.available_on),
        "applicable_on": bundle["applicable_on"],
        "receipt": None,
        "technical_qualification_issued": False,
        "financial_peer_admitted": False,
        "new_gold": 0,
        "model_calls": 0,
        "database_writes": 0,
        "note": "适用性说明为待复核命题；哈希存在不等于已批准，未创建运行输入或签收。",
    }
    BASE.mkdir(exist_ok=True)
    outputs = {
        "applicability-proposal.json": raw,
        "profile-proposal.json": (
            json.dumps(proposed.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode(),
        "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode(),
    }
    for name, value in outputs.items():
        path = BASE / name
        if path.exists() and path.read_bytes() != value:
            raise ValueError("不能覆盖待复核命题")
        path.write_bytes(value)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    build()

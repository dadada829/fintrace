"""冻结真实四命题意见及后继缺口的最终有效结果。"""
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bind_review import (
    BASE,
    ROOT,
    checked_inputs,
    control_detail,
    load,
    receipts,
    save,
    sha,
    successor,
)

if __name__ == "__main__":
    checked_inputs()
    reviews = receipts(load(BASE / "decision.json"))
    dossiers = successor(reviews)
    if (
        reviews != load(BASE / "proposition-reviews.json")
        or dossiers != load(BASE / "profile-dossiers.json")
        or control_detail() != load(BASE / "control-detail.json")
    ):
        raise ValueError("后继材料与冻结结果不一致")
    tests = ET.parse(BASE / "tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "11" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("11 项检查未全部通过")
    gold = load(ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json")
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线变化")
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "a9e449e",
            "status": "four_specific_propositions_accepted_full_profiles_pending",
            "decision_events": 1,
            "accepted_propositions": len(reviews),
            "business_cost_reviewed_companies": sum(
                d["independent_business_cost_propositions_reviewed"] for d in dossiers
            ),
            "successor_dossiers": len(dossiers),
            "new_control_detail": 1,
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "full_profiles_approved": 0,
            "runtime_profiles_created": 0,
            "runtime_review_receipts_created": 0,
            "economic_groups_verified": 0,
            "business_peers_admitted": 0,
            "new_gold": 0,
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "new_downloads": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "next_phase": "resolve_exposure_entities_then_control_sources",
            "evidence_sha256": {
                p.name: sha(p.read_bytes())
                for p in sorted(BASE.iterdir())
                if p.is_file()
                and p.suffix in {".py", ".json", ".xml", ".md"}
                and p.name != "summary.json"
            },
        },
    )
    print("1实际答复/4命题/2公司业务成本意见完成；11检查通过；画像、集团、Gold和写库增量0")

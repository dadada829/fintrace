"""固定采纳、精确分带及尚未取得的画像资格；不写旧输入或数据库。"""

# 固定路径先进入模块搜索目录；本机 JUnit 为可信本地产物。
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_policy import BASE, ROOT, build, load, save, sha

if __name__ == "__main__":
    values = build()
    if values != load(BASE / "size-assignments.json"):
        raise ValueError("实际归属与冻结输入不同")
    tests = ET.parse(BASE / "policy-final-tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "31" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("31 项检查未全部通过")
    adr = ROOT / "docs/adr/0063-p5-r10-business-cost-and-size-policy-proposal.md"
    if "已采纳六项原则及方案 A，仅用于后继开发候选" not in adr.read_text(encoding="utf-8"):
        raise ValueError("ADR 未登记实际采纳")
    gold_path = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线变化")
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "f4814fb",
            "status": (
                "six_principles_and_a_adopted_four_size_assignments_verified_profiles_pending"
            ),
            "actual_policy_decisions": 1,
            "six_principles_adopted": True,
            "scheme": "A",
            "scope": "development_candidate_only",
            "policy_version": "adr0063-a-v1",
            "decision_sha256": sha((BASE / "decision.json").read_bytes()),
            "policy_sha256": sha((BASE / "policy.json").read_bytes()),
            "adr_sha256": sha(adr.read_bytes()),
            "snapshot_sources": 4,
            "revenue_facts_consumed": 4,
            "size_assignments": 4,
            "distinct_candidate_bands": len({v["candidate_size_band"] for v in values}),
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "profile_receipts_issued": 0,
            "business_peers_admitted": 0,
            "economic_groups_approved": 0,
            "peer_minimum": None,
            "peer_iqr_multiplier": None,
            "production_enabled": False,
            "database_writes": 0,
            "old_snapshots_changed": 0,
            "model_send_attempts": 0,
            "new_gold": 0,
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "automatic_next_phase": "per_company_profile_propositions_and_remaining_source_gaps",
            "gold_baseline_sha256": sha(gold_path.read_bytes()),
            "evidence_sha256": {
                p.relative_to(BASE).as_posix(): sha(p.read_bytes())
                for p in sorted(BASE.rglob("*"))
                if p.is_file() and p.suffix in {".py", ".json", ".xml"} and p.name != "summary.json"
            },
        },
    )
    print("六原则＋A 已采纳，4 收入／4 归属／31 检查通过；画像及统计参数未批准")

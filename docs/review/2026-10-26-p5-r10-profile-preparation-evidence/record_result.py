"""汇总画像准备、元数据筛选及未获批准的真实边界。"""

# 固定目录先进入路径；本机 JUnit 为可信本地产物。
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dossiers import build
from collect_metadata import BASE, ROOT, load, save, sha

if __name__ == "__main__":
    values = build()
    if values != load(BASE / "profile-dossiers.json"):
        raise ValueError("准备材料变化")
    for relative, digest in load(BASE / "input-bindings.json").items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError("前继证据变化")
    tests = ET.parse(BASE / "tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "15" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("15 项检查未全部通过")
    gold_path = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线变化")
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "b866ea7",
            "status": "four_profile_dossiers_and_filing_metadata_ready_proxy_sources_pending",
            "policy_version": "adr0063-a-v1",
            "profile_dossiers": len(values),
            "annual_metadata_matches": 4,
            "proxy_metadata_candidates": sum(
                len(v["filing_metadata"]["proxy_candidates"]) for v in values
            ),
            "new_metadata_downloads": 2,
            "reused_metadata_snapshots": 2,
            "new_proxy_bodies_read": 0,
            "runtime_profiles_created": 0,
            "profile_receipts_issued": 0,
            "business_peers_admitted": 0,
            "economic_groups_verified": 0,
            "new_human_profile_approvals": 0,
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "new_gold": 0,
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "new_source_families": 0,
            "new_annual_body_files": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "automatic_next_phase": "fixed_issuer_proxy_source_completion_before_group_review",
            "remaining": [
                "新增代理正文及适用持股／控制时点",
                "业务成本影响与完整画像复核",
                "统计参数及M4/M5",
            ],
            "gold_baseline_sha256": sha(gold_path.read_bytes()),
            "evidence_sha256": {
                p.relative_to(BASE).as_posix(): sha(p.read_bytes())
                for p in sorted(BASE.rglob("*"))
                if p.is_file() and p.suffix in {".py", ".json", ".xml"} and p.name != "summary.json"
            },
        },
    )
    print("四案画像准备、4 年报／4 代理元数据定位及 15 检查通过；无运行画像、回执或新 Gold")

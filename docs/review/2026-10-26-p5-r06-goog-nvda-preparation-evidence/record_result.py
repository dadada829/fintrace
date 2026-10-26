"""固定两案准备计数及当前产品字节，不写数据库或替代用户判断。"""

# 固定目录先进入搜索路径；本机 pytest XML 为可信本地产物。
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import BASE, ROOT, build, encoded, load, save, sha

if __name__ == "__main__":
    spec = build()
    if encoded(spec) != (BASE / "source-spec.json").read_bytes():
        raise ValueError("冻结原件或候选变化")
    tests = ET.parse(BASE / "final-tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "15" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("15 项检查未全部通过")
    files = sorted((ROOT / "backend/app").rglob("*.py"))
    files += [BASE / name for name in ("prepare.py", "test_preparation.py", "source-spec.json")]
    save(
        BASE / "bindings.json", {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in files}
    )
    gold = load(ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json")
    if gold["development_gold"] != 74:
        raise ValueError("Gold 基线变化")
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "71057dc",
            "product_commit": "116d54d",
            "status": "two_originals_eight_native_annual_candidates_verified_engineering_pending",
            "originals": 2,
            "candidate_cells": 8,
            "tables": sum(c["parsed_tables"] for c in spec["cases"]),
            "blocks": sum(c["parsed_blocks"] for c in spec["cases"]),
            "period_days": {c["ticker"]: c["period_days"] for c in spec["cases"]},
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "new_judgments": 0,
            "new_gold": 0,
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "database_writes": 0,
            "model_send_attempts": 0,
            "new_source_families": 0,
            "engineer_ingestion_completed": False,
            "new_comparison_policy_adopted": False,
            "threshold_selected": False,
            "automatic_next_phase": (
                "two_original_engineering_ingestion_and_independent_snapshot_readback"
            ),
            "bindings_sha256": sha((BASE / "bindings.json").read_bytes()),
        },
    )
    print("2 原件／8 候选／15 检查通过；工程摄取及独立只读验收自动接续")

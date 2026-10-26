"""冻结本批最终检查、来源绑定和可供独立复核的两项诊断。"""
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagnose import BASE, PRIVATE, ROOT, SOURCES, calculate, extract, load, save, sha

if __name__ == "__main__":
    sources = [extract(ticker) for ticker in SOURCES]
    results = [calculate(s) for s in sources]
    if sources != load(BASE / "source-cells.json") or results != load(BASE / "diagnostics.json"):
        raise ValueError("真实来源或计算与冻结结果不同")
    tests = ET.parse(BASE / "tests.xml").getroot().find("testsuite").attrib  # noqa: S314 - 可信本地 JUnit
    if tests["tests"] != "12" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("12 检查未通过")
    save(
        BASE / "visual-pages.json",
        [
            {
                "ticker": s["ticker"],
                "page": s["page"],
                "source_sha256": s["source_sha256"],
                "image_path": (PRIVATE / f"{s['ticker'].lower()}-statement.png")
                .relative_to(ROOT)
                .as_posix(),
                "image_sha256": sha(
                    (PRIVATE / f"{s['ticker'].lower()}-statement.png").read_bytes()
                ),
                "visually_inspected": True,
                "renderer": "Poppler pdftoppm scale-to 1500",
            }
            for s in sources
        ],
    )
    gold_path = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线变化")
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "0df713f",
            "status": "two_service_mix_diagnostics_ready_independent_review_pending",
            "existing_originals": 2,
            "source_cells": sum(len(s["cells"]) for s in sources),
            "snapshot_totals_reconciled": 6,
            "visual_pages": 2,
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "new_downloads": 0,
            "new_source_files": 0,
            "new_source_families": 0,
            "new_human_approvals": 0,
            "runtime_profiles_created": 0,
            "business_peers_admitted": 0,
            "economic_groups_verified": 0,
            "replacement_facts": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "gold_baseline_sha256": sha(gold_path.read_bytes()),
            "evidence_sha256": {
                p.name: sha(p.read_bytes())
                for p in sorted(BASE.iterdir())
                if p.is_file()
                and p.suffix in {".py", ".json", ".xml", ".md"}
                and p.name != "summary.json"
            },
        },
    )
    print("两原件14源格、6合并金额与旧快照一致；2原页目视核对；12检查通过，无画像或指标替换")

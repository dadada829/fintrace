"""汇总固定四案的控制上下文补证；不批准画像或采纳待决政策。"""

# 固定目录先进入路径；本机 pytest XML 为可信本地产物。
# ruff: noqa: T201

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import BASE, PRIVATE, ROOT, build, load, save, sha

if __name__ == "__main__":
    records = build()
    if records != load(BASE / "source-records.json"):
        raise ValueError("来源命题不一致")
    tests = ET.parse(BASE / "tests.xml").getroot().find("testsuite").attrib  # noqa: S314
    if tests["tests"] != "11" or any(tests[k] != "0" for k in ("failures", "errors", "skipped")):
        raise ValueError("11 项检查未全部通过")
    pages = sorted({(r["ticker"], b["page_no"]) for r in records for b in r["blocks"]})
    save(
        BASE / "visual-review.json",
        {
            "actor": "codex",
            "mode": "source_visual_check_only",
            "pages_reviewed": len(pages),
            "renderer": "existing_local_poppler_pdftoppm",
            "source_pdf_edited": False,
            "new_human_opinion": False,
            "images": [
                {
                    "ticker": ticker,
                    "page_no": page,
                    "path": (PRIVATE / f"{ticker.lower()}-p{page}.png")
                    .relative_to(ROOT)
                    .as_posix(),
                    "sha256": sha((PRIVATE / f"{ticker.lower()}-p{page}.png").read_bytes()),
                }
                for ticker, page in pages
            ],
        },
    )
    gold_path = ROOT / "docs/review/2026-10-25-p5-turnover-review-evidence/label-summary.json"
    gold = load(gold_path)
    if (gold["development_gold"], gold["positive"], gold["negative"]) != (74, 36, 38):
        raise ValueError("Gold 基线变化")
    prior = ROOT / "docs/review/2026-10-25-p5-r10-peer-admission-evidence/summary.json"
    save(
        BASE / "summary.json",
        {
            "baseline_commit": "fc38dc9",
            "status": "four_source_control_context_verified_ultimate_control_and_policy_pending",
            "source_pdfs": 4,
            "source_claims": len(records),
            "consolidation_claims": 4,
            "layout_blocks": sum(len(r["blocks"]) for r in records),
            "visual_pages": len(pages),
            "tests": {k: tests[k] for k in ("tests", "failures", "errors", "skipped", "time")},
            "verified_ultimate_groups": 0,
            "profile_receipts_issued": 0,
            "business_peers_admitted": 0,
            "adr_0063_status": "proposal_pending_actual_user_choice",
            "new_judgments": 0,
            "new_gold": 0,
            "development_gold": 74,
            "positive": 36,
            "negative": 38,
            "new_source_files": 0,
            "new_source_families": 0,
            "source_downloads": 0,
            "database_writes": 0,
            "model_send_attempts": 0,
            "prior_peer_input_status": (
                "three_jobs_nine_primary_facts_three_snapshots_already_completed_not_reingested"
            ),
            "prior_peer_input_summary_sha256": sha(prior.read_bytes()),
            "gold_baseline_sha256": sha(gold_path.read_bytes()),
            "pending": [
                "ADR-0063 六原则及规模方案的实际用户选择",
                "适用时点最终控制证据、独立业务画像复核",
                "统计参数训练及M4/M5",
            ],
            "evidence_sha256": {
                p.relative_to(BASE).as_posix(): sha(p.read_bytes())
                for p in sorted(BASE.rglob("*"))
                if p.is_file() and p.suffix in {".py", ".json", ".xml"} and p.name != "summary.json"
            },
        },
    )
    print("4 固定原件／14 来源命题／15 原块／11 原页及 11 检查通过；政策和画像仍待适用决定")

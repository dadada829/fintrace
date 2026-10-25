"""合并真实复核、独立源金额验证及最终测试报告，不重写旧 Gold 或候选。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture import BASE, ROOT, encoded, sha, write_new
from record_review import payloads
from verify import validate_cases


def main():
    for name, raw in payloads().items():
        if (BASE / name).read_bytes() != raw:
            raise ValueError("实际答复与来源标签后继不符")
    cases = json.loads((BASE / "candidates.json").read_bytes())
    verified = validate_cases(cases)
    if (BASE / "verification.json").read_bytes() != encoded(verified):
        raise ValueError("独立重放结果变化")
    private = ROOT / "backend/var/p5-r12-counterclass-20261025"
    raw = (private / "review-tests-final.xml").read_bytes()
    suite = ElementTree.fromstring(raw).find("testsuite")  # noqa: S314 -- 本机 pytest 报告
    if suite is None or {
        k: int(suite.attrib[k]) for k in ("tests", "failures", "errors", "skipped")
    } != {"tests": 18, "failures": 0, "errors": 0, "skipped": 0}:
        raise ValueError("最终测试分母或结果不符")
    write_new(BASE / "tests.xml", raw)
    old_scan = json.loads((private / "scan.json").read_bytes())
    screening = [
        {
            "ticker": row["source"]["ticker"],
            "source_sha256": row["source"]["sha256"],
            "pronouncement_views_scanned": len(row["blocks"]),
            "selected_for_r12_review": row["source"]["ticker"] == "CVX",
            "disposition": (
                "本批选取已采用且明确声明财务状况/经营结果无影响的原文，实际答复为值得提醒"
                if row["source"]["ticker"] == "CVX"
                else "扫描材料未取得本批所需的明确影响边界；不以扩展披露或尚在评估当作负例"
            ),
            "shared_standard_dependency": "ASU-2023-09",
        }
        for row in old_scan
    ]
    write_new(BASE / "r12-screening.json", encoded(screening))
    outcome = (BASE / "review-outcome.template.md").read_text(encoding="utf-8")
    write_new(BASE / "review-outcome.md", outcome.encode())
    labels = json.loads((BASE / "label-summary.json").read_bytes())
    files = [
        p
        for p in sorted(BASE.iterdir())
        if p.is_file() and p.suffix in {".py", ".json", ".xml"} and p.name != "summary.json"
    ]
    summary = {
        "baseline_commit": "736e2e2",
        "cases_prepared": 4,
        "source_families_selected": 4,
        "r06_complete_annual_comparisons": 3,
        "source_amounts_verified": 12,
        "native_candidate_cells": 10,
        "source_only_meta_cells": 2,
        "r12_passages_verified": 1,
        "r12_sources_screened": len(screening),
        "actual_user_notices": 4,
        "label_result": labels,
        "tests": {k: suite.attrib[k] for k in ("tests", "failures", "errors", "skipped", "time")},
        "new_runtime_admissions": 0,
        "new_database_writes": 0,
        "new_source_families": 0,
        "holdout_bodies_read": 0,
        "model_send_attempts": 0,
        "rounding_comparison": verified["rounding_comparison"],
        "files_sha256": {p.name: sha(p.read_bytes()) for p in files},
    }
    write_new(BASE / "summary.json", encoded(summary))
    sys.stdout.write(
        encoded({"gold": 71, "positive": 33, "negative": 38, "tests_passed": 18}).decode()
    )


if __name__ == "__main__":
    main()

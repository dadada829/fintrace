"""同候选结构修复、独立公司与真实持久验证汇总；历史结果不可覆盖。"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.production import producer_digest


def read(path):
    return json.loads(path.read_bytes())


def main():
    code = producer_digest()
    dev = read(BASE / "verified-candidate.json")
    independent = read(BASE / "independent/verified-candidate.json")
    receivable = read(
        BASE.parent
        / "2026-10-31-other-b1-followup-evidence/receivables-independent/structural-candidate.json"
    )
    cold = read(BASE / "database/result.json")
    stored = read(BASE / "database/reference-cells.json")
    fact_counts = read(BASE / "database/fact-counts.json")
    repeat = read(BASE / "database/read-only-repeat/reference-cells.json")
    for item in (dev, independent, receivable, cold, stored, repeat):
        assert item["app_sha256"] == code
    assert repeat == stored
    cases = list(ET.parse(BASE / "tests.xml").iter("testcase"))
    by_metric, gaps = {}, []
    for batch in (independent, receivable):
        for item in batch["rows"]:
            ref = item["expected"]
            if not ref["expected_qualified"]:
                continue
            metric = by_metric.setdefault(
                ref["metric_code"], {"positive": 0, "correct": 0, "issuers": {}}
            )
            issuer = metric["issuers"].setdefault(
                Path(ref["source"]).name, {"positive": 0, "correct": 0}
            )
            for counts in (metric, issuer):
                counts["positive"] += 1
                counts["correct"] += item["correct"]
            if not item["correct"]:
                gaps.append(item)
    result = {
        "app_sha256": code,
        "development": {
            k: dev[k]
            for k in ("positives", "correct_positive", "negatives", "correct_rejections")
        },
        "independent": {
            k: independent[k] + receivable[k]
            for k in ("positives", "correct_positive", "negatives", "correct_rejections")
        },
        "independent_by_metric": by_metric,
        "remaining_positive_gaps": len(gaps),
        "non_integration": {
            "tests": len(cases),
            **{
                tag: sum(case.find(tag) is not None for case in cases)
                for tag in ("failure", "error", "skipped")
            },
        },
        "database": cold["final"]["identity"][0],
        "cold_counts": cold["final"]["counts"],
        "fact_counts": fact_counts,
        "persisted_qualified": stored["qualified"],
        "persisted_rejected": stored["rejected"],
        "duplicate_upload_unchanged": cold["replay_unchanged"],
        "read_only_repeat_equal": True,
        "formal_holdout_used": False,
        "model_calls": 0,
        "b1_closed": False,
        "b2_started": False,
        "production_enabled": False,
        "fault_scenarios_rerun": False,
    }
    assert result["non_integration"]["failure"] == result["non_integration"]["error"] == 0
    for filename, value in (("summary.json", result), ("remaining-gaps.json", gaps)):
        path = BASE / filename
        if path.exists():
            raise ValueError("禁止覆盖历史结果")
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

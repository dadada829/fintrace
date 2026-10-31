"""汇总同候选证据；只重试失败测试，按测试身份覆盖旧失败状态。"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.production import producer_digest

BASE = Path(__file__).resolve().parent


def read(path):
    return json.loads((BASE / path).read_bytes())


def main():
    code = producer_digest()
    tests = {}
    runs = []
    for name in ("tests.xml", "tests-corrected-witness.xml"):
        root = ET.parse(BASE / name)
        cases = list(root.iter("testcase"))
        for case in cases:
            tests[(case.get("classname"), case.get("name"))] = {
                tag: case.find(tag) is not None for tag in ("failure", "error", "skipped")
            }
        runs.append(
            {
                "file": name,
                "tests": len(cases),
                "failures": sum(c.find("failure") is not None for c in cases),
                "errors": sum(c.find("error") is not None for c in cases),
                "skipped": sum(c.find("skipped") is not None for c in cases),
            }
        )
    batches = {}
    by_metric = {}
    for name in ("development", "independent", "receivables-independent"):
        result = read(f"{name}/independent-result.json")
        assert result["app_sha256"] == code
        batches[name] = {
            k: result[k]
            for k in ("positives", "correct_positive", "negatives", "correct_rejections")
        }
        if name == "development":
            continue
        for item in result["rows"]:
            ref = item["expected"]
            if not ref["expected_qualified"]:
                continue
            metric = by_metric.setdefault(
                ref["metric_code"],
                {"positive": 0, "correct": 0, "issuers": {}},
            )
            metric["positive"] += 1
            metric["correct"] += item["correct"]
            issuer = metric["issuers"].setdefault(
                Path(ref["source"]).name, {"positive": 0, "correct": 0}
            )
            issuer["positive"] += 1
            issuer["correct"] += item["correct"]
    cold, persisted = read("database/result.json"), read("database/reference-cells.json")
    repeat = read("database/read-only-repeat/reference-cells.json")
    assert cold["app_sha256"] == persisted["app_sha256"] == repeat["app_sha256"] == code
    assert persisted == repeat
    result = {
        "app_sha256": code,
        "batches": batches,
        "independent_by_metric": by_metric,
        "independent_correct_positive": sum(
            batches[b]["correct_positive"] for b in ("independent", "receivables-independent")
        ),
        "independent_positive": sum(
            batches[b]["positives"] for b in ("independent", "receivables-independent")
        ),
        "independent_correct_rejections": sum(
            batches[b]["correct_rejections"] for b in ("independent", "receivables-independent")
        ),
        "independent_negative": sum(
            batches[b]["negatives"] for b in ("independent", "receivables-independent")
        ),
        "non_integration_runs": runs,
        "non_integration_effective": {
            "unique_tests": len(tests),
            **{tag: sum(t[tag] for t in tests.values()) for tag in ("failure", "error", "skipped")},
        },
        "cold_database": cold["final"]["identity"][0],
        "cold_counts": cold["final"]["counts"],
        "persisted_qualified": persisted["qualified"],
        "persisted_rejected": persisted["rejected"],
        "replay_unchanged": cold["replay_unchanged"],
        "read_only_repeat_equal": True,
        "b1_closed": False,
        "remaining_independent_positive_gaps": 6,
        "b2_started": False,
        "production_enabled": False,
        "formal_holdout_used": False,
        "model_calls": 0,
        "integration_fault_scenarios_rerun": False,
    }
    destination = BASE / "summary.json"
    if destination.exists():
        raise ValueError("不得覆盖；新增候选须另建记录")
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

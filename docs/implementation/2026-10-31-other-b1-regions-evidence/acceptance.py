"""同一最终候选验收汇总；入口在全部资格、真库与事务检查结束后执行。"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.facts.production import producer_digest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def read(name):
    return json.loads((BASE / name).read_bytes())


def tests(name):
    cases = list(ET.parse(BASE / name).iter("testcase"))
    return {
        "file": name,
        "tests": len(cases),
        **{
            tag: sum(c.find(tag) is not None for c in cases)
            for tag in ("failure", "error", "skipped")
        },
    }


def main():
    if (BASE / "summary.json").exists():
        raise ValueError("不得覆盖验收记录")
    code = producer_digest()
    independent = [
        read(f"{folder}/final-shared-candidate.json")
        for folder in ("next-independent", "coverage-extension", "goodwill-extension")
    ]
    development = [
        read("final-shared-candidate.json"),
        read("development-expanded/final-shared-candidate.json"),
    ]
    cold, stored = (
        read("database-final/result.json"),
        read("database-final/reference-cells.json"),
    )
    contract = [
        read(f"contract-final/{name}")
        for name in (
            "contract-scenarios.json",
            "failed-job-resume.json",
            "ack-loss-replay.json",
        )
    ]
    guards = read("source-guards.json")
    assert guards["status"] == "passed" and len(guards["cases"]) == 3
    assert all(
        r["app_sha256"] == code
        for r in [*independent, *development, cold, stored, *contract, guards]
    )
    for batch in independent + development:
        assert batch["positives"] == batch["correct_positive"]
        assert batch["negatives"] == batch["correct_rejections"]
    metric_rows = {}
    for batch in independent:
        for row in batch["rows"]:
            ref = row["expected"]
            if ref["expected_qualified"]:
                metric_rows.setdefault(ref["metric_code"], []).append(ref)
    coverage = {
        metric: {"qualified": len(rows), "issuers": sorted({r["source"] for r in rows})}
        for metric, rows in metric_rows.items()
    }
    assert set(coverage) == {"accounts_receivable_net", "goodwill", "intangible_assets"}
    assert all(len(r["issuers"]) >= 2 for r in coverage.values())
    suites = [
        tests(name)
        for name in ("notes-final.xml", "shared-final.xml", "integration-final.xml")
    ]
    assert all(s["failure"] == s["error"] == s["skipped"] == 0 for s in suites)
    assert cold["status"] == "passed" and cold["replay_unchanged"]
    assert stored["reader_read_only"]
    assert contract[1]["status"] == "passed" and contract[2]["status"] == "succeeded"
    resources = json.loads(
        (
            ROOT / "backend/var/other-b1-regions-20261031/database-final/resources.json"
        ).read_bytes()
    )
    engine = create_engine(
        make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"),
        hide_parameters=True,
    )
    try:
        with engine.connect() as connection:
            identity = connection.execute(
                text(
                    "SELECT current_database(),current_user,current_setting('transaction_read_only')"
                )
            ).one()
            assert tuple(identity) == (
                resources["database"],
                resources["reader_role"],
                "on",
            )
            counts = dict(
                connection.execute(
                    text(
                        "SELECT count(*) AS total_facts, count(*) FILTER (WHERE superseded_by IS NULL) "
                        "AS active_facts FROM facts"
                    )
                )
                .mappings()
                .one()
            )
    finally:
        engine.dispose()
    assert counts["total_facts"] == cold["final"]["counts"]["facts"]
    result = {
        "app_sha256": code,
        "development": {
            k: sum(r[k] for r in development)
            for k in (
                "positives",
                "correct_positive",
                "negatives",
                "correct_rejections",
            )
        },
        "independent": {
            k: sum(r[k] for r in independent)
            for k in (
                "positives",
                "correct_positive",
                "negatives",
                "correct_rejections",
            )
        },
        "independent_coverage": coverage,
        "tests": suites,
        "non_integration_passed": sum(s["tests"] for s in suites[:2]),
        "integration_passed": suites[2]["tests"],
        "shared_fault_scenarios": len(contract[0]["cases"]) + 2,
        "source_guard_scenarios": len(guards["cases"]),
        "fault_input_scope": "frozen original A17; B1-specific persistence checked by the cold original-file matrix",
        "database": resources["database"],
        "cold_counts": cold["final"]["counts"],
        "fact_counts": counts,
        "persisted_qualified": stored["qualified"],
        "persisted_rejected": stored["rejected"],
        "duplicate_upload_unchanged": True,
        "b1_registered_scope_passed": True,
        "business_gain_proven": False,
        "c5_real_consumer_passed": False,
        "wr_effective": False,
        "production_enabled": False,
        "b2_started": False,
        "formal_holdout_used": False,
        "model_calls": cold["final"]["counts"]["product_model_calls"],
    }
    (BASE / "summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

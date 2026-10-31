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
        read(f"{folder}/final-result.json")
        for folder in (
            "independent-next-retained",
            "independent-prior-negatives",
            "independent-final",
        )
    ]
    development = [
        read(f"{folder}/final-result.json")
        for folder in ("development", "development-followup", "development-netapp")
    ]
    cold, stored = (
        read("database/result.json"),
        read("database/reference-cells.json"),
    )
    contract = [
        read(f"contract/{name}")
        for name in (
            "contract-scenarios.json",
            "failed-job-resume.json",
            "ack-loss-replay.json",
        )
    ]
    guards = read("source-guards.json")
    gain = read("development-gain.json")
    assert gain["app_sha256"] == code and gain["net_new_count"] == 2
    assert gain["old_identities_and_values_and_authorities_and_cells_retained"]
    assert guards["status"] == "passed" and len(guards["cases"]) == 4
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
    assert set(coverage) == {
        "deferred_revenue_total",
        "deferred_revenue_current",
        "deferred_revenue_noncurrent",
    }
    assert all(len(r["issuers"]) >= 2 for r in coverage.values())
    suites = [
        tests(name)
        for name in ("tests-final.xml", "shared-final.xml", "integration.xml")
    ]
    assert all(s["failure"] == s["error"] == s["skipped"] == 0 for s in suites)
    assert cold["status"] == "passed" and cold["replay_unchanged"]
    assert stored["reader_read_only"]
    assert contract[1]["status"] == "passed" and contract[2]["status"] == "succeeded"
    resources = json.loads(
        (ROOT / "backend/var/other-b2-20261031/database/resources.json").read_bytes()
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
        "fault_input_scope": "frozen original A17; B2.1-specific persistence checked by the cold original-file matrix",
        "database": resources["database"],
        "cold_counts": cold["final"]["counts"],
        "fact_counts": counts,
        "persisted_qualified": stored["qualified"],
        "persisted_rejected": stored["rejected"],
        "duplicate_upload_unchanged": True,
        "b2_1_registered_scope_passed": True,
        "b2_complete": False,
        "business_gain_proven": False,
        "development_original_net_new": gain["net_new_count"],
        "wf2_independent_business_gain_proven": False,
        "c5_real_consumer_passed": False,
        "wr_effective": False,
        "production_enabled": False,
        "b2_started": True,
        "formal_holdout_used": False,
        "model_calls": cold["final"]["counts"]["product_model_calls"],
    }
    (BASE / "summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

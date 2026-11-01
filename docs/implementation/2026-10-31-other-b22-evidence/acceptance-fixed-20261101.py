"""Aggregate B2.2 evidence only after every frozen candidate gate has passed."""

import hashlib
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


def main():
    output = BASE / "summary-fixed-20261101.json"
    assert not output.exists(), "Preserve earlier acceptance outputs"
    code = producer_digest()
    freeze = read("freeze-fixed-20261101.json")
    assert code == freeze["app_sha256"]
    for name, digest in freeze["source_hashes"].items():
        assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == digest
    qualification = read("candidate-20261101/qualification-fixed.json")
    independent = read("independent-coverage-fixed-20261101.json")
    preflight = read("preflight-fixed-20261101.json")
    cold = read("database-fixed-20261101/result.json")
    stored = read("database-fixed-20261101/reference-cells.json")
    guards = read("source-guards-fixed-20261101.json")
    contract = [
        read("contract-fixed-20261101/" + name)
        for name in ("contract-scenarios.json", "failed-job-resume.json", "ack-loss-replay.json")
    ]
    assert all(
        r["app_sha256"] == code
        for r in (qualification, independent, preflight, cold, stored, guards, *contract)
    )
    assert all(row["correct"] for row in qualification["rows"])
    assert qualification["positives"] == qualification["correct_positive"] == 96
    assert qualification["negatives"] == qualification["correct_rejections"] == 1597
    assert preflight["checked"] == 96 and not preflight["issues"]
    assert independent["positives"] == independent["correct_positive"] == 15
    assert independent["negatives"] == independent["correct_rejections"] == 428
    assert len(independent["metrics"]) == 4
    assert all(len(m["issuers"]) >= 2 for m in independent["metrics"].values())
    suites = []
    for name, expected in (
        ("final-investment-20261101.xml", 977),
        ("final-compatibility-20261101.xml", 2414),
        ("contract-fixed-tests-20261101.xml", 3),
        ("fixed-zero-contract-20261101.xml", 1),
    ):
        cases = list(ET.parse(BASE / name).iter("testcase"))
        assert len(cases) == expected
        assert all(c.find(tag) is None for c in cases for tag in ("failure", "error", "skipped"))
        suites.append({"file": name, "passed": len(cases)})
    zero = read("fixed-zero-contract-20261101/fixed-zero-source-anchor.json")
    assert zero["app_sha256"] == code and zero["status"] == "passed"
    assert zero["written"] == 1 and zero["active_value"] == "0"
    assert zero["literal_row_anchor_verified"]
    for name, digest in freeze["repository_hashes"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    assert cold["status"] == "passed" and cold["replay_unchanged"]
    assert cold["upload_concurrency"] == 3
    assert cold["initial"]["counts"]["documents"] == 0
    assert cold["final"]["counts"]["documents"] == 72
    assert len(read("database-fixed-20261101/uploads.json")) == 72
    assert stored["reader_read_only"] and len(stored["rows"]) == 1693
    assert stored["qualified"] == 96 and stored["rejected"] == 1597
    assert len(contract[0]["cases"]) == 11
    assert contract[1]["status"] == "passed" and contract[2]["status"] == "succeeded"
    assert guards["status"] == "passed" and len(guards["cases"]) == 16
    assert guards["facts_and_gaps_before"] == guards["facts_and_gaps_after"]
    counts = cold["final"]["counts"]
    assert counts["chunk_embeddings"] == counts["product_model_calls"] == 0
    resources = json.loads(
        (ROOT / "backend/var/other-b22-20261101/fixed/database/resources.json").read_bytes()
    )
    engine = create_engine(
        make_url(resources["reader_url"]).set(drivername="postgresql+psycopg"), hide_parameters=True
    )
    try:
        with engine.connect() as conn:
            identity = conn.execute(
                text(
                    "SELECT current_database(),current_user,current_setting('transaction_read_only')"
                )
            ).one()
            assert tuple(identity) == (resources["database"], resources["reader_role"], "on")
            facts = dict(
                conn.execute(
                    text(
                        "SELECT count(*) AS total_facts, count(*) FILTER (WHERE superseded_by IS NULL) AS active_facts FROM facts"
                    )
                )
                .mappings()
                .one()
            )
    finally:
        engine.dispose()
    assert facts["total_facts"] == counts["facts"] and producer_digest() == code
    result = {
        "app_sha256": code,
        "b22_registered_scope_passed": True,
        "qualification": {
            k: qualification[k]
            for k in ("positives", "correct_positive", "negatives", "correct_rejections")
        },
        "independent": {**independent, "database_verified": True},
        "tests": suites,
        "non_integration_passed": 3391,
        "integration_passed": 4,
        "shared_fault_scenarios": 13,
        "fault_input_scope": "Frozen original A17 shared transaction controls; B2.2 originals separately checked by cold upload and persisted guards",
        "source_guard_scenarios": 16,
        "fixed_zero_source_anchor": zero,
        "database": resources["database"],
        "cold_counts": counts,
        "fact_counts": facts,
        "persisted_qualified": 96,
        "persisted_rejected": 1597,
        "duplicate_upload_unchanged": True,
        "business_gain_proven": False,
        "c5_real_consumer_passed": False,
        "wr_effective": False,
        "production_enabled": False,
        "b2_complete": False,
        "formal_holdout_used": False,
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "passed", "database": resources["database"], "facts": facts}))


if __name__ == "__main__":
    main()

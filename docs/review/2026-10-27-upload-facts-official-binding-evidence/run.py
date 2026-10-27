"""新隔离库的真实上传→主体识别→冻结官方输入→事实落库与reader逐字回查。"""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
PRIVATE = ROOT / "backend/var/upload-facts-official-binding-20261027/final-candidate"
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
from app.config.models import IngestSection
from app.facts.production import producer_digest


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    initial = module("official_binding_application", ROOT / "docs/review/2026-10-26-upload-facts-app-evidence/run.py")
    prior = module("official_binding_financial_checks", ROOT / "docs/review/2026-10-27-upload-facts-boundary-fix-evidence/run.py")
    manifest = BASE / "official-reference-manifest.json"
    manifest_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    def configured_ingest(**kwargs):
        return IngestSection(**kwargs, official_reference_manifest_file=str(manifest), official_reference_manifest_sha256=manifest_sha)
    initial.IngestSection = configured_ingest
    initial.PRIVATE = PRIVATE
    resources = initial.load(PRIVATE / "resources.json")
    assert resources["database"].startswith("fintrace_upload_facts_") and resources["database"] != "fintrace_upload_facts_dd421bba4784"
    cases = initial.sources()
    candidate = producer_digest()
    published = BASE / "application-summary.json"
    if published.exists():
        frozen = initial.load(published)
        assert frozen["producer_app_sha256"] == candidate, "冻结候选已变化，请使用新证据目录及新隔离库"
        assert frozen["manifest_sha256"] == manifest_sha and frozen["database"] == resources["database"]
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        with initial.database_only(resources) as network:
            receipts = loop.run_until_complete(initial.application(resources, cases))
    finally:
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
    assert producer_digest() == candidate
    readback = initial.reader(resources, receipts)
    checks = prior.financial_checks(resources, receipts)
    counts = {}
    for document in readback["documents"]:
        counts[document["ticker"]] = dict(Counter(f["xbrl_agreement"] for f in document["facts"]))
    assert counts == {"CVX": {"match": 54, "no_data": 59}, "RBRK": {"match": 52, "no_data": 26}}, counts
    for receipt in receipts:
        assert receipt["facts"]["result"]["active_fact_validation_counts"] == counts[receipt["ticker"]]
        assert receipt["facts"]["result"]["official_reference"]["manifest_sha256"] == manifest_sha
        assert receipt["facts"]["result"]["external_requests"] == 0
    for name, value in [("application-results.json", receipts), ("reader-results.json", readback), ("financial-checks.json", checks)]:
        if not (BASE / name).exists():
            initial.save(BASE / name, value)
    final_summary = {
        "status": "new_jobs_persist_official_validation_and_old_eleven_checks_passed",
        "producer_app_sha256": candidate, "manifest_sha256": manifest_sha,
        "database": resources["database"], "application_role": resources["app_role"], "reader_role": resources["reader_role"],
        "documents": len(receipts), "auto_identified_documents": sum(r["facts"]["confirmation"] is None for r in receipts),
        "facts_written": sum(r["facts"]["result"]["commit"]["written"] for r in receipts),
        "facts_read_back": sum(len(d["facts"]) for d in readback["documents"]),
        "persisted_validation_counts_by_document": counts,
        "persisted_validation_counts": dict(sum((Counter(value) for value in counts.values()), Counter())),
        "prior_rubrik_snapshot_values_matched": readback["prior_rubrik_snapshot_values_matched"],
        "python_socket_guard": network, "new_downloads": 0, "model_calls": 0, "gold_delta": 0, "production_enabled": False,
    }
    if not published.exists():
        initial.save(published, final_summary)
    print("新作业191条事实：106 match / 85 no_data；旧十一项回归保持，reader只读核对完成")


if __name__ == "__main__":
    main()
    module("persisted_official_individual_checks", BASE / "verify_individual.py").main()

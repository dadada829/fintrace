"""对已归档公开真实交付重计分；独立记录，不冒充当前检索候选的重跑。"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import psycopg
from psycopg.rows import dict_row
from sqlalchemy.engine import make_url

from scripts.p3_evidence_match import SourceCatalog
from scripts.p3_gold_contract import content_sha256, load_gold
from scripts.p3_public_corpus import inventory, runtime_dsn, snapshot
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_public_preaccept import ActualAdapter, candidate_code
from scripts.p3_split_gold import write_new

BASELINE = ROOT / "docs/implementation/2026-10-10-p3-source-context-fix-evidence"
BINDING = ROOT / "docs/evaluation/p3/public-live-binding-v1"


def verify_packet(directory: Path) -> None:
    manifest = json.loads((directory / "files.sha256.json").read_bytes())
    for name, digest in manifest.items():
        path = (directory / name).resolve()
        if (
            not path.is_relative_to(directory.resolve())
            or content_sha256(path.read_bytes()) != digest
        ):
            raise ValueError("input_packet_file_hash_mismatch")


def rescore(output: Path) -> dict[str, Any]:
    verify_packet(BASELINE)
    verify_packet(BINDING)
    gold, gold_hash = load_gold(
        BINDING / "gold.json", BINDING / "gold.access.json", operator="engineer"
    )
    proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
    if (
        len(gold.cases) != 160
        or len(proposals) != 42
        or any(c.split == "holdout" for c in gold.cases)
    ):
        raise ValueError("public_fixed_denominator_invalid")
    positive = {c.gold_id: c for c in gold.cases}
    expected_queries = {c.gold_id: c.query for c in gold.cases}
    expected_queries.update({p["control"]["control_id"]: p["control"]["query"] for p in proposals})
    paths = {p.stem: p for p in (BASELINE / "queries").glob("*.json")}
    if paths.keys() != expected_queries.keys():
        raise ValueError("archived_query_set_drift")
    baseline = {key: json.loads(path.read_bytes()) for key, path in paths.items()}
    if any(
        r["status"] != "executed" or r["bundle"]["query"] != expected_queries[key]
        for key, r in baseline.items()
    ):
        raise ValueError("archived_execution_or_query_drift")
    recipe = json.loads((BINDING / "producer.json").read_bytes())
    previous = json.loads((BASELINE / "summary.json").read_bytes())
    if previous["bound_gold_sha256"] != gold_hash:
        raise ValueError("archived_gold_binding_drift")
    try:
        candidate_code(recipe)
        replay_guard = "passed"
    except ValueError as exc:
        if str(exc) not in {
            "ingestion_dependency_changed_since_production",
            "production_dependency_lock_changed",
        }:
            raise
        replay_guard = str(exc)
    sources, _ = inventory()
    before = snapshot(runtime_dsn("reader"), sources=sources)
    if before["corpus_sha256"] != previous["corpus_sha256"]:
        raise ValueError("archived_delivery_live_corpus_drift")
    write_new(output / "corpus-before.json", before)
    print(json.dumps({"status": "corpus_before_verified", "queries": 202}), flush=True)
    dsn = (
        make_url(runtime_dsn("reader"))
        .set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )
    results = []
    fixture = []
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        identity = conn.execute(
            "SELECT current_database() AS database,current_user AS role,"
            "current_setting('transaction_read_only') AS readonly"
        ).fetchone()
        if identity != {
            "database": "fintrace_eval",
            "role": "fintrace_eval_readonly",
            "readonly": "on",
        }:
            raise ValueError("public_readonly_identity_mismatch")
        adapter = ActualAdapter(
            SourceCatalog.model_validate_json((BINDING / "sources.json").read_bytes()),
            conn,
            recipe["parser_version"],
            json.loads((BINDING / "unit-bindings.json").read_bytes()),
        )
        for key, record in baseline.items():
            bundle = record["bundle"]
            result = {
                "id": key,
                "positive": record["positive"],
                "baseline_result_sha256": content_sha256(paths[key].read_bytes()),
            }
            if key in positive:
                result["score"] = adapter.score(positive[key], bundle)
                result["previous_score"] = record["score"]
                for item in bundle["items"]:
                    if item["source_type"] != "calc":
                        continue
                    input_items = [
                        f
                        for f in bundle["items"]
                        if f["source_type"] == "fact" and f["fact_id"] in item["input_fact_ids"]
                    ]
                    facts = {
                        f["fact_id"]: adapter.fact(f).model_dump(mode="json") for f in input_items
                    }
                    rows = {f["fact_id"]: adapter.rows[f["fact_id"]] for f in input_items}
                    fixture.append(
                        {
                            "case_id": key,
                            "calc": item,
                            "facts": facts,
                            "input_items": input_items,
                            "rows": rows,
                        }
                    )
            else:
                result["expected_status_matched"] = record["expected_status_matched"]
                result["no_numeric_answer"] = record["no_numeric_answer"]
            results.append(result)
        fixture_body = json.loads(
            json.dumps(
                {"schema_version": "p3-returned-calc-fixture-v1", "cases": fixture}, default=str
            )
        )
        write_new(output / "actual-calc-inputs.json", fixture_body)
    after = snapshot(runtime_dsn("reader"), sources=sources)
    if after["corpus_sha256"] != before["corpus_sha256"]:
        raise ValueError("public_corpus_changed_during_rescore")
    write_new(output / "corpus-after.json", after)
    write_new(output / "results.json", results)
    positives = [r for r in results if r["positive"]]
    misses = Counter(
        e for r in positives for c in r["score"]["candidates"] for e in c["miss_reasons"]
    )
    summary = {
        "stage": "archived_public_delivery_rescore",
        "formal_acceptance": False,
        "private_holdout_read": False,
        "fresh_retrieval_executed": False,
        "fresh_latency_measured": False,
        "model_api_calls": 0,
        "current_pipeline_replay_guard": replay_guard,
        "baseline_candidate_code_sha256": previous["candidate_code"]["code_sha256"],
        "baseline_runner_sha256": previous["runner_sha256"],
        "gold_sha256": gold_hash,
        "corpus_sha256": after["corpus_sha256"],
        "positive_denominator": 160,
        "negative_denominator": 42,
        "source_group_numerator": sum(r["score"]["group_numerator"] for r in positives),
        "source_group_denominator": sum(len(c.evidence_groups) for c in gold.cases),
        "complete_positive_sources": sum(r["score"]["complete"] for r in positives),
        "actual_calculation_candidates": len(fixture),
        "validated_calculation_candidates": sum(
            c["source_type"] == "calc" and c["adapted"]
            for r in positives
            for c in r["score"]["candidates"]
        ),
        "calculation_request_denominator": sum(c.route == "calculation" for c in gold.cases),
        "source_miss_reasons": dict(misses),
        "source_improvements": [
            r["id"]
            for r in positives
            if r["score"]["complete"] and not r["previous_score"]["complete"]
        ],
        "source_regressions": [
            r["id"]
            for r in positives
            if not r["score"]["complete"] and r["previous_score"]["complete"]
        ],
        "negative_expected_status_matches": sum(
            r.get("expected_status_matched", False) for r in results
        ),
        "negative_no_numeric_answer": sum(r.get("no_numeric_answer", False) for r in results),
        "rescore_code_files": {
            n: content_sha256((ROOT / n).read_bytes())
            for n in (
                "scripts/p3_calc_adapter.py",
                "scripts/p3_public_preaccept.py",
                "scripts/p3_public_rescore.py",
                "scripts/p3_gold_contract.py",
                "scripts/p3_evidence_match.py",
                "scripts/p3_public_binding.py",
                "scripts/p3_public_corpus.py",
            )
        },
    }
    write_new(output / "summary.json", summary)
    write_new(
        output / "files.sha256.json",
        {p.name: content_sha256(p.read_bytes()) for p in sorted(output.iterdir()) if p.is_file()},
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = rescore(args.output)
        print(
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k not in {"rescore_code_files", "source_miss_reasons"}
                },
                ensure_ascii=False,
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001 — 不打印可能带连接信息的异常。
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

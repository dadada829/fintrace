"""工程身份仅 Train 只读核验来源范围期间修复；不调用模型或读取 Dev 标签。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.rag.evaluation import _constraints_view
from app.rag.query_analysis import retrieval_query
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_accuracy_preaccept import archive_policy
from scripts.p3_public_calibration_probe import archive_reviews, verify_delivery_scope
from scripts.p3_split_gold import write_new


def verify_frozen_files(directory: Path) -> None:
    for name, digest in json.loads((directory / "files.sha256.json").read_bytes()).items():
        path = (directory / name).resolve(strict=True)
        if not path.is_relative_to(directory.resolve()) or file_sha(path) != digest:
            raise ValueError("source_period_probe_frozen_input_drift")


def inspect_train(ctx, output: Path) -> dict:
    parent = ROOT / "backend/var/p3-public-calibration-measurement-v2"
    reference = ROOT / "backend/var/p3-rerank-scope-probe-v1"
    verify_frozen_files(parent)
    verify_frozen_files(reference)
    inputs = json.loads((parent / "inputs.json").read_bytes())
    reference_plan = json.loads((reference / "plan.json").read_bytes())
    if inputs["case_denominator"] != 220 or inputs["paths"][0] != "rerank":
        raise ValueError("source_period_probe_registered_population_invalid")
    if reference_plan["dev_label_rows_parsed"] != 0:
        raise ValueError("source_period_probe_query_reference_not_train_only")
    requests = {r["query_id"]: r for r in inputs["cases"] if r["split"] == "train"}
    reference_queries = {r["query_id"]: r["original_model_query"] for r in reference_plan["cases"]}
    if len(requests) != 135 or len(reference_queries) != 93:
        raise ValueError("source_period_probe_train_denominator_invalid")
    hashes = {
        str(r["doc_id"]): r["file_hash"]
        for r in ctx.connection.execute("SELECT doc_id,file_hash FROM documents").fetchall()
    }
    records, changes = [], []
    positives = intent_equal = scope_equal = query_equal = 0
    period_fields = {
        "period_start",
        "period_end",
        "period_type",
        "period_precision",
        "resolution_sources",
    }
    for index in range(135):
        row = json.loads((parent / "samples" / f"{index:03d}.json").read_bytes())
        if row["split"] != "train" or row["path"] != "rerank":
            raise ValueError("source_period_probe_non_train_window")
        body = RetrieveRequest.model_validate(requests[row["query_id"]]["request"])
        if not {str(d) for d in body.allowed_doc_ids} <= hashes.keys():
            raise ValueError("source_period_probe_live_scope_missing")
        verify_delivery_scope(row["bundle"], body, hashes)
        parsed = _parse(body)
        before, after = row["bundle"]["constraints"], _constraints_view(parsed)
        if any(before[k] != after[k] for k in before if k not in period_fields):
            raise ValueError("source_period_probe_nonperiod_constraint_changed")
        if any(
            before["resolution_sources"][k] != after["resolution_sources"][k]
            for k in before["resolution_sources"]
            if k != "period"
        ):
            raise ValueError("source_period_probe_nonperiod_resolution_changed")
        same_intent = parsed.intent.value == row["bundle"]["intent"]
        same_scope = after["allowed_doc_ids"] == before["allowed_doc_ids"]
        if not same_intent or not same_scope or parsed.query != row["bundle"]["query"]:
            raise ValueError("source_period_probe_query_intent_or_scope_changed")
        intent_equal += same_intent
        scope_equal += same_scope
        if row["query_id"] in reference_queries:
            if retrieval_query(parsed) != reference_queries[row["query_id"]]:
                raise ValueError("source_period_probe_rerank_input_changed")
            query_equal += 1
        if row["nominal_positive"]:
            if before != after:
                raise ValueError("source_period_probe_positive_constraint_changed")
            positives += 1
        if before != after:
            if before["period_end"] != "2024-12-31" or after["period_end"] != "2028-12-31":
                raise ValueError("source_period_probe_unexpected_period_delta")
            changes.append(row["query_id"])
        records.append({"query_id": row["query_id"], "before": before, "after": after})
    if positives != 100 or len(changes) != 6 or query_equal != 93:
        raise ValueError("source_period_probe_expected_changes_not_reproduced")
    write_new(output / "constraint-records.json", records)
    return {
        "status": "train_source_scope_period_verified",
        "train_requests": len(records),
        "positive_constraints_unchanged": positives,
        "intents_unchanged": intent_equal,
        "hard_scopes_unchanged": scope_equal,
        "real_rerank_input_queries_unchanged": query_equal,
        "corrected_period_queries": changes,
        "model_calls": 0,
        "dev_label_rows_parsed": 0,
        "production_thresholds_registered": False,
        "formal_acceptance": False,
        "private_holdout_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity = engineering_identity()
    gates = ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    load_adopted(gates)
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        code = archive_source(args.output)
        policy = archive_policy(gates, args.output)
        archive_reviews(args.output)
        with corpus_guard(
            ROOT / "backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json",
            ROOT / "backend/var/p3-public-rebuild-v4/binding",
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            result = inspect_train(ctx, args.output)
        reviews = json.loads((args.output / "reviews-index.json").read_bytes())["files"]
        for record in [*code, *policy, *reviews]:
            if file_sha(ROOT / record["path"]) != record["sha256"]:
                raise ValueError("source_period_probe_source_or_approval_changed")
        result.update(engineering_identity=identity, guard=ctx.receipt)
        write_new(args.output / "summary.json", result)
        write_new(
            args.output / "files.sha256.json",
            {
                p.relative_to(args.output).as_posix(): file_sha(p)
                for p in sorted(args.output.rglob("*"))
                if p.is_file()
            },
        )
        return 0
    except Exception as exc:  # noqa: BLE001 只公开类型，保留原始证据
        write_new(args.output / "invalid.json", {"valid": False, "error_type": type(exc).__name__})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

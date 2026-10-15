"""在冻结公开响应上执行三项确定性恢复；不访问数据库、模型或私有数据。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from scripts.p3_corpus_guard import file_sha
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import certificate_score
from scripts.p3_support_response_recovery import recover_saved_response

EVIDENCE = ROOT / "docs/implementation/2026-10-14-p3-accuracy-preaccept-evidence"


def load_failed(source: Path) -> tuple[list[tuple[int, dict, dict]], dict[str, str]]:
    """绑定已提交的旧批次摘要，不能选择别的数据或重新处理已有有效行。"""
    index = json.loads((EVIDENCE / "support-tokenflux-incremental-index.json").read_bytes())
    expected = next(r["sha256"] for r in index["logical_files"] if r["path"] == "files.sha256.json")
    if file_sha(source / "files.sha256.json") != expected:
        raise ValueError("support_recovery_unregistered_source")
    manifest = json.loads((source / "files.sha256.json").read_bytes())
    for name, digest in manifest.items():
        path = (source / name).resolve(strict=True)
        if not path.is_relative_to(source.resolve()) or file_sha(path) != digest:
            raise ValueError("support_recovery_frozen_source_drift")
    summary = json.loads((source / "summary.json").read_bytes())
    if (
        summary["registered"] != 40
        or summary["model_calls"] != 40
        or summary["failed_or_not_executed"] != 3
        or not summary["guard"]["before_after_equal"]
        or not summary["guard"]["original_store_before_after_equal"]
    ):
        raise ValueError("support_recovery_original_run_incomplete")
    plans = json.loads((source / "plan.json").read_bytes())["cases"]
    cases = []
    for i, plan in enumerate(plans):
        row = json.loads((source / "samples" / f"{i:03d}.json").read_bytes())
        if row["split"] != "train" or any(plan[k] != row[k] for k in ("query_id", "path", "split")):
            raise ValueError("support_recovery_sample_identity_invalid")
        if row["status"] != "executed":
            cases.append((i, plan, row))
    if [i for i, _, _ in cases] != [3, 13, 39]:
        raise ValueError("support_recovery_registered_failures_changed")
    return cases, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases, manifest = load_failed(args.source)
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    write_new(
        args.output / "source-reference.json",
        {
            "source_manifest_sha256": file_sha(args.source / "files.sha256.json"),
            "source_run": args.source.name,
            "source_summary": json.loads((args.source / "summary.json").read_bytes()),
            "frozen_files_verified": len(manifest),
        },
    )
    write_new(args.output / "plan.json", {"cases": [p for _, p, _ in cases]})
    rows = []
    for i, plan, original in cases:
        row = {
            "query_id": plan["query_id"],
            "path": plan["path"],
            "split": plan["split"],
            "original_window_index": plan["original_window_index"],
            "incremental_window_index": i,
            "original_sample_sha256": manifest[f"samples/{i:03d}.json"],
            "original_sample": original,
            "fresh_model_calls": 0,
        }
        try:
            result, receipt = recover_saved_response(plan["bundle"], original)
            row.update(
                status="recovered_from_frozen_response",
                response=result.model_dump(),
                recovery=receipt,
                certificate_score=certificate_score(plan["bundle"], plan["path"], result),
            )
        except ValueError as exc:
            row.update(status="not_recovered", reason=str(exc).splitlines()[0])
        rows.append(row)
        write_new(args.output / "samples" / f"{i:03d}.json", row)
    # 只证明冻结原件没被改写；不冒充又做了一次实库守卫或工程身份测量。
    for name, digest in manifest.items():
        if file_sha(args.source / name) != digest:
            raise ValueError("support_recovery_original_artifacts_changed")
    if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code):
        raise ValueError("support_recovery_source_code_changed")
    summary = {
        "operation": "offline_frozen_public_response_recovery",
        "operation_user": os.environ.get("USERNAME"),
        "registered": len(cases),
        "recovered": sum(r["status"] == "recovered_from_frozen_response" for r in rows),
        "fresh_model_calls": 0,
        "fresh_database_connections": 0,
        "live_corpus_guard_performed": False,
        "original_frozen_files_unchanged": True,
        "previous_valid_windows_reprocessed": 0,
        "cross_endpoint_thresholds_fitted": 0,
        "original_measurement_failures_rewritten": False,
        "semantic_accuracy_accepted": False,
        "production_behavior_changed": False,
        "dev_labels_read": False,
        "private_holdout_read": False,
        "formal_acceptance": False,
    }
    write_new(args.output / "summary.json", summary)
    write_new(
        args.output / "files.sha256.json",
        {
            p.relative_to(args.output).as_posix(): file_sha(p)
            for p in sorted(args.output.rglob("*"))
            if p.is_file()
        },
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["recovered"] == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""按负责人指示只补既有 Train 无有效结果窗口，不重测已完成或 unknown。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.config.manager import ConfigManager
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_accuracy_preaccept import archive_policy
from scripts.p3_public_calibration_probe import archive_reviews
from scripts.p3_split_gold import write_new
from scripts.p3_support_verification_probe import ADOPTION, measure, validate_model_configuration

OVERRIDE = ROOT / "docs/evaluation/p3/support-verification-tokenflux-v1/adoption.json"


def select_unfinished(plans: list[dict], rows: list[dict]) -> list[dict]:
    if len(plans) != len(rows):
        raise ValueError("support_incremental_source_denominator_mismatch")
    selected = []
    identities = set()
    for index, (plan, row) in enumerate(zip(plans, rows, strict=True)):
        identity = (row["query_id"], row["path"])
        if identity in identities or any(plan[k] != row[k] for k in ("query_id", "path", "split")):
            raise ValueError("support_incremental_source_identity_invalid")
        if row["split"] != "train":
            raise ValueError("support_incremental_non_train_source")
        identities.add(identity)
        if row["status"] == "executed":
            continue  # unknown 是有效保守判断；数值旁路同样不重测。
        if not plan["model_input"]["requirements"]:
            raise ValueError("support_incremental_numeric_bypass_must_not_call_model")
        selected.append({**copy.deepcopy(plan), "original_window_index": index})
    return selected


def load_source() -> tuple[list[dict], dict]:
    source = ROOT / "backend/var/p3-support-verification-train-v3"
    for name, digest in json.loads((source / "files.sha256.json").read_bytes()).items():
        path = (source / name).resolve(strict=True)
        if not path.is_relative_to(source.resolve()) or file_sha(path) != digest:
            raise ValueError("support_incremental_frozen_source_drift")
    summary = json.loads((source / "summary.json").read_bytes())
    if (
        summary["registered"] != 372
        or summary["model_calls"] != 360
        or not summary["guard"]["before_after_equal"]
    ):
        raise ValueError("support_incremental_source_incomplete")
    plans = json.loads((source / "plan.json").read_bytes())["cases"]
    rows = [json.loads((source / "samples" / f"{i:03d}.json").read_bytes()) for i in range(372)]
    selected = select_unfinished(plans, rows)
    if len(selected) != 40:
        raise ValueError("support_incremental_registered_missing_population_changed")
    return selected, {
        "source_manifest_sha256": file_sha(source / "files.sha256.json"),
        "source_summary": summary,
        "source_model_contract": json.loads((source / "model-contract.json").read_bytes()),
        "previously_valid_text_windows_preserved": 320,
        "previous_numeric_bypass_preserved": 12,
        "planned_new_model_calls": 40,
        "original_unknown_windows_requeried": 0,
        "mixed_endpoint_calibration_or_acceptance": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity = engineering_identity()
    config = ConfigManager()
    validate_model_configuration(config)
    if config.llm_base_url.rstrip("/") != "https://tokenflux.dev/v1":
        raise ValueError("support_incremental_requires_requested_tokenflux_endpoint")
    override = json.loads(OVERRIDE.read_bytes())
    if (
        override["base_url"] != config.llm_base_url.rstrip("/")
        or not override["only_unfinished_windows"]
    ):
        raise ValueError("support_incremental_endpoint_or_scope_authorization_invalid")
    adoption = json.loads(ADOPTION.read_bytes())
    if adoption["decision"] != "adopted":
        raise ValueError("support_incremental_owner_adoption_missing")
    frozen_receipts = [(ADOPTION, file_sha(ADOPTION)), (OVERRIDE, file_sha(OVERRIDE))]
    gates_path = ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    gates = load_adopted(gates_path)
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        code = archive_source(args.output)
        policy = archive_policy(gates_path, args.output)
        archive_reviews(args.output)
        write_new(args.output / "adoption.json", adoption)
        write_new(args.output / "endpoint-and-scope-adoption.json", override)
        plans, metadata = load_source()
        write_new(args.output / "source-reference.json", metadata)
        write_new(
            args.output / "plan.json",
            {
                "cases": plans,
                "scope": "only_40_previously_invalid_train_windows",
                "dev_label_rows_parsed": 0,
            },
        )
        with corpus_guard(
            ROOT / "backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json",
            ROOT / "backend/var/p3-public-rebuild-v4/binding",
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            if ctx.manifest.corpus_sha256 != metadata["source_summary"]["guard"]["corpus_sha256"]:
                raise ValueError("support_incremental_corpus_differs_from_original")
            result = asyncio.run(
                measure(plans, args.output, gates.calibration, fit_diagnostic=False)
            )
        reviews = json.loads((args.output / "reviews-index.json").read_bytes())["files"]
        for record in [*code, *policy, *reviews, *adoption["files"]]:
            if file_sha(ROOT / record["path"]) != record["sha256"]:
                raise ValueError("support_incremental_source_or_approval_changed")
        if any(file_sha(path) != digest for path, digest in frozen_receipts):
            raise ValueError("support_incremental_frozen_authorization_changed")
        result.update(
            engineering_identity=identity,
            guard=ctx.receipt,
            only_unfinished_windows=True,
            previously_valid_text_windows_requeried=0,
            unknown_windows_requeried=0,
            cross_endpoint_thresholds_fitted=0,
            private_holdout_read=False,
        )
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
    except Exception as exc:  # noqa: BLE001 原件保留，不暴露密钥
        reason = str(exc) if str(exc).startswith("support_incremental_") else None
        write_new(
            args.output / "invalid.json",
            {"valid": False, "error_type": type(exc).__name__, "reason_code": reason},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

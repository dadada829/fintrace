"""同一 TokenFlux 端点的 29 项 Train 定位输入配对实测，不拟合校准。"""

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
from scripts.p3_split_gold import write_new
from scripts.p3_support_semantic_audit import frozen_run
from scripts.p3_support_verification_probe import (
    measure,
    project_model_input,
    validate_model_configuration,
)


def paired_schedule(plans: list[dict]) -> list[dict]:
    schedule = []
    for pair, plan in enumerate(plans):
        if plan["split"] != "train":
            raise ValueError("support_position_non_train_case")
        old = plan["model_input"]
        new = project_model_input(plan["bundle"], old["constraints"])
        stripped = copy.deepcopy(new)
        stripped.pop("task_scope")
        for item in stripped["items"]:
            item.pop("table_kind")
            for fragment in item["fragments"]:
                fragment.pop("locators")
        if stripped != old:
            raise ValueError("support_position_unplanned_input_difference")
        arms = [("old", old), ("new", new)]
        for arm, payload in arms if pair % 2 == 0 else reversed(arms):
            schedule.append(
                {**copy.deepcopy(plan), "pair_index": pair, "arm": arm, "model_input": payload}
            )
    return schedule


def compare(schedule: list[dict], rows: list[dict]) -> dict:
    if len(schedule) != len(rows):
        raise ValueError("support_position_result_denominator_changed")
    pairs = {}
    for plan, row in zip(schedule, rows, strict=True):
        if any(plan[k] != row[k] for k in ("query_id", "path", "split", "support_label")):
            raise ValueError("support_position_result_identity_changed")
        group = pairs.setdefault(plan["pair_index"], {})
        if plan["arm"] in group:
            raise ValueError("support_position_duplicate_arm")
        group[plan["arm"]] = row
    results = []
    for pair, arms in sorted(pairs.items()):
        if set(arms) != {"old", "new"}:
            raise ValueError("support_position_pair_incomplete")
        before, after = arms["old"], arms["new"]
        comparable = all(r["status"] == "executed" for r in arms.values())
        old_right = (before["verification"] == "supported") == bool(before["support_label"])
        new_right = (after["verification"] == "supported") == bool(after["support_label"])
        results.append(
            {
                "pair_index": pair,
                "query_id": before["query_id"],
                "path": before["path"],
                "support_label": before["support_label"],
                "old": before["verification"],
                "new": after["verification"],
                "comparable": comparable,
                "change": "incomparable_failure"
                if not comparable
                else "improved"
                if new_right and not old_right
                else "regressed"
                if old_right and not new_right
                else "unchanged",
            }
        )
    return {
        "pairs": results,
        "registered_pairs": len(results),
        **{
            key: sum(r["change"] == key for r in results)
            for key in ("improved", "regressed", "unchanged", "incomparable_failure")
        },
        "thresholds_fitted": 0,
        "full_train_or_dev_acceptance": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity = engineering_identity()
    config = ConfigManager()
    validate_model_configuration(config)
    if config.llm_base_url.rstrip("/") != "https://tokenflux.dev/v1":
        raise ValueError("support_position_requires_tokenflux")
    source = ROOT / "backend/var/p3-support-semantic-audit-v1"
    original = ROOT / "backend/var/p3-support-verification-train-v3"
    manifests = [
        (source, frozen_run(source, "support-semantic-audit")),
        (original, frozen_run(original, "support-verification-train-v3")),
    ]
    base = json.loads((original / "plan.json").read_bytes())["cases"]
    targets = []
    for path in sorted((source / "disagreements").glob("*.json")):
        record = json.loads(path.read_bytes())
        plan = base[record["original_window_index"]]
        if any(plan[k] != record[k] for k in ("query_id", "path", "bundle", "model_input")):
            raise ValueError("support_position_frozen_case_changed")
        targets.append(plan)
    if len(targets) != 29 or len({(p["query_id"], p["path"]) for p in targets}) != 29:
        raise ValueError("support_position_registered_population_changed")
    schedule = paired_schedule(targets)
    gates_path = ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    gates = load_adopted(gates_path)
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    policy = archive_policy(gates_path, args.output)
    write_new(
        args.output / "plan.json",
        {
            "cases": schedule,
            "selection": "all_29_frozen_train_disagreements",
            "order": "alternating_old_new_by_pair",
        },
    )
    write_new(
        args.output / "source-reference.json",
        {str(d.relative_to(ROOT)): file_sha(d / "files.sha256.json") for d, _ in manifests},
    )
    try:
        with corpus_guard(
            ROOT / "backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json",
            ROOT / "backend/var/p3-public-rebuild-v4/binding",
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            summary = asyncio.run(
                measure(schedule, args.output, gates.calibration, fit_diagnostic=False)
            )
        rows = [
            json.loads((args.output / "samples" / f"{i:03d}.json").read_bytes()) for i in range(58)
        ]
        write_new(args.output / "paired-results.json", compare(schedule, rows))
        if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in [*code, *policy]):
            raise ValueError("support_position_code_or_policy_changed")
        for directory, manifest in manifests:
            if any(file_sha(directory / name) != digest for name, digest in manifest.items()):
                raise ValueError("support_position_frozen_source_changed")
        summary.update(
            engineering_identity=identity,
            guard=ctx.receipt,
            scope="29_pairs_same_tokenflux_endpoint",
            dev_labels_read=False,
            private_holdout_read=False,
        )
        write_new(args.output / "summary.json", summary)
        write_new(
            args.output / "files.sha256.json",
            {
                p.relative_to(args.output).as_posix(): file_sha(p)
                for p in sorted(args.output.rglob("*"))
                if p.is_file()
            },
        )
        return 0
    except Exception as exc:  # noqa: BLE001 保留失败且不输出凭据
        write_new(
            args.output / "invalid.json",
            {
                "error_type": type(exc).__name__,
                "reason": str(exc) if str(exc).startswith("support_position_") else None,
            },
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

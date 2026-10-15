"""Train 固定问题条件的定向修复与独立控制；不登记阈值、不接触 Dev。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.config.manager import ConfigManager
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_accuracy_preaccept import archive_policy
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import SupportResponse, certificate_score
from scripts.p3_support_conditions import (
    EVIDENCE_SYSTEM,
    QUESTION_SYSTEM,
    QuestionConditions,
    ask_json,
    freeze_conditions,
    question_payload,
    validate_frozen_answer,
)
from scripts.p3_support_response_repair import validate_model_configuration
from scripts.p3_support_semantic_audit import frozen_run, original_train_row
from scripts.p3_support_verification_probe import project_model_input


def select_cases(paired: list[dict], original: list[dict], baseline: Path) -> list[dict]:
    """冻结全部 29 新组；每路另选原序前两正常正例和两独立负例。"""
    targets = [{**copy.deepcopy(p), "cohort": "repair"} for p in paired if p["arm"] == "new"]
    if len(targets) != 29 or len({(p["query_id"], p["path"]) for p in targets}) != 29:
        raise ValueError("support_conditions_target_population_changed")
    excluded = {p["query_id"] for p in targets}
    counts = Counter()
    controls = []
    for p in original:
        if p["query_id"] in excluded or not p["model_input"]["requirements"]:
            continue
        row = original_train_row(p, baseline)
        cohort = "positive_control" if p["support_label"] == 1 else "negative_control"
        if cohort == "negative_control" and row["nominal_positive"]:
            continue
        key = (p["path"], cohort)
        if counts[key] < 2:
            counts[key] += 1
            controls.append({**copy.deepcopy(p), "cohort": cohort})
    if len(controls) != 16 or len(counts) != 8 or any(n != 2 for n in counts.values()):
        raise ValueError("support_conditions_control_population_changed")
    cases = targets + controls
    for p in cases:
        original_train_row(p, baseline)
        p["model_input"] = project_model_input(p["bundle"], p["model_input"]["constraints"])
        p["question_input"] = question_payload(p["model_input"])
        p["question_key"] = canonical_sha256(p["question_input"])
    return cases


def outcomes(plans: list[dict], rows: list[dict]) -> dict:
    if len(plans) != len(rows):
        raise ValueError("support_conditions_result_denominator_changed")
    groups = {}
    for plan, row in zip(plans, rows, strict=True):
        if plan["split"] != "train" or any(
            plan[k] != row[k]
            for k in ("query_id", "path", "support_label", "cohort", "score", "native_item_scores")
        ):
            raise ValueError("support_conditions_result_identity_changed")
        c = groups.setdefault(plan["cohort"], Counter())
        c["registered"] += 1
        if row["status"] != "executed":
            c["failed_or_not_executed"] += 1
            continue
        c["valid"] += 1
        positive, accepted = row["support_label"] == 1, row["verification"] == "supported"
        c["tp" if positive and accepted else "fp" if accepted else "fn" if positive else "tn"] += 1
        c["unknown"] += row["verification"] == "unknown"
    return {k: dict(v) for k, v in groups.items()}


async def measure(plans: list[dict], output: Path, config) -> dict:
    write_new(
        output / "model-contract.json",
        {
            "model": config.llm_model,
            "base_url": config.llm_base_url,
            "question_system": QUESTION_SYSTEM,
            "evidence_system": EVIDENCE_SYSTEM,
            "question_schema": QuestionConditions.model_json_schema(),
            "evidence_schema": SupportResponse.model_json_schema(),
            "question_logical_calls_planned": len({p["question_key"] for p in plans}),
            "evidence_logical_calls_planned": len(plans),
            "concurrency": 1,
            "transient_retries": 0,
            "max_format_repairs": 2,
            "format_repair_cannot_upgrade_original_negative": True,
            "timeout_s": config.file.llm.timeout_s,
        },
    )
    cache, rows = {}, []
    async with httpx.AsyncClient(timeout=config.file.llm.timeout_s) as client:
        for index, plan in enumerate(plans):
            key, question = plan["question_key"], plan["question_input"]
            if key not in cache:
                frozen, trace = await ask_json(
                    client,
                    config,
                    QUESTION_SYSTEM,
                    question,
                    QuestionConditions,
                    lambda value, question=question: freeze_conditions(question, value),
                )
                cache[key] = frozen
                write_new(
                    output / "questions" / f"{key}.json",
                    {
                        "input": question,
                        "frozen": frozen,
                        "http_attempts": trace,
                        "status": "executed" if frozen else "measurement_error",
                    },
                )
            frozen = cache[key]
            row = {
                k: plan[k]
                for k in (
                    "query_id",
                    "split",
                    "path",
                    "actual_path",
                    "support_label",
                    "cohort",
                    "score",
                    "native_item_scores",
                    "question_key",
                )
            }
            row.update(
                status="not_executed",
                verification="question_contract_failed",
                certificate_score=None,
                http_attempts=[],
            )
            if frozen:
                payload = {
                    **copy.deepcopy(plan["model_input"]),
                    "text_task": frozen["text_task"],
                    "frozen_conditions": [c["text"] for c in frozen["conditions"]],
                }
                write_new(output / "inputs" / f"{index:03d}.json", payload)
                result, trace = await ask_json(
                    client,
                    config,
                    EVIDENCE_SYSTEM,
                    payload,
                    SupportResponse,
                    lambda value, bundle=plan["bundle"], frozen=frozen: validate_frozen_answer(
                        bundle, frozen, value
                    ),
                )
                row.update(
                    http_attempts=trace,
                    status="executed" if result else "measurement_error",
                    verification=result.decision if result else "failed",
                )
                if result:
                    row.update(
                        response=result.model_dump(),
                        certificate_score=certificate_score(plan["bundle"], plan["path"], result),
                    )
            write_new(output / "samples" / f"{index:03d}.json", row)
            rows.append(row)
            print(
                json.dumps(
                    {"completed": len(rows), "registered": len(plans), "status": row["status"]}
                ),
                flush=True,
            )
    return {
        "outcomes": outcomes(plans, rows),
        "thresholds_fitted": 0,
        "dev_labels_read": False,
        "private_holdout_read": False,
        "production_behavior_changed": False,
        "formal_acceptance": False,
        "frozen_prior_baseline_not_concurrent_ab": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity, config = engineering_identity(), ConfigManager()
    validate_model_configuration(config)
    if config.llm_base_url.rstrip("/") != "https://tokenflux.dev/v1":
        raise ValueError("support_conditions_requires_tokenflux")
    paired = ROOT / "backend/var/p3-support-position-pairs-v1"
    original = ROOT / "backend/var/p3-support-verification-train-v3"
    sources = [
        (paired, frozen_run(paired, "support-position-pairs")),
        (original, frozen_run(original, "support-verification-train-v3")),
    ]
    plans = select_cases(
        json.loads((paired / "plan.json").read_bytes())["cases"],
        json.loads((original / "plan.json").read_bytes())["cases"],
        ROOT / "backend/var/p3-public-calibration-measurement-v2",
    )
    gates_path = ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    load_adopted(gates_path)
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    policy = archive_policy(gates_path, args.output)
    write_new(
        args.output / "plan.json",
        {
            "cases": plans,
            "control_selection": "first_two_per_path_per_class_excluding_all_target_queries",
            "source_manifests": {
                str(d.relative_to(ROOT)): file_sha(d / "files.sha256.json") for d, _ in sources
            },
        },
    )
    try:
        with corpus_guard(
            ROOT / "backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json",
            ROOT / "backend/var/p3-public-rebuild-v4/binding",
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            summary = asyncio.run(measure(plans, args.output, config))
        if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in [*code, *policy]):
            raise ValueError("support_conditions_code_or_policy_changed")
        for directory, manifest in sources:
            if any(file_sha(directory / name) != digest for name, digest in manifest.items()):
                raise ValueError("support_conditions_source_changed")
        summary.update(engineering_identity=identity, guard=ctx.receipt)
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
    except Exception as exc:  # noqa: BLE001 保留失败，不输出凭据
        write_new(
            args.output / "invalid.json",
            {
                "error_type": type(exc).__name__,
                "reason": str(exc) if str(exc).startswith("support_conditions_") else None,
            },
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

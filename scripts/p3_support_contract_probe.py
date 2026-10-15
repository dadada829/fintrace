"""继续修复授权下的新契约32窗口回归；含剩余问题、固定控制及真实关系正证书。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.config.manager import ConfigManager
from scripts.p3_corpus_guard import file_sha
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import certificate_score, validate_certificate
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_contract import (
    CONTRACT_SYSTEM,
    VERSION,
    isolated_input,
    parse_with_layout,
    response_schema,
)
from scripts.p3_support_model_trial import ADOPTION, BASE, MODEL, adopted
from scripts.p3_support_relations import (
    is_capacity_question,
    qualify_foundry_direction,
    qualify_project_scope,
)
from scripts.p3_support_response_recovery import recover_saved_response
from scripts.p3_support_semantic_audit import frozen_run, original_train_row
from scripts.p3_support_task_view import _PROJECT
from scripts.p3_support_verification_probe import project_model_input

PLAN = "docs/evaluation/p3/support-contract-repair-v1/plan.json"
CODE = [
    "scripts/p3_support_contract.py",
    "scripts/p3_support_relations.py",
    "scripts/p3_support_contract_probe.py",
]


def select_cases(
    pro: list[dict],
    rows: list[dict],
    incoming: list[tuple[int, dict]],
    project_positive: tuple[int, dict],
) -> list[dict]:
    if len(pro) != 45 or len(rows) != 45:
        raise ValueError("support_contract_probe_source_population_changed")
    controls, targets = [], []
    for index, (p, row) in enumerate(zip(pro, rows, strict=True)):
        if any(
            p[k] != row[k]
            for k in ("query_id", "path", "support_label", "cohort", "score", "native_item_scores")
        ):
            raise ValueError("support_contract_probe_source_identity_changed")
        p = {**copy.deepcopy(p), "source_run": "p3-support-model-pro-v1", "source_index": index}
        if p["cohort"] != "repair":
            controls.append(p)
            continue
        decision = row["verification"]
        failed = row["status"] != "executed"
        if failed:
            try:
                recovered, _ = recover_saved_response(p["bundle"], row)
            except (ValueError, KeyError, IndexError, TypeError):
                pass
            else:
                failed, decision = False, recovered.decision
        if failed or ((decision == "supported") != bool(p["support_label"])):
            targets.append(p)
    positive = [
        {
            **copy.deepcopy(p),
            "source_run": "p3-support-verification-train-v3",
            "source_index": index,
            "cohort": "incoming_control",
            "base_support_label": p["support_label"],
        }
        for index, p in incoming
    ]
    project_index, project = project_positive
    project = {
        **copy.deepcopy(project),
        "source_run": "p3-support-verification-train-v3",
        "source_index": project_index,
        "cohort": "project_control",
        "base_support_label": project["support_label"],
    }
    cases = controls + targets + positive + [project]
    if (
        len(controls) != 16
        or len(targets) != 9
        or len(positive) != 6
        or len({(p["query_id"], p["path"]) for p in cases}) != 32
        or any(p["split"] != "train" for p in cases)
    ):
        raise ValueError("support_contract_probe_registered_population_changed")
    return cases


def frozen_plan(cases: list[dict], manifests: dict) -> dict:
    return {
        "schema_version": "p3-support-contract-repair-engineering-plan-v1",
        "authorization_basis": {
            "owner_model_permission_receipt": ADOPTION,
            "owner_model_permission_receipt_sha256": file_sha(ROOT / ADOPTION),
            "owner_followup_request_verbatim": "继续修",
            "scope_kind": "engineering_selected_regression_within_authorized_repair",
            "new_owner_signature_for_individual_windows_claimed": False,
        },
        "model": MODEL,
        "base_url": BASE,
        "contract_version": VERSION,
        "max_http_requests": 32,
        "format_repairs": 0,
        "network_retries": 0,
        "max_tokens": 8192,
        "readiness_windows": 3,
        "production_model_changed": False,
        "full_train_or_dev_authorized": False,
        "source_manifests": manifests,
        "source_code": {p: file_sha(ROOT / p) for p in CODE},
        "system_sha256": canonical_sha256(CONTRACT_SYSTEM),
        "cases": [
            {
                "index": index,
                "query_id": p["query_id"],
                "path": p["path"],
                "cohort": p["cohort"],
                "source_run": p["source_run"],
                "source_index": p["source_index"],
                "input_sha256": isolated_input(
                    project_model_input(p["bundle"], p["model_input"]["constraints"])
                )["input_sha256"],
            }
            for index, p in enumerate(cases)
        ],
    }


async def measure(cases: list[dict], output: Path, config, *, transport=None) -> dict:
    if len(cases) != 32:
        raise ValueError("support_contract_probe_request_budget_population_changed")
    rows, halted = [], False
    async with httpx.AsyncClient(timeout=config.file.llm.timeout_s, transport=transport) as client:
        for index, p in enumerate(cases):
            row = {
                k: p[k]
                for k in (
                    "query_id",
                    "split",
                    "path",
                    "actual_path",
                    "cohort",
                    "support_label",
                    "base_support_label",
                    "score",
                    "native_item_scores",
                )
            }
            row.update(
                status="not_executed",
                verification="readiness_failed",
                certificate_score=None,
                http_attempts=[],
            )
            if not halted:
                payload = isolated_input(
                    project_model_input(p["bundle"], p["model_input"]["constraints"])
                )
                schema = response_schema(payload)
                write_new(output / "inputs" / f"{index:03d}.json", payload)
                attempt = {}
                row["http_attempts"].append(attempt)
                started = time.perf_counter()
                try:
                    response = await client.post(
                        BASE + "/chat/completions",
                        headers={"Authorization": "Bearer " + config.llm_api_key},
                        json={
                            "model": MODEL,
                            "messages": [
                                {
                                    "role": "system",
                                    "content": CONTRACT_SYSTEM
                                    + "\nJSON schema:\n"
                                    + json.dumps(schema, ensure_ascii=False),
                                },
                                {
                                    "role": "user",
                                    "content": json.dumps(payload, ensure_ascii=False),
                                },
                            ],
                            "response_format": {"type": "json_object"},
                            "max_tokens": 8192,
                            "thinking": {"type": "disabled"},
                        },
                    )
                    attempt.update(
                        http_status=response.status_code,
                        response_text=response.text.replace(config.llm_api_key, "[REDACTED]"),
                    )
                    response.raise_for_status()
                    body = response.json()
                    if (
                        body.get("model") != MODEL
                        or body["choices"][0].get("finish_reason") != "stop"
                    ):
                        raise ValueError(
                            "support_contract_probe_response_model_or_completion_invalid"
                        )
                    value = json.loads(body["choices"][0]["message"]["content"])
                    raw, layout = parse_with_layout(p["bundle"], payload, value)
                    directional, direction = qualify_foundry_direction(
                        payload["query"], p["bundle"], raw
                    )
                    effective, project = qualify_project_scope(p["bundle"], payload, directional)
                    row.update(
                        status="executed",
                        raw_contract_response=value,
                        contract_derived_decision=raw.decision,
                        canonical_response_before_qualification=raw.model_dump(),
                        verification=effective.decision,
                        response=effective.model_dump(),
                        qualification={
                            "layout": layout,
                            "direction": direction,
                            "project": project,
                        },
                        certificate_score=certificate_score(p["bundle"], p["path"], effective),
                    )
                    attempt["validated"] = True
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                    row.update(status="measurement_error", verification="failed")
                    attempt.update(
                        error_type=type(exc).__name__,
                        reason_code=None
                        if isinstance(exc, httpx.HTTPError)
                        else str(exc).splitlines()[0],
                    )
                    if hasattr(exc, "details"):
                        attempt["details"] = exc.details
                    halted = index < 3
                finally:
                    attempt["seconds"] = time.perf_counter() - started
            write_new(output / "samples" / f"{index:03d}.json", row)
            rows.append(row)
            print(
                json.dumps(
                    {"completed": len(rows), "registered": len(cases), "status": row["status"]}
                ),
                flush=True,
            )
    return {
        "outcomes": outcomes(cases, rows),
        "contract_derived_outcomes_before_qualification": outcomes(
            cases,
            [{**r, "verification": r.get("contract_derived_decision", "failed")} for r in rows],
        ),
        "http_requests": sum(len(r["http_attempts"]) for r in rows),
        "readiness_failed": halted,
        "new_dev_labels_read": False,
        "private_holdout_read": False,
        "thresholds_fitted": 0,
        "production_model_changed": False,
        "formal_acceptance": False,
        "frozen_source_replay_not_live_corpus_or_fullchain": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--freeze-plan", type=Path)
    group.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = ConfigManager()
    adopted(ROOT, config)  # 核验负责人型号许可；本轮另有冻结回归范围，不延长旧45次试验。
    base = ROOT / "backend/var"
    frozen = [
        (base / name, frozen_run(base / name, prefix))
        for name, prefix in [
            ("p3-support-model-pro-v1", "support-model-pro"),
            ("p3-support-verification-train-v3", "support-verification-train-v3"),
        ]
    ]
    pro = json.loads((frozen[0][0] / "plan.json").read_bytes())["cases"]
    original = json.loads((frozen[1][0] / "plan.json").read_bytes())["cases"]
    for p in pro:
        original_train_row(
            {**p, "support_label": p["base_support_label"]},
            base / "p3-public-calibration-measurement-v2",
        )
    incoming, project_positive = [], None
    for index, p in enumerate(original):
        original_train_row(p, base / "p3-public-calibration-measurement-v2")
        if p["support_label"] == 1 and is_capacity_question(p["model_input"]["query"]):
            incoming.append((index, p))
        if (
            project_positive is None
            and p["support_label"] == 1
            and len(_PROJECT.findall(p["model_input"]["query"])) == 1
        ):
            row = json.loads((frozen[1][0] / "samples" / f"{index:03d}.json").read_bytes())
            if row["status"] == "executed" and row["verification"] == "supported":
                validate_certificate(p["bundle"], row["response"])
                project_positive = (index, p)
    if project_positive is None:
        raise ValueError("support_contract_probe_project_positive_missing")
    cases = select_cases(
        pro,
        [json.loads((frozen[0][0] / "samples" / f"{i:03d}.json").read_bytes()) for i in range(45)],
        incoming,
        project_positive,
    )
    plan = frozen_plan(
        cases, {str(d.relative_to(ROOT)): file_sha(d / "files.sha256.json") for d, _ in frozen}
    )
    if args.freeze_plan:
        write_new(args.freeze_plan, plan)
        return 0
    identity = engineering_identity()
    plan_path = ROOT / PLAN
    if json.loads(plan_path.read_bytes()) != plan:
        raise ValueError("support_contract_probe_frozen_plan_changed")
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    write_new(args.output / "plan.json", {"frozen_plan": plan, "cases": cases})
    write_new(
        args.output / "model-contract.json",
        {
            "system": CONTRACT_SYSTEM,
            "base_url": BASE,
            "model": MODEL,
            "max_http_requests": 32,
            "format_repairs": 0,
            "network_retries": 0,
            "production_config_model_unchanged": config.llm_model,
        },
    )
    summary = asyncio.run(measure(cases, args.output, config))
    if (
        any(file_sha(d / n) != digest for d, manifest in frozen for n, digest in manifest.items())
        or any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code)
        or json.loads(plan_path.read_bytes()) != plan
    ):
        raise ValueError("support_contract_probe_frozen_source_or_code_changed")
    for p in cases:
        original_train_row(
            {**p, "support_label": p["base_support_label"]},
            base / "p3-public-calibration-measurement-v2",
        )
    adopted(ROOT, config)
    summary.update(engineering_identity=identity, frozen_sources_before_after_equal=True)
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


if __name__ == "__main__":
    raise SystemExit(main())

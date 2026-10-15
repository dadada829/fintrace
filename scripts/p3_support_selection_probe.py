"""仅继续旧32计划中未执行的30窗；先前两响应只做来源选择投影，不新增重试。"""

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
from scripts.p3_support_certificates import certificate_score
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_contract_probe import PLAN as OLD_PLAN
from scripts.p3_support_model_trial import ADOPTION, BASE, MODEL, adopted
from scripts.p3_support_relations import qualify_foundry_direction, qualify_project_scope
from scripts.p3_support_selection import (
    SYSTEM,
    native_input,
    project_v1_selection,
)
from scripts.p3_support_selection_encoding import compatible_schema, decode_selection
from scripts.p3_support_semantic_audit import original_train_row
from scripts.p3_support_verification_probe import project_model_input

PLAN = "docs/evaluation/p3/support-native-selection-repair-v2/plan.json"
CODE = [
    "scripts/p3_support_selection.py",
    "scripts/p3_support_selection_probe.py",
    "scripts/p3_support_contract.py",
    "scripts/p3_support_relations.py",
    "scripts/p3_support_selection_encoding.py",
]


def prepare():
    prior = ROOT / "backend/var/p3-support-contract-repair-v1"
    manifest = json.loads((prior / "files.sha256.json").read_bytes())
    if any(file_sha(prior / n) != d for n, d in manifest.items()):
        raise ValueError("support_selection_prior_changed")
    registered = json.loads((prior / "plan.json").read_bytes())
    if registered["frozen_plan"] != json.loads((ROOT / OLD_PLAN).read_bytes()):
        raise ValueError("support_selection_prior_plan_changed")
    plans = registered["cases"]
    rows = [json.loads((prior / "samples" / f"{i:03d}.json").read_bytes()) for i in range(32)]
    called = [i for i, r in enumerate(rows) if r["http_attempts"]]
    remaining = [i for i, r in enumerate(rows) if r["status"] == "not_executed"]
    if (
        called != [0, 1]
        or remaining != list(range(2, 32))
        or sum(len(r["http_attempts"]) for r in rows) != 2
    ):
        raise ValueError("support_selection_continuation_population_changed")
    cases = [{**copy.deepcopy(plans[i]), "prior_contract_index": i} for i in remaining]
    return prior, manifest, plans, rows, cases


def frozen_plan(prior, cases):
    return {
        "schema_version": "p3-support-native-selection-continuation-v2",
        "authorization_basis": {
            "owner_model_permission_receipt_sha256": file_sha(ROOT / ADOPTION),
            "owner_followup_request_verbatim": "继续修",
            "engineering_selected_continuation": True,
        },
        "prior_run": "backend/var/p3-support-contract-repair-v1",
        "prior_manifest_sha256": file_sha(prior / "files.sha256.json"),
        "prior_actual_http_requests": 2,
        "new_http_limit": 30,
        "cumulative_http_limit": 32,
        "format_repairs": 0,
        "network_retries": 0,
        "previously_called_windows_retried": 0,
        "offline_projection_indices": [0, 1],
        "model": MODEL,
        "base_url": BASE,
        "system_sha256": canonical_sha256(SYSTEM),
        "source_code": {p: file_sha(ROOT / p) for p in CODE},
        "cases": [
            {
                "index": i,
                "prior_contract_index": p["prior_contract_index"],
                "query_id": p["query_id"],
                "path": p["path"],
                "cohort": p["cohort"],
                "input_sha256": native_input(
                    project_model_input(p["bundle"], p["model_input"]["constraints"])
                )["input_sha256"],
            }
            for i, p in enumerate(cases)
        ],
    }


async def measure(cases: list[dict], output: Path, config, *, transport=None) -> dict:
    if len(cases) != 30:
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
                payload = native_input(
                    project_model_input(p["bundle"], p["model_input"]["constraints"])
                )
                schema = compatible_schema(payload)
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
                                    "content": SYSTEM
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
                    raw, extraction = decode_selection(p["bundle"], payload, value)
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
                            "native_extraction": extraction,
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--freeze-plan", type=Path)
    group.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = ConfigManager()
    adopted(ROOT, config)
    prior, manifest, old_plans, old_rows, cases = prepare()
    baseline = ROOT / "backend/var/p3-public-calibration-measurement-v2"
    for p in old_plans:
        original_train_row({**p, "support_label": p["base_support_label"]}, baseline)
    frozen = frozen_plan(prior, cases)
    if args.freeze_plan:
        write_new(args.freeze_plan, frozen)
        return 0
    identity = engineering_identity()
    if json.loads((ROOT / PLAN).read_bytes()) != frozen:
        raise ValueError("support_selection_frozen_plan_changed")
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    write_new(args.output / "plan.json", {"frozen_plan": frozen, "cases": cases})
    projections = []
    for index in [0, 1]:
        old = old_rows[index]
        p = old_plans[index]
        attempt = old["http_attempts"][0]
        body = json.loads(attempt["response_text"])
        value = json.loads(body["choices"][0]["message"]["content"])
        payload = json.loads((prior / "inputs" / f"{index:03d}.json").read_bytes())
        new_payload, new_value, result, receipt = project_v1_selection(p["bundle"], payload, value)
        directional, direction = qualify_foundry_direction(
            new_payload["query"], p["bundle"], result
        )
        effective, project = qualify_project_scope(p["bundle"], new_payload, directional)
        entry = {
            "prior_contract_index": index,
            "old_status_unchanged": old["status"],
            "query_id": p["query_id"],
            "path": p["path"],
            "new_model_calls": 0,
            "fresh_model_response": False,
            "native_input": new_payload,
            "source_selection_projection": new_value,
            "canonical_source_selection": result.model_dump(),
            "qualified_projection": effective.model_dump(),
            "projection_receipt": receipt,
            "direction_receipt": direction,
            "project_receipt": project,
        }
        write_new(args.output / "offline-projections" / f"{index:03d}.json", entry)
        projections.append(
            {
                "prior_contract_index": index,
                "old_status": old["status"],
                "projection_decision": effective.decision,
                "fresh_model_response": False,
            }
        )
    write_new(
        args.output / "model-contract.json",
        {
            "system": SYSTEM,
            "model": MODEL,
            "base_url": BASE,
            "fresh_window_count": 30,
            "prior_http_requests": 2,
            "cumulative_http_limit": 32,
            "format_repairs": 0,
            "network_retries": 0,
            "production_config_model_unchanged": config.llm_model,
        },
    )
    summary = asyncio.run(measure(cases, args.output, config))
    if (
        any(file_sha(prior / n) != d for n, d in manifest.items())
        or any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code)
        or json.loads((ROOT / PLAN).read_bytes()) != frozen
    ):
        raise ValueError("support_selection_frozen_source_or_code_changed")
    for p in old_plans:
        original_train_row({**p, "support_label": p["base_support_label"]}, baseline)
    adopted(ROOT, config)
    summary.update(
        engineering_identity=identity,
        frozen_sources_before_after_equal=True,
        offline_projections=projections,
        cumulative_http_requests=2 + summary["http_requests"],
        previously_called_windows_retried=0,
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


if __name__ == "__main__":
    raise SystemExit(main())

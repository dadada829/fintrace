"""ADR-0049 工程身份全部 Train 原文支撑试验；不改生产、不消费 Dev。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import _parse
from app.api.schemas.retrieve import RetrieveRequest
from app.config.manager import ConfigManager
from app.rag.evaluation import _constraints_view
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_accuracy_preaccept import archive_policy
from scripts.p3_public_calibration_probe import (
    archive_reviews,
    delivered_score,
    verify_delivery_scope,
)
from scripts.p3_rerank_scope_probe import frozen_train_rows
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import (
    SUPPORT_SYSTEM,
    SupportResponse,
    certificate_score,
    fit_combined_train,
    validate_certificate,
)
from scripts.p3_support_response_repair import (
    MAX_FORMAT_REPAIRS,
    repair_one,
    validate_model_configuration,
)

ADOPTION = ROOT / "docs/evaluation/p3/support-verification-adopted-v1/adoption.json"


def model_input(bundle: dict, parsed) -> dict:
    """模型只看真实问题与原文，不看评分、标签、题号或 Gold。"""
    return project_model_input(bundle, _constraints_view(parsed))


def project_model_input(bundle: dict, constraints: dict) -> dict:
    """按真实 Bundle 投影；允许对照回读已冻结约束，不重解析问题。"""
    return {
        "query": bundle["query"],
        "constraints": copy.deepcopy(constraints),
        "task_scope": {
            "intent": bundle["intent"],
            "route": bundle["route"],
            "kind": "text_support",
            "numeric_answers_handled_by_existing_kernel": True,
        },
        "requirements": [r["kind"] for r in bundle["requirements"] if r["kind"] == "text_support"],
        "deterministic_context": [
            {
                k: item.get(k)
                for k in (
                    "source_type",
                    "label",
                    "metric_code",
                    "period_start",
                    "period_end",
                    "scope",
                    "value_source_tier",
                )
            }
            for item in bundle["items"]
            if item["source_type"] in {"fact", "calc"}
        ],
        "items": [
            {
                "item_index": index,
                "source_type": item["source_type"],
                "label": item.get("label"),
                "table_kind": item.get("table_kind"),
                "fragments": [
                    {
                        "fragment_index": fi,
                        "doc_id": fragment["doc_id"],
                        "document_hash": fragment["document_hash"],
                        "quote": fragment["quote"],
                        "locators": [
                            {k: v for k, v in loc.items() if v is not None}
                            for loc in fragment["locators"]
                        ],
                    }
                    for fi, fragment in enumerate(item["source_fragments"])
                ],
            }
            for index, item in enumerate(bundle["items"])
            if item["source_type"] in {"narrative", "table"}
        ],
    }


def build_plan(ctx) -> tuple[list[dict], dict]:
    source = ROOT / "backend/var/p3-public-calibration-measurement-v2"
    _, metadata = frozen_train_rows(source)
    requests = {r["query_id"]: r["request"] for r in metadata["inputs"]["cases"]}
    hashes = {
        str(r["doc_id"]): r["file_hash"]
        for r in ctx.connection.execute("SELECT doc_id,file_hash FROM documents").fetchall()
    }
    plans = []
    for index in range(metadata["train_rows_parsed"]):
        row = json.loads((source / "samples" / f"{index:03d}.json").read_bytes())
        if not row["calibration_applicable"]:
            continue
        if (
            row["status"] != "executed"
            or row["actual_path"] != row["path"]
            or row["support_label"] not in {0, 1}
        ):
            raise ValueError("support_probe_original_train_sample_invalid")
        body = RetrieveRequest.model_validate(requests[row["query_id"]])
        verify_delivery_scope(row["bundle"], body, hashes)
        parsed = _parse(body)
        payload = model_input(row["bundle"], parsed)
        plans.append(
            {
                "sample_file": f"samples/{index:03d}.json",
                "sample_sha256": file_sha(source / "samples" / f"{index:03d}.json"),
                "query_id": row["query_id"],
                "split": row["split"],
                "path": row["path"],
                "actual_path": row["actual_path"],
                "support_label": row["support_label"],
                "score": row["score"],
                "bundle": row["bundle"],
                "model_input": payload,
                "model_input_sha256": canonical_sha256(payload),
                "native_item_scores": sorted(
                    {
                        s
                        for item in row["bundle"]["items"]
                        if (s := delivered_score({"items": [item]}, row["path"])) is not None
                    }
                ),
            }
        )
    if (
        len(plans) != 372
        or any(p["split"] != "train" for p in plans)
        or sum(bool(p["model_input"]["requirements"]) for p in plans) != 360
        or any(p["score"] is not None for p in plans if not p["model_input"]["requirements"])
    ):
        raise ValueError("support_probe_registered_train_population_changed")
    return plans, metadata


async def invoke(client, config, payload, attempts) -> tuple[dict, dict | None]:
    model, base = config.llm_model, config.llm_base_url.rstrip("/")
    validate_model_configuration(config)
    request = {
        "model": model,
        "messages": [
            {"role": "system", "content": SUPPORT_SYSTEM},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "quoted_support",
                "strict": True,
                "schema": SupportResponse.model_json_schema(),
            },
        },
        "max_tokens": 8192,
        "thinking": {"type": "disabled"},
    }
    for mode in ("json_schema", "json_object"):
        started = time.perf_counter()
        try:
            response = await client.post(
                base + "/chat/completions",
                headers={"Authorization": "Bearer " + config.llm_api_key},
                json=request,
            )
        except httpx.HTTPError as exc:
            attempts.append(
                {
                    "mode": mode,
                    "http_status": None,
                    "seconds": time.perf_counter() - started,
                    "error_type": type(exc).__name__,
                }
            )
            raise
        raw = response.text.replace(config.llm_api_key, "[REDACTED]")
        attempts.append(
            {
                "mode": mode,
                "http_status": response.status_code,
                "seconds": time.perf_counter() - started,
                "response_text": raw,
            }
        )
        if (
            mode == "json_schema"
            and response.status_code in {400, 422}
            and ("json_schema" in raw or "response_format" in raw)
        ):
            request["response_format"] = {"type": "json_object"}
            request["messages"][0]["content"] += "\nJSON schema:\n" + json.dumps(
                SupportResponse.model_json_schema(), ensure_ascii=False
            )
            continue
        response.raise_for_status()
        body = response.json()
        choice = body["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("support_probe_response_not_complete")
        return json.loads(choice["message"]["content"]), body.get("usage")
    raise ValueError("support_probe_no_complete_response")


async def measure(plans, output, calibration, *, fit_diagnostic: bool = True) -> dict:
    config = ConfigManager()
    validate_model_configuration(config)
    write_new(
        output / "model-contract.json",
        {
            "model": config.llm_model,
            "base_url": config.llm_base_url,
            "timeout_s": config.file.llm.timeout_s,
            "system": SUPPORT_SYSTEM,
            "schema": SupportResponse.model_json_schema(),
            "system_sha256": content_sha256(SUPPORT_SYSTEM.encode()),
            "schema_sha256": canonical_sha256(SupportResponse.model_json_schema()),
            "logical_calls_planned": sum(bool(p["model_input"]["requirements"]) for p in plans),
            "concurrency": 1,
            "transient_retries": 0,
            "schema_fallback_max": 1,
            "max_format_repairs": MAX_FORMAT_REPAIRS,
            "format_repair_cannot_upgrade_original_negative": True,
        },
    )
    rows, calls, readiness_failed = [], 0, False
    async with httpx.AsyncClient(timeout=config.file.llm.timeout_s) as client:
        for index, plan in enumerate(plans):
            row = {
                k: plan[k]
                for k in (
                    "query_id",
                    "split",
                    "path",
                    "actual_path",
                    "support_label",
                    "score",
                    "native_item_scores",
                )
            }
            row.update(status="executed", certificate_score=None, verification="not_applicable")
            row["native_status"] = "executed"
            row["repair_attempts"] = []
            attempts = []
            if plan["model_input"]["requirements"]:
                if readiness_failed:
                    row.update(status="not_executed", verification="readiness_failed")
                else:
                    calls += 1
                    try:
                        value, usage = await invoke(client, config, plan["model_input"], attempts)
                        try:
                            result = validate_certificate(plan["bundle"], value)
                        except ValueError as invalid:
                            row["initial_response"] = value
                            row["initial_validation_error_type"] = type(invalid).__name__
                            result, repairs = await repair_one(
                                client,
                                config,
                                plan["model_input"],
                                plan["bundle"],
                                {"http_attempts": attempts},
                            )
                            row["repair_attempts"] = repairs
                            if result is None:
                                raise ValueError(
                                    "support_probe_format_repair_exhausted"
                                ) from invalid
                        row.update(
                            verification=result.decision,
                            certificate_score=certificate_score(
                                plan["bundle"], plan["path"], result
                            ),
                            response=result.model_dump(),
                            usage=usage,
                        )
                    except Exception as exc:  # noqa: BLE001 保留分母、原始响应，公开错误类型
                        row.update(
                            status="measurement_error",
                            verification="failed",
                            error_type=type(exc).__name__,
                        )
                        if calls <= 3:
                            readiness_failed = True
            row["http_attempts"] = attempts
            write_new(output / "samples" / f"{index:03d}.json", row)
            rows.append(row)
            print(
                json.dumps(
                    {
                        "completed": len(rows),
                        "registered": len(plans),
                        "model_calls": calls,
                        "status": row["status"],
                    }
                ),
                flush=True,
            )
    fitted = (
        fit_combined_train(rows, calibration)
        if fit_diagnostic
        else {"not_fitted": "incremental_cross_endpoint_protocol_measurement_only"}
    )
    return {
        "status": "train_support_probe_complete"
        if not readiness_failed
        else "train_support_probe_readiness_failed",
        "registered": len(rows),
        "model_calls": calls,
        "http_attempts": sum(len(r["http_attempts"]) + len(r["repair_attempts"]) for r in rows),
        "initial_protocol_errors": sum("initial_response" in r for r in rows),
        "recovered_protocol_errors": sum(
            "initial_response" in r and r["status"] == "executed" for r in rows
        ),
        "format_repair_http_attempts": sum(len(r["repair_attempts"]) for r in rows),
        "verification_counts": dict(Counter(r["verification"] for r in rows)),
        "failed_or_not_executed": sum(r["status"] != "executed" for r in rows),
        "train_fit": fitted,
        "production_behavior_changed": False,
        "production_thresholds_registered": False,
        "dev_label_rows_parsed": 0,
        "formal_acceptance": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity = engineering_identity()
    adoption = json.loads(ADOPTION.read_bytes())
    adoption_sha256 = file_sha(ADOPTION)
    if adoption["decision"] != "adopted":
        raise ValueError("support_probe_owner_adoption_missing")
    adopted_files = adoption["files"]
    for record in adopted_files:
        if file_sha(ROOT / record["path"]) != record["sha256"]:
            raise ValueError("support_probe_adopted_document_changed")
    gates_path = ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    gates = load_adopted(gates_path)
    args.output.mkdir(parents=True, exist_ok=False)
    phase = "dependency_configuration"
    try:
        runtime = ConfigManager()
        validate_model_configuration(runtime)
        write_new(
            args.output / "runtime-preflight.json",
            {
                "configured": True,
                "model": runtime.llm_model,
                "base_url": runtime.llm_base_url,
                "network_health_verified": False,
            },
        )
        phase = "source_archive"
        code = archive_source(args.output)
        policy = archive_policy(gates_path, args.output)
        archive_reviews(args.output)
        write_new(args.output / "adoption.json", adoption)
        for record in adopted_files:
            target = args.output / "adopted" / record["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / record["path"]).read_bytes())
        phase = "corpus_before_guard"
        with corpus_guard(
            ROOT / "backend/var/p3-phase-a-task567-v1/manifest-v5/manifest.json",
            ROOT / "backend/var/p3-public-rebuild-v4/binding",
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            phase = "fixed_train_plan"
            plans, metadata = build_plan(ctx)
            write_new(
                args.output / "plan.json",
                {
                    "cases": plans,
                    "source_manifest_sha256": metadata["files_manifest_sha256"],
                    "dev_label_rows_parsed": 0,
                },
            )
            phase = "model_measurement"
            result = asyncio.run(measure(plans, args.output, gates.calibration))
            phase = "corpus_after_guard"
        phase = "post_run_source_validation"
        reviews = json.loads((args.output / "reviews-index.json").read_bytes())["files"]
        for record in [*code, *policy, *reviews, *adopted_files]:
            if file_sha(ROOT / record["path"]) != record["sha256"]:
                raise ValueError("support_probe_source_or_adoption_changed")
        if file_sha(ADOPTION) != adoption_sha256:
            raise ValueError("support_probe_adoption_receipt_changed")
        result.update(engineering_identity=identity, guard=ctx.receipt, private_holdout_read=False)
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
    except Exception as exc:  # noqa: BLE001 错误原件保留，防止输出凭证
        code = str(exc) if str(exc).startswith("support_probe_") and len(str(exc)) < 160 else None
        write_new(
            args.output / "invalid.json",
            {"valid": False, "error_type": type(exc).__name__, "phase": phase, "reason_code": code},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

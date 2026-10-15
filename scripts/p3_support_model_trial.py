"""负责人批准的 deepseek-v4-pro 原45窗口有界试验；不切换生产配置。"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.config.manager import ConfigManager
from scripts.p3_corpus_guard import file_sha
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_source_alternative_overlay import approved_packet
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import (
    SUPPORT_SYSTEM,
    SupportResponse,
    certificate_score,
    validate_certificate,
)
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_semantic_audit import frozen_run
from scripts.p3_support_task_view_probe import OVERLAY_MANIFEST_SHA, bind_reviewed_labels

MODEL = "deepseek-v4-pro"
BASE = "https://tokenflux.dev/v1"
ADOPTION = "docs/evaluation/p3/support-model-capability-adopted-v1/adoption.json"
BOUND_FILES = {
    "docs/adr/0051-p3-support-model-capability-trial.md",
    "docs/evaluation/p3/support-model-capability-proposal-v1/plan.json",
    "docs/evaluation/p3/public-apple-license-source-overlay-v1/files.sha256.json",
    "docs/evaluation/p3/public-apple-license-source-review-v1/review-receipt.json",
}


def adopted(root: Path, config) -> dict:
    receipt = json.loads((root / ADOPTION).read_bytes())
    required = {
        "schema_version": "p3-support-model-capability-owner-adoption-v1",
        "decision": "adopted",
        "owner_response_verbatim": "可以用deepseekv4pro",
        "supersedes_prior_deferral": True,
        "base_url": BASE,
        "candidate_model": MODEL,
        "registered_windows": 45,
        "max_http_calls": 45,
        "format_repairs": 0,
        "network_retries": 0,
        "production_model_changed": False,
        "new_dev_labels_authorized": False,
        "private_holdout_read_authorized": False,
    }
    if any(receipt.get(k) != v for k, v in required.items()):
        raise ValueError("support_model_trial_adoption_scope_changed")
    if set(receipt["files"]) != BOUND_FILES or any(
        file_sha(root / name) != digest for name, digest in receipt["files"].items()
    ):
        raise ValueError("support_model_trial_adoption_files_changed")
    if not config.llm_api_key or config.llm_base_url.rstrip("/") != BASE:
        raise ValueError("support_model_trial_configuration_unavailable")
    return receipt


def check_plan(plans: list[dict], proposal: dict) -> None:
    if len(plans) != 45 or len(proposal["cases"]) != 45:
        raise ValueError("support_model_trial_population_changed")
    for index, (plan, registered) in enumerate(zip(plans, proposal["cases"], strict=True)):
        if (
            registered["window_index"] != index
            or any(plan[k] != registered[k] for k in ("query_id", "path", "cohort", "split"))
            or plan["split"] != "train"
            or proposal_digest(plan["bundle"]) != registered["bundle_sha256"]
            or proposal_digest(plan["model_input"]) != registered["model_input_sha256"]
        ):
            raise ValueError("support_model_trial_frozen_input_changed")


def proposal_digest(value: dict) -> str:
    # 历史提案用排序键及默认 JSON 空格，不能改用其他规范序列化后误报输入漂移。
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


async def measure(plans: list[dict], output: Path, config, *, transport=None) -> dict:
    rows, halted = [], False
    write_new(
        output / "model-contract.json",
        {
            "model": MODEL,
            "base_url": BASE,
            "system": SUPPORT_SYSTEM,
            "schema": SupportResponse.model_json_schema(),
            "response_format": "json_object",
            "max_tokens": 8192,
            "thinking": "disabled",
            "registered": 45,
            "max_http_calls": 45,
            "format_repairs": 0,
            "network_retries": 0,
            "readiness_windows": 3,
            "timeout_s": config.file.llm.timeout_s,
            "production_config_model_unchanged": config.llm_model,
        },
    )
    async with httpx.AsyncClient(timeout=config.file.llm.timeout_s, transport=transport) as client:
        for index, plan in enumerate(plans):
            row = {
                k: plan[k]
                for k in (
                    "query_id",
                    "split",
                    "path",
                    "actual_path",
                    "cohort",
                    "base_support_label",
                    "support_label",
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
                write_new(output / "inputs" / f"{index:03d}.json", plan["model_input"])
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
                                    "content": SUPPORT_SYSTEM
                                    + "\nJSON schema:\n"
                                    + json.dumps(
                                        SupportResponse.model_json_schema(), ensure_ascii=False
                                    ),
                                },
                                {
                                    "role": "user",
                                    "content": json.dumps(plan["model_input"], ensure_ascii=False),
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
                    if body.get("model") != MODEL:
                        raise ValueError("support_model_trial_unexpected_response_model")
                    choice = body["choices"][0]
                    if choice.get("finish_reason") != "stop":
                        raise ValueError("support_model_trial_response_incomplete")
                    result = validate_certificate(
                        plan["bundle"], json.loads(choice["message"]["content"])
                    )
                    row.update(
                        status="executed",
                        verification=result.decision,
                        response=result.model_dump(),
                        certificate_score=certificate_score(plan["bundle"], plan["path"], result),
                    )
                    attempt["validated"] = True
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                    row.update(status="measurement_error", verification="failed")
                    attempt["error_type"] = type(exc).__name__
                    attempt["reason_code"] = (
                        None if isinstance(exc, httpx.HTTPError) else str(exc).splitlines()[0]
                    )
                    halted = index < 3
                finally:
                    attempt["seconds"] = time.perf_counter() - started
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
        "http_requests": sum(len(r["http_attempts"]) for r in rows),
        "readiness_failed": halted,
        "new_dev_labels_read": False,
        "private_holdout_read": False,
        "production_model_changed": False,
        "thresholds_fitted": 0,
        "formal_acceptance": False,
        "frozen_source_replay_not_live_corpus_or_fullchain": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity, config = engineering_identity(), ConfigManager()
    receipt = adopted(ROOT, config)
    source = ROOT / "backend/var/p3-support-fixed-conditions-v1"
    frozen = frozen_run(source, "support-fixed-conditions")
    proposal = json.loads(
        (ROOT / "docs/evaluation/p3/support-model-capability-proposal-v1/plan.json").read_bytes()
    )
    plans = json.loads((source / "plan.json").read_bytes())["cases"]
    check_plan(plans, proposal)
    packet = ROOT / "docs/evaluation/p3/public-apple-license-source-review-v1"
    approved_packet(packet)
    overlay = ROOT / "docs/evaluation/p3/public-apple-license-source-overlay-v1"
    if file_sha(overlay / "files.sha256.json") != OVERLAY_MANIFEST_SHA:
        raise ValueError("support_model_trial_overlay_version_changed")
    overlay_files = json.loads((overlay / "files.sha256.json").read_bytes())
    if any(file_sha(overlay / n) != d for n, d in overlay_files.items()):
        raise ValueError("support_model_trial_overlay_changed")
    plans = bind_reviewed_labels(
        plans,
        json.loads((overlay / "reviewed-train-labels.json").read_bytes())["rows"],
        ROOT / "backend/var/p3-public-calibration-measurement-v2",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    write_new(args.output / "plan.json", {"registered": 45, "cases": plans, "adoption": receipt})
    write_new(
        args.output / "source-reference.json",
        {
            "source": str(source.relative_to(ROOT)),
            "manifest_sha256": file_sha(source / "files.sha256.json"),
            "source_guard": json.loads((source / "summary.json").read_bytes())["guard"],
            "overlay_manifest_sha256": OVERLAY_MANIFEST_SHA,
            "adoption_sha256": file_sha(ROOT / ADOPTION),
        },
    )
    summary = asyncio.run(measure(plans, args.output, config))
    approved_packet(packet)
    if (
        any(file_sha(source / n) != d for n, d in frozen.items())
        or any(file_sha(overlay / n) != d for n, d in overlay_files.items())
        or any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code)
        or any(
            file_sha(ROOT / "backend/var/p3-public-calibration-measurement-v2" / p["sample_file"])
            != p["sample_sha256"]
            for p in plans
        )
        or adopted(ROOT, config) != receipt
    ):
        raise ValueError("support_model_trial_frozen_source_or_code_changed")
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

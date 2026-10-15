"""复用冻结原文和已完成证书，独立补测支持证书的关系，不重跑前两阶段。"""

from __future__ import annotations

import argparse
import asyncio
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
from scripts.p3_split_gold import write_new
from scripts.p3_support_certificates import certificate_score, validate_certificate
from scripts.p3_support_challenge import (
    CHALLENGE_SYSTEM,
    ChallengeResponse,
    challenge_input,
    validate_challenge,
)
from scripts.p3_support_conditions import validate_frozen_answer
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_response_repair import validate_model_configuration
from scripts.p3_support_semantic_audit import frozen_run


async def measure(source: Path, plans: list[dict], output: Path, config) -> dict:
    rows, calls = [], 0
    write_new(
        output / "model-contract.json",
        {
            "model": config.llm_model,
            "base_url": config.llm_base_url,
            "system": CHALLENGE_SYSTEM,
            "schema": ChallengeResponse.model_json_schema(),
            "transient_retries": 0,
            "format_repairs": 0,
            "concurrency": 1,
            "timeout_s": config.file.llm.timeout_s,
            "selection": "all_executed_positive_certificates_only_not_selected_by_label",
        },
    )
    async with httpx.AsyncClient(timeout=config.file.llm.timeout_s) as client:
        for i, plan in enumerate(plans):
            row = json.loads((source / "samples" / f"{i:03d}.json").read_bytes())
            row.update(frozen_source_verification=row["verification"], challenge_http_attempts=[])
            if row["status"] == "executed" and row["verification"] == "supported":
                frozen = json.loads(
                    (source / "questions" / f"{plan['question_key']}.json").read_bytes()
                )["frozen"]
                validate_frozen_answer(plan["bundle"], frozen, row["response"])
                payload = challenge_input(plan["model_input"], frozen, row["response"])
                write_new(output / "inputs" / f"{i:03d}.json", payload)
                attempt = {}
                row["challenge_http_attempts"].append(attempt)
                calls += 1
                started = time.perf_counter()
                try:
                    response = await client.post(
                        config.llm_base_url.rstrip("/") + "/chat/completions",
                        headers={"Authorization": "Bearer " + config.llm_api_key},
                        json={
                            "model": config.llm_model,
                            "messages": [
                                {
                                    "role": "system",
                                    "content": CHALLENGE_SYSTEM
                                    + "\nJSON schema:\n"
                                    + json.dumps(
                                        ChallengeResponse.model_json_schema(), ensure_ascii=False
                                    ),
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
                    choice = response.json()["choices"][0]
                    if choice.get("finish_reason") != "stop":
                        raise ValueError("support_challenge_response_incomplete")
                    result, decision, accepted = validate_challenge(
                        payload, json.loads(choice["message"]["content"])
                    )
                    row.update(
                        verification=decision,
                        challenge_response=result.model_dump(),
                        challenge_accepted_certificate_indexes=accepted,
                    )
                    if decision != "supported":
                        row["certificate_score"] = None
                    else:
                        effective = {
                            **row["response"],
                            "certificates": [row["response"]["certificates"][g] for g in accepted],
                        }
                        row["effective_response"] = effective
                        row["certificate_score"] = certificate_score(
                            plan["bundle"],
                            plan["path"],
                            validate_certificate(plan["bundle"], effective),
                        )
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                    row.update(
                        status="measurement_error", verification="failed", certificate_score=None
                    )
                    attempt["error_type"] = type(exc).__name__
                    attempt["reason_code"] = (
                        str(exc).splitlines()[0] if not isinstance(exc, httpx.HTTPError) else None
                    )
                finally:
                    attempt["seconds"] = time.perf_counter() - started
            write_new(output / "samples" / f"{i:03d}.json", row)
            rows.append(row)
            print(
                json.dumps(
                    {
                        "completed": len(rows),
                        "registered": len(plans),
                        "challenge_calls": calls,
                        "status": row["status"],
                    }
                ),
                flush=True,
            )
    return {
        "outcomes": outcomes(plans, rows),
        "challenge_model_calls": calls,
        "prior_calls_reexecuted": 0,
        "thresholds_fitted": 0,
        "dev_labels_read": False,
        "private_holdout_read": False,
        "production_behavior_changed": False,
        "formal_acceptance": False,
        "frozen_source_replay_not_live_corpus_or_fullchain": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity, config = engineering_identity(), ConfigManager()
    validate_model_configuration(config)
    if config.llm_base_url.rstrip("/") != "https://tokenflux.dev/v1":
        raise ValueError("support_challenge_requires_tokenflux")
    source = ROOT / "backend/var/p3-support-fixed-conditions-v1"
    manifest = frozen_run(source, "support-fixed-conditions")
    plans = json.loads((source / "plan.json").read_bytes())["cases"]
    if len(plans) != 45 or any(p["split"] != "train" for p in plans):
        raise ValueError("support_challenge_registered_population_changed")
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    selected = [
        i
        for i in range(45)
        if (r := json.loads((source / "samples" / f"{i:03d}.json").read_bytes()))["status"]
        == "executed"
        and r["verification"] == "supported"
    ]
    write_new(
        args.output / "plan.json",
        {
            "registered": 45,
            "cases": plans,
            "challenge_indices": selected,
            "challenge_calls_planned": len(selected),
        },
    )
    write_new(
        args.output / "source-reference.json",
        {
            "manifest_sha256": file_sha(source / "files.sha256.json"),
            "source": str(source.relative_to(ROOT)),
            "source_guard": json.loads((source / "summary.json").read_bytes())["guard"],
        },
    )
    summary = asyncio.run(measure(source, plans, args.output, config))
    if any(file_sha(source / name) != digest for name, digest in manifest.items()) or any(
        file_sha(ROOT / r["path"]) != r["sha256"] for r in code
    ):
        raise ValueError("support_challenge_frozen_source_or_code_changed")
    summary.update(engineering_identity=identity)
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

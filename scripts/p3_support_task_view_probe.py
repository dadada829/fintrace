"""同一 45 个 Train 窗口的文字任务隔离与命名项目引用资格试验。"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import sys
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
from scripts.p3_support_certificates import SupportResponse, certificate_score
from scripts.p3_support_conditions import ask_json
from scripts.p3_support_conditions_probe import outcomes
from scripts.p3_support_response_repair import validate_model_configuration
from scripts.p3_support_semantic_audit import frozen_run, original_train_row
from scripts.p3_support_task_view import (
    TASK_SYSTEM,
    qualify_project,
    task_view,
    validate_task_answer,
)

OVERLAY_MANIFEST_SHA = "21b1949792536fb1c1e91b6def058c0ee350d23b6000d3f076a14827ed2de278"


def bind_reviewed_labels(plans: list[dict], reviewed: list[dict], baseline: Path) -> list[dict]:
    """先验证冻结旧标签，再绑定负责人批准的同问句、同样本来源增补。"""
    if (
        len(plans) != 45
        or [p["cohort"] for p in plans[:29]] != ["repair"] * 29
        or sorted(p["cohort"] for p in plans[29:])
        != ["negative_control"] * 8 + ["positive_control"] * 8
        or len({(p["query_id"], p["path"]) for p in plans}) != 45
    ):
        raise ValueError("support_task_view_population_changed")
    labels = {(r["query_id"], r["path"]): r for r in reviewed}
    if len(labels) != len(reviewed):
        raise ValueError("support_task_view_duplicate_reviewed_label")
    result = copy.deepcopy(plans)
    changed = 0
    for plan in result:
        original_train_row(plan, baseline)
        plan["base_support_label"] = plan["support_label"]
        label = labels.get((plan["query_id"], plan["path"]))
        if label is not None:
            if (
                plan["split"] != label["split"]
                or any(plan[k] != label[k] for k in ("sample_file", "sample_sha256"))
                or plan["support_label"] != label["base_support_label"]
                or plan["score"] != label["native_score"]
                or plan["native_item_scores"] != label["native_item_scores"]
                or label["reviewed_support_label"] not in {0, 1}
                or plan["cohort"] != "repair"
            ):
                raise ValueError("support_task_view_reviewed_label_mismatch")
            plan["support_label"] = label["reviewed_support_label"]
        changed += plan["support_label"] != plan["base_support_label"]
    if changed != 5:
        raise ValueError("support_task_view_reviewed_population_changed")
    return result


async def measure(plans: list[dict], output: Path, config) -> dict:
    write_new(
        output / "model-contract.json",
        {
            "model": config.llm_model,
            "base_url": config.llm_base_url,
            "system": TASK_SYSTEM,
            "schema": SupportResponse.model_json_schema(),
            "logical_calls_planned": 45,
            "concurrency": 1,
            "transient_retries": 0,
            "max_format_repairs": 2,
            "format_repair_cannot_upgrade_original_negative": True,
            "timeout_s": config.file.llm.timeout_s,
        },
    )
    rows = []
    async with httpx.AsyncClient(timeout=config.file.llm.timeout_s) as client:
        for index, plan in enumerate(plans):
            payload = task_view(plan["model_input"])
            write_new(output / "inputs" / f"{index:03d}.json", payload)
            raw, attempts = await ask_json(
                client,
                config,
                TASK_SYSTEM,
                payload,
                SupportResponse,
                lambda value, p=plan, v=payload: validate_task_answer(p["bundle"], v, value),
            )
            row = {
                k: plan[k]
                for k in (
                    "query_id",
                    "split",
                    "path",
                    "actual_path",
                    "base_support_label",
                    "support_label",
                    "cohort",
                    "score",
                    "native_item_scores",
                )
            }
            row.update(
                status="executed" if raw is not None else "measurement_error",
                verification="failed",
                certificate_score=None,
                http_attempts=attempts,
            )
            if raw is not None:
                effective, receipt = qualify_project(payload, raw)
                # 资格拒绝单独保存，不能把程序结论伪装成模型原判。
                row.update(
                    raw_response=raw.model_dump(),
                    raw_verification=raw.decision,
                    response=effective.model_dump(),
                    verification=effective.decision,
                    qualification_receipt=receipt,
                    certificate_score=certificate_score(plan["bundle"], plan["path"], effective),
                )
            write_new(output / "samples" / f"{index:03d}.json", row)
            rows.append(row)
            print(
                json.dumps({"completed": len(rows), "registered": 45, "status": row["status"]}),
                flush=True,
            )
    raw_rows = [dict(r, verification=r.get("raw_verification", "failed")) for r in rows]
    return {
        "outcomes": outcomes(plans, rows),
        "raw_model_outcomes": outcomes(plans, raw_rows),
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
        raise ValueError("support_task_view_requires_tokenflux")
    source = ROOT / "backend/var/p3-support-fixed-conditions-v1"
    frozen = frozen_run(source, "support-fixed-conditions")
    packet = ROOT / "docs/evaluation/p3/public-apple-license-source-review-v1"
    _, receipt = approved_packet(packet)
    overlay = ROOT / "docs/evaluation/p3/public-apple-license-source-overlay-v1"
    if file_sha(overlay / "files.sha256.json") != OVERLAY_MANIFEST_SHA:
        raise ValueError("support_task_view_overlay_version_changed")
    manifest = json.loads((overlay / "files.sha256.json").read_bytes())
    if any(file_sha(overlay / name) != digest for name, digest in manifest.items()):
        raise ValueError("support_task_view_overlay_changed")
    metadata = json.loads((overlay / "overlay.json").read_bytes())
    if (
        metadata["review_receipt_sha256"] != file_sha(packet / "review-receipt.json")
        or metadata["review_packet_sha256"] != receipt["packet_sha256"]
        or metadata["question_ids"] != receipt["question_ids"]
    ):
        raise ValueError("support_task_view_overlay_approval_changed")
    reviewed = json.loads((overlay / "reviewed-train-labels.json").read_bytes())["rows"]
    plans = bind_reviewed_labels(
        json.loads((source / "plan.json").read_bytes())["cases"],
        reviewed,
        ROOT / "backend/var/p3-public-calibration-measurement-v2",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    code = archive_source(args.output)
    write_new(args.output / "plan.json", {"registered": 45, "cases": plans, "labels_changed": 5})
    inputs = {
        path: file_sha(path)
        for path in [
            overlay / "files.sha256.json",
            packet / "review-request.json",
            packet / "review-receipt.json",
            *[
                packet / n
                for n in json.loads((packet / "review-request.json").read_bytes())["files"]
            ],
            *[
                ROOT / "backend/var/p3-public-calibration-measurement-v2" / p["sample_file"]
                for p in plans
            ],
        ]
    }
    write_new(
        args.output / "source-reference.json",
        {
            "source": str(source.relative_to(ROOT)),
            "manifest_sha256": file_sha(source / "files.sha256.json"),
            "overlay_manifest_sha256": OVERLAY_MANIFEST_SHA,
            "source_guard": json.loads((source / "summary.json").read_bytes())["guard"],
            "frozen_inputs": {str(p.relative_to(ROOT)): digest for p, digest in inputs.items()},
        },
    )
    summary = asyncio.run(measure(plans, args.output, config))
    if (
        any(file_sha(source / n) != digest for n, digest in frozen.items())
        or any(file_sha(overlay / n) != digest for n, digest in manifest.items())
        or any(file_sha(p) != digest for p, digest in inputs.items())
        or any(file_sha(ROOT / r["path"]) != r["sha256"] for r in code)
    ):
        raise ValueError("support_task_view_frozen_source_or_code_changed")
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

"""真实公开四路评分出口采样；Train 阈值先冻结，Dev 只验证，不改生产默认。"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import zipfile
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from fastapi import Request

from app.api.routers.retrieve import _deps
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_calibration_inputs import (
    APPROVAL,
    ELIGIBILITY_APPROVAL,
    ELIGIBILITY_APPROVAL_SHA,
    ELIGIBILITY_PACKET,
    PACKET,
    PROBABILISTIC_NEGATIVE_CATEGORIES,
    load_eligibility_supplement,
    load_supplement,
    supplement_request,
    verify_positive_annotation,
    verify_supplement_sources,
)
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import canonical_sha256, content_sha256, normalize_quote
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_accuracy_preaccept import (
    archive_policy,
    negative_request,
    validate_population,
)
from scripts.p3_public_fullchain_perf import (
    model_config,
    observe_client_retries,
    observe_model_http,
    performance_config,
)
from scripts.p3_public_negative_reviews import REMAINING_REVIEW
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_public_negatives import validate as validate_negatives
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_public_rank_experiment import execute, timing_summary
from scripts.p3_retrieval_trace import observe_production
from scripts.p3_score_calibration import PATHS, fit_train, validate_dev
from scripts.p3_split_gold import write_new

EXPECTED_CASES = 220
EXPECTED_CALLS = EXPECTED_CASES * len(PATHS)


async def injected_lexical_outage(*args: Any, **kwargs: Any) -> None:
    """仅评测进程：走生产 fanout 的异常隔离出口，不伪造成功候选。"""
    raise RuntimeError("registered_public_calibration_lexical_outage")


@contextmanager
def scoring_profile(deps: Any, path: str):
    if path not in PATHS:
        raise ValueError("calibration_profile_invalid")
    actual = deps if path == "rerank" else replace(deps, rerank=None)
    if path == "lexical":
        actual = replace(actual, embedding=None)
    with ExitStack() as stack:
        if path == "vector":
            stack.enter_context(
                patch("app.rag.fanout.retrieve_lexical_channel", injected_lexical_outage)
            )
        yield actual


def delivered_score(bundle: dict, path: str) -> float | None:
    """与生产 item_path_score 同方向，仅使用实际交付 item 的本路分值。"""
    values = []
    for item in bundle.get("items", []):
        if item["source_type"] not in {"narrative", "table"}:
            continue
        if path in {"rerank", "rrf"}:
            score = item.get("rerank_score" if path == "rerank" else "rrf_score")
        else:
            scores = [
                v
                for name, v in item.get("channel_scores", {}).items()
                if name.endswith("_lexical" if path == "lexical" else "_vector")
            ]
            score = (max(scores) if path == "lexical" else min(scores)) if scores else None
        if score is not None:
            values.append(score)
    if not values:
        return None
    return min(values) if path == "vector" else max(values)


def calibration_score(bundle: dict, path: str) -> float | None:
    """只采集生产子需求会使用的概率分值，不能把确定性前提拒绝当作低分。

    与 _check_numeric 的唯一答案格前提相同。每个概率子需求先取本路
    最佳分值，再取所有子需求的最弱者；任何必需前提未满足仍为 None。
    """
    required_scores = []
    for requirement in bundle["requirements"]:
        kind = requirement["kind"]
        if kind == "text_support":
            score = delivered_score(bundle, path)
        elif kind == "numeric_value":
            if bundle["route"] in {"facts", "calculation"}:
                if not requirement["satisfied"]:
                    return None
                continue
            if bundle["intent"] == "compute":
                return None  # 未经计算的表格原值不作计算结果。
            items = [
                i
                for i in bundle["items"]
                if i["source_type"] == "table"
                and i["table_kind"] == "row"
                and i["value_source_tier"] is not None
            ]
            score = delivered_score({"items": items}, path)
        elif kind == "calc_inputs":
            if not requirement["satisfied"]:
                return None
            continue
        else:
            raise ValueError("calibration_unknown_requirement_kind")
        if score is None:
            return None
        required_scores.append(score)
    if not required_scores:
        return None
    return max(required_scores) if path == "vector" else min(required_scores)


def verify_delivery_scope(bundle: dict, request: Any, documents: dict[str, str]) -> None:
    allowed = {str(d) for d in request.allowed_doc_ids}
    if set(bundle["constraints"]["allowed_doc_ids"]) != allowed:
        raise ValueError("calibration_delivered_scope_drift")
    for item in bundle["items"]:
        for fragment in item["source_fragments"]:
            if (
                fragment["doc_id"] not in allowed
                or fragment["document_hash"] != documents[fragment["doc_id"]]
                or fragment["quote_normalized"] != normalize_quote(fragment["quote"])
                or fragment["quote_hash"] != content_sha256(fragment["quote_normalized"].encode())
            ):
                raise ValueError("calibration_delivered_source_integrity_error")


def archive_reviews(output: Path) -> None:
    directories = [
        PACKET,
        APPROVAL,
        ELIGIBILITY_PACKET,
        ELIGIBILITY_APPROVAL,
        REMAINING_REVIEW,
        ROOT / "docs/evaluation/p3/public-negative-semantic-remaining-v1",
        ROOT / "docs/review/2026-10-11-p3-five-negative-semantic-evidence",
        ROOT / "docs/evaluation/p3/public-train-dev-160-reviewed-v1",
        ROOT / "docs/evaluation/p3/guideline-pilot-50-reviewed-v1",
        ROOT / "docs/review/2026-10-11-p3-adobe-source-corrections-evidence",
    ]
    rows = []
    with zipfile.ZipFile(output / "reviews.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for directory in directories:
            for path in sorted(directory.glob("*")):
                if not path.is_file():
                    continue
                name = path.relative_to(ROOT).as_posix()
                raw = path.read_bytes()
                archive.writestr(name, raw)
                rows.append({"path": name, "sha256": content_sha256(raw)})
    write_new(output / "reviews-index.json", {"files": rows})


async def run(ctx: Any, args: Any, gates: Any) -> dict:
    env = PublicRankEnvironment(ctx, args.binding)
    try:
        proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
        validate_population(env.gold.cases, proposals)
        supplement = load_supplement()
        eligibility_supplement = load_eligibility_supplement()
        positive_validation = verify_positive_annotation(env)
        validation = await asyncio.to_thread(
            validate_negatives,
            args.output / "negative-preconditions",
            ROOT / "docs/review/2026-10-11-p3-five-negative-semantic-evidence",
            REMAINING_REVIEW,
        )
        extra_validation = verify_supplement_sources(env, supplement)
        eligibility_validation = verify_supplement_sources(
            env, eligibility_supplement, owner_receipt_sha256=ELIGIBILITY_APPROVAL_SHA
        )
        config = model_config(env)
        if canonical_sha256(performance_config(env)) != gates.performance.effective_config_sha256:
            raise ValueError("calibration_real_model_config_changed")
        plans = []
        for case in env.gold.cases:
            plans.append((case, env.request(case), True, case.kind != "structured"))
        for proposal in proposals:
            c = proposal["control"]
            plans.append(
                (
                    SimpleNamespace(gold_id=c["control_id"], split=c["split"], control=c),
                    negative_request(env, c),
                    False,
                    c["category"] in PROBABILISTIC_NEGATIVE_CATEGORIES,
                )
            )
        for row in [*supplement, *eligibility_supplement]:
            c = row["control"]
            plans.append(
                (
                    SimpleNamespace(gold_id=c["control_id"], split=c["split"], control=c),
                    supplement_request(env, row),
                    False,
                    True,
                )
            )
        if (
            len(plans) != EXPECTED_CASES
            or len({c.gold_id for c, _, _, _ in plans}) != EXPECTED_CASES
        ):
            raise ValueError("calibration_fixed_population_invalid")
        random.Random(20261014).shuffle(plans)  # noqa: S311 固定评测顺序
        documents = {
            str(r["doc_id"]): r["file_hash"]
            for r in ctx.connection.execute("SELECT doc_id,file_hash FROM documents").fetchall()
        }
        write_new(
            args.output / "inputs.json",
            {
                "cases": [
                    {
                        "query_id": c.gold_id,
                        "split": c.split,
                        "nominal_positive": positive,
                        "calibration_applicable": applicable,
                        "request": request.model_dump(mode="json"),
                    }
                    for c, request, positive, applicable in plans
                ],
                "paths": list(PATHS),
                "case_denominator": EXPECTED_CASES,
                "planned_calls": EXPECTED_CALLS,
                "normal_candidate_limits_preserved": True,
                "response_cache": False,
                "probabilistic_negative_categories": sorted(PROBABILISTIC_NEGATIVE_CATEGORIES),
                "deterministic_controls_measured_separately_not_fpr_padding": True,
                "profile_controls": {
                    "rrf": "rerank_unconfigured",
                    "lexical": "rerank_unconfigured_and_embedding_unconfigured",
                    "vector": "rerank_unconfigured_and_registered_lexical_exception",
                },
                "gold_sha256": env.gold_sha,
                "model_config": config,
                "source_label_contract": gates.calibration.sufficiency_label_contract,
                "score_contract": "production_requirement_eligible_scores_v2",
                "formal_acceptance": False,
            },
        )
        base = {
            "positive_annotation": positive_validation,
            "negative_preconditions": validation,
            "supplement_preconditions": extra_validation,
            "eligibility_supplement_preconditions": eligibility_validation,
            "case_denominator": EXPECTED_CASES,
            "planned_calls": EXPECTED_CALLS,
            "private_holdout_read": False,
            "formal_acceptance": False,
        }
        if args.preflight_only:
            return {
                **base,
                "status": "public_calibration_preflight_ready",
                "model_requests_executed": 0,
                "calibrations_fitted": 0,
            }
        models = env.model_dependencies()
        deps = _deps(
            Request(
                {
                    "type": "http",
                    "app": SimpleNamespace(
                        state=SimpleNamespace(
                            resources=SimpleNamespace(
                                engine=env.engine, rerank=models.rerank, embedding=models.embedding
                            )
                        )
                    ),
                }
            )
        )
        if deps.original_source is None:
            raise ValueError("calibration_http_original_source_missing")
        rows, train, dev = [], [], []
        with ExitStack() as observers:
            observers.enter_context(observe_production())
            observers.enter_context(observe_client_retries("fintrace.rerank"))
            observers.enter_context(observe_client_retries("fintrace.embed"))
            observers.enter_context(observe_model_http(deps))
            for split in ("train", "dev"):
                for path in PATHS:
                    with scoring_profile(deps, path) as profiled:
                        for case, request, positive, applicable in plans:
                            if case.split != split:
                                continue
                            view = SimpleNamespace(request=lambda _case, body=request: body)
                            row, _ = await execute(
                                view, profiled, case, float(env.config.file.http.request_timeout_s)
                            )
                            index = len(rows)
                            row.update(
                                query_id=case.gold_id,
                                split=split,
                                path=path,
                                nominal_positive=positive,
                                calibration_applicable=applicable,
                                actual_path="none",
                                score=None,
                                support_label=None,
                            )
                            write_new(args.output / "outputs" / f"{index:03d}.json", row)
                            if row["status"] == "executed":
                                try:
                                    bundle = row["bundle"]
                                    verify_delivery_scope(bundle, request, documents)
                                    row["actual_path"] = (
                                        bundle["ranking"]["scoring_path"]
                                        if bundle["ranking"] is not None
                                        else "none"
                                    )
                                    if row["actual_path"] not in {path, "none"}:
                                        raise ValueError("calibration_unplanned_fallback_path")
                                    row["score"] = calibration_score(bundle, path)
                                    if positive:
                                        row["full_source_score"] = env.adapter.score(case, bundle)
                                        row["support_label"] = int(
                                            row["full_source_score"]["complete"]
                                        )
                                    else:
                                        row["support_label"] = 0
                                        row["expected_status_matched"] = (
                                            bundle["sufficiency"]
                                            == case.control["expected_sufficiency"]
                                        )
                                except Exception as exc:  # noqa: BLE001 不泄漏源/驱动凭证
                                    row.update(
                                        status="scoring_error",
                                        support_label=None,
                                        score=None,
                                        scoring_error_type=type(exc).__name__,
                                    )
                            write_new(args.output / "samples" / f"{index:03d}.json", row)
                            rows.append(row)
                            if applicable:
                                (train if split == "train" else dev).append(row)
                            print(
                                json.dumps(
                                    {
                                        "stage": "public_calibration",
                                        "completed": len(rows),
                                        "total": EXPECTED_CALLS,
                                        "split": split,
                                        "path": path,
                                        "status": row["status"],
                                    }
                                ),
                                flush=True,
                            )
                if split == "train":
                    frozen = fit_train(train, gates.calibration)
                    frozen.update(
                        train_data_sha256=canonical_sha256(train),
                        frozen_before_first_dev_request=True,
                    )
                    write_new(args.output / "train-frozen.json", frozen)
                    frozen_sha = file_sha(args.output / "train-frozen.json")
        if file_sha(args.output / "train-frozen.json") != frozen_sha or model_config(env) != config:
            raise ValueError("calibration_frozen_threshold_or_model_changed")
        result = validate_dev(dev, frozen, gates.calibration)
        write_new(args.output / "dev-validation.json", result)
        return {
            **base,
            "status": "public_calibration_measured",
            "calls": len(rows),
            "train_fitted_paths": frozen["fitted_paths"],
            "dev_validation": result,
            "train_frozen_sha256": frozen_sha,
            "timing": timing_summary(rows),
            "production_calibrations_registered": False,
            "formal_performance_measured": False,
            "real_models_and_http_originals": True,
        }
    finally:
        await env.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "binding", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--gates", type=Path, default=ROOT / "docs/evaluation/p3/protocol-adopted-v2/gates.json"
    )
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    identity = engineering_identity()
    gates = load_adopted(args.gates)
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        files = archive_source(args.output)
        policy_files = archive_policy(args.gates, args.output)
        archive_reviews(args.output)
        with corpus_guard(
            args.manifest,
            args.binding,
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            result = asyncio.run(run(ctx, args, gates))
        for record in [
            *files,
            *policy_files,
            *json.loads((args.output / "reviews-index.json").read_bytes())["files"],
        ]:
            if file_sha(ROOT / record["path"]) != record["sha256"]:
                raise ValueError("calibration_source_or_review_changed")
        result.update(guard=ctx.receipt, engineering_identity=identity)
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
    except Exception as exc:  # noqa: BLE001 失败保持原件，不回显凭证
        write_new(
            args.output / "invalid.json",
            {"valid": False, "error_type": type(exc).__name__, "formal_acceptance": False},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

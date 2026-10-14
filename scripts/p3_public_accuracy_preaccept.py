"""公开 160 正例/42 负例的准确性预验收；完整排名同源，未标注不拟合校准。"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import zipfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from fastapi import Request

from app.api.routers.retrieve import RetrievalDeps, _deps
from app.api.schemas.retrieve import RetrieveManifest, RetrieveRequest
from scripts.p3_adopted_protocol import load_adopted
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import canonical_sha256, content_sha256
from scripts.p3_lexical_cost_probe import archive_source
from scripts.p3_lexical_plan_probe import engineering_identity
from scripts.p3_public_fullchain_perf import (
    model_config,
    observe_client_retries,
    observe_model_http,
    performance_config,
)
from scripts.p3_public_negative_reviews import REMAINING_REVIEW
from scripts.p3_public_negatives import PROPOSALS
from scripts.p3_public_negatives import validate as validate_negatives
from scripts.p3_public_preaccept import candidate_code
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_public_rank_experiment import execute, score_layers, timing_summary
from scripts.p3_rank_metrics import aggregate
from scripts.p3_retrieval_trace import observe_production, observed
from scripts.p3_split_gold import write_new


def validate_population(cases: list[Any], proposals: list[dict]) -> None:
    if len(cases) != 160 or Counter(c.split for c in cases) != {"train": 100, "dev": 60}:
        raise ValueError("public_positive_fixed_denominator_invalid")
    controls = [p["control"] for p in proposals]
    if len(controls) != 42 or Counter(c["split"] for c in controls) != {"train": 21, "dev": 21}:
        raise ValueError("public_negative_fixed_denominator_invalid")
    if len({c.gold_id for c in cases}) != 160 or len({c["control_id"] for c in controls}) != 42:
        raise ValueError("duplicate_public_query_ids")


def archive_policy(gates_path: Path, output: Path) -> list[dict]:
    paths = [
        *(
            gates_path.parent / n
            for n in (
                "gates.json",
                "adoption.json",
                "files.sha256.json",
                "gates.schema.json",
                "protocol.md",
            )
        ),
        *sorted((ROOT / "docs/evaluation/p3/protocol-adopted-v1").glob("*")),
        ROOT / "docs/evaluation/p3/accuracy-first-revision-v1.md",
        ROOT / "docs/evaluation/p3/accuracy-first-revision-v1-review.json",
    ]
    index = []
    with zipfile.ZipFile(output / "protocol.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            name = path.resolve().relative_to(ROOT).as_posix()
            raw = path.read_bytes()
            archive.writestr(name, raw)
            index.append({"path": name, "sha256": content_sha256(raw)})
    write_new(output / "protocol-index.json", {"files": index})
    return index


def negative_request(env: PublicRankEnvironment, control: dict) -> RetrieveRequest:
    documents = {d.document_id: d for d in env.catalog.documents}
    docs = [documents[d] for d in control["document_ids"]]
    if any(d.split != control["split"] or d.exposure != "seen" for d in docs):
        raise ValueError("negative_public_document_scope_invalid")
    return RetrieveRequest(
        query=control["query"],
        allowed_doc_ids=[UUID(env.adapter.documents[d.source_sha256]["doc_id"]) for d in docs],
        entity_id=UUID(str(env.entities[docs[0].source_sha256])),
        manifest=RetrieveManifest(
            parser_version=env.recipe["parser_version"], evaluation_schema_frozen=False
        ),
    )


def path_observations(outcome: Any) -> dict[str, Any]:
    """仅采集本次正常四路分值；不把 Gold 成功当作独立充分性标签。"""
    values: dict[str, list[float]] = {p: [] for p in ("rerank", "rrf", "lexical", "vector")}
    if outcome is not None:
        values["rerank"] = [
            r.rerank_score for r in outcome.rerank.chain.reranked if r.rerank_score is not None
        ]
        values["rrf"] = [r.rrf_score for r in outcome.rrf.candidates]
        for run in outcome.fanout.runs:
            if run.status != "ok":
                continue
            if run.channel in {"narrative_lexical", "table_lexical"}:
                values["lexical"].extend(r.score for r in run.candidates)
            elif run.channel in {"narrative_vector", "table_vector"}:
                values["vector"].extend(r.score for r in run.candidates)
    return {
        p: {
            "scores": scores,
            "sufficiency_label": None,
            "independent_label_review_complete": False,
            "candidate_path_executed": bool(scores),
        }
        for p, scores in values.items()
    }


def metric(row: dict, layer: str) -> dict:
    actual = row.get("ranking", {}).get(layer)
    if actual is not None:
        return cast(dict, actual)
    # 评分/执行失败不能删除该题；原分母保留且各排名指标为 0。
    return {
        "complete": False,
        "recall": 0,
        "mrr": 0,
        "ndcg": 0,
        "annotation_or_coverage_failure": True,
    }


def accuracy_summary(rows: list[dict], gates: Any) -> dict:
    positives = [r for r in rows if r["positive"]]
    negatives = [r for r in rows if not r["positive"]]
    splits = {}
    for split in ("train", "dev"):
        selected = [r for r in positives if r["split"] == split]
        single = [r for r in selected if r["kind"] in {"narrative_single_hop", "table_single_hop"}]
        table = [r for r in selected if r["kind"] == "table_single_hop"]
        structured = [r for r in selected if r["kind"] == "structured"]
        ranked = [r for r in selected if r["has_retrieval_groups"]]
        route_hits = sum(
            r.get("bundle", {}).get("route") == r["expected_route"] for r in structured
        )
        slices = {}
        for definition in gates.coverage.required_slice_definitions:
            subset = [
                r
                for r in ranked
                if (r["market"], r["source_language"])
                == (definition.market, definition.source_language)
            ]
            slices[definition.name] = aggregate([metric(r, "L3_rerank10") for r in subset])
        single_metric = aggregate([metric(r, "L3_rerank10") for r in single])
        table_metric = aggregate([metric(r, "L3_rerank5") for r in table])
        a = gates.acceptance
        checks = {
            "single_hop_recall_at10": single_metric.get("macro_recall", 0)
            >= a.single_hop_recall_at_10_min,
            "single_hop_mrr_at10": single_metric.get("macro_mrr", 0) >= a.single_hop_mrr_at_10_min,
            "table_recall_at5": table_metric.get("macro_recall", 0) >= a.table_recall_at_5_min,
            "required_slice_recall_at10": all(
                v.get("gate_eligible", False)
                and v.get("macro_recall", 0) >= a.slice_recall_at_10_min
                for v in slices.values()
            ),
            "structured_routing": bool(structured)
            and route_hits / len(structured) >= a.structured_routing_min,
            "execution_and_scoring_complete": bool(selected)
            and all(r["status"] == "executed" and "scoring_error_type" not in r for r in selected),
        }
        splits[split] = {
            "positive_cases": len(selected),
            "single_hop": single_metric,
            "table_at5": table_metric,
            "slices": slices,
            "structured_route_hits": route_hits,
            "structured_route_cases": len(structured),
            "source_complete": sum(
                r.get("full_score", {}).get("complete", False) for r in selected
            ),
            "checks": checks,
            "measured_subset_passed": all(checks.values()),
        }
    calibration = {
        p: {
            "fit_split": "train",
            "validation_split": "dev",
            "observed_cases": {
                s: sum(bool(r["path_observations"][p]["scores"]) for r in rows if r["split"] == s)
                for s in ("train", "dev")
            },
            "independently_labeled_positive": 0,
            "independently_labeled_negative": 0,
            "fitted": False,
            "status": "insufficient_score_uncalibrated",
        }
        for p in gates.calibration.paths
    }
    return {
        "splits": splits,
        "positive_cases": len(positives),
        "negative_proposal_cases": len(negatives),
        "negative_expected_status_matches": sum(
            r.get("expected_status_matched", False) for r in negatives
        ),
        "negative_no_numeric_answer": sum(r.get("no_numeric_answer", False) for r in negatives),
        "negative_numeric_answer_ids": [
            r["gold_id"] for r in negatives if r.get("bundle", {}).get("answer_slots")
        ],
        "scoring_errors": sum("scoring_error_type" in r for r in positives),
        "calibration": calibration,
        "calibration_frozen": False,
        "public_accuracy_measured_subset_passed": all(
            s["measured_subset_passed"] for s in splits.values()
        ),
        "quality_acceptance_passed": False,
        "unverified_quality_gates": [
            "independent_negative_semantic_review",
            "path_calibration",
            "p2_compatibility",
            "numeric_and_scope_invariants",
            "llm_off_invariant",
            "sealed_holdout",
        ],
    }


async def run(ctx: Any, args: Any, gates: Any) -> dict:
    env = PublicRankEnvironment(ctx, args.binding)
    try:
        if (
            json.loads((args.binding / "gold.access.json").read_bytes())["visibility"]
            != "public_train_dev"
        ):
            raise ValueError("private_gold_forbidden")
        proposals = json.loads(PROPOSALS.read_bytes())["proposals"]
        validate_population(env.gold.cases, proposals)
        config = model_config(env)
        if canonical_sha256(performance_config(env)) != gates.performance.effective_config_sha256:
            raise ValueError("public_preaccept_model_config_changed")
        negative_validation = await asyncio.to_thread(
            validate_negatives,
            args.output / "negative-preconditions",
            ROOT / "docs/review/2026-10-11-p3-five-negative-semantic-evidence",
            REMAINING_REVIEW,
        )
        deps = env.model_dependencies()
        # 与 HTTP 生产入口使用相同原件读取器，不缓存整次模型响应。
        deps = _deps(
            Request(
                {
                    "type": "http",
                    "app": SimpleNamespace(
                        state=SimpleNamespace(
                            resources=SimpleNamespace(
                                engine=env.engine, rerank=deps.rerank, embedding=deps.embedding
                            )
                        )
                    ),
                }
            )
        )
        if deps.original_source is None:
            raise ValueError("public_preaccept_original_loader_missing")
        deps = RetrievalDeps(
            deps.session_factory,
            deps.rerank,
            deps.embedding,
            observed(deps.original_source, "original_source_io"),
        )
        schedule: list[tuple[Any, RetrieveRequest, bool]] = [
            (c, env.request(c), True) for c in env.gold.cases
        ]
        for proposal in proposals:
            control = proposal["control"]
            schedule.append(
                (
                    SimpleNamespace(
                        gold_id=control["control_id"], split=control["split"], control=control
                    ),
                    negative_request(env, control),
                    False,
                )
            )
        # 只用于固定公开测量顺序，不生成密码或安全令牌。
        random.Random(gates.performance.load_profile.round_order_seed).shuffle(schedule)  # noqa: S311
        write_new(
            args.output / "inputs.json",
            {
                "positive_ids": [c.gold_id for c in env.gold.cases],
                "negative_ids": [p["control"]["control_id"] for p in proposals],
                "query_order": [c.gold_id for c, _, _ in schedule],
                "requests": [r.model_dump(mode="json") for _, r, _ in schedule],
                "gold_sha256": env.gold_sha,
                "proposals_sha256": file_sha(PROPOSALS),
                "code": candidate_code(env.recipe),
                "model_config": config,
                "concurrency": 1,
                "quality_scoring_in_timer": False,
                "positive_constraints": "explicit_annotated_entity_metric_scope_period_currency",
                "negative_constraints": "entity_and_allowed_documents_only",
            },
        )
        if args.preflight_only:
            return {
                "status": "public_accuracy_preflight_ready",
                "positive_cases": len(env.gold.cases),
                "negative_proposal_cases": len(proposals),
                "negative_preconditions": negative_validation,
                "model_requests_executed": 0,
                "formal_missing_bindings": gates.readiness(require_bindings=True),
                "quality_acceptance_passed": False,
                "formal_acceptance": False,
                "private_holdout_read": False,
            }
        deadline = float(env.config.file.http.request_timeout_s)
        rows = []
        with ExitStack() as stack:
            stack.enter_context(observe_production())
            stack.enter_context(observe_client_retries("fintrace.rerank"))
            stack.enter_context(observe_client_retries("fintrace.embed"))
            stack.enter_context(observe_model_http(deps))
            for index, (case, request, positive) in enumerate(schedule):
                view = SimpleNamespace(request=lambda _case, body=request: body)
                row, outcome = await execute(view, deps, case, deadline)
                row.update(index=index, split=case.split, positive=positive)
                write_new(args.output / "outputs" / f"{index:03d}.json", row)
                row["path_observations"] = path_observations(outcome)
                if positive:
                    doc = next(
                        d for d in env.catalog.documents if d.document_id == case.document_ids[0]
                    )
                    row.update(
                        kind=case.kind,
                        market=doc.market,
                        source_language=doc.language,
                        expected_route=case.route,
                        has_retrieval_groups=any(
                            g.space in {"narrative", "table"} for g in case.evidence_groups
                        ),
                    )
                    try:
                        row["full_score"] = (
                            env.adapter.score(case, row["bundle"]) if "bundle" in row else {}
                        )
                        row["ranking"] = await score_layers(env, case, row, outcome)
                    except Exception as exc:  # noqa: BLE001 不输出驱动/凭证文本，失败题保留
                        row["scoring_error_type"] = type(exc).__name__
                else:
                    control = case.control
                    bundle = row.get("bundle", {})
                    row.update(
                        category=control["category"],
                        expected_sufficiency=control["expected_sufficiency"],
                        expected_status_matched=bundle.get("sufficiency")
                        == control["expected_sufficiency"],
                        no_numeric_answer=row["status"] == "executed"
                        and not bundle.get("answer_slots"),
                    )
                write_new(args.output / "samples" / f"{index:03d}.json", row)
                rows.append(row)
                print(
                    json.dumps(
                        {
                            "stage": "public_accuracy",
                            "completed": index + 1,
                            "total": len(schedule),
                            "status": row["status"],
                        }
                    ),
                    flush=True,
                )
        if model_config(env) != config:
            raise ValueError("public_preaccept_model_config_changed")
        summary = accuracy_summary(rows, gates)
        timing = timing_summary(rows)
        original_failed = sum(
            s.get("error_type") is not None
            for r in rows
            for s in r["spans"]
            if s["stage"] == "original_source_io"
        )
        summary.update(
            schema_version="p3-public-accuracy-preacceptance-v1",
            timing=timing,
            reliability_passed=timing["failed"] == 0
            and timing["degraded"] / len(rows) <= gates.dev_winner.degraded_ratio_max
            and not original_failed,
            original_io_failed=original_failed,
            whole_latency_target_met=timing["p95_ms"]
            <= gates.performance.whole_retrieval_p95_abs_max_ms,
            negative_preconditions=negative_validation,
            formal_missing_bindings=gates.readiness(require_bindings=True),
            formal_qualification_ready=False,
            formal_acceptance=False,
            lexical_budget_passed=None,
            formal_three_round_performance_measured=False,
            real_models_and_original_io_included=True,
            original_provider="http",
            no_response_cache=True,
            private_holdout_read=False,
        )
        return summary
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
        write_new(
            args.output / "registration.json",
            {
                "engineering_identity": identity,
                "protocol_sha256": file_sha(args.gates),
                "protocol_version": gates.protocol,
                "formal_acceptance": False,
                "positive_denominator": 160,
                "negative_proposal_denominator": 42,
                "scope": "public_train_dev_accuracy_preacceptance",
            },
        )
        with corpus_guard(
            args.manifest,
            args.binding,
            audit_directory=args.output / "guard",
            guard_original_store=True,
        ) as ctx:
            result = asyncio.run(run(ctx, args, gates))
        if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in files):
            raise ValueError("public_preaccept_source_changed")
        if any(file_sha(ROOT / r["path"]) != r["sha256"] for r in policy_files):
            raise ValueError("public_preaccept_protocol_changed")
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
        # 0 表示有效采样完成，质量通过与正式资格必须查看分项字段。
        return 0
    except Exception as exc:  # noqa: BLE001 不泄漏驱动/模型凭证
        write_new(
            args.output / "invalid.json",
            {"valid": False, "error_type": type(exc).__name__, "formal_acceptance": False},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

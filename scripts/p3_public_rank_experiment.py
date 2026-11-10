"""公开工程冻结、Train 参数选择、Dev 同源排名与分阶段耗时诊断；不消费 Holdout。"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import math
import random
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.api.routers.retrieve import _parse, run_evidence_retrieval
from app.api.schemas.retrieve import bundle_to_model
from app.rag.fanout import ChannelRun, FanoutResult, _lexical_candidates
from app.rag.lexical import LEXICAL_RULE_VERSION
from app.rag.query_analysis import retrieval_query
from app.rag.source_eligibility import filter_uncitable_intros
from app.rag.vector import EvidenceSpace
from scripts.p3_adopted_protocol import load_adopted, policy
from scripts.p3_bm25_rank import FORMULA_VERSION, PublicBm25Ranker, build_reference
from scripts.p3_corpus_guard import corpus_guard, file_sha
from scripts.p3_gold_contract import canonical_sha256
from scripts.p3_public_preaccept import candidate_code
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_rank_metrics import METRIC_VERSION, aggregate, ranked_metrics
from scripts.p3_retrieval_trace import RetrievalTrace, activate, observe_production
from scripts.p3_split_gold import write_new
from scripts.p3_ts_rank import retrieve_ts_rank


def percentile(values: list[float], fraction: float) -> float | None:
    return sorted(values)[math.ceil(fraction * len(values)) - 1] if values else None


def timing_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    stages = sorted({k for r in rows for k in r["durations_ms"]})
    return {
        "requests": len(rows),
        "failed": sum(r["status"] != "executed" for r in rows),
        "degraded": sum(r.get("health") == "degraded" for r in rows),
        "p50_ms": percentile([r["elapsed_ms"] for r in rows], 0.5),
        "p95_ms": percentile([r["elapsed_ms"] for r in rows], 0.95),
        "max_ms": max((r["elapsed_ms"] for r in rows), default=None),
        "stages": {
            k: {
                "observed_requests": sum(k in r["durations_ms"] for r in rows),
                "p50_ms": percentile(
                    [r["durations_ms"][k] for r in rows if k in r["durations_ms"]], 0.5
                ),
                "p95_ms": percentile(
                    [r["durations_ms"][k] for r in rows if k in r["durations_ms"]], 0.95
                ),
                "max_ms": max(r["durations_ms"][k] for r in rows if k in r["durations_ms"]),
            }
            for k in stages
        },
        "slowest": [
            {k: r[k] for k in ("gold_id", "elapsed_ms", "status", "durations_ms")}
            for r in sorted(rows, key=lambda r: r["elapsed_ms"], reverse=True)[:5]
        ],
        "percentile_algorithm": "nearest_rank_ceil",
        "nested_and_parallel_spans_are_not_additive": True,
    }


def grid_parameters(gates: Any, space: EvidenceSpace) -> list[dict[str, float]]:
    grid = getattr(gates.bm25.train_grid, space.value)
    return [{"k1": k1, "b": b} for k1, b in itertools.product(grid.k1, grid.b)]


def choose_parameter(rows: list[dict[str, Any]]) -> dict[str, Any]:
    # 已冻结顺序打破完全并列，不借 Dev 选择参数。
    if not rows or any(r["metrics"]["zero_idcg_cases"] for r in rows):
        raise ValueError("train_parameter_selection_incomplete")
    return max(
        rows,
        key=lambda r: (
            r["metrics"]["complete"],
            r["metrics"]["macro_recall"],
            r["metrics"]["macro_mrr"],
        ),
    )


async def fit(
    env: PublicRankEnvironment, reference: dict[str, Any], gates: Any, output: Path
) -> dict[str, Any]:
    results, winners = {}, {}
    for space in EvidenceSpace:
        grid = grid_parameters(gates, space)
        accum: list[list[dict[str, Any]]] = [[] for _ in grid]
        cases = [
            c
            for c in env.gold.cases
            if c.split == "train" and any(g.space == space.value for g in c.evidence_groups)
        ]
        for ci, case in enumerate(cases, 1):
            reduced, universe = await env.source_universe(case)
            reduced = reduced.model_copy(
                update={
                    "evidence_groups": [
                        g for g in reduced.evidence_groups if g.space == space.value
                    ]
                }
            )
            request = env.request(case)
            query = retrieval_query(_parse(request))
            rankings = []
            for params in grid:
                parameters = {s.value: params for s in EvidenceSpace}
                ranker = PublicBm25Ranker(env.ctx, reference, parameters)
                async with env.sessions() as session:
                    channel_result = await ranker(
                        session, query, allowed_doc_ids=request.allowed_doc_ids, space=space
                    )
                    channel = ChannelRun(
                        channel_result.channel,
                        "ok",
                        _lexical_candidates(channel_result),
                        requested=channel_result.requested,
                    )
                    filtered = await filter_uncitable_intros(
                        session, FanoutResult((channel,), False), request.allowed_doc_ids
                    )
                rankings.append(filtered.runs[0].candidates)
            ids = {r.chunk_id for ranked in rankings for r in ranked}
            cache = {**universe, **await env.hydrate_candidates(case, ids - universe.keys())}
            for i, ranked in enumerate(rankings):
                metric = ranked_metrics(
                    [cache[r.chunk_id] for r in ranked],
                    list(universe.values()),
                    case=reduced,
                    catalog=env.catalog,
                    k=ranked_limit(space),
                )
                accum[i].append(
                    {
                        "gold_id": case.gold_id,
                        **metric,
                        "candidate_ids": [str(r.chunk_id) for r in ranked],
                    }
                )
            print(
                json.dumps(
                    {
                        "stage": "train_grid",
                        "space": space.value,
                        "completed": ci,
                        "total": len(cases),
                    }
                ),
                flush=True,
            )
        rows = [
            {"parameters": p, "metrics": aggregate(a), "cases": a}
            for p, a in zip(grid, accum, strict=True)
        ]
        winner = choose_parameter(rows)
        winners[space.value] = winner["parameters"]
        results[space.value] = rows
    result = {
        "reference_sha256": reference["reference_sha256"],
        "parameters": winners,
        "fit_split": "train",
        "selection": "Complete_then_Recall_then_MRR_then_grid_order",
        "grid_results": results,
        "dev_used_for_parameter_selection": False,
    }
    write_new(output / "train-grid.json", result)
    frozen = {k: v for k, v in result.items() if k != "grid_results"}
    frozen["parameters_sha256"] = canonical_sha256(frozen)
    # 此文件必须在第一条 Dev 请求前创建。
    write_new(output / "train-selected-parameters.json", frozen)
    return frozen


def ranked_limit(space: EvidenceSpace) -> int:
    return 40 if space is EvidenceSpace.NARRATIVE else 30


class RequestEnvironment(Protocol):
    def request(self, case: Any) -> Any: ...


async def execute(
    env: RequestEnvironment, deps: Any, case: Any, deadline_s: float
) -> tuple[dict, Any]:
    trace = RetrievalTrace()
    started = time.monotonic()
    row: dict[str, Any] = {"gold_id": case.gold_id, "status": "executed"}
    try:
        with activate(trace):
            # 与 HTTP 请求中间件同一外层截止时间，超时保留原分母。
            async with asyncio.timeout(deadline_s):
                bundle = await run_evidence_retrieval(
                    deps, body=env.request(case), deadline=started + deadline_s
                )
        row["elapsed_ms"] = (time.monotonic() - started) * 1000
        row["bundle"] = bundle_to_model(bundle).model_dump(mode="json")
        row["health"] = row["bundle"]["retrieval_health"]
    except Exception as exc:  # noqa: BLE001 — 不输出包含连接凭证的驱动异常。
        row.update(
            status="execution_error",
            error_type=type(exc).__name__,
            elapsed_ms=(time.monotonic() - started) * 1000,
        )
    row["durations_ms"], row["spans"] = trace.durations(), trace.events
    return row, trace.retrieval


async def score_layers(env: PublicRankEnvironment, case: Any, row: dict, outcome: Any) -> dict:
    reduced, universe = await env.source_universe(case)
    if not reduced.evidence_groups:
        return {"applicable": False, "reason": "pure_structured_separate_denominator"}
    layers: dict[str, list[UUID]] = {
        "L1_narrative40": [],
        "L1_table30": [],
        "L2_rrf100": [],
        "L3_rerank10": [],
        "L3_rerank8": [],
        "L3_rerank5": [],
    }
    if outcome is not None:
        for run in outcome.fanout.runs:
            if run.channel in ("narrative_lexical", "table_lexical"):
                key = "L1_narrative40" if run.channel == "narrative_lexical" else "L1_table30"
                layers[key] = [r.chunk_id for r in run.candidates]
        layers["L2_rrf100"] = [r.chunk_id for r in outcome.rrf.candidates]
        # 回落 RRF 仍计 L4，不能伪装成一次成功的 L3 rerank。
        layers["L3_rerank10"] = [UUID(str(r.chunk_id)) for r in outcome.rerank.chain.reranked]
        layers["L3_rerank8"] = layers["L3_rerank10"][:8]
        layers["L3_rerank5"] = layers["L3_rerank10"][:5]
    ids = {i for values in layers.values() for i in values}
    cache = {**universe, **await env.hydrate_candidates(case, ids - universe.keys())}
    ideals = list(universe.values())
    result: dict[str, Any] = {
        name: ranked_metrics(
            [cache[i] for i in values],
            ideals,
            case=reduced,
            catalog=env.catalog,
            k={
                "L1_narrative40": 40,
                "L1_table30": 30,
                "L2_rrf100": 100,
                "L3_rerank10": 10,
                "L3_rerank8": 8,
                "L3_rerank5": 5,
            }[name],
        )
        for name, values in layers.items()
    }
    union = layers["L1_narrative40"] + layers["L1_table30"]
    result["L1_union70"] = ranked_metrics(
        [cache[i] for i in union], ideals, case=reduced, catalog=env.catalog, k=70
    )
    result["L1_union70"]["rank_order_note"] = "two_channel_union_only_no_fused_mrr_claim"
    delivered, unmatched = delivery_sequence(row.get("bundle", {}).get("items", []), env.adapter)
    result["unregistered_delivered_sources"] = unmatched
    result["L4_delivered8"] = ranked_metrics(
        delivered, ideals, case=reduced, catalog=env.catalog, k=8
    )
    result["applicable"] = True
    result["ranked_ids"] = {k: [str(i) for i in v] for k, v in layers.items()}
    return result


def delivery_sequence(items: list[dict[str, Any]], adapter: Any) -> tuple[list[Any], list[dict]]:
    """非注册来源是原名次零分干扰项，不是无效标注或可压缩的空位。"""
    delivered: list[Any] = [None] * 10
    seen, unmatched = set(), []
    for item in items:
        if item["source_type"] not in ("narrative", "table"):
            continue
        rank = item["final_rank"]
        if type(rank) is not int or not 1 <= rank <= 10:
            raise ValueError("delivery_rank_missing_or_out_of_bounds")
        if rank in seen:
            raise ValueError("delivery_rank_duplicate")
        seen.add(rank)
        if not adapter.references(item):
            unmatched.append(
                {
                    "rank": rank,
                    "evidence_id": item["evidence_id"],
                    "reason": "no_registered_source_coverage",
                }
            )
            continue
        delivered[rank - 1] = adapter.candidate(item, delivered_items=items)
    return delivered, unmatched


async def compare(
    env: PublicRankEnvironment,
    frozen: dict[str, Any],
    reference: dict[str, Any],
    output: Path,
    seed: int,
) -> dict[str, Any]:
    cases = [c for c in env.gold.cases if c.split == "dev"]
    random.Random(seed).shuffle(cases)  # noqa: S311 — deterministic evaluation order.
    deps = env.model_dependencies()
    deadline = float(env.config.file.http.request_timeout_s)
    arms = {}
    for arm in ("ts_rank", "bm25"):
        ranker = (
            PublicBm25Ranker(env.ctx, reference, frozen["parameters"])
            if arm == "bm25"
            else retrieve_ts_rank
        )
        rows = []
        with observe_production(ranker):
            for i in range(10):
                warm, _ = await execute(env, deps, cases[i], deadline)
                write_new(output / arm / "warmup" / f"{i:02d}.json", warm)
            for i, case in enumerate(cases, 1):
                row, outcome = await execute(env, deps, case, deadline)
                write_new(output / arm / "outputs" / f"{case.gold_id}.json", row)
                # 截止 elapsed_ms 已停止。来源全集/层级评分不得混入检索延迟。
                scoring_start = time.monotonic()
                row["ranking"] = await score_layers(env, case, row, outcome)
                row["full_score"] = (
                    env.adapter.score(case, row["bundle"])
                    if "bundle" in row
                    else {
                        "complete": False,
                        "group_numerator": 0,
                        "group_denominator": len(case.evidence_groups),
                    }
                )
                row["scoring_overhead_ms"] = (time.monotonic() - scoring_start) * 1000
                document = next(
                    d for d in env.catalog.documents if d.document_id == case.document_ids[0]
                )
                row["kind"], row["market"], row["source_language"] = (
                    case.kind,
                    document.market,
                    document.language,
                )
                write_new(output / arm / "queries" / f"{case.gold_id}.json", row)
                rows.append(row)
                print(
                    json.dumps(
                        {
                            "stage": "dev",
                            "arm": arm,
                            "completed": i,
                            "total": len(cases),
                            "elapsed_ms": row["elapsed_ms"],
                            "status": row["status"],
                        }
                    ),
                    flush=True,
                )
        ranked_rows = [r for r in rows if r["ranking"]["applicable"]]
        names = [k for k in ranked_rows[0]["ranking"] if k.startswith("L")]
        arms[arm] = {
            "timing": timing_summary(rows),
            "layers": {k: aggregate([r["ranking"][k] for r in ranked_rows]) for k in names},
            "single_hop": aggregate(
                [
                    r["ranking"]["L3_rerank10"]
                    for r in ranked_rows
                    if r["kind"] in ("narrative_single_hop", "table_single_hop")
                ]
            ),
            "table_at5": aggregate(
                [r["ranking"]["L3_rerank5"] for r in ranked_rows if r["kind"] == "table_single_hop"]
            ),
            "slices": {
                market: aggregate(
                    [r["ranking"]["L3_rerank10"] for r in ranked_rows if r["market"] == market]
                )
                for market in sorted({r["market"] for r in ranked_rows})
            },
            "full_source_complete": sum(r["full_score"]["complete"] for r in rows),
            "full_source_cases": len(rows),
            "full_source_group_hits": sum(r["full_score"]["group_numerator"] for r in rows),
            "full_source_group_total": sum(r["full_score"]["group_denominator"] for r in rows),
            "query_order": [c.gold_id for c in cases],
        }
    return {
        "arms": arms,
        "performance_kind": "one_round_diagnostic_60_dev_per_arm",
        "performance_formal_requirement_met": False,
        "warmup_per_arm": 10,
        "request_deadline_s": deadline,
        "external_model_wait_included": True,
        "quality_scoring_excluded_from_timer": True,
        "no_response_cache": True,
        "dev_parameter_search": False,
        "baseline_kept_in_production": True,
        "formal_promotion": False,
        "private_holdout_read": False,
    }


async def run(ctx: Any, args: Any, gates: Any) -> dict[str, Any]:
    env = PublicRankEnvironment(ctx, args.binding)
    try:
        reference = build_reference(ctx)
        write_new(args.output / "reference.json", reference)
        frozen = await fit(env, reference, gates, args.output)
        result = await compare(
            env, frozen, reference, args.output, gates.performance.load_profile.round_order_seed
        )
        result["train_selected_parameters"] = frozen
        result["reference_summary"] = {
            s: {k: v for k, v in r.items() if k != "df"} for s, r in reference["spaces"].items()
        }
        return result
    finally:
        await env.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    gates_path = ROOT / "docs/evaluation/p3/protocol-adopted-v1/gates.json"
    gates = load_adopted(gates_path)
    args.output.mkdir(parents=True, exist_ok=False)
    registration = {
        "schema_version": "p3-public-rank-engineering-freeze-v1",
        "scope": "public_train_dev",
        "formal_acceptance": False,
        "formal_missing_bindings": gates.readiness(require_bindings=True),
        "protocol_adopted": True,
        "policy_sha256": canonical_sha256(policy(json.loads(gates_path.read_bytes()))),
        "candidate": candidate_code(json.loads((args.binding / "producer.json").read_bytes())),
        "formula_version": FORMULA_VERSION,
        "metric_version": METRIC_VERSION,
        "lexical_rule_version": LEXICAL_RULE_VERSION,
        "grid": gates.bm25.model_dump(mode="json"),
        "winner_selection": "Train_Complete_Recall_MRR_grid_order_no_Dev_search",
        "diagnostic": {
            "rounds": 1,
            "population": "all_60_public_Dev_positive_cases",
            "warmup_per_arm": 10,
            "concurrency": 1,
            "arm_order": ["ts_rank", "bm25"],
            "deadline": "unchanged_current_ConfigManager_http_request_timeout_s",
        },
        "baseline_default_unchanged": True,
        "private_holdout_read": False,
        "public_dev_already_seen_in_source_repairs": True,
        "not_an_unseen_generalization_claim": True,
    }
    write_new(args.output / "registration.json", registration)
    try:
        with corpus_guard(args.manifest, args.binding) as ctx:
            result = asyncio.run(run(ctx, args, gates))
        result["guard"] = ctx.receipt
        result["registration_sha256"] = file_sha(args.output / "registration.json")
        write_new(args.output / "summary.json", result)
        write_new(
            args.output / "files.sha256.json",
            {
                p.relative_to(args.output).as_posix(): file_sha(p)
                for p in sorted(args.output.rglob("*"))
                if p.is_file()
            },
        )
        print(
            json.dumps(
                {"status": "public_rank_completed", "arms": result["arms"]}, ensure_ascii=False
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001 — 不回显模型或数据库凭证。
        write_new(
            args.output / "failure.json",
            {
                "status": "experiment_invalid",
                "error_type": type(exc).__name__,
                "frames": [
                    {"file": Path(f.filename).name, "line": f.lineno, "function": f.name}
                    for f in traceback.extract_tb(exc.__traceback__)
                ],
            },
        )
        print(json.dumps({"status": "experiment_invalid", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

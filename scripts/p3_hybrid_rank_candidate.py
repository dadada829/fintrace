"""独立公开候选：表格 BM25、正文生产 ts_rank；不注册为生产默认。"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
import time
from collections.abc import Collection
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routers import retrieve as router
from app.api.routers.retrieve import _parse
from app.errors import RerankUnavailableError
from app.rag.evaluation import DEFAULT_CALIBRATIONS
from app.rag.fanout import ChannelRun, FanoutResult, _lexical_candidates
from app.rag.lexical import retrieve_lexical_channel
from app.rag.query_analysis import retrieval_query
from app.rag.source_eligibility import filter_uncitable_intros
from app.rag.vector import EvidenceSpace
from scripts.p3_bm25_rank import FORMULA_VERSION, PublicBm25Ranker, build_reference
from scripts.p3_build_corpus_manifest import binding_inputs
from scripts.p3_corpus_guard import corpus_guard, file_sha, load_manifest, require_same
from scripts.p3_gold_contract import canonical_sha256, load_gold
from scripts.p3_public_rank_env import PublicRankEnvironment
from scripts.p3_public_rank_experiment import execute, score_layers, timing_summary
from scripts.p3_rank_metrics import aggregate, ranked_metrics
from scripts.p3_retrieval_trace import observe_production
from scripts.p3_split_gold import write_new

VERSION = "p3-table-bm25-narrative-ts-rank-v1"
ALGORITHMS = {"narrative": "lexical_ts_rank", "table": "lexical_bm25"}


def validate_parameters(frozen: dict[str, Any]) -> None:
    """只接受 Train 冻结的参数，不能根据本轮 Dev 结果换参数。"""
    material = {k: v for k, v in frozen.items() if k != "parameters_sha256"}
    if frozen.get("parameters_sha256") != canonical_sha256(material):
        raise ValueError("hybrid_parameters_hash_changed")
    if (
        frozen.get("fit_split") != "train"
        or frozen.get("dev_used_for_parameter_selection") is not False
    ):
        raise ValueError("hybrid_parameters_not_train_frozen")
    params = frozen["parameters"]["table"]
    for key in ("k1", "b"):
        value = params[key]
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError("hybrid_parameters_invalid")
    if params["k1"] <= 0 or not 0 <= params["b"] <= 1:
        raise ValueError("hybrid_parameters_invalid")


class HybridLexicalRanker:
    """显式传给实验观察器的覆盖器；原文通道保持当前生产函数行为。"""

    def __init__(self, ctx: Any, reference: dict[str, Any], frozen: dict[str, Any]) -> None:
        validate_parameters(frozen)
        require_same(frozen["reference_sha256"], reference["reference_sha256"])
        # PublicBm25Ranker 校验参考统计与活跃语料、规则、公式的绑定。
        self.table = PublicBm25Ranker(ctx, reference, frozen["parameters"])

    async def __call__(
        self,
        session: AsyncSession,
        query: str,
        *,
        allowed_doc_ids: Collection[UUID],
        space: EvidenceSpace,
        limit: int | None = None,
    ) -> Any:
        self.table.ctx.require_active()
        if space not in (EvidenceSpace.NARRATIVE, EvidenceSpace.TABLE):
            raise ValueError("hybrid_space_invalid")
        ranker = self.table if space is EvidenceSpace.TABLE else retrieve_lexical_channel
        return await ranker(
            session, query, allowed_doc_ids=allowed_doc_ids, space=space, limit=limit
        )


class UnavailableRerank:
    """受控故障：走真实异常回落代码，不向外部端点发送请求。"""

    configured = True
    max_documents = 100
    model = "candidate-injected-rerank-unavailable"

    async def rerank(self, *args: Any, **kwargs: Any) -> Any:
        raise RerankUnavailableError("candidate_injected_unavailable")


@contextmanager
def observe_candidate(ranker: Any, *, scenario: str = "normal") -> Any:
    """仅独立、串行实验进程使用；异常后恢复所有入口，不登记默认算法。"""
    if scenario not in ("normal", "rerank_failed"):
        raise ValueError("hybrid_scenario_invalid")
    if DEFAULT_CALIBRATIONS.all():
        raise ValueError("hybrid_requires_separate_calibration")
    with observe_production(ranker):
        original = router._run_rerank

        async def unavailable(deps: Any, *args: Any, **kwargs: Any) -> Any:
            return await original(replace(deps, rerank=UnavailableRerank()), *args, **kwargs)

        try:
            if scenario == "rerank_failed":
                router._run_rerank = unavailable
            yield
        finally:
            router._run_rerank = original


async def compare_chains(env: Any, ranker: Any, deps: Any, output: Path) -> dict[str, Any]:
    """供具备冻结向量/真实模型预算的调用方使用；本模块不自行创建模型客户端。

    调用方须持有原 corpus_guard，after 校验通过后才能发布返回值；
    deps 的正常分支可发真实请求，故 CLI 的零模型模式不会调用本函数。
    """
    result = {}
    cases = sorted((c for c in env.gold.cases if c.split == "dev"), key=lambda c: c.gold_id)
    for scenario in ("normal", "rerank_failed"):
        arms = {}
        for arm, override in (("baseline", None), ("candidate", ranker)):
            rows = []
            with observe_candidate(override, scenario=scenario):
                for case in cases:
                    row, outcome = await execute(
                        env, deps, case, float(env.config.file.http.request_timeout_s)
                    )
                    row["ranking"] = await score_layers(env, case, row, outcome)
                    write_new(output / scenario / arm / f"{case.gold_id}.json", row)
                    rows.append(row)
            ranked = [r for r in rows if r["ranking"]["applicable"]]
            names = ("L1_narrative40", "L1_table30", "L2_rrf100", "L3_rerank10", "L4_delivered8")
            arms[arm] = {
                "timing": timing_summary(rows),
                "layers": {name: aggregate([r["ranking"][name] for r in ranked]) for name in names},
                "sufficiency": {
                    state: sum(r.get("bundle", {}).get("sufficiency") == state for r in rows)
                    for state in ("sufficient", "insufficient", "ambiguous", "conflicting")
                },
            }
        result[scenario] = {
            "status": "measured_pending_after_guard",
            "arms": arms,
            "fault_mode": "injected_immediate_unavailable" if scenario == "rerank_failed" else None,
        }
    return result


def empty_report() -> dict[str, Any]:
    return {
        "schema_version": VERSION,
        "status": "prepared",
        "baseline_default_unchanged": True,
        "formal_promotion": False,
        "private_holdout_read": False,
        "model_calls": 0,
        "algorithms": ALGORITHMS,
        "channels": {space.value: {"status": "not_run"} for space in EvidenceSpace},
        "chains": {
            "normal": {
                "status": "not_run",
                "reason": "requires_frozen_four_channel_inputs_and_rerank",
            },
            "rerank_failed": {
                "status": "not_run",
                "reason": "requires_frozen_four_channel_inputs_and_actual_hydration",
                "delivery": "original_rrf_top10_hydrate_then_valid_top8",
            },
        },
        "calibration": {
            "status": "not_registered",
            "raw_scores_cross_algorithm_comparable": False,
            "probabilistic_sufficiency_without_calibration": "insufficient",
        },
        "scale_experiments": {
            "more_questions_fixed_corpus": "not_run",
            "larger_corpus_fixed_questions": "not_run",
        },
    }


def registration(manifest: Path, binding: Path, parameters: Path) -> dict[str, Any]:
    corpus = load_manifest(manifest)
    # 制备清单只核验公开输入快照；运行资格仍必须经过原 corpus_guard。
    # 跨阶段源码变化可阻止实测，但不应阻止记录一个“未具运行资格”的独立候选。
    gold, digest = load_gold(
        binding / "gold.json", binding / "gold.access.json", operator="engineer"
    )
    if len(gold.cases) != 160 or any(c.split == "holdout" for c in gold.cases):
        raise ValueError("public_manifest_gold_denominator_invalid")
    if any(Path(name).name != name for name in corpus.input_bindings):
        raise ValueError("public_binding_path_invalid")
    bindings = {name: file_sha(binding / name) for name in corpus.input_bindings}
    require_same(corpus.input_bindings, bindings)
    require_same(digest, bindings["gold.json"])
    eligibility = {"status": "requires_live_guard"}
    try:
        binding_inputs(binding)
    except ValueError as exc:
        if str(exc) not in {
            "ingestion_dependency_changed_since_production",
            "production_dependency_lock_changed",
        }:
            raise
        eligibility = {"status": "blocked", "reason": str(exc)}
    frozen = json.loads(parameters.read_bytes())
    validate_parameters(frozen)
    files = [
        *sorted((ROOT / "backend/app").rglob("*.py")),
        *sorted((ROOT / "scripts").glob("p3_*.py")),
    ]
    sources = {p.relative_to(ROOT).as_posix(): file_sha(p) for p in files}
    value = {
        "version": VERSION,
        "algorithms": ALGORITHMS,
        "corpus_sha256": corpus.corpus_sha256,
        "bindings": bindings,
        "parameter_file_sha256": file_sha(parameters),
        "frozen_parameters": frozen,
        "formula_version": FORMULA_VERSION,
        "source_sha256": sources,
        "source_set_sha256": canonical_sha256(sources),
        "dependency_lock_sha256": file_sha(ROOT / "backend/uv.lock"),
        "baseline": "current_production_ts_rank_both_spaces",
        "candidate_only": True,
        "live_guard_verified": False,
        "eligibility": eligibility,
        "dev_parameter_search": False,
        "metric_population": "all_public_dev_cases_with_table_or_narrative_groups",
    }
    return {**value, "candidate_sha256": canonical_sha256(value)}


async def compare_lexical(env: Any, ranker: HybridLexicalRanker, output: Path) -> dict[str, Any]:
    """零模型词法对照；不把两路词法并集冒充四路 RRF 或最终交付。"""
    rows = []
    cases = sorted((c for c in env.gold.cases if c.split == "dev"), key=lambda c: c.gold_id)
    for case in cases:
        reduced, universe = await env.source_universe(case)
        if not reduced.evidence_groups:
            continue
        request = env.request(case)
        query = retrieval_query(_parse(request))
        metrics: dict[str, Any] = {}
        for arm, retrieve in (("baseline", retrieve_lexical_channel), ("candidate", ranker)):
            metrics[arm] = {}
            for space in EvidenceSpace:
                started = time.monotonic()
                async with env.sessions() as session:
                    result = await retrieve(
                        session, query, allowed_doc_ids=request.allowed_doc_ids, space=space
                    )
                    run = ChannelRun(
                        result.channel,
                        "ok",
                        _lexical_candidates(result),
                        requested=result.requested,
                    )
                    filtered = await filter_uncitable_intros(
                        session, FanoutResult((run,), False), request.allowed_doc_ids
                    )
                elapsed_ms = (time.monotonic() - started) * 1000
                candidates = filtered.runs[0].candidates
                ids = {r.chunk_id for r in candidates}
                cache = {**universe, **await env.hydrate_candidates(case, ids - universe.keys())}
                metric = ranked_metrics(
                    [cache[r.chunk_id] for r in candidates],
                    list(universe.values()),
                    case=reduced,
                    catalog=env.catalog,
                    k=result.requested,
                )
                metrics[arm][space.value] = {
                    **metric,
                    "elapsed_ms": elapsed_ms,
                    "scoring_source": result.scoring_source,
                    "candidate_ids": [str(r.chunk_id) for r in candidates],
                }
        row = {"gold_id": case.gold_id, "metrics": metrics}
        write_new(output / "queries" / f"{case.gold_id}.json", row)
        rows.append(row)
    return {
        space.value: {
            "status": "measured" if rows else "no_applicable_cases",
            "population": "same_mixed_ranking_questions_not_space_specific_pass_rate",
            **{
                arm: aggregate([r["metrics"][arm][space.value] for r in rows])
                for arm in ("baseline", "candidate")
            },
        }
        for space in EvidenceSpace
    }


async def run_lexical(args: Any, ctx: Any) -> dict[str, Any]:
    # 这是纯排名实验，不允许借用旧量纲阈值签署混合评分的充分性。
    if DEFAULT_CALIBRATIONS.all():
        raise ValueError("hybrid_requires_separate_calibration")
    reference = build_reference(ctx)
    frozen = json.loads(args.parameters.read_bytes())
    ranker = HybridLexicalRanker(ctx, reference, frozen)
    write_new(args.output / "reference.json", reference)
    env = PublicRankEnvironment(ctx, args.binding)
    try:
        return await compare_lexical(env, ranker, args.output)
    finally:
        await env.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--parameters", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--lexical-only", action="store_true", help="在原只读 guard 下运行零模型词法对照"
    )
    args = parser.parse_args(argv)
    # O_EXCL 风格目录与 write_new 保证新版本不覆盖旧报告。
    args.output.mkdir(parents=True, exist_ok=False)
    report = empty_report()
    code = 0
    try:
        registered = registration(args.manifest, args.binding, args.parameters)
        write_new(args.output / "candidate.json", registered)
        report["candidate_sha256"] = registered["candidate_sha256"]
        report["eligibility"] = registered.get("eligibility", {"status": "requires_live_guard"})
        if args.lexical_only:
            with corpus_guard(
                args.manifest, args.binding, audit_directory=args.output / "guard"
            ) as ctx:
                channels = asyncio.run(run_lexical(args, ctx))
            # 仅 after guard 通过后发布测量；失败的中间输出不算有效成绩。
            report.update(status="lexical_only_completed", channels=channels, guard=ctx.receipt)
    except Exception as exc:  # noqa: BLE001 — 不输出可能携带凭证的驱动异常内容。
        safe_codes = {
            "ingestion_dependency_changed_since_production",
            "production_dependency_lock_changed",
            "live_corpus_or_environment_changed",
            "public_runtime_credentials_missing",
            "hybrid_requires_separate_calibration",
        }
        report.update(status="blocked", error_type=type(exc).__name__)
        if str(exc) in safe_codes:
            report["blocker"] = str(exc)
        code = 2
    write_new(args.output / "report.json", report)
    print(json.dumps({k: report[k] for k in ("status", "model_calls", "formal_promotion")}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
